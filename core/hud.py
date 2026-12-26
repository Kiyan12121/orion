"""Second-screen HUD — ORION's ambient Iron-Man display for your other monitor.

The window itself is created by the desktop app (ORION.pyw, Api.hud_toggle); this just gives
the AI a way to open, close or move it by voice or chat."""
import re

from .tools import CTX, tool


@tool("Put ORION's live HUD on your second monitor — an ambient Iron-Man-style display that shows the time, "
      "ORION's status and what it's doing in real time. Also closes it or moves it to another screen. "
      "Use for 'put yourself on my second monitor', 'open the HUD', 'second screen on', 'close the HUD', "
      "'move the HUD to monitor 2'.",
      {"action": ("string", "open, close, or toggle (default toggle)", False),
       "monitor": ("string", "optional monitor number to use, e.g. 2", False)})
def second_screen(action="toggle", monitor=None):
    fn = CTX.get("hud")
    if not fn:
        return "The HUD opens a window on your PC, so it only works from the desktop app — not from here."
    act = str(action or "toggle").strip().lower()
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
    return res.get("msg", "Done.")
