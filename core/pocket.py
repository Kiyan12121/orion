"""Pocket (8.34): the small things you'd otherwise keep in your head. Lists, countdowns and birthdays, who owes who, and
saved replies. All local and instant, no AI needed. Saved to data/pocket.json."""
import datetime as dt
import json
import os
import re
import threading
import uuid

from .paths import DATA_DIR
from .tools import CTX, tool

PATH = os.path.join(DATA_DIR, "pocket.json")
_lock = threading.RLock()


def _load():
    try:
        with open(PATH, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d = d if isinstance(d, dict) else {}
    d.setdefault("lists", {})
    for k in ("countdowns", "ious", "snippets"):
        d.setdefault(k, [])
    return d


def _save(d):
    from .safeio import write_json
    write_json(PATH, d, indent=1)
    CTX.get("emit", lambda *a, **k: None)("pocket_changed")


def _id():
    return uuid.uuid4().hex[:8]


def _find(items, key, name):
    n = str(name or "").strip().lower()
    return next((x for x in items if x["id"] == n or x[key].lower() == n), None) or \
        next((x for x in items if n and n in x[key].lower()), None)


# ------------------------------------------------------------------ lists
def _list_name(name, d):
    n = re.sub(r"^(?:my|the)\s+|\s+list$", "", str(name or "shopping").strip().lower()) or "shopping"
    return next((k for k in d["lists"] if k.lower() == n), n.capitalize())


def split_items(text):
    return [p.strip(" .")[:120] for p in re.split(r"\s*(?:,|\n|;|\band\b)\s*", str(text)) if p.strip(" .")][:40]


@tool("Add things to a LIST the user keeps (shopping, watch, packing, anything). Makes the list if it's new. "
      "Use for 'add milk and eggs to my shopping list', 'put Dune on my watch list'.",
      {"items": ("string", "One or more things, separated by commas", True), "list_name": ("string", "Which list (default shopping)", False)})
def list_add(items, list_name="shopping"):
    with _lock:
        d = _load()
        n = _list_name(list_name, d)
        have = d["lists"].setdefault(n, [])
        new = [i for i in split_items(items) if not any(x["text"].lower() == i.lower() and not x["done"] for x in have)]
        have += [{"id": _id(), "text": i, "done": False} for i in new]
        _save(d)
    return f"Added {', '.join(new)} to your {n.lower()} list." if new else f"That's already on your {n.lower()} list."


@tool("Read out a LIST, or name every list if none is given.", {"list_name": ("string", "e.g. shopping", False)})
def list_show(list_name=""):
    d = _load()
    if not list_name:
        return "Your lists: " + ", ".join(f"{k} ({sum(not x['done'] for x in v)})" for k, v in d["lists"].items()) + "." if d["lists"] \
            else "You don't have any lists yet."
    n = _list_name(list_name, d)
    left = [x["text"] for x in d["lists"].get(n, []) if not x["done"]]
    return f"{n}: " + ", ".join(left) + "." if left else f"Your {n.lower()} list is empty."


@tool("Tick something off a LIST, or clear a whole list.",
      {"item": ("string", "The thing, or 'everything'", True), "list_name": ("string", "Which list", False)})
def list_done(item, list_name=""):
    with _lock:
        d = _load()
        names = [_list_name(list_name, d)] if list_name else list(d["lists"])
        if str(item).lower().strip() in ("everything", "all", "it all") and list_name:
            d["lists"].pop(names[0], None)
            _save(d)
            return f"Cleared your {names[0].lower()} list."
        for n in names:
            x = _find([i for i in d["lists"].get(n, []) if not i["done"]], "text", item)
            if x:
                x["done"] = True
                _save(d)
                return f"Ticked off {x['text']}."
    return "I couldn't find that on your lists."


# ------------------------------------------------------------------ countdowns and birthdays
def parse_day(text):
    """'2027-03-04', '4 March', '25/12', 'christmas' -> a date (the next one if no year is given)."""
    t = str(text or "").strip().lower()
    today = dt.date.today()
    t = {"christmas": "25 december", "christmas day": "25 december", "new year": "1 january", "new year's day": "1 january",
         "halloween": "31 october", "valentine's day": "14 february", "bonfire night": "5 november"}.get(t, t)
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", t)
    if m:
        return dt.date(*map(int, m.groups()))
    t = re.sub(r"(\d)(?:st|nd|rd|th)\b|\bof\b", lambda x: x.group(1) or "", t)
    m = re.match(r"^(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?$", t)
    if m:
        d, mo, y = int(m[1]), int(m[2]), m[3]
    else:
        m = re.match(r"^(\d{1,2})\s+([a-z]{3,9})\.?(?:\s+(\d{4}))?$", t) or re.match(r"^([a-z]{3,9})\s+(\d{1,2})(?:,?\s+(\d{4}))?$", t)
        if not m:
            raise ValueError("I need a date, like 4 March.")
        a, b, y = m.groups()
        d, name = (int(a), b) if a.isdigit() else (int(b), a)
        mons = "jan feb mar apr may jun jul aug sep oct nov dec".split()
        if name[:3] not in mons:
            raise ValueError("I need a date, like 4 March.")
        mo = mons.index(name[:3]) + 1
    if y:
        return dt.date(int(y) + (2000 if int(y) < 100 else 0), mo, d)
    return _next(mo, d, today)


def _next(mo, d, today):
    for y in range(today.year, today.year + 9):            # 29 February waits for a leap year
        try:
            if dt.date(y, mo, d) >= today:
                return dt.date(y, mo, d)
        except ValueError:
            continue
    raise ValueError("That date doesn't exist.")


def countdowns(within=None):
    today, out = dt.date.today(), []
    for c in _load()["countdowns"]:
        try:
            day = dt.date.fromisoformat(c["date"])
            if c.get("yearly"):
                day = _next(day.month, day.day, today)
        except Exception:
            continue
        n = (day - today).days
        if n >= 0 and (within is None or n <= within):
            out.append({**c, "date": day.isoformat(), "days": n})
    return sorted(out, key=lambda c: c["days"])


def _until(n):
    return "today" if n == 0 else "tomorrow" if n == 1 else f"in {n} days"


@tool("Start a COUNTDOWN to something, or save a BIRTHDAY (yearly). Use for 'countdown to Christmas', 'Sam's birthday is 4 March', "
      "'how long until my holiday' (add it first if it's new).",
      {"name": ("string", "e.g. 'Sam's birthday'", True), "date": ("string", "YYYY-MM-DD or like '4 March'", True),
       "yearly": ("boolean", "True for birthdays and anything that repeats every year", False)})
def countdown_add(name, date, yearly=False):
    try:
        day = parse_day(date)
    except ValueError as e:
        return f"ERROR: {e}"
    yearly = bool(yearly) or "birthday" in str(name).lower()
    if day < dt.date.today() and not yearly:
        return "ERROR: that date has already gone."
    with _lock:
        d = _load()
        d["countdowns"] = [c for c in d["countdowns"] if c["name"].lower() != str(name).strip().lower()]
        d["countdowns"].append({"id": _id(), "name": str(name).strip()[:60], "date": day.isoformat(), "yearly": yearly})
        _save(d)
    c = next(c for c in countdowns() if c["name"].lower() == str(name).strip()[:60].lower())
    return f"{c['name']} is {_until(c['days'])}."


@tool("How long until each saved COUNTDOWN and birthday, or one of them.", {"name": ("string", "Which one (blank = all)", False)})
def countdown_list(name=""):
    cs = countdowns()
    if name:
        c = _find(cs, "name", name)
        return f"{c['name']} is {_until(c['days'])}." if c else "I don't have that one saved. Tell me the date and I'll count down to it."
    return "\n".join(f"{c['name']}: {_until(c['days'])}" for c in cs[:12]) or "No countdowns yet."


# ------------------------------------------------------------------ who owes who
def balances():
    out = {}
    for i in _load()["ious"]:
        out[i["who"]] = out.get(i["who"], 0) + (i["amount"] if i["dir"] == "in" else -i["amount"])
    return {k: round(v, 2) for k, v in out.items() if abs(v) >= .01}


def _owes(who, v):
    return f"{who} owes you £{v:.2f}" if v > 0 else f"you owe {who} £{-v:.2f}"


@tool("Remember that someone OWES the user money, or that the user owes them. 'Sam owes me a fiver for pizza', 'I owe Dad £20'.",
      {"who": ("string", "The person", True), "amount": ("number", "Pounds", True),
       "direction": ("string", "'they owe me' or 'i owe them'", True), "note": ("string", "What for", False)})
def iou_add(who, amount, direction="they owe me", note=""):
    a = round(float(re.sub(r"[£,\s]", "", str(amount))), 2)
    if not 0 < a < 100000:
        return "ERROR: how much, in pounds?"
    with _lock:
        d = _load()
        name = next((i["who"] for i in d["ious"] if i["who"].lower() == str(who).strip().lower()), str(who).strip()[:40].title())
        mine = str(direction).lower().strip()
        d["ious"].append({"id": _id(), "who": name, "amount": a, "dir": "out" if mine.startswith(("i ", "out")) else "in",
                          "note": str(note or "").strip()[:80], "date": dt.date.today().isoformat()})
        _save(d)
    v = balances().get(name, 0)
    return ("Noted. " + (_owes(name, v)[0].upper() + _owes(name, v)[1:] + " in total." if v else f"You and {name} are now even."))


@tool("Who OWES who right now.")
def iou_list():
    b = balances()
    return "; ".join(_owes(k, v) for k, v in sorted(b.items(), key=lambda x: -abs(x[1]))).capitalize() + "." if b else "Nobody owes anybody anything."


@tool("Someone paid up: clear what's owed between the user and a person.", {"who": ("string", "The person", True)})
def iou_settle(who):
    with _lock:
        d = _load()
        n = str(who).strip().lower()
        gone = [i for i in d["ious"] if i["who"].lower() == n]
        if not gone:
            return f"There's nothing between you and {who}."
        d["ious"] = [i for i in d["ious"] if i["who"].lower() != n]
        _save(d)
    return f"Settled. You and {gone[0]['who']} are even."


# ------------------------------------------------------------------ saved replies
@tool("Save a reusable piece of text (a SNIPPET): a reply to customers, a stream title, an address format.",
      {"name": ("string", "Short name, e.g. 'price reply'", True), "text": ("string", "The text", True)})
def snippet_save(name, text):
    from .jots import SECRET
    if SECRET.search(str(text)):
        return "ERROR: that looks like a key or password, so I won't keep it here. Settings is the safe place for keys."
    with _lock:
        d = _load()
        d["snippets"] = [s for s in d["snippets"] if s["name"].lower() != str(name).strip().lower()]
        d["snippets"].append({"id": _id(), "name": str(name).strip()[:50], "text": str(text)[:4000]})
        _save(d)
    return f"Saved as “{str(name).strip()[:50]}”. Say “copy my {str(name).strip()[:50]}” when you want it."


@tool("Copy a saved SNIPPET to the clipboard, or list them.", {"name": ("string", "Which one (blank = list)", False)})
def snippet_copy(name=""):
    sn = _load()["snippets"]
    x = _find(sn, "name", name) if name else None
    if not x:
        return "Your snippets: " + ", ".join(s["name"] for s in sn) + "." if sn else "No snippets saved yet."
    from .tools import clipboard_set
    clipboard_set(x["text"])
    return f"Copied “{x['name']}”. Paste it anywhere."


# ------------------------------------------------------------------ for the page
def overview():
    d = _load()
    return {"lists": d["lists"], "countdowns": countdowns(), "owed": [{"who": k, "amount": v} for k, v in sorted(balances().items(), key=lambda x: -abs(x[1]))],
            "snippets": d["snippets"]}


def do(b):
    """Buttons on the Pocket page."""
    op, msg = b.get("op"), ""
    if op == "add":
        msg = list_add(b.get("text", ""), b.get("list") or "shopping")
    elif op in ("tick", "clear", "drop"):
        with _lock:
            d = _load()
            items = d["lists"].get(b.get("list"), [])
            if op == "tick":
                for x in items:
                    if x["id"] == b.get("id"):
                        x["done"] = not x["done"]
            elif op == "clear":
                d["lists"][b.get("list")] = [x for x in items if not x["done"]]
            else:
                d["lists"].pop(b.get("list"), None)
            _save(d)
    elif op == "countdown":
        msg = countdown_add(b.get("name", ""), b.get("date", ""), b.get("yearly", False))
    elif op == "iou":
        msg = iou_add(b.get("who", ""), b.get("amount", 0), b.get("direction", ""), b.get("note", ""))
    elif op == "settle":
        msg = iou_settle(b.get("who", ""))
    elif op == "snippet":
        msg = snippet_save(b.get("name", ""), b.get("text", ""))
    elif op == "copy":
        msg = snippet_copy(b.get("name", ""))
    elif op == "remove" and b.get("kind") in ("countdowns", "snippets"):
        with _lock:
            d = _load()
            d[b["kind"]] = [x for x in d[b["kind"]] if x["id"] != b.get("id")]
            _save(d)
    return {**overview(), "msg": msg}
