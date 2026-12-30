"""Progress (8.34): XP, levels, three daily quests, a year of activity, and a one-line journal.
XP comes from things ORION already records (focus, homework, habits, money), so there's nothing extra to log.
A day's XP is banked, so tidying old homework never takes levels away. Saved to data/progress.json, on this PC only."""
import datetime as dt
import json
import os
import random
import threading

from .paths import DATA_DIR
from .tools import CTX, tool

PATH = os.path.join(DATA_DIR, "progress.json")
_lock = threading.RLock()
QUEST_XP, STEP = 50, 120


def _load():
    try:
        with open(PATH, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d = d if isinstance(d, dict) else {}
    for k in ("bank", "quests", "journal"):
        d.setdefault(k, {})
    return d


def _save(d):
    from .safeio import write_json
    write_json(PATH, d, indent=1)


def _facts():
    """Everything countable, by day: {'focus': {date: minutes}, 'habits': {date: n}, 'homework': {...}, 'earned': {...}}"""
    f = {"focus": {}, "habits": {}, "homework": {}, "earned": {}}

    def add(k, day, n):
        if day:
            f[k][str(day)[:10]] = f[k].get(str(day)[:10], 0) + n
    try:
        from .study import _load as study
        f["focus"] = dict(study()["log"])
    except Exception:
        pass
    try:
        from .pctools import _hload
        for v in _hload().values():
            for day in set(v.get("done", [])):
                add("habits", day, 1)
    except Exception:
        pass
    try:
        from .life import homework
        for h in homework():
            if h.get("done"):
                add("homework", h.get("done_on"), 1)
    except Exception:
        pass
    try:
        from .ventures import earnings
        for e in earnings():
            add("earned", e.get("date") or e.get("t"), max(0, float(e.get("amount", 0))))
    except Exception:
        pass
    return f


def day_xp(f, d, day):
    return round(min(300, f["focus"].get(day, 0) * 2) + min(90, f["habits"].get(day, 0) * 15) + min(200, f["homework"].get(day, 0) * 40)
                 + min(60, f["earned"].get(day, 0)) + (10 if day in d["journal"] else 0) + QUEST_XP * len(d["quests"].get(day, [])))


def level_for(xp):
    """(level, xp into it, xp it takes). Each level is a little longer than the last."""
    n, base = 1, 0
    while xp >= base + (need := round(STEP * n ** .7)):
        base, n = base + need, n + 1
    return n, xp - base, need


# three a day, the same all day long: one for study, one for upkeep, one wildcard
_STUDY = [("focus25", "Focus for 25 minutes", "focus", 25), ("focus50", "Focus for 50 minutes", "focus", 50)]
_UPKEEP = [("habits2", "Tick off two habits", "habits", 2), ("home1", "Finish a piece of homework", "homework", 1), ("habit1", "Keep a habit going", "habits", 1)]
_WILD = [("journal", "Write one line about today", "journal", 1), ("earn", "Log something you earned", "earned", .01)]


def quests(f, d, day):
    r = random.Random("orion" + day)
    out = []
    for qid, text, k, goal in (r.choice(_STUDY), r.choice(_UPKEEP), r.choice(_WILD)):
        have = (1 if day in d["journal"] else 0) if k == "journal" else f[k].get(day, 0)
        out.append({"id": qid, "text": text, "done": have >= goal, "have": min(have, goal) if goal >= 1 else 0, "goal": goal if goal >= 1 else 0, "kind": k})
    return out


def overview(quiet=False):
    """Works everything out, banks it, and celebrates a finished quest or a new level once."""
    today = dt.date.today()
    day = today.isoformat()
    with _lock:
        d, f = _load(), _facts()
        before = json.dumps([d["bank"], d["quests"], d.get("level")])
        qs = quests(f, d, day)
        got = d["quests"].setdefault(day, [])
        new = [q for q in qs if q["done"] and q["id"] not in got]
        got += [q["id"] for q in new]
        for k in set(f["focus"]) | set(f["habits"]) | set(f["homework"]) | set(f["earned"]) | set(d["journal"]) | {day}:
            x = day_xp(f, d, k)
            if x > d["bank"].get(k, 0):
                d["bank"][k] = x
        total = sum(d["bank"].values())
        lv, into, need = level_for(total)
        old = d.get("level")
        d["level"] = lv
        if not d["quests"][day]:
            d["quests"].pop(day)
        if json.dumps([d["bank"], d["quests"], d["level"]]) != before:
            _save(d)
    if not quiet:
        emit = CTX.get("emit", lambda *a, **k: None)
        for q in new:
            emit("toast", text=f"Quest done: {q['text']}. +{QUEST_XP} XP", level="info")
        if old and lv > old:
            emit("level_up", level=lv)
    streak, k = 0, today if d["bank"].get(day, 0) else today - dt.timedelta(days=1)
    while d["bank"].get(k.isoformat(), 0):
        streak, k = streak + 1, k - dt.timedelta(days=1)
    start = today - dt.timedelta(days=364 + today.weekday())            # a Monday, 53 weeks back
    year = [d["bank"].get((start + dt.timedelta(days=i)).isoformat(), 0) for i in range((today - start).days + 1)]
    js = sorted(d["journal"].items(), reverse=True)
    return {"level": lv, "into": into, "need": need, "xp": total, "today": d["bank"].get(day, 0), "streak": streak, "quests": qs,
            "year": year, "start": start.isoformat(), "best": max(d["bank"].values(), default=0),
            "journal": [{"date": k, **v} for k, v in js[:30]], "wrote": day in d["journal"]}


def journal_save(text, mood=0, day=None):
    day = day or dt.date.today().isoformat()
    with _lock:
        d = _load()
        d["journal"][day] = {"text": str(text or "").strip()[:600], "mood": max(0, min(5, int(mood or 0)))}
        _save(d)


@tool("Write today's JOURNAL line: how the day went, in the user's words, with an optional 1-5 rating. Use for 'dear diary', 'journal: ...', "
      "'today was good, I ...' when they ask to note it.",
      {"text": ("string", "What they said", True), "mood": ("integer", "1 (rough) to 5 (great), if they gave one", False)})
def journal_add(text, mood=0):
    journal_save(text, mood)
    overview()
    return "Written down, sir. It stays on this PC."


@tool("Read back JOURNAL entries.", {"days": ("integer", "How many recent entries (default 7)", False)})
def journal_read(days=7):
    js = overview(quiet=True)["journal"][:max(1, int(days or 7))]
    return "\n".join(f"{dt.date.fromisoformat(j['date']):%a %d %b}: {j['text']}" + (f" ({j['mood']}/5)" if j["mood"] else "") for j in js) or "Nothing written yet."


@tool("The user's LEVEL, XP, streak and today's QUESTS. Use for 'what level am I', 'my quests', 'my progress'.")
def level_status():
    o = overview()
    left = [q["text"] for q in o["quests"] if not q["done"]]
    return (f"Level {o['level']}, {o['need'] - o['into']} XP from the next. {o['today']} XP today, {o['streak']}-day streak. "
            + ("Quests left: " + "; ".join(left) + "." if left else "All three quests done today."))
