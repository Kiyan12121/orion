"""7.5 reselling — for flipping on Vinted and elsewhere.

Two parts:
- Vinted deal watcher: you set searches ("Nike tech fleece M under £15"); ORION checks Vinted every few
  minutes and pings your phone the moment a new match is listed, with the link. It does NOT buy anything —
  you tap and decide. No auto-checkout: that's how accounts get banned and money gets wasted unattended.
- Flips tracker: log what you bought (cost) and what it sold for; ORION works out your profit and feeds it
  into the money pages (as the "Reselling" venture), so flips count towards your totals like everything else.

Everything is local and free.
"""
import threading
import time
import uuid

import requests

from .paths import DATA_DIR
from .safeio import write_json
from .tools import CTX, tool

import json
import os

STORE = os.path.join(DATA_DIR, "resell.json")
DOMAIN = "https://www.vinted.co.uk"
API = DOMAIN + "/api/v2/catalog/items"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
MAX_WATCHES = 6


def _load():
    try:
        with open(STORE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("watches", [])
    d.setdefault("flips", [])
    return d


def _save(d):
    write_json(STORE, d, indent=1)


def _title():
    return CTX.get("config", {}).get("user_title", "sir")


# ============================================================ Vinted
def _session():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "application/json", "Referer": DOMAIN + "/"})
    try:
        s.get(DOMAIN + "/", timeout=10)   # picks up the anonymous session cookie Vinted needs
    except Exception:
        pass
    return s


def _price(item):
    p = item.get("price")
    if isinstance(p, dict):
        p = p.get("amount")
    try:
        return float(p)
    except Exception:
        return None


def search(query, price_to=None, per_page=20, session=None):
    """Newest Vinted listings matching a text search. Returns a list of plain dicts, newest first."""
    s = session or _session()
    params = {"search_text": query or "", "order": "newest_first", "per_page": per_page, "currency": "GBP"}
    if price_to:
        params["price_to"] = price_to
    r = s.get(API, params=params, timeout=12)
    if r.status_code != 200:
        raise RuntimeError(f"Vinted returned {r.status_code}")
    items = r.json().get("items", []) or []
    out = []
    for it in items:
        price = _price(it)
        if price_to and price is not None and price > float(price_to):
            continue
        out.append({"id": str(it.get("id")), "title": it.get("title", "")[:80],
                    "price": price, "brand": it.get("brand_title", ""), "size": it.get("size_title", ""),
                    "url": it.get("url") or (DOMAIN + "/items/" + str(it.get("id"))),
                    "photo": ((it.get("photo") or {}) or {}).get("url", ""),
                    "fav": it.get("favourite_count", 0) or 0})
    return out


def _fmt(it):
    bits = [it["title"]]
    if it["price"] is not None:
        bits.append(f"£{it['price']:.2f}")
    if it["brand"]:
        bits.append(it["brand"])
    if it["size"]:
        bits.append("size " + it["size"])
    return " · ".join(bits)


@tool("VINTED WATCH: track an item (sneakers, jackets, anything) and get pinged for new listings — or only for DEALS. "
      "Set deal_under to, say, 70 and ORION learns the item's usual price and only alerts when one's listed at or "
      "under 70% of it (a flip). It never buys anything.",
      {"query": ("string", "What to track, e.g. 'jordan 1 mid' or 'nike tech fleece'", True),
       "max_price": ("number", "Only alert at or under this price in £ (optional)", False),
       "deal_under": ("number", "Only alert when it's this %% (or less) of the usual price, e.g. 70 (optional)", False),
       "label": ("string", "A short name for this watch (optional)", False)})
def vinted_watch(query, max_price=0, deal_under=0, label=""):
    if not (query or "").strip():
        return "ERROR: tell me what to watch for."
    d = _load()
    if len(d["watches"]) >= MAX_WATCHES:
        return f"You've already got {MAX_WATCHES} Vinted watches running, {_title()} — remove one first."
    w = {"id": uuid.uuid4().hex[:5], "query": query.strip()[:80], "price_to": float(max_price) or None,
         "under": float(deal_under) or None, "typical": None, "hist": [],
         "label": (label or query).strip()[:40], "seen": [], "added": time.time(), "baselined": False}
    d["watches"].append(w)
    _save(d)
    if w["under"]:
        return (f"Tracking \"{w['query']}\" for deals — I'll learn the usual price and ping you when one's listed at "
                f"{w['under']:.0f}% of it or less, {_title()}.")
    cap = f" under £{w['price_to']:.0f}" if w["price_to"] else ""
    return f"Watching Vinted for \"{w['query']}\"{cap}. I'll ping you the second one's listed, {_title()}."


@tool("List your Vinted saved searches.")
def vinted_watches():
    d = _load()
    if not d["watches"]:
        return "No Vinted searches yet. Say e.g. 'watch Vinted for north face puffer under £20'."
    parts = []
    for w in d["watches"]:
        extra = []
        if w.get("under"): extra.append(f"deals ≤{w['under']:.0f}% of usual")
        if w.get("price_to"): extra.append(f"≤£{w['price_to']:.0f}")
        if w.get("typical"): extra.append(f"usual ~£{w['typical']:.0f}")
        parts.append(w["label"] + (f" ({', '.join(extra)})" if extra else ""))
    return "Vinted watches: " + "; ".join(parts)


@tool("Stop a Vinted saved search.", {"which": ("string", "The search name or id to remove", True)})
def vinted_unwatch(which):
    d = _load()
    q = (which or "").lower().strip()
    before = len(d["watches"])
    d["watches"] = [w for w in d["watches"] if q not in w["label"].lower() and q != w["id"] and q not in w["query"].lower()]
    _save(d)
    return "Removed that search." if len(d["watches"]) < before else "No search matched that."


@tool("Check your Vinted searches right now and show the latest matches (doesn't buy anything).",
      {"which": ("string", "Optional: just one search by name; blank = all", False)})
def vinted_now(which=""):
    d = _load()
    watches = d["watches"]
    if which:
        watches = [w for w in watches if which.lower() in w["label"].lower() or which.lower() in w["query"].lower()]
    if not watches:
        return "No matching Vinted searches." if which else "You haven't set any Vinted searches yet."
    sess = _session()
    lines, found = [], []
    for w in watches:
        try:
            res = search(w["query"], w.get("price_to"), per_page=8, session=sess)[:3]
            found += [(w, it) for it in res]
            lines.append(f"{w['label']}: " + ("; ".join(_fmt(it) for it in res) if res else "nothing right now"))
        except Exception:
            lines.append(f"{w['label']}: Vinted blocked the request (they do that sometimes) — try again shortly.")
    if found:
        from .holo import emit_card
        emit_card("points", "Vinted — latest", items=[f"{_fmt(it)}  →  {it['url']}" for w, it in found[:8]])
    return " | ".join(lines)


@tool("VINTED PRICE CHECK / PROFIT FINDER: for an item, what it typically sells for on Vinted, how in-demand it is, "
      "and the most you should pay to flip it for a profit. Reads what others are currently listing. "
      "Use for 'what's X worth', 'is this worth flipping', 'how much could I make on X'.",
      {"query": ("string", "The item, e.g. 'stone island jumper'", True),
       "target_profit": ("number", "Profit you'd want to make in £ (default 8)", False)})
def vinted_research(query, target_profit=8):
    if not (query or "").strip():
        return "ERROR: tell me what to price up."
    try:
        items = search(query, None, per_page=40)
    except Exception:
        return f"Vinted blocked that request, {_title()} — give it a minute and try again."
    prices = sorted(it["price"] for it in items if it["price"])
    if len(prices) < 3:
        return f"Not enough listings to price '{query}' reliably, {_title()}."
    import statistics
    med = statistics.median(prices)
    lo, hi = prices[max(0, len(prices) // 10)], prices[min(len(prices) - 1, len(prices) * 9 // 10)]  # trimmed range
    favs = [it["fav"] for it in items]
    avg_fav = sum(favs) / len(favs) if favs else 0
    demand = "hot" if avg_fav >= 8 else "steady" if avg_fav >= 3 else "slow"
    postage = 3
    tgt = float(target_profit) if target_profit else 8
    buy_under = max(0.0, med - tgt - postage)
    hot = sorted(items, key=lambda x: x["fav"], reverse=True)[:3]
    items_card = [f"Typical: £{med:.0f}  (most sell £{lo:.0f}–£{hi:.0f})",
                  f"Listings seen: {len(prices)} · demand {demand} (avg {avg_fav:.0f} likes)",
                  f"To clear ~£{tgt:.0f} profit, buy under £{buy_under:.0f}"]
    if hot and hot[0]["fav"]:
        items_card.append("Most-liked now: " + "; ".join(f"{h['title']} £{h['price']:.0f} ({h['fav']}♥)" for h in hot if h["price"]))
    try:
        from .holo import emit_card
        emit_card("points", f"Vinted: {query}", items=items_card)
    except Exception:
        pass
    return (f"\"{query}\" typically goes for about £{med:.0f} (£{lo:.0f}–£{hi:.0f}), demand looks {demand} "
            f"(~{avg_fav:.0f} likes each). To make ~£{tgt:.0f} after postage, buy under £{buy_under:.0f}, {_title()}. "
            f"Heads up: this is a rough read off current listings, not sold prices.")


# ---- trend / opportunity finder ---------------------------------------------
TREND_BASKETS = {
    "sneakers": ["nike tn", "jordan 1", "air max 95", "yeezy", "new balance 550", "adidas samba", "salomon xt-6"],
    "menswear": ["stone island", "the north face jacket", "carhartt jacket", "ralph lauren jumper",
                 "nike tech fleece", "corteiz", "trapstar", "arc'teryx"],
    "womenswear": ["lululemon leggings", "north face puffer", "uggs", "zara dress",
                   "brandy melville", "adanola", "gymshark"],
    "y2k": ["ed hardy", "von dutch", "juicy couture", "true religion jeans", "evisu", "affliction"],
    "tech": ["airpods pro", "nintendo switch", "kindle", "gopro", "ipad", "apple watch"],
    "designer": ["moncler", "canada goose", "burberry", "cp company", "palm angels", "amiri"],
}
_ALL_BASKET = "sneakers"

@tool("RESELL IDEAS: find what's worth flipping right now. Scans popular reselling niches on Vinted, "
      "reads live demand (how many people are liking listings) and typical prices, and ranks the best "
      "things to buy-low-sell-high. Use for 'what should I sell', 'what's trending', 'what's hot to flip', "
      "'good reselling ideas'.",
      {"category": ("string", "Which niche: sneakers, menswear, womenswear, y2k, tech, or designer "
                    "(optional — defaults to sneakers). Or pass your own thing to gauge, e.g. 'football shirts'.", False)})
def resell_ideas(category=""):
    import statistics
    cat = (category or "").strip().lower()
    if cat in TREND_BASKETS:
        keywords, label = TREND_BASKETS[cat], cat
    elif cat:
        keywords, label = [cat], cat          # user named their own thing to gauge
    else:
        keywords, label = TREND_BASKETS[_ALL_BASKET], _ALL_BASKET
    sess = _session()
    rows = []
    for kw in keywords:
        try:
            items = search(kw, None, per_page=25, session=sess)
        except Exception:
            continue
        prices = sorted([it["price"] for it in items if it["price"]])
        if len(prices) < 4:
            continue
        med = statistics.median(prices)
        avg_fav = sum(it["fav"] for it in items) / len(items)
        rows.append({"kw": kw, "med": med, "fav": avg_fav, "n": len(prices)})
        time.sleep(0.6)                        # be gentle on Vinted
    if not rows:
        return f"Couldn't read Vinted just now, {_title()} — give it a minute and try again."
    # score = demand, but nudge toward items with enough value to be worth the effort
    for r in rows:
        r["hot"] = "🔥 hot" if r["fav"] >= 10 else "steady" if r["fav"] >= 4 else "slow"
        r["buy_under"] = max(0.0, r["med"] - 8 - 3)        # ~£8 profit after ~£3 postage
        r["score"] = r["fav"] * (1 if r["med"] >= 12 else 0.5)
    rows.sort(key=lambda r: r["score"], reverse=True)
    top = rows[:6]
    card = [f"{r['kw'].title()} — usual £{r['med']:.0f}, {r['hot']} (~{r['fav']:.0f}♥), buy under £{r['buy_under']:.0f}"
            for r in top]
    try:
        from .holo import emit_card
        emit_card("points", f"Flip ideas: {label}", items=card)
    except Exception:
        pass
    best = top[0]
    lines = [f"Best flip bets in {label} right now, {_title()} (ranked by how hard people are liking listings):", ""]
    for i, r in enumerate(top, 1):
        lines.append(f"{i}. {r['kw'].title()} — usually ~£{r['med']:.0f}, demand {r['hot']} "
                     f"(~{r['fav']:.0f} likes/listing). Buy under £{r['buy_under']:.0f} to clear ~£8.")
    lines.append("")
    lines.append(f"Top pick: {best['kw'].title()}. Want me to watch it for deals? Just say "
                 f"\"track {best['kw']} at 70%\".")
    lines.append("(Demand is read off current listings' likes, not confirmed sold prices — treat as a steer.)")
    return chr(10).join(lines)


class VintedWatcher:
    """Background: polls each saved search and alerts on genuinely new listings. Never buys."""

    def __init__(self, cfg, emit, notify):
        self.cfg, self.emit, self.notify = cfg, emit, notify
        threading.Thread(target=self._loop, daemon=True).start()

    def _poll(self):
        return max(120, int(self.cfg.get("vinted_poll", 300)))

    def _loop(self):
        time.sleep(40)
        while True:
            try:
                d = _load()
                if d["watches"]:
                    sess = _session()
                    changed = False
                    for w in d["watches"]:
                        changed |= self._check(w, sess)
                    if changed:
                        _save(d)
            except Exception:
                pass
            time.sleep(self._poll())

    def _check(self, w, sess):
        import statistics
        try:
            items = search(w["query"], None, per_page=25, session=sess)
        except Exception:
            return False
        prices = sorted([it["price"] for it in items if it["price"] is not None])
        if prices:
            w["typical"] = round(statistics.median(prices), 2)
            today = time.strftime("%Y-%m-%d")
            hist = w.get("hist", [])
            if hist and hist[-1][0] == today:
                hist[-1][1] = w["typical"]
            else:
                hist.append([today, w["typical"]])
            w["hist"] = hist[-30:]
        seen = set(w.get("seen", []))
        fresh = [it for it in items if it["id"] not in seen]
        w["seen"] = ([it["id"] for it in items] + list(seen))[:200]
        if not w.get("baselined"):
            w["baselined"] = True            # first pass just records what's already there
            return True
        typ = w.get("typical")
        thresh = w.get("price_to")
        if w.get("under") and typ:
            t2 = typ * float(w["under"]) / 100.0
            thresh = min(thresh, t2) if thresh is not None else t2
        alerts = 0
        for it in fresh:
            if alerts >= 3:
                break
            if thresh is not None and (it["price"] is None or it["price"] > thresh):
                continue                     # a deal/max watch: skip anything that isn't a bargain
            deal = ""
            if typ and it["price"] is not None and it["price"] < typ:
                off = round((1 - it["price"] / typ) * 100)
                if off >= 15:
                    deal = f" — {off}% under the usual £{typ:.0f}"
            self.emit("card", kind="points", title="Vinted find", items=[_fmt(it) + deal, it["url"]],
                      actions=[{"label": "Open on Vinted", "url": it["url"]}])
            self.notify(f"Vinted — {w['label']}: {_fmt(it)}{deal}  {it['url']}", True)
            alerts += 1
        return True


# ============================================================ flips tracker
@tool("RESELL: log an item you BOUGHT to flip (cost goes against your reselling profit). "
      "Later tell me what it sold for with 'mark sold'.",
      {"item": ("string", "What it is, e.g. 'Nike tech fleece M'", True),
       "cost": ("number", "What you paid in £", True),
       "where": ("string", "Where you bought it (optional), e.g. Vinted", False)})
def flip_add(item, cost, where=""):
    if not item or float(cost) < 0:
        return "ERROR: give me the item and what you paid."
    d = _load()
    f = {"id": uuid.uuid4().hex[:5], "item": item.strip()[:60], "cost": round(float(cost), 2),
         "where": (where or "").strip()[:30], "bought": time.strftime("%Y-%m-%d"), "sold": None, "sale": None, "fees": 0, "ship": 0}
    d["flips"].append(f)
    _save(d)
    try:
        from .ceo import expense_add
        expense_add("Reselling", f["cost"], f"Bought {f['item']}")
    except Exception:
        pass
    stock = [x for x in d["flips"] if not x["sold"]]
    cfg = CTX.get("config", {})
    budget = float(cfg.get("resell_budget", 10) or 10)
    tied = sum(x["cost"] for x in stock)
    left = budget - tied
    msg = f"Logged: bought {f['item']} for £{f['cost']:.2f}. {len(stock)} item(s) in stock."
    if left < 0:
        msg += f" ⚠ That's £{-left:.2f} over your £{budget:.0f} budget, {_title()} — sell something before buying more."
    else:
        msg += f" £{left:.2f} of your £{budget:.0f} budget left."
    return msg


@tool("RESELL: mark a flip as SOLD. Auto-works out net profit after fees + postage and your margin, and adds it to your money. "
      "(On Vinted the seller pays no fee — the buyer does — so usually just your postage comes off.)",
      {"item": ("string", "Which item (name or id)", True),
       "price": ("number", "What it sold for in £", True),
       "fees": ("number", "Any selling fee in £ (0 on Vinted) (optional)", False),
       "ship": ("number", "Postage you paid in £ (optional)", False)})
def flip_sold(item, price, fees=0, ship=0):
    d = _load()
    q = (item or "").lower().strip()
    match = next((f for f in d["flips"] if not f["sold"] and (q in f["item"].lower() or q == f["id"])), None)
    if not match:
        return "No unsold item matched that — check the name with 'my flips'."
    match["sold"] = time.strftime("%Y-%m-%d")
    match["sale"] = round(float(price), 2)
    match["fees"] = round(float(fees) or 0, 2)
    match["ship"] = round(float(ship) or 0, 2)
    _save(d)
    out = match["fees"] + match["ship"]
    net = match["sale"] - match["cost"] - out
    roi = (net / (match["cost"] + out) * 100) if (match["cost"] + out) > 0 else 0
    try:
        from .ventures import earn_add
        earn_add("Reselling", match["sale"], f"Sold {match['item']}")
        if out:
            from .ceo import expense_add
            expense_add("Reselling", out, f"Fees/postage on {match['item']}")
    except Exception:
        pass
    verdict = "nice flip" if net > 0 else "about even" if net == 0 else "small loss on that one"
    extra = f" (after £{out:.2f} fees/postage)" if out else ""
    return f"Sold {match['item']} for £{match['sale']:.2f}{extra} — net £{net:.2f}, {roi:+.0f}% margin ({verdict}), {_title()}."


@tool("RESELL: your flips — what's in stock, what you've sold, and total reselling profit. Shows a card.")
def flips_summary():
    d = _load()
    flips = d["flips"]
    if not flips:
        return "No flips logged yet. When you buy something to resell, tell me 'bought X for £Y'."
    stock = [f for f in flips if not f["sold"]]
    sold = [f for f in flips if f["sold"]]
    spent_stock = sum(f["cost"] for f in stock)
    def _net(f): return f["sale"] - f["cost"] - f.get("fees", 0) - f.get("ship", 0)
    profit = sum(_net(f) for f in sold)
    month = time.strftime("%Y-%m")
    mprofit = sum(_net(f) for f in sold if (f.get("sold") or "").startswith(month))
    margins = [(_net(f) / (f["cost"] + f.get("fees", 0) + f.get("ship", 0)) * 100)
               for f in sold if (f["cost"] + f.get("fees", 0) + f.get("ship", 0)) > 0]
    avg = sum(margins) / len(margins) if margins else 0
    cfg = CTX.get("config", {})
    budget = float(cfg.get("resell_budget", 10) or 10)
    left = budget - spent_stock
    items = [f"In stock: {len(stock)} item(s), £{spent_stock:.2f} tied up",
             f"Budget: £{left:.2f} of £{budget:.0f} left",
             f"Sold: {len(sold)} · profit £{profit:.2f} (avg {avg:+.0f}% margin)",
             f"This month: £{mprofit:.2f}"]
    if stock:
        items.append("To sell: " + ", ".join(f["item"] for f in stock[:5]))
    try:
        from .holo import emit_card
        emit_card("points", "Reselling", items=items)
    except Exception:
        pass
    return " | ".join(items)


@tool("RESELL: set or show your buying budget (how much you'll tie up in stock at once). "
      "Say an amount to set it, or nothing to check what's left.",
      {"amount": ("number", "New budget in £ (optional)", False)})
def resell_budget(amount=0):
    cfg = CTX.get("config", {})
    if amount and float(amount) > 0:
        cfg["resell_budget"] = round(float(amount), 2)
        try:
            from . import config as config_mod
            config_mod.save(cfg)
        except Exception:
            pass
    budget = float(cfg.get("resell_budget", 10) or 10)
    d = _load()
    tied = sum(f["cost"] for f in d["flips"] if not f["sold"])
    left = budget - tied
    return (f"Reselling budget: £{budget:.2f}. You've £{tied:.2f} tied up in stock, so £{left:.2f} left to spend"
            + ("." if left >= 0 else f" — you're £{-left:.2f} over, {_title()}."))


@tool("RESELL: write a ready-to-paste Vinted listing (title + description) and suggest a price from what similar items sell for. "
      "ORION does NOT post it — you paste it into Vinted yourself.",
      {"item": ("string", "What it is, e.g. 'Nike tech fleece'", True),
       "brand": ("string", "Brand (optional)", False), "size": ("string", "Size (optional)", False),
       "condition": ("string", "Condition, e.g. 'worn twice, like new' (optional)", False),
       "notes": ("string", "Anything else — colour, flaws, bought-for (optional)", False)})
def listing_draft(item, brand="", size="", condition="", notes=""):
    import statistics
    price = None
    try:
        items = search(f"{brand} {item}".strip(), None, per_page=40)
        ps = sorted(x["price"] for x in items if x["price"])
        if len(ps) >= 3:
            price = statistics.median(ps)
    except Exception:
        pass
    title = " ".join(x for x in [brand, item, size and f"size {size}"] if x).strip()[:70]
    cond = condition or "Good used condition"
    lines = [f"{brand + ' ' if brand else ''}{item}".strip() + (f" — size {size}" if size else ""),
             f"Condition: {cond}."]
    if notes:
        lines.append(notes)
    lines += ["Smoke-free home. Bundle with my other items to save on postage!",
              "Fast dispatch. Any questions, just ask 😊"]
    tags = " ".join("#" + w.lower() for w in (brand + " " + item).split() if len(w) > 2)[:120]
    nl = chr(10)
    out = "TITLE:" + nl + title + nl + nl + "DESCRIPTION:" + nl + nl.join(lines)
    if tags:
        out += nl + nl + tags
    if price:
        out += nl + nl + ("SUGGESTED PRICE: around £%.0f (typical Vinted price for similar — list a touch higher to leave room for offers)." % price)
    else:
        out += nl + nl + "(Couldn't fetch a price — use 'what's X worth' once you're online.)"
    out += nl + nl + "Copy this into a new Vinted listing — I don't post it for you."
    return out


@tool("RESELL: flips dashboard — total profit, average margin, this week/month, best flip, as a chart card.")
def flips_report():
    d = _load()
    sold = [f for f in d["flips"] if f["sold"]]
    if not sold:
        return "No sold flips yet to report on, {t}.".format(t=_title())
    def _net(f): return f["sale"] - f["cost"] - f.get("fees", 0) - f.get("ship", 0)
    import datetime as dt
    today = dt.date.today()
    wk = (today - dt.timedelta(days=7)).isoformat()
    mn = time.strftime("%Y-%m")
    total = sum(_net(f) for f in sold)
    week = sum(_net(f) for f in sold if (f.get("sold") or "") >= wk)
    month = sum(_net(f) for f in sold if (f.get("sold") or "").startswith(mn))
    margins = [(_net(f) / (f["cost"] + f.get("fees", 0) + f.get("ship", 0)) * 100)
               for f in sold if (f["cost"] + f.get("fees", 0) + f.get("ship", 0)) > 0]
    avg = sum(margins) / len(margins) if margins else 0
    best = max(sold, key=_net)
    items = [f"Total: £{total:.2f} from {len(sold)} flips", f"Avg margin: {avg:+.0f}%",
             f"This week: £{week:.2f} · this month: £{month:.2f}",
             f"Best: {best['item']} (£{_net(best):.2f})"]
    try:
        from .holo import emit_card
        recent = sorted(sold, key=lambda f: f.get("sold") or "")[-8:]
        emit_card("chart", "Flip profit", items=items,
                  text=f"Net profit per flip (last {len(recent)}).",
                  points=[[f["item"][:10], round(_net(f), 2)] for f in recent])
    except Exception:
        pass
    return " | ".join(items)


@tool("RESELL: export all your flips to a CSV file (for accounting or to show your parents).")
def flips_export():
    import csv
    d = _load()
    flips = d["flips"]
    if not flips:
        return "No flips to export yet."
    folder = os.path.join(os.path.expanduser("~"), "Documents", "ORION")
    try:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "flips.csv")
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["item", "bought", "cost", "where", "sold", "sale", "fees", "postage", "net"])
            for f in flips:
                net = (f["sale"] - f["cost"] - f.get("fees", 0) - f.get("ship", 0)) if f["sold"] else ""
                w.writerow([f["item"], f.get("bought", ""), f["cost"], f.get("where", ""),
                            f.get("sold") or "", f.get("sale") or "", f.get("fees", 0), f.get("ship", 0), net])
        return f"Exported {len(flips)} flips to Documents/ORION/flips.csv, {_title()}."
    except Exception as e:
        return f"Couldn't write the CSV: {str(e)[:120]}"


# Rough UK postage (2nd class, approx — check at the counter). Keyed by rough size.
_POST = {"letter": ("Large letter (≤2cm thick, ≤750g)", 1.55),
         "small": ("Small parcel (≤45×35×16cm, ≤2kg)", 3.45),
         "medium": ("Medium parcel (≤61×46×46cm, ≤2kg)", 6.55),
         "vinted": ("Vinted (Evri/InPost small)", 2.99)}


@tool("RESELL: rough UK postage estimate so you can price a flip. size = letter | small | medium | vinted.",
      {"size": ("string", "letter (thin, like a t-shirt in a bag) | small | medium | vinted", False)})
def postage_estimate(size="small"):
    k = (size or "small").lower().strip()
    k = "small" if k not in _POST else k
    name, cost = _POST[k]
    others = "; ".join(f"{_POST[o][0].split('(')[0].strip()} ~£{_POST[o][1]:.2f}" for o in _POST if o != k)
    return f"{name}: about £{cost:.2f} (UK 2nd class, approx). Others: {others}. Check the exact price when you post, {_title()}."
