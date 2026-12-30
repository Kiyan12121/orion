"""Checks for 8.34: lists, countdowns, IOUs, snippets, quick sums, XP, quests and the journal. Uses throwaway data.

Run:  PYTHONPATH=. python scripts/test_pocket.py
"""
import datetime as dt
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import life, pctools, pocket, progress, quick, reflexes, study, ventures  # noqa: E402
from core.tools import CTX  # noqa: E402

TMP = tempfile.mkdtemp(prefix="orion-pocket-")
pocket.PATH, progress.PATH = os.path.join(TMP, "pocket.json"), os.path.join(TMP, "progress.json")
study.PATH, life.HW = os.path.join(TMP, "study.json"), os.path.join(TMP, "hw.json")
pctools.HABITS, ventures.EARN = os.path.join(TMP, "habits.json"), os.path.join(TMP, "earn.json")
SENT, BAD = [], []
CTX["emit"] = lambda kind, **d: SENT.append((kind, d))


def check(name, ok, detail=""):
    if not ok:
        BAD.append(name)
        print(f" FAIL {name}: {detail}")


# lists
pocket.list_add("milk, eggs and bread")
pocket.list_add("Milk", "my shopping list")
check("lists split, and don't repeat", [x["text"] for x in pocket.overview()["lists"]["Shopping"]] == ["milk", "eggs", "bread"], pocket.overview()["lists"])
check("tick off", "eggs" in pocket.list_done("eggs") and "eggs" not in pocket.list_show("shopping"), pocket.list_show("shopping"))
check("unknown item", "couldn't find" in pocket.list_done("caviar"))
# countdowns
today = dt.date.today()
check("christmas is this year's or next", pocket.parse_day("christmas") >= today and pocket.parse_day("christmas").month == 12)
check("UK day order", (pocket.parse_day("4/3/2030").month, pocket.parse_day("4th of March 2030").day) == (3, 4))
check("leap day waits", pocket.parse_day("29 february").day == 29)
check("rubbish date is refused", pocket.countdown_add("x", "soonish").startswith("ERROR"))
check("past date is refused", pocket.countdown_add("x", "2001-01-01").startswith("ERROR"))
pocket.countdown_add("Sam's birthday", "2001-" + today.strftime("%m-%d"))
check("birthdays come round every year", "today" in pocket.countdown_list("sam"), pocket.countdown_list())
# who owes who
pocket.iou_add("sam", "£5", "they owe me", "pizza")
pocket.iou_add("Sam", 7.5, "they owe me")
pocket.iou_add("Dad", 20, "i owe them")
check("debts add up", pocket.balances() == {"Sam": 12.5, "Dad": -20}, pocket.balances())
check("says it plainly", "£12.50" in pocket.iou_list() and "you owe Dad £20.00".lower() in pocket.iou_list().lower(), pocket.iou_list())
check("bad amount refused", pocket.iou_add("Sam", 0).startswith("ERROR"))
pocket.iou_settle("sam")
check("settling clears it", "Sam" not in pocket.balances())
check("keys aren't kept as snippets", pocket.snippet_save("k", "gsk_" + "a" * 40).startswith("ERROR"))
# sums
for q, a in [("15% of 80", "12"), ("80 + 20%", "96"), ("£20 - 15%", "£17.00"), ("12x7.5", "90"), ("0.1+0.2", "0.3"), ("1/3", "0.333333"), ("70 kg to stone", "11.0231 stone"),
             ("100 c in f", "212°F"), ("9/0", None), ("2**9999", None), ("9**9**9", None), ("5 kg in miles", None), ("hello", None), ("2026", None)]:
    check(f"calc {q}", quick.calc(q) == a, quick.calc(q))
check("dice stay in range", all(1 <= int(quick.dice_roll("d20")[:-1]) <= 20 for _ in range(200)))
SENT.clear()
said = quick.wheel_spin("Sam, Joe, Mia")
w = SENT[-1][1]
check("the wheel shows what it says", said == f"The wheel says {w['options'][w['win']]}.", (said, w))
check("a wheel needs two", quick.wheel_spin("Sam").startswith("ERROR"))
# progress
check("starts at level 1", progress.level_for(0)[0] == 1 and progress.level_for(119)[0] == 1 and progress.level_for(120)[0] == 2)
check("levels always go up", all(progress.level_for(x)[0] <= progress.level_for(x + 50)[0] for x in range(0, 20000, 50)))
day = today.isoformat()
study._save({"decks": {}, "exams": [], "log": {day: 60}})
SENT.clear()
o = progress.overview()
check("focus earns XP and finishes the study quest", o["today"] >= 120 + 50 and o["quests"][0]["done"], o)
check("a quest is celebrated once", sum(k == "toast" for k, _ in SENT) == 1 and not (SENT.clear() or progress.overview() and any(k == "toast" for k, _ in SENT)), SENT)
h = life.hw_add("Maths", "Sparx", day)
hid = life.homework()[0]["id"]
before = progress.overview()["xp"]
life.hw_set(hid, True)
after = progress.overview()["xp"]
check("homework earns XP", after >= before + 40, (before, after))
life.hw_remove(hid)
check("tidying up never costs XP", progress.overview()["xp"] == after)
check("quests are the same all day", [q["id"] for q in progress.overview()["quests"]] == [q["id"] for q in progress.overview()["quests"]])
check("the year ends today", len(progress.overview()["year"]) == (today - dt.date.fromisoformat(progress.overview()["start"])).days + 1 and dt.date.fromisoformat(progress.overview()["start"]).weekday() == 0)
progress.journal_add("Good stream", 4)
check("journal reads back", "Good stream (4/5)" in progress.journal_read(), progress.journal_read())
# said out loud
for t, tool, args in [("add milk and eggs to my shopping list", "list_add", {"items": "milk and eggs", "list_name": "shopping"}), ("what's on my watch list", "list_show", {"list_name": "watch"}),
                      ("flip a coin", "coin_flip", {}), ("roll 2d6", "dice_roll", {"dice": "2d6"}), ("who owes me money", "iou_list", {}), ("what's my level", "level_status", {}), ("show my quests", "level_status", {})]:
    m = reflexes.match(t)
    check(f"'{t}'", bool(m) and m[0] == tool and m[1] == args, m and m[:2])
m = reflexes.match("Sam owes me £5 for pizza")
check("'Sam owes me £5'", bool(m) and m[0] == "iou_add" and pocket.iou_add(**m[1]).startswith("Noted. Sam owes you £5"), m and m[:2])
for t, a in [("what's 15% of 80", "12"), ("12 x 7.5", "90"), ("70 kg in stone", "11.0231 stone"), ("what is 20 c in f", "68°F")]:
    m = reflexes.match(t)
    check(f"'{t}'", bool(m) and m[0] == "quick_calc" and quick.quick_calc(**m[1]) == a, m and m[:2])
for t in ("what's on today", "show my jots", "open spotify", "call me at 5-6", "what's 5 to 1 odds"):
    m = reflexes.match(t)
    check(f"'{t}' is left alone", not m or m[0] not in ("quick_calc", "list_show", "list_add", "iou_add"), m and m[:2])

print(f"{len(BAD)} FAILED" if BAD else "POCKET: ALL CHECKS PASSED")
sys.exit(1 if BAD else 0)
