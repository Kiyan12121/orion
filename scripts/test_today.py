"""Checks for the Today page: the next-move rules, and that one broken part never takes the page down.

Run:  PYTHONPATH=. python scripts/test_today.py
"""
import datetime as dt
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import jots, life, pctools, schedule, study, today  # noqa: E402

TMP = tempfile.mkdtemp(prefix="orion-today-")
jots.PATH, schedule.PATH = os.path.join(TMP, "jots.json"), os.path.join(TMP, "schedule.json")
life.HW, study.PATH = os.path.join(TMP, "homework.json"), os.path.join(TMP, "study.json")
pctools.HABITS = os.path.join(TMP, "habits.json")
BAD = []


def check(name, ok, detail=""):
    if not ok:
        BAD.append(name)
        print(f" FAIL {name}: {detail}")


def day(**kw):
    return {"minute": 960, "events": [], "homework": [], "study": None, "weak": [], "money": None, "channel": None,
            "habits": [], "jots": 0, "plan": None, "school": None, **kw}


def ev(title, a, b):
    f = lambda m: f"{m // 60:02d}:{m % 60:02d}"  # noqa: E731
    return {"title": title, "from": a, "to": b, "start": f(a), "end": f(b)}


hw = lambda d: [{"id": "1", "subject": "Maths", "task": "Sparx", "days": d}]  # noqa: E731
exam = lambda d: {"exams": [{"subject": "Biology Paper 1", "days": d, "date": ""}], "cards_due": 6}  # noqa: E731

for name, s, want in [
    ("an event on now wins", day(events=[ev("Tutoring", 940, 1000)], homework=hw(0)), "Tutoring"),
    ("an event starting soon beats homework", day(events=[ev("Dentist", 990, 1020)], homework=hw(0)), "Dentist"),
    ("due homework beats a later event", day(events=[ev("Party", 1140, 1200)], homework=hw(0)), "Maths: Sparx"),
    ("a near exam beats homework due tomorrow", day(study=exam(3), homework=hw(1), weak=["Maths — Vectors", "Biology — Transport"]),
     "Revise Biology Paper 1: Transport"),
    ("a far exam doesn't", day(study=exam(60), homework=hw(1)), "Maths: Sparx"),
    ("flashcards when nothing's due", day(study=exam(60)), "Go through 6 flashcards"),
    ("a pile of jots", day(jots=4), "Clear 4 jots"),
    ("a quiet lead", day(money={"chase": ["Ace Driving"], "next": "x"}), "Chase Ace Driving"),
    ("a clear day offers a plan", day(), "Nothing pressing"),
]:
    got = today.next_move(s)
    check(name, got["title"] == want, got)
    check(name + " has a button that does something", got.get("label") and (got.get("page") or got.get("say") or got.get("jots")), got)

now = dt.datetime.now().replace(hour=12, minute=0)
schedule.add_event("Stream", now.strftime("%Y-%m-%d 19:00"), 90)
schedule.add_event("Late one", now.strftime("%Y-%m-%d 23:30"), 120)
s = today.snapshot({}, now)
check("today's events are there, in order", [e["title"] for e in s["events"]] == ["Stream", "Late one"], s["events"])
check("an event past midnight stops at midnight", s["events"][-1]["to"] == 1440, s["events"][-1])
check("the text version reads", "Stream at 19:00" in today.as_text(s), today.as_text(s))

today._study = today._money = today._events = lambda *a: 1 / 0
s = today.snapshot({}, now)
check("broken parts are left out, not fatal", s["study"] is None and s["money"] is None and s["events"] == [] and s["next"]["title"], s)

print(f"{len(BAD)} FAILED" if BAD else "TODAY: ALL CHECKS PASSED")
sys.exit(1 if BAD else 0)
