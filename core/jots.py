"""Jots: one place to throw a thought, and ORION files it.

"jot maths homework page 42 due friday" goes to homework, "jot dentist tuesday at 4" to the calendar, "jot video
idea: ..." to notes. Sorting is done by plain rules on this PC, so it's instant, works offline and nothing is sent
to a cloud brain. Anything unclear waits in the inbox, and every filing can be undone or moved.
Saved to data/jots.json."""
import datetime as dt
import json
import os
import re
import threading
import time
import uuid

from .paths import DATA_DIR
from .tools import CTX, tool

PATH = os.path.join(DATA_DIR, "jots.json")
_lock = threading.RLock()

KINDS = ("homework", "event", "exam", "habit", "idea", "note")
LABELS = {"homework": "Homework", "event": "Calendar", "exam": "Exams", "habit": "Habits", "idea": "Ideas",
          "note": "Notes", "inbox": "Inbox"}
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")

SECRET = re.compile(r"gsk_|sk-[\w-]{12}|ghp_|github_pat_|AIza|xox[bp]-|-----BEGIN|\b(?:password|passcode|pin)\s*(?:is|:|=)|"
                    r"\b(?:\d[ -]?){12,19}\b", re.I)
SUBJECT = re.compile(r"\b(maths?|further maths|english(?: lit(?:erature)?| lang(?:uage)?)?|biology|chemistry|physics|"
                     r"science|history|geography|french|spanish|german|computer science|computing|business|"
                     r"religious studies|drama)\b", re.I)
SHORT_SUBJECT = re.compile(r"\b(re|pe|art|music|dt|it) (?:homework|coursework|assignment|worksheet)\b", re.I)
HOMEWORK = re.compile(r"\b(homework|hwk|coursework|worksheet|assignment|sparx|seneca|essay)\b", re.I)
REVISE = re.compile(r"\brevis(?:e|ion|ing)\b", re.I)
EXAM = re.compile(r"\b(exam|mock|paper [1-4])\b", re.I)
IDEA = re.compile(r"^(?:(?:a |new )?(?:(video|clip|stream|content|business|app|game|merch|money|tiktok|youtube) )?ideas?\b"
                  r"(?:\s*(?:for|about|:|-|–|,))?|what if\b)\s*", re.I)
NOTE = re.compile(r"^(?:note(?: to self)?|remember that|fyi)\b\s*[:,-]?\s*", re.I)
HABIT = re.compile(r"^(?:new habit|habit|start tracking|track)\b\s*[:,-]?\s*(?:a habit\b\s*[:,-]?\s*)?", re.I)
EVENTISH = re.compile(r"\b(dentist|doctors?|optician|appointment|meeting|call|birthday|party|match|trip|concert|gig|"
                      r"cinema|haircut|barbers?|training|practice|lesson|interview|parents'? evening|dinner|lunch)\b", re.I)
LEAD = re.compile(r"^(?:please |can you )?(?:remind me (?:to |about |that )?|i(?:'ve| have) got (?:an? )?|"
                  r"i (?:need|have) to |don'?t forget (?:to )?|remember to |need to |there'?s (?:an? )?)", re.I)


# ------------------------------------------------------------------ storage
def _load():
    try:
        with open(PATH, "r", encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, list) else []
    except Exception:
        return []


def _save(items):
    from .safeio import write_json
    waiting = [x for x in items if x.get("status") == "inbox"]
    rest = [x for x in items if x.get("status") != "inbox"][-200:]          # history is capped, the inbox never is
    write_json(PATH, sorted(waiting + rest, key=lambda x: x.get("t", "")))


def _changed():
    try:
        CTX.get("emit", lambda *a, **k: None)("jots_changed", waiting=len(inbox()))
    except Exception:
        pass


def _settings():
    c = CTX.get("config")
    return (c.get("jots") or {}) if isinstance(c, dict) else {}


# ------------------------------------------------------------------ reading dates and times
def _clock(h, m, mer, text):
    """12h words to 24h. A bare 'at 4' means the afternoon; 'at 8' stays morning unless it's said to be evening."""
    if h > 23 or m > 59 or (mer and not 1 <= h <= 12):
        return None
    if mer:
        h = h % 12 + (12 if mer.lower() == "pm" else 0)
    elif 1 <= h <= 7 or (h < 12 and re.search(r"\b(tonight|evening|night)\b", text, re.I)):
        h += 12
    return f"{h:02d}:{m:02d}"


def _date(y, m, d):
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def parse_when(text, now=None):
    """Pull a date, time and repeat out of plain English. Returns {date, time, repeat, rest}."""
    now = now or dt.datetime.now()
    today, rest = now.date(), " " + text + " "
    day = clock = None
    repeat = "none"

    def take(pattern):
        nonlocal rest
        m = re.search(pattern, rest, re.I)
        if m:
            rest = rest[:m.start()] + " " + rest[m.end():]
        return m

    pre = r"(?:\b(?:due|by|on|for|from|this|starting)\s+)*"
    # "in 20 minutes", "in 2 hours"
    m = take(r"\bin (an?|\d{1,3}) (min(?:ute)?s?|h(?:ou)?rs?)\b")
    if m:
        n = 1 if m.group(1).lower() in ("a", "an") else int(m.group(1))
        t = now + (dt.timedelta(minutes=n) if m.group(2).lower().startswith("m") else dt.timedelta(hours=n))
        return {"date": t.date().isoformat(), "time": t.strftime("%H:%M"), "repeat": "none", "rest": _tidy(rest)}

    # repeats
    m = take(r"\b(?:every|each) (" + "|".join(DAYS) + r")s?\b")
    if m:
        repeat = "weekly"
        day = today + dt.timedelta(days=(DAYS.index(m.group(1).lower()) - today.weekday()) % 7)
    elif take(r"\b(?:every weekday|(?:on )?weekdays)\b"):
        repeat = "weekdays"
    elif take(r"\b(?:every ?day|each day|daily|every (?:morning|evening|night))\b"):
        repeat = "daily"

    # clock times
    m = take(r"\b(?:at |by |from )?half (?:past )?(\d{1,2})\b")
    if m:
        clock = _clock(int(m.group(1)), 30, None, text)
    if not clock:
        m = take(r"(?:\b(?:at|by|from) |@ ?)?\b(\d{1,2}):(\d{2}) ?(am|pm)?\b") or \
            take(r"(?:\b(?:at|by|from) |@ ?)(\d{1,2})\.(\d{2}) ?(am|pm)?\b")
        if m:
            clock = _clock(int(m.group(1)), int(m.group(2)), m.group(3), text)
    if not clock:
        m = take(r"(?:\b(?:at|by|from) |@ ?)?(?<![£$\d.])\b(\d{1,2}) ?(am|pm)\b")
        if m:
            clock = _clock(int(m.group(1)), 0, m.group(2), text)
    if not clock:
        m = take(r"(?:\bat |@ ?)(\d{1,2})\b(?! ?(?:%|st\b|nd\b|rd\b|th\b|/|\.\d|pounds?|quid|p\b|x\b))")
        if m:
            clock = _clock(int(m.group(1)), 0, None, text)
    if not clock and take(r"\b(?:at )?(?:noon|midday)\b"):
        clock = "12:00"

    # days
    if not day:
        if take(pre + r"\b(?:today|tonight|(?<=this )(?:morning|afternoon|evening))\b"):
            day = today
        elif take(pre + r"\b(?:tomorrow|tmrw|tmr)(?: (?:morning|afternoon|evening|night))?\b"):
            day = today + dt.timedelta(days=1)
    if not day:
        m = take(pre + r"\bin (a|\d{1,3}) (days?|weeks?)\b")
        if m:
            n = 1 if m.group(1).lower() == "a" else int(m.group(1))
            day = today + dt.timedelta(days=n * (7 if m.group(2).lower().startswith("w") else 1))
    if not day:
        m = take(pre + r"\b(next )?(" + "|".join(DAYS) + r"|tues|weds|thurs)\b(?: (?:morning|afternoon|evening|night))?")
        if m:
            i = next(k for k, d in enumerate(DAYS) if d.startswith(m.group(2).lower()[:3]))
            if m.group(1):                                      # "next friday" = the one in next week
                day = today - dt.timedelta(days=today.weekday()) + dt.timedelta(days=7 + i)
            else:
                day = today + dt.timedelta(days=(i - today.weekday()) % 7 or 7)
    if not day:
        month = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
        m = take(pre + r"\b(?:the )?(\d{1,2})(?:st|nd|rd|th)? (?:of )?" + month + r"\b(?: (\d{4})\b)?")
        if m:
            dd, mm, yy = int(m.group(1)), MONTHS.index(m.group(2).lower()) + 1, m.group(3)
        else:
            m = take(pre + r"\b(\d{4})-(\d{2})-(\d{2})\b")
            if m:
                dd, mm, yy = int(m.group(3)), int(m.group(2)), m.group(1)
            else:
                m = take(pre + r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
                if m:                                           # UK order: day first
                    dd, mm, yy = int(m.group(1)), int(m.group(2)), m.group(3)
        if m:
            y = int(yy) + (2000 if len(yy) == 2 else 0) if yy else today.year
            day = _date(y, mm, dd)
            if day and not yy and day < today:
                day = _date(today.year + 1, mm, dd)
    if clock and not day:
        hh, mi = map(int, clock.split(":"))
        day = today if (hh, mi) > (now.hour, now.minute) else today + dt.timedelta(days=1)
    return {"date": day.isoformat() if day else None, "time": clock, "repeat": repeat, "rest": _tidy(rest)}


def _tidy(s):
    s = re.sub(r"\s+", " ", s).strip(" \t\n,;:-–")
    s = re.sub(r"(?:\s+(?:due|by|on|at|for|from|starting|the))+$", "", s, flags=re.I)
    return s.strip(" \t\n,;:-–")


def _title(s):
    s = _tidy(LEAD.sub("", s))
    return s[:1].upper() + s[1:]


def _subject(text):
    m = SHORT_SUBJECT.search(text)
    if m:
        return m.group(1).upper() if len(m.group(1)) == 2 else m.group(1).capitalize()
    m = SUBJECT.search(text)
    if not m:
        return ""
    s = m.group(1).lower()
    return "Maths" if s in ("math", "maths") else s.title()


def when_label(p):
    if not p.get("date"):
        return {"daily": "every day", "weekdays": "weekdays"}.get(p.get("repeat"), "")
    d = dt.date.fromisoformat(p["date"])
    gap = (d - dt.date.today()).days
    if p.get("repeat") == "weekly":
        s = f"every {d:%A}"
    elif p.get("repeat") == "daily":
        s = "every day"
    elif p.get("repeat") == "weekdays":
        s = "weekdays"
    else:
        s = "today" if gap == 0 else "tomorrow" if gap == 1 else f"{d:%A}" if 1 < gap < 7 else f"{d:%a} {d.day} {d:%b}"
    return s + (f" {p['time']}" if p.get("time") else "")


def classify(text, now=None):
    """Where a jot belongs. sure=True means it can be filed without asking."""
    raw = re.sub(r"\s+", " ", (text or "")).strip()
    p = parse_when(raw, now)
    out = {"kind": "inbox", "sure": False, "title": _title(raw), "subject": "", "date": p["date"], "time": p["time"],
           "repeat": p["repeat"]}

    def as_(kind, sure, title, **kw):
        out.update(kind=kind, sure=sure, title=title or out["title"], **kw)
        return out

    m = IDEA.match(raw)
    if m:
        body = raw if raw.lower().startswith("what if") else raw[m.end():]
        return as_("idea", bool(body.strip()), _title(body), tag=(m.group(1) or "").lower())
    m = NOTE.match(raw)
    if m:
        return as_("note", True, _title(raw[m.end():]))
    m = HABIT.match(raw)
    if m and not p["time"]:
        return as_("habit", True, _title(HABIT.sub("", p["rest"])))
    subj, body = _subject(raw), _title(p["rest"])
    if EXAM.search(raw) and subj and p["date"]:
        return as_("exam", True, body, subject=re.sub(r"\s*\b(?:exam|mock)\b", "", body, flags=re.I).strip() or subj)
    if HOMEWORK.search(raw) and not p["time"]:
        return as_("homework", bool(p["date"] or subj), body, subject=subj or "General")
    if p["repeat"] == "daily" and not p["time"]:
        return as_("habit", True, body)
    if subj and p["date"] and not p["time"]:
        return as_("homework", not REVISE.search(raw), body, subject=subj)
    if p["date"] and (p["time"] or EVENTISH.search(raw) or EXAM.search(raw)):
        return as_("event", True, body)
    if p["date"]:
        return as_("event", False, body)
    return out


def preview(text):
    """What would happen to this jot, for the capture bar's live hint."""
    if len((text or "").strip()) < 3:
        return {"kind": "", "label": "", "detail": "", "sure": False}
    c = classify(text)
    auto = c["sure"] and _settings().get("auto_file", True)
    bits = [c["subject"] if c["kind"] in ("homework", "exam") else "",
            when_label(c) if c["kind"] in ("homework", "event", "exam", "habit") else ""]
    return {"kind": c["kind"] if auto else "inbox", "guess": c["kind"], "sure": c["sure"], "title": c["title"],
            "label": LABELS[c["kind"] if auto else "inbox"], "detail": " · ".join(b for b in bits if b) if auto else
            (f"looks like {LABELS[c['kind']].lower()}" if c["kind"] != "inbox" else "waits for you to file it")}


# ------------------------------------------------------------------ filing and undoing
def _file(kind, c):
    """Put a jot in its real home. Returns (ref to undo it with, spoken summary)."""
    title = c.get("title") or "Untitled"
    if kind == "homework":
        from .life import hw_add
        h = hw_add(c.get("subject") or "General", title, c.get("date") or "")
        return {"id": h["id"]}, f"{h['subject']} homework, due {when_label({'date': h['due']})}"
    if kind == "event":
        if not c.get("date"):
            raise ValueError("When is it, sir? Add a day, like 'tomorrow at 4'.")
        from .schedule import add_event
        timed = bool(c.get("time"))
        e = add_event(title, f"{c['date']} {c.get('time') or '09:00'}", 60 if timed else 30, c.get("repeat") or "none",
                      10 if timed else 0)
        return {"id": e["id"]}, f"calendar, {when_label(c)}" + ("" if timed else " (no time given, so 09:00)")
    if kind == "exam":
        if not c.get("date"):
            raise ValueError("Which day is the exam, sir? Add a date, like '14 May'.")
        from . import study
        name = c.get("subject") or title
        old = next((e for e in study._load()["exams"] if e["subject"].lower() == name.lower()), None)
        study.exam_add(name, c["date"])
        return {"id": name, "old": old}, f"{name} exam, {when_label(c)}"
    if kind == "habit":
        from . import pctools
        new = not any(h["name"].lower() == title.lower() for h in pctools.habits())
        pctools.habit("add", title)
        return {"id": title, "new": new}, "your habits"
    from .life import note_add_raw
    n = note_add_raw(title, (c.get("tag") or "idea") if kind == "idea" else "")
    return {"id": n["id"]}, "your ideas" if kind == "idea" else "your notes"


def _unfile(kind, ref):
    rid = (ref or {}).get("id")
    if not rid:
        return
    if kind == "homework":
        from .life import hw_remove
        hw_remove(rid)
    elif kind == "event":
        from . import schedule
        # exact id only: remove_event() also matches words in titles
        if any(e["id"] == rid for e in schedule._load()["events"]):
            schedule.remove_event(rid)
    elif kind == "exam":
        from . import study
        with study._lock:
            d = study._load()
            d["exams"] = [e for e in d["exams"] if e["subject"] != rid] + ([ref["old"]] if ref.get("old") else [])
            study._save(d)
    elif kind == "habit":
        from . import pctools
        h = next((x for x in pctools.habits() if x["name"] == rid), None)
        if ref.get("new") and h and not h["best"] and not h["today"]:       # never bin a streak
            pctools.habit("remove", rid)
    else:
        from .life import note_remove
        note_remove(rid)


def add(text, kind="", source="chat"):
    """Capture a jot. Files it straight away when it's clear where it goes; otherwise it waits in the inbox."""
    text = re.sub(r"[ \t]+", " ", (text or "")).strip()[:1000]
    if not text:
        raise ValueError("There's nothing to jot, sir.")
    if SECRET.search(text):
        raise ValueError("That looks like a password, key or card number, sir, so I haven't saved it.")
    c = classify(text)
    want = kind if kind in KINDS else (c["kind"] if c["sure"] and _settings().get("auto_file", True) else "inbox")
    j = {"id": uuid.uuid4().hex[:8], "text": text, "t": time.strftime("%Y-%m-%d %H:%M:%S"), "status": "inbox",
         "guess": c["kind"], "source": source}
    say = "It's in your inbox, sir."
    if want in KINDS:
        try:
            ref, where = _file(want, c)
            j.update(status="filed", kind=want, ref=ref, where=where)
            say = f"Filed to {where}, sir."
        except ValueError as e:                                             # needs a date: keep it safe in the inbox
            say = f"It's in your inbox. {e}"
    with _lock:
        _save(_load() + [j])
    _changed()
    return {**j, "say": say}


def move(jid, kind):
    """File an inbox jot, or move one that went to the wrong place. kind='inbox' takes it back out."""
    if kind not in KINDS + ("inbox",):
        raise ValueError("I don't have a place called that, sir.")
    with _lock:
        items = _load()
        j = next((x for x in items if x["id"] == jid), None)
        if not j or j["status"] == "done":
            raise ValueError("That jot's gone, sir.")
        old_kind, old_ref = (j.get("kind"), j.get("ref")) if j["status"] == "filed" else (None, None)
        if old_kind == kind:
            return j
        if kind == "inbox":
            j.update(status="inbox")
            for k in ("kind", "ref", "where"):
                j.pop(k, None)
        else:
            ref, where = _file(kind, classify(j["text"]))                   # file first: if it fails, nothing is lost
            j.update(status="filed", kind=kind, ref=ref, where=where)
        if old_kind:
            _unfile(old_kind, old_ref)
        _save(items)
    _changed()
    return j


def done(jid):
    """Tick an inbox jot off. What was filed elsewhere is left alone."""
    with _lock:
        items = _load()
        for j in items:
            if j["id"] == jid:
                j["status"] = "done"
        _save(items)
    _changed()


def edit(jid, text):
    """Reword a waiting jot, and file it if it's clear now."""
    with _lock:
        items = _load()
        j = next((x for x in items if x["id"] == jid and x["status"] == "inbox"), None)
        if not j:
            raise ValueError("That jot's gone, sir.")
        new = add(text, source=j.get("source", "app"))                      # raises before the old one is touched
        _save([x for x in _load() if x["id"] != jid])
    _changed()
    return new


def inbox():
    return [j for j in reversed(_load()) if j.get("status") == "inbox"]


def recent(n=8):
    return [j for j in reversed(_load()) if j.get("status") == "filed"][:n]


def overview():
    return {"inbox": [{k: j.get(k) for k in ("id", "text", "t", "guess")} for j in inbox()],
            "filed": [{k: j.get(k) for k in ("id", "text", "t", "kind", "where")} for j in recent()],
            "auto_file": _settings().get("auto_file", True)}


# ------------------------------------------------------------------ AI tools
@tool("JOT a thought and ORION files it in the right place (homework, calendar, exams, habits, ideas or notes); unclear "
      "ones wait in the jot inbox. Use for 'jot this', 'jot down ...', 'capture this', 'add to my inbox'. Pass the "
      "user's own words, including any day or time.",
      {"text": ("string", "The thought, in the user's words", True),
       "kind": ("string", "Only if the user said where: homework, event, exam, habit, idea or note", False)})
def jot(text, kind=""):
    try:
        return add(text, (kind or "").lower().strip())["say"]
    except ValueError as e:
        return str(e)


@tool("Show the JOT INBOX: thoughts waiting to be filed, and where the latest ones went.")
def jots_list():
    o = overview()
    out = ["Waiting to be filed:"] + [f"• {j['text']}" for j in o["inbox"][:15]] if o["inbox"] else ["Your jot inbox is clear, sir."]
    if o["filed"]:
        out += ["Filed lately:"] + [f"• {j['text']} ({j['where']})" for j in o["filed"][:5]]
    return "\n".join(out)


@tool("Move a jot to a different place, or take back the last one filed. Use for 'no, that's homework', 'move that jot "
      "to notes', 'undo that jot'.",
      {"to": ("string", "homework, event, exam, habit, idea, note, or inbox to take it back out", True),
       "which": ("string", "Words from the jot (blank = the latest)", False)})
def jot_move(to, which=""):
    kind = {"calendar": "event", "schedule": "event", "notes": "note", "ideas": "idea", "habits": "habit",
            "exams": "exam"}.get((to or "").lower().strip(), (to or "").lower().strip())
    w = (which or "").lower().strip()
    j = next((x for x in reversed(_load()) if x["status"] != "done" and (not w or w in x["text"].lower())), None)
    if not j:
        return "I can't find that jot, sir."
    try:
        j = move(j["id"], kind)
    except ValueError as e:
        return str(e)
    return f"Moved to {j['where']}, sir." if j["status"] == "filed" else "Back in your inbox, sir."
