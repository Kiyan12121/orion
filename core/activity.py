"""Activity: a saved history of what ORION told you, so nothing is lost when a pop-up fades or the app restarts.

Alerts (reminders, new mail, vinted finds...), notices and cards all land here, newest first. Repeats are folded
together, moment-to-moment chatter ("Listening...") is skipped, and writes are batched so it costs next to nothing.
Saved to data/activity.json on this PC only."""
import datetime as dt
import json
import os
import re
import threading
import time
import uuid

from .paths import DATA_DIR
from .tools import CTX, tool

PATH = os.path.join(DATA_DIR, "activity.json")
LIMIT, FOLD, DELAY = 300, 600, 3            # most kept, seconds within which a repeat is folded, seconds between saves
CHATTER = re.compile(r"^\W*(?:listening\b|dictation (?:on|off)|recording your memo|couldn'?t hear|checking|installing|searching)", re.I)

_lock = threading.RLock()
_items = None
_timer = None


def _settings():
    c = CTX.get("config")
    return (c.get("activity") or {}) if isinstance(c, dict) else {}


def _all():
    global _items
    if _items is None:
        try:
            with open(PATH, "r", encoding="utf-8") as f:
                d = json.load(f)
                _items = d if isinstance(d, list) else []
        except Exception:
            _items = []
        oldest = time.time() - 86400 * max(1, int(_settings().get("days", 14) or 14))
        _items = [x for x in _items if isinstance(x, dict) and x.get("t", 0) >= oldest]
    return _items


def flush():
    """Write now. Called a few seconds after a change, and on the way out."""
    global _timer
    with _lock:
        if _timer:
            _timer.cancel()
            _timer = None
        if _items is not None:
            from .safeio import write_json
            write_json(PATH, _items)


def _touch():
    global _timer
    if not _timer:
        _timer = threading.Timer(DELAY, flush)
        _timer.daemon = True
        _timer.start()


def record(kind, text, card=None):
    """kind: alert (ORION came to you), info, warn or card."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()[:400]
    if not text or not _settings().get("enabled", True) or (kind == "info" and CHATTER.search(text)):
        return None
    now = time.time()
    with _lock:
        items = _all()
        for x in items[-12:]:
            if x["text"] == text and now - x["t"] < FOLD:
                x.update(t=now, n=x.get("n", 1) + 1, read=False)
                items.remove(x)
                items.append(x)
                _touch()
                return x
        x = {"id": uuid.uuid4().hex[:8], "t": now, "kind": kind, "text": text, "read": False}
        if card and len(json.dumps(card, ensure_ascii=False, default=str)) < 6000:      # big pictures aren't kept
            x["card"] = json.loads(json.dumps(card, ensure_ascii=False, default=str))
        items.append(x)
        del items[:-LIMIT]
        _touch()
        return x


def from_event(kind, data):
    """Called for every event ORION sends to the screen; keeps the ones worth keeping. Never raises."""
    try:
        if kind == "toast":
            lvl = data.get("level")
            return record("alert" if data.get("alert") else "warn" if lvl in ("warn", "err") else "info", data.get("text"))
        if kind == "card":
            c = data.get("card") or {}
            if c.get("title"):
                return record("card", c["title"], {k: v for k, v in c.items() if k not in ("proactive", "pinned")})
    except Exception:
        pass
    return None


def overview():
    with _lock:
        return {"items": [dict(x) for x in reversed(_all())], "unread": sum(1 for x in _all() if not x.get("read"))}


def mark_read():
    with _lock:
        for x in _all():
            x["read"] = True
        _touch()


def remove(aid=None):
    """One entry, or the whole history when no id is given."""
    global _items
    with _lock:
        _items = [x for x in _all() if aid and x["id"] != aid]
        _touch()


@tool("What ORION told the user lately: reminders, alerts and pop-ups they may have missed. Use for 'what did I miss', "
      "'any notifications', 'what happened while I was away'.",
      {"hours": ("integer", "How far back to look (blank = everything unread)", False)})
def activity_recent(hours=0):
    items = overview()["items"]
    h = int(hours or 0)
    pick = [x for x in items if x["t"] > time.time() - h * 3600] if h else [x for x in items if not x.get("read")]
    if not pick:
        return "You haven't missed anything, sir."
    pick.sort(key=lambda x: (x["kind"] not in ("alert", "warn"), -x["t"]))          # things that needed you come first
    today = dt.date.today()

    def when(t):
        d = dt.datetime.fromtimestamp(t)
        return f"{d:%H:%M}" if d.date() == today else f"{d:%a %H:%M}"

    more = f"\n...and {len(pick) - 8} more behind the bell." if len(pick) > 8 else ""
    return "\n".join(f"• {when(x['t'])}: {x['text']}" + (f" (x{x['n']})" if x.get("n", 1) > 1 else "") for x in pick[:8]) + more
