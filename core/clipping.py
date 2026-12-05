"""7.21 clipping hustle — getting paid to clip.

The money model: creators/agencies run "clipping campaigns" (often via Whop, Discord, or a creator's
own programme). You cut short clips from their long content, post on TikTok/IG/YT with the tags they
require, submit the links, and get paid per 1,000 views (e.g. £0.50–£2 / 1k) up to a budget cap, usually
once a clip passes a minimum view count.

This module tracks that side:
- campaigns you've joined (who pays, the rate, the rules),
- clips you've posted and their view counts -> estimated earnings,
- payouts actually received -> booked into the money pages as the "Clipping" venture.

ORION does NOT auto-post or auto-submit anything (that's how accounts get banned) — you stay in control.
The actual editing is done by the clip tools in video.py (clip_hype / video_shorts): cut vertical,
captioned, hooked clips from a recording.
"""
import json
import os
import time
import uuid

from .paths import DATA_DIR
from .safeio import write_json
from .tools import CTX, tool

STORE = os.path.join(DATA_DIR, "clipping.json")
MAX_CAMPAIGNS = 12


def _title():
    return CTX.get("config", {}).get("user_title", "sir")


def _load():
    try:
        with open(STORE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("campaigns", [])
    d.setdefault("clips", [])
    return d


def _save(d):
    write_json(STORE, d, indent=1)


def _find_campaign(d, name):
    name = (name or "").strip().lower()
    for c in d["campaigns"]:
        if c["name"].lower() == name or c["id"] == name:
            return c
    # loose contains match
    for c in d["campaigns"]:
        if name and name in c["name"].lower():
            return c
    return None


def _est(clip, camp):
    """Estimated earnings for a clip given its campaign's rate, gated by the min-views qualifier."""
    if not camp:
        return 0.0
    if clip["views"] < camp.get("min_views", 0):
        return 0.0
    gross = clip["views"] / 1000.0 * camp.get("rate", 0)
    cap = camp.get("cap")
    return round(min(gross, cap) if cap else gross, 2)


@tool("CLIPPING CAMPAIGN: save a clipping deal you've joined (a creator/agency that pays you per views for "
      "clips you post). Use for 'I joined a clipping campaign', 'add a clipping deal'.",
      {"name": ("string", "Who/what it's for, e.g. 'Sidemen clips' or 'KSI Whop'", True),
       "rate": ("number", "Pay per 1,000 views in £ (e.g. 0.8)", True),
       "platform": ("string", "Where you post: tiktok / youtube / instagram (optional)", False),
       "min_views": ("number", "Minimum views a clip needs to qualify for pay (optional)", False),
       "cap": ("number", "Most you can earn from this campaign in £ (budget cap, optional)", False),
       "rules": ("string", "Key rules to remember — required tags, which content, etc. (optional)", False)})
def clip_campaign_add(name, rate, platform="", min_views=0, cap=0, rules=""):
    if not (name or "").strip():
        return "ERROR: name the campaign."
    d = _load()
    if len(d["campaigns"]) >= MAX_CAMPAIGNS:
        return f"You've already got {MAX_CAMPAIGNS} campaigns tracked, {_title()} — remove one first."
    c = {"id": uuid.uuid4().hex[:5], "name": name.strip()[:50], "rate": round(float(rate), 3),
         "platform": (platform or "").strip().lower()[:12], "min_views": int(min_views or 0),
         "cap": round(float(cap), 2) if cap else None, "rules": (rules or "").strip()[:200],
         "added": time.time()}
    d["campaigns"].append(c)
    _save(d)
    bits = [f"£{c['rate']:.2f}/1k views"]
    if c["min_views"]:
        bits.append(f"min {c['min_views']:,} views to qualify")
    if c["cap"]:
        bits.append(f"cap £{c['cap']:.0f}")
    extra = (" — " + ", ".join(bits)) if bits else ""
    return (f"Tracking clipping campaign \"{c['name']}\"{extra}, {_title()}. "
            f"Log clips with 'add clip <url> to {c['name']}'.")


@tool("CLIPPING: list the clipping campaigns you've joined and their rules.")
def clip_campaigns():
    d = _load()
    if not d["campaigns"]:
        return (f"No clipping campaigns tracked yet, {_title()}. When you join one, tell me the name and the "
                f"pay per 1,000 views and I'll track it.")
    out = []
    for c in d["campaigns"]:
        line = f"{c['name']}: £{c['rate']:.2f}/1k"
        if c["platform"]:
            line += f" on {c['platform']}"
        if c["min_views"]:
            line += f", min {c['min_views']:,}"
        if c["cap"]:
            line += f", cap £{c['cap']:.0f}"
        if c["rules"]:
            line += f" — {c['rules']}"
        out.append(line)
    return "Clipping campaigns:\n" + "\n".join(out)


@tool("CLIPPING: log a clip you posted for a campaign (so ORION can track its views and estimate pay). "
      "Use for 'add clip <url>', 'I posted a clip for <campaign>'.",
      {"url": ("string", "Link to the clip you posted", True),
       "campaign": ("string", "Which campaign it's for (name)", True),
       "views": ("number", "Current views if you know them (optional)", False)})
def clip_post_add(url, campaign, views=0):
    if not (url or "").strip():
        return "ERROR: give me the clip's link."
    d = _load()
    camp = _find_campaign(d, campaign)
    if not camp:
        return (f"I'm not tracking a campaign called '{campaign}', {_title()}. Add it first with its "
                f"pay-per-1k rate, then log the clip.")
    clip = {"id": uuid.uuid4().hex[:5], "url": url.strip()[:300], "camp": camp["id"],
            "views": int(views or 0), "paid": 0.0, "added": time.strftime("%Y-%m-%d")}
    d["clips"].append(clip)
    _save(d)
    est = _est(clip, camp)
    tail = f" Est. so far: £{est:.2f}." if clip["views"] else ""
    return f"Logged your clip for {camp['name']}, {_title()}.{tail} Tell me its views any time to update the estimate."


@tool("CLIPPING: update the view count on a clip you posted (updates the earnings estimate). "
      "Use for 'that clip has 40k views now'.",
      {"url": ("string", "The clip's link (or part of it)", True),
       "views": ("number", "Current view count", True)})
def clip_views(url, views):
    d = _load()
    u = (url or "").strip().lower()
    hit = next((c for c in d["clips"] if u and u in c["url"].lower()), None)
    if not hit:
        return f"I don't have a clip matching that link, {_title()}."
    hit["views"] = int(views or 0)
    _save(d)
    camp = next((c for c in d["campaigns"] if c["id"] == hit["camp"]), None)
    est = _est(hit, camp)
    q = ""
    if camp and camp.get("min_views") and hit["views"] < camp["min_views"]:
        q = f" (needs {camp['min_views']:,} to qualify — {camp['min_views'] - hit['views']:,} to go)"
    return f"Updated to {hit['views']:,} views. Estimated pay on it: £{est:.2f}{q}, {_title()}."


@tool("CLIPPING: record a payout you actually received from a campaign — books it into your money totals "
      "as the 'Clipping' venture. Use for 'got paid £12 from <campaign>'.",
      {"campaign": ("string", "Which campaign paid you", True),
       "amount": ("number", "How much you were paid in £", True)})
def clip_paid(campaign, amount):
    d = _load()
    camp = _find_campaign(d, campaign)
    label = camp["name"] if camp else (campaign or "clipping").strip()
    amt = round(float(amount or 0), 2)
    if amt <= 0:
        return "ERROR: give me the amount you were paid."
    try:
        from .ventures import earn_add
        earn_add("Clipping", amt, f"Clipping payout — {label}")
    except Exception:
        pass
    if camp:
        camp["paid_total"] = round(camp.get("paid_total", 0) + amt, 2)
        _save(d)
    return f"Booked £{amt:.2f} from {label} into your Clipping earnings, {_title()}. Nice one."


@tool("CLIPPING: summary of your clipping hustle — total views, estimated pending pay, and what you've "
      "actually been paid, per campaign. Use for 'how's clipping going', 'clipping summary'.")
def clips_summary():
    d = _load()
    if not d["campaigns"] and not d["clips"]:
        return (f"Nothing tracked for clipping yet, {_title()}. The flow: join a campaign (a creator/agency "
                f"paying per views), cut clips with 'clip my latest stream', post them, then log each clip's "
                f"link here so I can track the views and your pay.")
    by_camp = {}
    tot_views = est_pending = 0
    for cl in d["clips"]:
        camp = next((c for c in d["campaigns"] if c["id"] == cl["camp"]), None)
        e = _est(cl, camp)
        tot_views += cl["views"]
        est_pending += e
        k = camp["name"] if camp else "Unknown"
        s = by_camp.setdefault(k, {"n": 0, "views": 0, "est": 0.0, "paid": 0.0})
        s["n"] += 1
        s["views"] += cl["views"]
        s["est"] += e
    # apply each campaign's budget cap to its AGGREGATE estimate (minus what's already been paid)
    est_pending = 0
    for c in d["campaigns"]:
        s = by_camp.get(c["name"])
        if not s:
            continue
        s["paid"] = c.get("paid_total", 0)
        if c.get("cap"):
            s["est"] = round(max(0.0, min(s["est"], c["cap"] - s["paid"])), 2)
        est_pending += s["est"]
    paid_total = sum(c.get("paid_total", 0) for c in d["campaigns"])
    items = [f"{k}: {v['n']} clip(s), {v['views']:,} views · est £{v['est']:.2f} pending · £{v['paid']:.2f} paid"
             for k, v in sorted(by_camp.items(), key=lambda kv: -kv[1]["est"])]
    items.append(f"TOTAL: {tot_views:,} views · ~£{est_pending:.2f} estimated pending · £{paid_total:.2f} paid")
    try:
        from .holo import emit_card
        emit_card("points", "Clipping", items=items)
    except Exception:
        pass
    return (f"Clipping so far, {_title()}: {tot_views:,} total views across {len(d['clips'])} clip(s), "
            f"about £{est_pending:.2f} estimated pending and £{paid_total:.2f} actually paid.\n" + "\n".join(items)
            + "\n(Estimates use each campaign's rate and view counts you've given me — real pay depends on their review.)")
