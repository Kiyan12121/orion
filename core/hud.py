"""Second-screen HUD — ORION's ambient Iron-Man display for your other monitor.

The window itself is created by the desktop app (ORION.pyw, Api.hud_toggle); this just gives
the AI a way to open, close or move it by voice or chat."""
import re

from .tools import CTX, tool

NAMES = {"home": "the home view", "plan": "your plan", "focus": "the focus timer", "live": "the live view", "game": "the game view", "sys": "systems"}
VIEWS = set(NAMES) | {"auto"}


@tool("Put ORION's live HUD on your second monitor — an ambient Iron-Man-style display that shows the time, "
      "ORION's status and what it's doing in real time. Also closes it or moves it to another screen. "
      "Use for 'put yourself on my second monitor', 'open the HUD', 'second screen on', 'close the HUD', "
      "'move the HUD to monitor 2'.",
      {"action": ("string", "open, close, or toggle (default toggle)", False),
       "monitor": ("string", "optional monitor number to use, e.g. 2", False),
       "view": ("string", "What to show on it: home, plan, focus, live, game, systems, or auto to follow what they're doing", False)})
def second_screen(action="toggle", monitor=None, view=None):
    fn = CTX.get("hud")
    if not fn:
        return "The HUD opens a window on your PC, so it only works from the desktop app — not from here."
    v = re.sub(r"[^a-z]", "", str(view or "").lower())
    v = {"systems": "sys", "system": "sys", "gaming": "game", "stream": "live", "streaming": "live", "today": "home", "day": "plan", "calendar": "plan", "timer": "focus"}.get(v, v)
    act = "open" if v in VIEWS and str(action or "toggle").lower() == "toggle" else str(action or "toggle").strip().lower()
    on = {"open": True, "on": True, "show": True, "up": True, "yes": True,
          "close": False, "off": False, "hide": False, "down": False, "stop": False}.get(act, None)
    mon = None
    if monitor not in (None, ""):
        d = re.sub(r"\D", "", str(monitor))
        mon = int(d) if d else None
    try:
        res = fn(on, mon) or {}
    except Exception as e:  # noqa: BLE001
        return f"Couldn't move the HUD: {e}"
    if v in VIEWS and res.get("open"):
        import threading
        show = CTX.get("emit", lambda *a, **k: None)
        show("hud_view", view=v)
        t = threading.Timer(4, lambda: show("hud_view", view=v))      # again once a newly opened window has loaded
        t.daemon = True
        t.start()
        if "already" in res.get("msg", ""):
            return "Your second screen follows what you're doing again." if v == "auto" else f"Showing {NAMES[v]} on your second screen."
    return res.get("msg", "Done.")
