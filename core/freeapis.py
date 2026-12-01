"""7.3: a few genuinely useful free, no-key public APIs, picked to fit Kiyan's life
(from the public-apis directory). All keyless, all free:
- define()           dictionaryapi.dev   — GCSE English / vocab
- currency_convert() frankfurter.dev     — merch pricing (Fourthwall pays in USD)
- holidays_next()    gov.uk              — UK bank holidays for the schedule
Each fails quietly to a plain message if the service is down or the user's offline.
"""
import datetime as dt

import requests

from .tools import CTX, tool

_TIMEOUT = 8
_SYM = {"£": "GBP", "$": "USD", "€": "EUR", "¥": "JPY"}


def _title():
    return CTX.get("config", {}).get("user_title", "sir")


def _card(kind, title, **d):
    try:
        emit = CTX.get("emit")
        emit and emit("card", kind=kind, title=title, **d)
    except Exception:
        pass


# ---------------------------------------------------------------- dictionary
@tool("DEFINE a word — meaning(s), part of speech and an example sentence. Good for GCSE English and vocab. Free, no key.",
      {"word": ("string", "The word to look up", True)})
def define(word):
    w = (word or "").strip().split()[0] if word else ""
    if not w:
        return "ERROR: give me a word to define."
    try:
        r = requests.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{w}", timeout=_TIMEOUT)
        if r.status_code == 404:
            return f"I couldn't find '{w}' in the dictionary, {_title()} — check the spelling?"
        data = r.json()
        entry = data[0]
    except Exception:
        return f"Couldn't reach the dictionary just now, {_title()} — are you online?"
    word_out = entry.get("word", w)
    phon = entry.get("phonetic") or next((p.get("text") for p in entry.get("phonetics", []) if p.get("text")), "")
    lines, items = [], []
    for meaning in entry.get("meanings", [])[:3]:
        pos = meaning.get("partOfSpeech", "")
        for d in meaning.get("definitions", [])[:1]:
            defn = d.get("definition", "")
            ex = d.get("example", "")
            lines.append(f"({pos}) {defn}" + (f"  e.g. \"{ex}\"" if ex else ""))
            items.append(f"{pos}: {defn}")
    _card("points", f"{word_out}" + (f"  /{phon}/" if phon else ""), items=items[:4])
    head = f"{word_out}" + (f" /{phon}/" if phon else "")
    return head + " — " + "  ".join(lines[:3]) if lines else f"No definitions found for '{w}'."


# ---------------------------------------------------------------- currency
def _ccy(code):
    c = (code or "").strip()
    return _SYM.get(c, c.upper())[:3]


@tool("CONVERT CURRENCY using live rates (European Central Bank, free, no key). Default is USD to GBP — useful for "
      "Fourthwall / merch payouts in dollars.",
      {"amount": ("number", "How much to convert", True),
       "frm": ("string", "From currency, e.g. USD, $, EUR (default USD)", False),
       "to": ("string", "To currency, e.g. GBP, £ (default GBP)", False)})
def currency_convert(amount, frm="USD", to="GBP"):
    try:
        amt = float(amount)
    except Exception:
        return "ERROR: give me an amount to convert."
    a, b = _ccy(frm) or "USD", _ccy(to) or "GBP"
    if a == b:
        return f"{amt:g} {a} is just {amt:g} {b}."
    try:
        r = requests.get("https://api.frankfurter.dev/v1/latest",
                         params={"base": a, "symbols": b, "amount": amt}, timeout=_TIMEOUT).json()
        out = r["rates"][b]
        rate = out / amt if amt else 0
    except Exception:
        return f"Couldn't fetch exchange rates just now, {_title()} — are you online?"
    _card("points", "Currency", items=[f"{amt:g} {a} = {out:,.2f} {b}", f"1 {a} = {rate:.4f} {b}",
                                       f"Rate from {r.get('date', 'today')} (ECB)"])
    return f"{amt:g} {a} = {out:,.2f} {b}  (1 {a} = {rate:.4f} {b}, ECB rate {r.get('date', 'today')})."


# ---------------------------------------------------------------- UK holidays
@tool("NEXT UK BANK HOLIDAY (or the next few) — official gov.uk dates, free, no key. Handy for planning around school.",
      {"count": ("integer", "How many upcoming holidays to list (default 1)", False)})
def holidays_next(count=1):
    try:
        data = requests.get("https://www.gov.uk/bank-holidays.json", timeout=_TIMEOUT).json()
        events = data["england-and-wales"]["events"]
    except Exception:
        return f"Couldn't reach the gov.uk holiday list just now, {_title()}."
    today = dt.date.today()
    up = []
    for e in events:
        try:
            d = dt.date.fromisoformat(e["date"])
        except Exception:
            continue
        if d >= today:
            up.append((d, e["title"]))
    up.sort()
    up = up[:max(1, int(count or 1))]
    if not up:
        return "No upcoming bank holidays are listed for the rest of the year."
    out = []
    for d, name in up:
        days = (d - today).days
        when = "today" if days == 0 else "tomorrow" if days == 1 else f"in {days} days"
        out.append(f"{name} — {d:%a %d %b} ({when})")
    _card("points", "Next bank holiday" + ("s" if len(out) > 1 else ""), items=out)
    return "Next bank holiday: " + out[0] if len(out) == 1 else "Upcoming bank holidays: " + "; ".join(out)


# ---------------------------------------------------------------- domain check (for his website project)
@tool("DOMAIN CHECK: is a domain name taken, and when does it expire/renew? Uses RDAP (the public domain registry, "
      "free, no key). Good for picking or tracking a domain for the games website.",
      {"domain": ("string", "A domain name, e.g. mygames.co.uk", True)})
def domain_check(domain):
    d = (domain or "").strip().lower().lstrip("@").replace("https://", "").replace("http://", "").split("/")[0]
    if not d or "." not in d:
        return "ERROR: give me a full domain, like mysite.com."
    try:
        r = requests.get(f"https://rdap.org/domain/{d}", timeout=_TIMEOUT)
    except Exception:
        return f"Couldn't reach the domain registry just now, {_title()}."
    if r.status_code == 404:
        _card("points", d, items=["✅ Looks available", "Not currently registered"])
        return f"{d} looks available, {_title()} — nobody's registered it."
    try:
        j = r.json()
        events = {e.get("eventAction"): e.get("eventDate", "")[:10] for e in j.get("events", [])}
    except Exception:
        return f"{d} appears to be registered, but I couldn't read the details."
    reg, exp = events.get("registration", "?"), events.get("expiration") or events.get("expiry", "?")
    items = [f"❌ Taken (registered {reg})", f"Expires/renews: {exp}"]
    _card("points", d, items=items)
    return f"{d} is already registered (since {reg}; expires {exp})."


# ---------------------------------------------------------------- wayback lookup
@tool("ARCHIVED PAGE: find the most recent Wayback Machine snapshot of a web page (free, no key). "
      "Useful for seeing an old version of a site, or a page that's since gone down.",
      {"url": ("string", "The page URL to look up", True)})
def web_archive(url):
    u = (url or "").strip()
    if not u:
        return "ERROR: give me a URL to look up."
    if not u.startswith("http"):
        u = "https://" + u
    try:
        j = requests.get("https://archive.org/wayback/available", params={"url": u}, timeout=_TIMEOUT).json()
        snap = (j.get("archived_snapshots") or {}).get("closest")
    except Exception:
        return f"Couldn't reach the Wayback Machine just now, {_title()}."
    if not snap or not snap.get("available"):
        return f"No archived copy of that page exists yet, {_title()}."
    ts = snap.get("timestamp", "")
    when = f"{ts[6:8]}/{ts[4:6]}/{ts[0:4]}" if len(ts) >= 8 else ts
    _card("points", "Archived page", items=[f"Snapshot from {when}", snap.get("url", "")])
    return f"Most recent archived copy is from {when}: {snap.get('url', '')}"
