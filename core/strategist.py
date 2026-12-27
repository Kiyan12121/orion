"""ORION as chief of staff — it chooses what Kiyan should do today, decides his next move,
and invents fresh money ideas on its own, using the brain plus his real situation (schedule,
money, ventures). The latest plan is kept so the second-screen HUD can show it live."""
import datetime as dt
import json
import re

from .tools import CTX, tool

# who it's planning for — durable facts so ideas actually fit him
WHO = ("Kiyan: UK Year 11 GCSE student in Desford, £0 startup budget, automation-first. Ventures already running: "
       "TikTok LIVE streaming (Roblox Rivals), Fourthwall merch, Vinted reselling, paid clipping, and he builds apps, "
       "games and plugins. Bikes to school; school ends 15:10 on weekdays.")

_STATE = {}   # latest plan/decision/ideas, for the HUD


def latest():
    """Snapshot for the HUD's STRATEGY panel."""
    return dict(_STATE) if _STATE else None


def _context():
    now = dt.datetime.now()
    bits = [now.strftime("%A %d %B, %H:%M"),
            ("weekday — school till 15:10" if now.weekday() < 5 else "weekend — no school")]
    try:
        from . import schedule
        up = schedule.upcoming(3)
        if up:
            bits.append("Coming up: " + "; ".join(f"{o['title']} ({o['at'].strftime('%a %H:%M')})" for o in up[:5]))
        b = schedule.busy_now()
        if b:
            bits.append("Busy right now with: " + b["title"])
    except Exception:
        pass
    try:
        from .money import centre
        c = centre()
        bits.append(f"Money: £{c.get('last7', 0)} in last 7 days, £{c.get('this_month', 0)} this month; "
                    f"next move = {c.get('next_action') or 'n/a'}")
    except Exception:
        pass
    try:
        from .streams import overview
        o = overview() or {}
        last = o.get("last") or {}
        if last.get("followers") is not None:
            bits.append(f"TikTok: {last['followers']} followers ({o.get('d7', 0):+} this week)"
                        + (", LIVE now" if o.get("live") else ""))
    except Exception:
        pass
    try:                                           # v8.23: exams + revision so plans go exam-first when they're near
        from .study import overview as _study_ov
        s = _study_ov()
        exams = s.get("exams") or []
        due = sum(int(d.get("due", 0) or 0) for d in (s.get("decks") or []))
        if exams:
            nx = exams[0]
            label = nx.get("subject") or nx.get("name") or nx.get("title") or "exam"
            bits.append(f"EXAMS: next is {label} in {nx.get('days')} day(s)"
                        + (f" ({len(exams)} exams coming up)" if len(exams) > 1 else ""))
        if due:
            bits.append(f"{due} flashcard(s) due for revision")
    except Exception:
        pass
    try:
        from .scholar import weakest_topics
        weak = weakest_topics(4)
        if weak:
            bits.append("Weakest topics to revise: " + "; ".join(weak))
    except Exception:
        pass
    return "\n".join(bits)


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


def _gen_plan(when):
    system = ("You are ORION, Kiyan's decisive personal chief of staff. Plan his " + str(when or "today") +
              " as a realistic, prioritised timeline. You CHOOSE for him — be specific and confident, not wishy-washy. "
              "Fit school hours and energy, protect a little downtime. If an exam is within ~10 days, make revising "
              "the WEAKEST named topics the day's top priority over hustle work, and name the topic in the task; "
              "otherwise balance revision and his money ventures. "
              'Reply JSON only: {"headline":"one punchy line for the day","blocks":[{"time":"HH:MM","task":"...",'
              '"why":"a few words"}],"focus":"the single most important thing today"}. 5-8 blocks.')
    return _ask_json(system, WHO + "\n\nHis situation now:\n" + _context() + f"\n\nPlan {when}.")


@tool("ORION plans Kiyan's whole day for him — a realistic, prioritised timeline that fits a Year 11 student on a "
      "£0 budget, built from his schedule, money goals and ventures. It decides what he does. Also pushes the plan "
      "to the second-screen HUD. Use for 'plan my day', 'sort my day', 'what's the plan today', 'organise my day'.",
      {"when": ("string", "today or tomorrow (default today)", False)})
def plan_day(when="today"):
    data = _gen_plan(when)
    if not data or not data.get("blocks"):
        return "I couldn't put a plan together just now, sir — the brain didn't answer. Try again in a moment."
    blocks = data["blocks"][:8]
    _STATE.clear()
    _STATE.update({"kind": "plan", "headline": data.get("headline", "Today's plan"),
                   "focus": data.get("focus", ""), "blocks": blocks, "at": dt.datetime.now().strftime("%H:%M")})
    emit = CTX.get("emit")
    if emit:                                    # make it the live MISSION on the HUD / main screen
        try:
            emit("mission", title=data.get("headline", "Today's plan"),
                 steps=[f"{b.get('time', '')} {b.get('task', '')}".strip() for b in blocks],
                 done=[False] * len(blocks))
        except Exception:
            pass
    lines = [f"**{data.get('headline', 'Your day, sorted')}**", ""]
    for b in blocks:
        lines.append(f"**{b.get('time', '')}** — {b.get('task', '')}" + (f"  _({b.get('why')})_" if b.get("why") else ""))
    if data.get("focus"):
        lines.append("")
        lines.append(f"🎯 Focus: {data['focus']}")
    lines.append("")
    lines.append("I've put this up as today's mission on your HUD, sir.")
    return "\n".join(lines)


@tool("ORION plans Kiyan's day AND books every block straight into his calendar as real timed events with "
      "reminders — it fills the day for him. Use for 'book my day', 'plan and book my day', 'fill my calendar', "
      "'sort and book my day'. Only for today unless told otherwise.",
      {"when": ("string", "today or tomorrow (default today)", False)})
def book_my_day(when="today"):
    import datetime as _dt
    from . import schedule
    data = _gen_plan(when)
    if not data or not data.get("blocks"):
        return "Couldn't build a plan to book just now, sir — the brain didn't answer. Try again shortly."
    blocks = data["blocks"][:8]
    day = _dt.date.today() + (_dt.timedelta(days=1) if str(when).strip().lower() == "tomorrow" else _dt.timedelta(0))
    try:
        n = schedule.rebook_plan(blocks, day)
    except Exception as e:  # noqa: BLE001
        return f"I planned your day but couldn't book it: {e}"
    _STATE.clear()
    _STATE.update({"kind": "plan", "headline": data.get("headline", "Today's plan"),
                   "focus": data.get("focus", ""), "blocks": blocks, "at": _dt.datetime.now().strftime("%H:%M")})
    emit = CTX.get("emit")
    if emit:
        try:
            emit("mission", title=data.get("headline", "Today's plan"),
                 steps=[f"{b.get('time', '')} {b.get('task', '')}".strip() for b in blocks], done=[False] * len(blocks))
            emit("schedule_changed")
        except Exception:
            pass
    lines = [f"Done, sir — I've planned and **booked {n} block(s)** into your calendar for {day:%A}:", ""]
    for b in blocks:
        lines.append(f"**{b.get('time', '')}** — {b.get('task', '')}")
    if data.get("focus"):
        lines += ["", f"🎯 Focus: {data['focus']}"]
    lines += ["", "Each one's got a 10-minute reminder. Say *'what's on today'* any time, or tell me to move something."]
    return "\n".join(lines)


@tool("ORION decides the single best thing Kiyan should do RIGHT NOW, given the time and his situation — one clear "
      "action, why, and a first step. Use for 'what should I do', 'what now', 'decide for me', 'what should I do next'.",
      {})
def decide_now():
    system = ("You are ORION, Kiyan's decisive chief of staff. Pick the SINGLE best thing he should do right now, "
              "given the time of day and his situation. Be confident and concrete — you decide. If an exam is near "
              "and flashcards or weak topics are pending, revising a weak topic usually wins over hustle work. "
              'Reply JSON only: {"do":"the one action","why":"one sentence","first_step":"a 1-line starting point"}.')
    data = _ask_json(system, WHO + "\n\nHis situation now:\n" + _context() + "\n\nWhat should he do right now?")
    if not data or not data.get("do"):
        return "Couldn't decide just now, sir — the brain didn't answer. Ask me again in a sec."
    _STATE.clear()
    _STATE.update({"kind": "now", "do": data["do"], "why": data.get("why", ""),
                   "first_step": data.get("first_step", ""), "at": dt.datetime.now().strftime("%H:%M")})
    out = [f"Right now, sir: **{data['do']}**"]
    if data.get("why"):
        out.append(data["why"])
    if data.get("first_step"):
        out.append(f"Start with: {data['first_step']}")
    return "\n".join(out)


@tool("Turn ORION's automatic morning day-planning on or off. When on, ORION plans (and books) your day each "
      "morning and shows it in your brief + on the HUD. Use for 'plan my mornings automatically', "
      "'auto-plan my day', 'stop planning my mornings', 'don't auto-book my day'.",
      {"on": ("boolean", "true to enable, false to disable", True),
       "book": ("boolean", "also book it into the calendar (default true)", False)})
def auto_plan_set(on, book=True):
    cfg = CTX.get("config")
    if not cfg:
        return "I can't reach your settings right now, sir."
    b = cfg.setdefault("brief", {})
    b["auto_plan"] = bool(on)
    b["auto_book"] = bool(book)
    save = CTX.get("save_config")
    if save:
        try:
            save()
        except Exception:
            pass
    if on:
        return ("Right, sir — every morning I'll plan your day"
                + (" and book it straight into your calendar." if book else " and show it (without booking it).")
                + " It'll be in your brief and up on the HUD.")
    return "Done — I'll stop auto-planning your mornings, sir. Just say 'plan my day' whenever you want it."


@tool("ORION invents fresh business / money ideas for Kiyan on its own — new, realistic, low-cost ideas he could "
      "start this week, each with why it fits and a first step. Use for 'new business idea', 'money ideas', "
      "'give me a side hustle', 'think of a new idea', 'ways to make money'.",
      {"count": ("integer", "how many ideas (default 3)", False)})
def business_ideas(count=3):
    n = max(1, min(int(count or 3), 6))
    system = ("You are ORION, generating genuinely NEW money ideas for Kiyan. Realistic for a UK 16-year-old with a "
              "£0 budget who can code and make content. Avoid things he already does unless it's a sharp new angle. "
              "No get-rich-quick nonsense, nothing dodgy or against platform rules. "
              'Reply JSON only: {"ideas":[{"name":"...","what":"one line","why_fits":"...","first_step":"...",'
              '"potential":"rough £/week"}]}. Exactly ' + str(n) + " ideas.")
    data = _ask_json(system, WHO + "\n\nHis situation:\n" + _context() + f"\n\nGive {n} new ideas he isn't already doing.")
    ideas = (data or {}).get("ideas") or []
    if not ideas:
        return "No ideas came through just now, sir — the brain didn't answer. Try again shortly."
    ideas = ideas[:n]
    _STATE.clear()
    _STATE.update({"kind": "ideas", "ideas": ideas, "at": dt.datetime.now().strftime("%H:%M")})
    out = ["Here's what I'd try, sir:", ""]
    for i, d in enumerate(ideas, 1):
        out.append(f"**{i}. {d.get('name', 'Idea')}** — {d.get('what', '')}")
        if d.get("why_fits"):
            out.append(f"   Why it fits you: {d['why_fits']}")
        if d.get("first_step"):
            out.append(f"   First step: {d['first_step']}")
        if d.get("potential"):
            out.append(f"   Potential: {d['potential']}")
        out.append("")
    return "\n".join(out).rstrip()
