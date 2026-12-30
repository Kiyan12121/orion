"""Checks for Low-RAM mode: heavy libraries stay unloaded until used, and the switch does what it says.

Run:  PYTHONPATH=. python scripts/test_lowram.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BAD = []


def check(name, ok, detail=""):
    if not ok:
        BAD.append(name)
        print(f" FAIL {name}: {detail}")


from core import ears, gestures, listen, procs, reflexes, settings_tools, voice  # noqa: E402
from core.lazy import lazy  # noqa: E402
from core.tools import CTX  # noqa: E402

loaded = [m for m in ("numpy", "edge_tts", "aiohttp") if m in sys.modules]
check("voice modules don't load the heavy libraries", not loaded, loaded)
check("a missing library reads as None", lazy("no_such_library_x") is None)
if voice.np is not None:
    check("a lazy library works when used", int(voice.np.abs(voice.np.array([-3]))[0]) == 3 and "numpy" in sys.modules)
check("all three modules agree", len({ears.np is None, listen.np is None, voice.np is None}) == 1)

st, cams = listen.extras_status(), gestures.available()
check("asking what's installed doesn't load it", not {"openwakeword", "onnxruntime", "resemblyzer", "mediapipe", "cv2"} & set(sys.modules))
check("the answers have the shape the app expects", {"wake", "voice_id", "frozen"} <= set(st) and set(cams) == {"cv2", "mediapipe"}, (st, cams))

naps = []
procs.time = type("T", (), {"sleep": staticmethod(naps.append), "monotonic": staticmethod(lambda: 0)})
CTX["config"] = {"profile": "auto"}
procs.nap(10)
CTX["config"]["profile"] = "lite"
procs.nap(10)
check("background checks slow down in Low-RAM mode only", naps == [10, 20], naps)

calls = []
CTX["low_ram_set"] = lambda on: (calls.append(on), CTX["config"].update(profile="lite" if on else "auto"))
check("says when it's already on", "already on" in settings_tools.low_ram_mode("on") and not calls)
check("turns off", "is off" in settings_tools.low_ram_mode("off") and calls == [False], calls)
check("status", "off" in settings_tools.low_ram_mode("status"))
for said, want in [("turn on low ram mode", "on"), ("turn low ram mode off", "off"), ("low memory mode on", "on"), ("switch off lite mode", "off")]:
    m = reflexes.match(said)
    check(f"'{said}'", bool(m) and m[0] == "low_ram_mode" and m[1] == {"state": want}, m and m[:2])
m = reflexes.match("what's using my ram")
check("doesn't steal the RAM question", not m or m[0] != "low_ram_mode", m and m[0])

print(f"{len(BAD)} FAILED" if BAD else "LOW-RAM: ALL CHECKS PASSED")
sys.exit(1 if BAD else 0)
