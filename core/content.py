"""Creator Coach — ORION helps Kiyan GROW (not just track): fresh content ideas for his niche,
scroll-stopping clip titles + hashtags, the best times to post/go-live, and a weekly content plan.
All tailored to him and brain-powered. Audience growth feeds merch + clipping income."""
import json
import re

from .tools import CTX, tool

WHO = ("Kiyan: UK 16-year-old creator. Streams Roblox Rivals on TikTok LIVE, makes short gaming clips, does paid "
       "clipping campaigns, and sells merch on Fourthwall. Audience is mostly UK/other teens into Roblox and gaming. "
       "Student, so he's free after 15:10 on weekdays and more on weekends.")


def _ask_json(system, user, tier="smart"):
    brain = CTX.get("brain")
    if not brain:
        return None
    out = brain.quick(system, user, tier=tier, max_steps=1) or ""
    m = re.search(r"\{.*\}", out, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None


def _ctx():
    bits = [WHO]
    try:
        from .streams import overview
        o = overview() or {}
        last = o.get("last") or {}
        if last.get("followers") is not None:
            bits.append(f"Currently {last['followers']} TikTok followers ({o.get('d7', 0):+} this week).")
    except Exception:
        pass
    return "\n".join(bits)


@tool("CREATOR COACH: fresh, specific content/video/clip IDEAS for Kiyan's niche (Roblox Rivals, gaming, TikTok) — "
      "each with a hook and why it'd pop. Use for 'content ideas', 'what should I stream', 'video ideas', "
      "'ideas for clips', 'what should I post'.",
      {"count": ("integer", "how many ideas (default 5)", False),
       "angle": ("string", "optional theme/angle to focus on", False)})
def content_ideas(count=5, angle=""):
    n = max(1, min(int(count or 5), 8))
    system = ("You are ORION, Kiyan's content strategist. Give genuinely fresh, SPECIFIC short-form ideas that suit a "
              "Roblox Rivals TikTok streamer/clipper — not generic 'post consistently' fluff. Each idea = a concrete "
              "video with a strong hook. "
              'Reply JSON only: {"ideas":[{"title":"...","hook":"the first-2-seconds line","why":"why it\'d pop",'
              '"format":"clip/live/skit/etc"}]}. Exactly ' + str(n) + " ideas.")
    user = _ctx() + (f"\nFocus on: {angle}" if angle else "") + f"\n\nGive {n} ideas."
    data = _ask_json(system, user)
    ideas = (data or {}).get("ideas") or []
    if not ideas:
        return "No ideas came through just now, sir — the brain didn't answer. Try again shortly."
    out = ["Here's what I'd make, sir:", ""]
    for i, d in enumerate(ideas[:n], 1):
        out.append(f"**{i}. {d.get('title', 'Idea')}**" + (f"  _({d.get('format')})_" if d.get("format") else ""))
        if d.get("hook"):
            out.append(f"   Hook: \u201c{d['hook']}\u201d")
        if d.get("why"):
            out.append(f"   Why: {d['why']}")
        out.append("")
    return "\n".join(out).rstrip()


@tool("CREATOR COACH: scroll-stopping TikTok/Shorts TITLES + HASHTAGS for a clip or video. Give what it's about and "
      "ORION writes options. Use for 'title ideas', 'caption for this clip', 'hashtags for', 'what should I call this'.",
      {"about": ("string", "what the clip/video is about", True),
       "count": ("integer", "how many title options (default 5)", False)})
def clip_titles(about, count=5):
    n = max(1, min(int(count or 5), 8))
    system = ("You are ORION, writing short-form packaging for a Roblox/gaming TikTok. Titles must be punchy, create "
              "curiosity or stakes, and fit TikTok (not clickbait lies). Then give one tight hashtag set. "
              'Reply JSON only: {"titles":["...","..."],"hashtags":["#...","#..."]}. ' + str(n) + " titles, 6-10 hashtags.")
    data = _ask_json(system, _ctx() + f"\n\nThe clip is about: {about}\nWrite {n} titles + hashtags.")
    titles = (data or {}).get("titles") or []
    tags = (data or {}).get("hashtags") or []
    if not titles:
        return "No titles came through just now, sir — try again in a sec."
    out = ["Title options, sir:", ""]
    out += [f"**{i}.** {t}" for i, t in enumerate(titles[:n], 1)]
    if tags:
        out += ["", "Hashtags: " + " ".join(tags[:12])]
    return "\n".join(out)


@tool("CREATOR COACH: the best times for Kiyan to POST clips and GO LIVE for his audience, around his school day. "
      "Use for 'best time to post', 'when should I go live', 'when should I post'.", {})
def best_time_to_post():
    system = ("You are ORION advising a UK teen Roblox creator on posting/go-live timing. Base it on a UK/teen gaming "
              "audience and his school schedule (free after 15:10 weekdays, more on weekends). Be concrete with time "
              "windows and say it's a starting point to test against his own analytics. "
              'Reply JSON only: {"post":["window — why", "..."],"live":["window — why", "..."],"tip":"one line"}.')
    data = _ask_json(system, _ctx() + "\n\nRecommend posting and go-live windows.")
    if not data:
        return "Couldn't work that out just now, sir — try again shortly."
    out = ["Best times to post, sir — a starting point to test against your own analytics:", ""]
    if data.get("post"):
        out.append("**Post clips:**")
        out += [f"• {x}" for x in data["post"][:4]]
    if data.get("live"):
        out.append("")
        out.append("**Go live:**")
        out += [f"• {x}" for x in data["live"][:4]]
    if data.get("tip"):
        out += ["", f"💡 {data['tip']}"]
    return "\n".join(out)


@tool("CREATOR COACH: a short content PLAN for the next few days — what to stream, clip and post each day. "
      "Use for 'content plan', 'plan my content', 'what should I post this week'.",
      {"days": ("integer", "how many days (default 7)", False)})
def content_plan(days=7):
    n = max(2, min(int(days or 7), 14))
    system = ("You are ORION, planning Kiyan's short-form content. Realistic for a student around school — a mix of "
              "LIVE streams, clips from them, and quick posts. Specific, not generic. "
              'Reply JSON only: {"days":[{"day":"Mon","do":"what to make/post","why":"short"}]}. ' + str(n) + " days.")
    data = _ask_json(system, _ctx() + f"\n\nPlan the next {n} days of content.")
    plan = (data or {}).get("days") or []
    if not plan:
        return "No plan came through just now, sir — try again shortly."
    out = ["Your content plan, sir:", ""]
    for d in plan[:n]:
        out.append(f"**{d.get('day', '')}** — {d.get('do', '')}" + (f"  _({d.get('why')})_" if d.get("why") else ""))
    return "\n".join(out)
