"""7.5 reselling — for flipping on Vinted and elsewhere.

Two parts:
- Vinted deal watcher: you set searches ("Nike tech fleece M under £15"); ORION checks Vinted every few
  minutes and pings your phone the moment a new match is listed, with the link. It does NOT buy anything —
  you tap and decide. No auto-checkout: that's how accounts get banned and money gets wasted unattended.
- Flips tracker: log what you bought (cost) and what it sold for; ORION works out your profit and feeds it
  into the money pages (as the "Reselling" venture), so flips count towards your totals like everything else.

Everything is local and free.
"""
import threading
import time
import uuid

import requests

from .paths import DATA_DIR
from .safeio import write_json
from .tools import CTX, tool

import json
import os

STORE = os.path.join(DATA_DIR, "resell.json")
DOMAIN = "https://www.vinted.co.uk"
API = DOMAIN + "/api/v2/catalog/items"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
MAX_WATCHES = 6


def _load():
    try:
        with open(STORE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("watches", [])
    d.setdefault("flips", [])
    return d


def _save(d):
    write_json(STORE, d, indent=1)


def _title():
    return CTX.get("config", {}).get("user_title", "sir")


# ============================================================ Vinted
def _session():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "application/json", "Referer": DOMAIN + "/"})
    try:
        s.get(DOMAIN + "/", timeout=10)   # picks up the anonymous session cookie Vinted needs
    except Exception:
        pass
    return s


def _price(item):
    p = item.get("price")
    if isinstance(p, dict):
        p = p.get("amount")
    try:
        return float(p)
    except Exception:
        return None


def search(query, price_to=None, per_page=20, session=None):
    """Newest Vinted listings matching a text search. Returns a list of plain dicts, newest first."""
    s = session or _session()
    params = {"search_text": query or "", "order": "newest_first", "per_page": per_page, "currency": "GBP"}
    if price_to:
        params["price_to"] = price_to
    r = s.get(API, params=params, timeout=12)
    if r.status_code != 200:
        raise RuntimeError(f"Vinted returned {r.status_code}")
    items = r.json().get("items", []) or []
    out = []
    for it in items:
        price = _price(it)
        if price_to and price is not None and price > float(price_to):
            continue
        out.append({"id": str(it.get("id")), "title": it.get("title", "")[:80],
                    "price": price, "brand": it.get("brand_title", ""), "size": it.get("size_title", ""),
                    "url": it.get("url") or (DOMAIN + "/items/" + str(it.get("id"))),
                    "photo": ((it.get("photo") or {}) or {}).get("url", ""),
                    "fav": it.get("favourite_count", 0) or 0})
    return out


def _fmt(it):
    bits = [it["title"]]
    if it["price"] is not None:
        bits.append(f"£{it['price']:.2f}")
    if it["brand"]:
        bits.append(it["brand"])
    if it["size"]:
        bits.append("size " + it["size"])
    return " · ".join(bits)


@tool("VINTED WATCH: set a saved search so ORION pings your phone when a matching item is newly listed (for reselling). "
      "It alerts you with the link — it never buys anything.",
      {"query": ("string", "What to look for, e.g. 'nike tech fleece'", True),
       "max_price": ("number", "Only alert items at or under this price in £ (optional)", False),
       "label": ("string", "A short name for this search (optional)", False)})
def vinted_watch(query, max_price=0, label=""):
    if not (query or "").strip():
        return "ERROR: tell me what to watch for."
    d = _load()
    if len(d["watches"]) >= MAX_WATCHES:
        return f"You've already got {MAX_WATCHES} Vinted searches running, {_title()} — remove one first."
    w = {"id": uuid.uuid4().hex[:5], "query": query.strip()[:80], "price_to": float(max_price) or None,
         "label": (label or query).strip()[:40], "seen": [], "added": time.time(), "baselined": False}
    d["watches"].append(w)
    _save(d)
    cap = f" under £{w['price_to']:.0f}" if w["price_to"] else ""
    return f"Watching Vinted for \"{w['query']}\"{cap}. I'll ping your phone the second one's listed, {_title()}."


@tool("List your Vinted saved searches.")
def vinted_watches():
    d = _load()
    if not d["watches"]:
        return "No Vinted searches yet. Say e.g. 'watch Vinted for north face puffer under £20'."
    return "Vinted searches: " + "; ".join(
        f"{w['label']}" + (f" (≤£{w['price_to']:.0f})" if w.get("price_to") else "") for w in d["watches"])


@tool("Stop a Vinted saved search.", {"which": ("string", "The search name or id to remove", True)})
def vinted_unwatch(which):
    d = _load()
    q = (which or "").lower().strip()
    before = len(d["watches"])
    d["watches"] = [w for w in d["watches"] if q not in w["label"].lower() and q != w["id"] and q not in w["query"].lower()]
    _save(d)
    return "Removed that search." if len(d["watches"]) < before else "No search matched that."


@tool("Check your Vinted searches right now and show the latest matches (doesn't buy anything).",
      {"which": ("string", "Optional: just one search by name; blank = all", False)})
def vinted_now(which=""):
    d = _load()
    watches = d["watches"]
    if which:
        watches = [w for w in watches if which.lower() in w["label"].lower() or which.lower() in w["query"].lower()]
    if not watches:
        return "No matching Vinted searches." if which else "You haven't set any Vinted searches yet."
    sess = _session()
    lines, found = [], []
    for w in watches:
        try:
            res = search(w["query"], w.get("price_to"), per_page=8, session=sess)[:3]
            found += [(w, it) for it in res]
            lines.append(f"{w['label']}: " + ("; ".join(_fmt(it) for it in res) if res else "nothing right now"))
        except Exception:
            lines.append(f"{w['label']}: Vinted blocked the request (they do that sometimes) — try again shortly.")
    if found:
        from .holo import emit_card
        emit_card("points", "Vinted — latest", items=[f"{_fmt(it)}  →  {it['url']}" for w, it in found[:8]])
    return " | ".join(lines)


@tool("VINTED PRICE CHECK / PROFIT FINDER: for an item, what it typically sells for on Vinted, how in-demand it is, "
      "and the most you should pay to flip it for a profit. Reads what others are currently listing. "
      "Use for 'what's X worth', 'is this worth flipping', 'how much could I make on X'.",
      {"query": ("string", "The item, e.g. 'stone island jumper'", True),
       "target_profit": ("number", "Profit you'd want to make in £ (default 8)", False)})
def vinted_research(query, target_profit=8):
    if not (query or "").strip():
        return "ERROR: tell me what to price up."
    try:
        items = search(query, None, per_page=40)
    except Exception:
        return f"Vinted blocked that request, {_title()} — give it a minute and try again."
    prices = sorted(it["price"] for it in items if it["price"])
    if len(prices) < 3:
        return f"Not enough listings to price '{query}' reliably, {_title()}."
    import statistics
    med = statistics.median(prices)
    lo, hi = prices[max(0, len(prices) // 10)], prices[min(len(prices) - 1, len(prices) * 9 // 10)]  # trimmed range
    favs = [it["fav"] for it in items]
    avg_fav = sum(favs) / len(favs) if favs else 0
    demand = "hot" if avg_fav >= 8 else "steady" if avg_fav >= 3 else "slow"
    postage = 3
    tgt = float(target_profit) if target_profit else 8
    buy_under = max(0.0, med - tgt - postage)
    hot = sorted(items, key=lambda x: x["fav"], reverse=True)[:3]
    items_card = [f"Typical: £{med:.0f}  (most sell £{lo:.0f}–£{hi:.0f})",
                  f"Listings seen: {len(prices)} · demand {demand} (avg {avg_fav:.0f} likes)",
                  f"To clear ~£{tgt:.0f} profit, buy under £{buy_under:.0f}"]
    if hot and hot[0]["fav"]:
        items_card.append("Most-liked now: " + "; ".join(f"{h['title']} £{h['price']:.0f} ({h['fav']}♥)" for h in hot if h["price"]))
    try:
        from .holo import emit_card
        emit_card("points", f"Vinted: {query}", items=items_card)
    except Exception:
        pass
    return (f"\"{query}\" typically goes for about £{med:.0f} (£{lo:.0f}–£{hi:.0f}), demand looks {demand} "
            f"(~{avg_fav:.0f} likes each). To make ~£{tgt:.0f} after postage, buy under £{buy_under:.0f}, {_title()}. "
            f"Heads up: this is a rough read off current listings, not sold prices.")


class VintedWatcher:
    """Background: polls each saved search and alerts on genuinely new listings. Never buys."""

    def __init__(self, cfg, emit, notify):
        self.cfg, self.emit, self.notify = cfg, emit, notify
        threading.Thread(target=self._loop, daemon=True).start()

    def _poll(self):
        return max(120, int(self.cfg.get("vinted_poll", 300)))

    def _loop(self):
        time.sleep(40)
        while True:
            try:
                d = _load()
                if d["watches"]:
                    sess = _session()
                    changed = False
                    for w in d["watches"]:
                        changed |= self._check(w, sess)
                    if changed:
                        _save(d)
            except Exception:
                pass
            time.sleep(self._poll())

    def _check(self, w, sess):
        try:
            items = search(w["query"], w.get("price_to"), per_page=20, session=sess)
        except Exception:
            return False
        seen = set(w.get("seen", []))
        fresh = [it for it in items if it["id"] not in seen]
        w["seen"] = ([it["id"] for it in items] + list(seen))[:200]
        if not w.get("baselined"):
            w["baselined"] = True            # first pass just records what's already there
            return True
        for it in fresh[:3]:                 # cap alerts so one busy search can't spam
            self.emit("card", kind="points", title="Vinted find", items=[_fmt(it), it["url"]],
                      actions=[{"label": "Open on Vinted", "url": it["url"]}])
            self.notify(f"Vinted — {w['label']}: {_fmt(it)}  {it['url']}", True)
        return True


# ============================================================ flips tracker
@tool("RESELL: log an item you BOUGHT to flip (cost goes against your reselling profit). "
      "Later tell me what it sold for with 'mark sold'.",
      {"item": ("string", "What it is, e.g. 'Nike tech fleece M'", True),
       "cost": ("number", "What you paid in £", True),
       "where": ("string", "Where you bought it (optional), e.g. Vinted", False)})
def flip_add(item, cost, where=""):
    if not item or float(cost) < 0:
        return "ERROR: give me the item and what you paid."
    d = _load()
    f = {"id": uuid.uuid4().hex[:5], "item": item.strip()[:60], "cost": round(float(cost), 2),
         "where": (where or "").strip()[:30], "bought": time.strftime("%Y-%m-%d"), "sold": None, "sale": None, "fees": 0}
    d["flips"].append(f)
    _save(d)
    try:
        from .ceo import expense_add
        expense_add("Reselling", f["cost"], f"Bought {f['item']}")
    except Exception:
        pass
    n = len([x for x in d["flips"] if not x["sold"]])
    return f"Logged: bought {f['item']} for £{f['cost']:.2f}. You've got {n} item(s) in stock to sell, {_title()}."


@tool("RESELL: mark a flip as SOLD. Records your profit and adds it to your reselling money.",
      {"item": ("string", "Which item (name or id)", True),
       "price": ("number", "What it sold for in £", True),
       "fees": ("number", "Platform/postage fees in £ (optional)", False)})
def flip_sold(item, price, fees=0):
    d = _load()
    q = (item or "").lower().strip()
    match = next((f for f in d["flips"] if not f["sold"] and (q in f["item"].lower() or q == f["id"])), None)
    if not match:
        return "No unsold item matched that — check the name with 'my flips'."
    match["sold"] = time.strftime("%Y-%m-%d")
    match["sale"] = round(float(price), 2)
    match["fees"] = round(float(fees) or 0, 2)
    _save(d)
    profit = match["sale"] - match["cost"] - match["fees"]
    try:
        from .ventures import earn_add
        earn_add("Reselling", match["sale"], f"Sold {match['item']}")
        if match["fees"]:
            from .ceo import expense_add
            expense_add("Reselling", match["fees"], f"Fees on {match['item']}")
    except Exception:
        pass
    verdict = "nice flip" if profit > 0 else "about even" if profit == 0 else "small loss on that one"
    return f"Sold {match['item']} for £{match['sale']:.2f} — profit £{profit:.2f} ({verdict}), {_title()}."


@tool("RESELL: your flips — what's in stock, what you've sold, and total reselling profit. Shows a card.")
def flips_summary():
    d = _load()
    flips = d["flips"]
    if not flips:
        return "No flips logged yet. When you buy something to resell, tell me 'bought X for £Y'."
    stock = [f for f in flips if not f["sold"]]
    sold = [f for f in flips if f["sold"]]
    spent_stock = sum(f["cost"] for f in stock)
    profit = sum(f["sale"] - f["cost"] - f["fees"] for f in sold)
    items = [f"In stock: {len(stock)} item(s), £{spent_stock:.2f} tied up",
             f"Sold: {len(sold)} item(s)", f"Total reselling profit: £{profit:.2f}"]
    if stock:
        items.append("To sell: " + ", ".join(f["item"] for f in stock[:5]))
    try:
        from .holo import emit_card
        emit_card("points", "Reselling", items=items)
    except Exception:
        pass
    return " | ".join(items)
