"""Checks for the jot inbox: sorting, dates, filing, moving and undoing. Uses a throwaway data folder.

Run:  PYTHONPATH=. python scripts/test_jots.py
"""
import datetime as dt
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import jots, life, pctools, schedule, study  # noqa: E402

TMP = tempfile.mkdtemp(prefix="orion-jots-")
jots.PATH = os.path.join(TMP, "jots.json")
life.HW, life.NOTES = os.path.join(TMP, "homework.json"), os.path.join(TMP, "notes.json")
study.PATH, pctools.HABITS = os.path.join(TMP, "study.json"), os.path.join(TMP, "habits.json")
schedule.PATH = os.path.join(TMP, "schedule.json")

BAD = []


def check(name, got, want):
    if got != want:
        BAD.append(name)
        print(f" FAIL {name}: got {got!r}, wanted {want!r}")


NOW = dt.datetime(2026, 11, 4, 16, 30)          # a Wednesday afternoon
for text, kind, sure, date, clock in [
    ("maths homework page 42 due friday", "homework", True, "2026-11-06", None),
    ("RE worksheet for monday", "homework", True, "2026-11-09", None),
    ("english essay", "homework", True, None, None),
    ("biology questions due 12 november", "homework", True, "2026-11-12", None),
    ("revise physics tomorrow", "homework", False, "2026-11-05", None),
    ("dentist tuesday at 4", "event", True, "2026-11-10", "16:00"),
    ("meeting with Sam tomorrow 10:30", "event", True, "2026-11-05", "10:30"),
    ("call Joe at 5", "event", True, "2026-11-04", "17:00"),
    ("call Joe at 3", "event", True, "2026-11-05", "15:00"),
    ("stream tonight at 8", "event", True, "2026-11-04", "20:00"),
    ("Mum's birthday 3/12", "event", True, "2026-12-03", None),
    ("football half 6 on friday", "event", True, "2026-11-06", "18:30"),
    ("remind me to email the client next friday 9am", "event", True, "2026-11-13", "09:00"),
    ("take the bins out in 20 minutes", "event", True, "2026-11-04", "16:50"),
    ("training every thursday at 6pm", "event", True, "2026-11-05", "18:00"),
    ("order the cable by saturday", "event", False, "2026-11-07", None),
    ("chemistry mock 14 january", "exam", True, "2027-01-14", None),
    ("habit: read 10 pages", "habit", True, None, None),
    ("drink more water every day", "habit", True, None, None),
    ("video idea: hatchlands speedrun", "idea", True, None, None),
    ("what if ORION had a jetpack", "idea", True, None, None),
    ("note to self: the spare key is with Nan", "note", True, None, None),
    ("buy milk", "inbox", False, None, None),
    ("sold the hoodie for £12.50", "inbox", False, None, None),
    ("got 4 at the shop", "inbox", False, None, None),
    ("selling 3 jackets at 20 pounds", "inbox", False, None, None),
]:
    c = jots.classify(text, NOW)
    check(text, (c["kind"], c["sure"], c["date"], c["time"]), (kind, sure, date, clock))

for text, title in [("remind me to email the client next friday 9am", "Email the client"),
                    ("dentist tuesday at 4", "Dentist"), ("maths homework page 42 due friday", "Maths homework page 42"),
                    ("video idea: hatchlands speedrun", "Hatchlands speedrun"), ("drink more water every day", "Drink more water")]:
    check(f"title of '{text}'", jots.classify(text, NOW)["title"], title)
check("weekly repeat", jots.classify("training every thursday at 6pm", NOW)["repeat"], "weekly")

# filing really lands in each place, and undoing really takes it back out
j = jots.add("maths homework page 42 due friday")
check("homework filed", [h["subject"] for h in life.homework()], ["Maths"])
jots.move(j["id"], "note")
check("moved out of homework", life.homework(), [])
check("moved into notes", len(life.notes()), 1)
jots.move(j["id"], "inbox")
check("taken back out of notes", life.notes(), [])
check("back in the inbox", [x["id"] for x in jots.inbox()], [j["id"]])

schedule.add_event("Dentist for the dog", "2030-01-01 10:00")
j = jots.add("dentist tomorrow at 4")
check("event booked", len(schedule._load()["events"]), 2)
jots.move(j["id"], "inbox")
check("only its own event removed", [e["title"] for e in schedule._load()["events"]], ["Dentist for the dog"])

pctools.habit("done", "Gym")
j = jots.add("habit: gym")
jots.move(j["id"], "inbox")
check("an existing habit survives an undo", [h["name"] for h in pctools.habits()], ["Gym"])

study.exam_add("Physics", "2031-05-01")
j = jots.add("physics exam 14 june 2031")
check("exam date changed", study._load()["exams"], [{"subject": "Physics", "date": "2031-06-14"}])
jots.move(j["id"], "inbox")
check("old exam date restored", study._load()["exams"], [{"subject": "Physics", "date": "2031-05-01"}])

j = jots.add("buy milk")
check("unclear jots wait", j["status"], "inbox")
try:
    jots.move(j["id"], "event")
    check("a calendar jot needs a day", "no error", "error")
except ValueError:
    pass
check("and it's still waiting", jots.inbox()[0]["text"], "buy milk")
check("editing files it", jots.edit(j["id"], "buy milk tomorrow at 9am")["kind"], "event")
check("the old wording is gone", any(x["text"] == "buy milk" for x in jots.inbox()), False)

for secret in ("password: hunter2", "4111 1111 1111 1111", "my key is gsk_abcdefgh"):
    n = len(jots._load())
    try:
        jots.add(secret)
    except ValueError:
        pass
    check(f"secret not saved ({secret[:8]}...)", len(jots._load()), n)
jots.CTX["config"] = {"jots": {"auto_file": False}}
check("auto-file off keeps everything in the inbox", jots.add("dentist tomorrow at 4")["status"], "inbox")

print(f"{len(BAD)} FAILED" if BAD else "JOTS: ALL CHECKS PASSED")
sys.exit(1 if BAD else 0)
