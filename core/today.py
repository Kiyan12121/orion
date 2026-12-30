"""Today: everything about the day in one place, for the Today page, voice and chat.

It gathers what the other modules already know (calendar, plan, homework, exams, money, channel) and picks a next
move by plain rules, so it opens instantly, costs no AI allowance and still works offline. If one part isn't set up
or fails, that part is simply left out."""
import datetime as dt

from .tools import CTX, tool


def _part(fn):
    try:
        return fn()
    except Exception:
        return None


def _mins(hhmm):
    h, m = str(hhmm).split(":")[:2]
    return int(h) * 60 + int(m)


def _events(day):
    from . import schedule
    out = []
    for e in schedule.week(day, 1):
        a = _mins(e["start"])
        out.append({"id": e["id"], "title": e["title"], "start": e["start"], "end": e["end"], "from": a,
                    "to": min(1440, a + max(5, e["mins"])), "kind": e["kind"], "busy": e["busy"], "with": e["with"],
                    "clash": bool(e["clash"])})
    return sorted(out, key=lambda e: e["from"])


def _school(cfg, day):
    from . import daily
    if not daily.is_school_day(day, cfg):
        return None
    d = daily.day_cfg(cfg)
    return {"from": _mins(d["school_start"]), "to": _mins(d["school_end"])}


def _plan():
    from . import strategist
    p = strategist.latest() or {}
    return {"headline": p.get("headline", ""), "focus": p.get("focus", "")} if p.get("kind") == "plan" else None


def _homework():
    from .life import homework
    return [{k: h[k] for k in ("id", "subject", "task", "days")} for h in homework() if not h.get("done") and h["days"] <= 7][:6]


def _study():
    from .study import overview
    s = overview()
    return {"today": s["today"], "streak": s["streak"], "cards_due": sum(d["due"] for d in s["decks"]),
            "exams": [{"subject": e["subject"], "days": e["days"], "date": e["date"]} for e in s["exams"][:3]]}


def _weak():
    from .scholar import weakest_topics
    return weakest_topics(6)


def _money():
    from .money import centre
    c = centre()
    if not c["total"] and not c["goals"]:
        return None
    g = next((g for g in c["goals"] if g["pct"] < 100), None)
    return {"month": c["this_month"], "last7": c["last7"], "trend": c["trend"], "next": c["next_action"],
            "bars": [m["total"] for m in c["months"]], "chase": [f["name"] for f in c["followups"][:3]],
            "goal": {"name": g["name"], "got": g["got"], "target": g["target"], "pct": g["pct"]} if g else None}


def _channel():
    from .streams import overview
    o = overview() or {}
    last = o.get("last") or {}
    if last.get("followers") is None:
        return None
    return {"followers": last["followers"], "week": o.get("d7"), "live": bool(o.get("live"))}


def _habits():
    from .pctools import habits
    return [{"name": h["name"], "streak": h["streak"], "today": h["today"], "week": h["week"]} for h in habits()][:6]


def snapshot(cfg=None, now=None):
    cfg = cfg if cfg is not None else (CTX.get("config") or {})
    now = now or dt.datetime.now()
    day = now.date()
    s = {"date": day.isoformat(), "minute": now.hour * 60 + now.minute,
         "events": _part(lambda: _events(day)) or [], "school": _part(lambda: _school(cfg, day)), "plan": _part(_plan),
         "homework": _part(_homework) or [], "study": _part(_study), "weak": _part(_weak) or [],
         "money": _part(_money), "channel": _part(_channel), "habits": _part(_habits) or [],
         "jots": _part(lambda: len(__import__("core.jots", fromlist=["inbox"]).inbox())) or 0}
    first = (_part(lambda: _events(day + dt.timedelta(days=1))) or [None])[0]
    s["countdowns"] = _part(lambda: [{"name": c["name"], "days": c["days"]} for c in __import__("core.pocket", fromlist=["countdowns"]).countdowns(30)][:3]) or []
    s["tomorrow"] = {"title": first["title"], "start": first["start"]} if first else None
    s["next"] = next_move(s)
    return s


def _in(mins):
    return f"{mins} minute{'s' if mins != 1 else ''}" if mins < 60 else \
        f"{mins // 60}h" + (f" {mins % 60}m" if mins % 60 else "")


def _days(n):
    return "today" if n == 0 else "tomorrow" if n == 1 else f"in {n} days"


def next_move(s):
    """The one thing worth doing now. Returns {title, why, page, say}: page opens it, say asks ORION to start it."""
    now = s["minute"]
    live = [e for e in s["events"] if e["from"] <= now < e["to"]]
    if live:
        e = live[-1]
        return {"title": e["title"], "why": f"On now, until {e['end']}.", "page": "sched", "label": "Open calendar"}
    ahead = [e for e in s["events"] if e["from"] > now]
    if ahead and ahead[0]["from"] - now <= 45:
        e = ahead[0]
        return {"title": e["title"], "why": f"Starts in {_in(e['from'] - now)}, at {e['start']}.", "page": "sched", "label": "Open calendar"}
    hw = sorted(s["homework"], key=lambda h: h["days"])
    if hw and hw[0]["days"] <= 0:
        h = hw[0]
        return {"title": f"{h['subject']}: {h['task']}", "why": "This homework is overdue." if h["days"] < 0 else "This homework is due today.",
                "page": "study", "label": "Open homework"}
    st = s["study"] or {}
    exam = (st.get("exams") or [None])[0]
    if exam and exam["days"] <= 14:
        word = exam["subject"].lower().split()[0]
        topic = next((w.split(" — ", 1)[1] for w in s["weak"] if " — " in w and w.lower().startswith(word)), "")
        return {"title": f"Revise {exam['subject']}" + (f": {topic}" if topic else ""),
                "why": f"The exam is {_days(exam['days'])}" + (", and it's your weakest topic there." if topic else "."),
                "page": "study", "say": f"start a 25 minute focus session on {exam['subject']}", "label": "Start 25 minutes"}
    if hw and hw[0]["days"] == 1:
        h = hw[0]
        return {"title": f"{h['subject']}: {h['task']}", "why": "Due tomorrow, so tonight's the night.", "page": "study", "label": "Open homework"}
    if st.get("cards_due"):
        n = st["cards_due"]
        return {"title": f"Go through {n} flashcard{'s' if n != 1 else ''}", "why": "They're due now, while they're easy to remember.",
                "page": "study", "say": "quiz me on my flashcards", "label": "Quiz me"}
    if s["jots"] >= 3:
        return {"title": f"Clear {s['jots']} jots", "why": "They're waiting for you to say where they go.", "jots": True, "label": "Open jots"}
    m = s["money"] or {}
    if m.get("chase"):
        return {"title": f"Chase {m['chase'][0]}", "why": "They've gone quiet, and it takes one message.", "page": "ventures", "label": "Open ventures"}
    if ahead:
        e = ahead[0]
        return {"title": e["title"], "why": f"Next up, at {e['start']}. You're free until then.", "page": "sched", "label": "Open calendar"}
    if m.get("next"):
        return {"title": m["next"], "why": "Nothing's pressing, so it's a good time for money.", "page": "ventures", "label": "Open ventures"}
    return {"title": "Nothing pressing", "why": "I can plan the rest of the day if you'd like, sir.", "say": "plan my day", "label": "Plan my day"}


def as_text(s=None):
    s = s or snapshot()
    n = s["next"]
    out = [f"Next: {n['title']}. {n['why']}"]
    left = [e for e in s["events"] if e["to"] > s["minute"]]
    if left:
        out.append("Still to come: " + ", ".join(f"{e['title']} at {e['start']}" for e in left[:4]) + ".")
    if s["homework"]:
        out.append("Homework: " + "; ".join(f"{h['subject']} {'overdue' if h['days'] < 0 else _days(h['days'])}" for h in s["homework"][:3]) + ".")
    if s["study"] and s["study"]["exams"]:
        e = s["study"]["exams"][0]
        out.append(f"{e['subject']} exam {_days(e['days'])}.")
    for c in s.get("countdowns") or []:
        if c["days"] <= 7:
            out.append(f"{c['name']} {_days(c['days'])}.")
    if s["money"]:
        out.append(f"£{s['money']['month']:.0f} earned this month.")
    todo = [h["name"] for h in s["habits"] if not h["today"]]
    if todo:
        out.append("Habits left: " + ", ".join(todo) + ".")
    return "\n".join(out)


@tool("Open the TODAY page (the day dial, next move, homework, exams, money, channel and habits in one place) and say "
      "what matters. Use for 'show me my day', 'open today', 'my day at a glance'.")
def today_page():
    CTX.get("emit", lambda *a, **k: None)("goto", page="today")
    return as_text()
