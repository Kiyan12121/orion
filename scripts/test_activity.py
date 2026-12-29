"""Checks for the activity history: what's kept, folding repeats, surviving a restart. Uses a throwaway data folder.

Run:  PYTHONPATH=. python scripts/test_activity.py
"""
import json
import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import activity as a  # noqa: E402

a.PATH = os.path.join(tempfile.mkdtemp(prefix="orion-activity-"), "activity.json")
BAD = []


def check(name, ok, detail=""):
    if not ok:
        BAD.append(name)
        print(f" FAIL {name}: {detail}")


texts = lambda: [x["text"] for x in a.overview()["items"]]  # noqa: E731
a.from_event("toast", {"text": "Maths in 10 minutes", "alert": True, "level": "info"})
a.from_event("toast", {"text": "Listening — just talk.", "level": "info"})
a.from_event("toast", {"text": "Couldn't reach Vinted", "level": "warn"})
a.from_event("card", {"card": {"title": "Rain at 15:00", "kind": "weather", "proactive": True}})
a.from_event("card", {"card": {"title": "Huge", "img": "x" * 9000}})
a.from_event("delta", {"text": "chat words"})
a.from_event("card", None)                                  # nonsense must not raise
check("keeps alerts, warnings and cards; skips chatter and chat",
      texts() == ["Huge", "Rain at 15:00", "Couldn't reach Vinted", "Maths in 10 minutes"], texts())
kinds = {x["text"]: x["kind"] for x in a.overview()["items"]}
check("alerts are marked as alerts", kinds["Maths in 10 minutes"] == "alert" and kinds["Couldn't reach Vinted"] == "warn", kinds)
cards = {x["text"]: x.get("card") for x in a.overview()["items"]}
check("cards can be reopened, but don't pop up as new", cards["Rain at 15:00"] == {"title": "Rain at 15:00", "kind": "weather"}, cards)
check("a huge card keeps its title only", cards["Huge"] is None)

a.mark_read()
check("reading clears the count", a.overview()["unread"] == 0)
check("nothing missed", "haven't missed" in a.activity_recent())
a.from_event("toast", {"text": "Maths in 10 minutes", "alert": True})
top = a.overview()["items"][0]
check("a repeat is folded, moved up and unread again", (top["text"], top.get("n"), a.overview()["unread"], len(texts())) == ("Maths in 10 minutes", 2, 1, 4), top)
check("what did I miss", "Maths in 10 minutes (x2)" in a.activity_recent(), a.activity_recent())

a.flush()
a._items = None
check("survives a restart", len(texts()) == 4 and a.overview()["unread"] == 1, a.overview())
with open(a.PATH, encoding="utf-8") as f:
    old = json.load(f)
old[0]["t"] = time.time() - 40 * 86400
with open(a.PATH, "w", encoding="utf-8") as f:
    json.dump(old, f)
a._items = None
check("old entries expire", len(texts()) == 3, texts())

ts = [threading.Thread(target=lambda k=k: [a.record("info", f"note {k}-{i}") for i in range(60)]) for k in range(8)]
[t.start() for t in ts]
[t.join() for t in ts]
check("busy threads can't break it, and it stays capped", len(texts()) == a.LIMIT, len(texts()))
a.remove(a.overview()["items"][0]["id"])
check("dismiss one", len(texts()) == a.LIMIT - 1)
a.remove()
check("clear all", texts() == [])
a.CTX["config"] = {"activity": {"enabled": False}}
check("can be switched off", a.record("alert", "x") is None and texts() == [])

print(f"{len(BAD)} FAILED" if BAD else "ACTIVITY: ALL CHECKS PASSED")
sys.exit(1 if BAD else 0)
