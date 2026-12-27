"""AFK Clip Factory — drop a stream/podcast recording in a folder and ORION auto-cuts clips from it
while you're away (to a paid-campaign brief if one is set). Lets the AFK laptop earn on its own."""
import glob
import os
import shutil
import threading
import time

from .tools import CTX, tool

_VID = (".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi")
_state = {"thread": None, "stop": None}


def _fac():
    c = CTX.get("config") or {}
    f = c.setdefault("clipfactory", {})
    f.setdefault("enabled", False)
    f.setdefault("in_dir", "")
    f.setdefault("brief", "")
    f.setdefault("mode", "brief")
    f.setdefault("count", 3)
    return f


def _save():
    fn = CTX.get("save_config")
    if fn:
        try:
            fn()
        except Exception:
            pass


def _dirs(f):
    base = f.get("in_dir") or os.path.join(os.path.expanduser("~"), "Videos", "ORION Clip Factory")
    drop, done = os.path.join(base, "drop"), os.path.join(base, "done")
    for d in (drop, done):
        try:
            os.makedirs(d, exist_ok=True)
        except Exception:
            pass
    return base, drop, done


def _stable(path, wait=2.0):
    """True once the file has finished copying (size stops changing)."""
    try:
        s1 = os.path.getsize(path)
        time.sleep(wait)
        return s1 > 0 and os.path.getsize(path) == s1
    except Exception:
        return False


def _process(path, f):
    from . import video
    notify = CTX.get("notify") or (lambda *a, **k: None)
    name = os.path.basename(path)
    notify(f"Clip Factory: cutting clips from {name}…", True)
    try:
        if f.get("mode") == "brief" and f.get("brief"):
            res = video.clip_brief(path, f["brief"])
        else:
            res = video.video_shorts(path, int(f.get("count") or 3))
        notify(f"Clip Factory: {name} done. {str(res)[:200]}", True)
    except Exception as e:  # noqa: BLE001
        notify(f"Clip Factory: couldn't process {name} — {e}", True)


def _loop(stop):
    while not stop.is_set():
        try:
            f = _fac()
            if f.get("enabled"):
                _base, drop, done = _dirs(f)
                for path in sorted(glob.glob(os.path.join(drop, "*"))):
                    if stop.is_set():
                        break
                    if not path.lower().endswith(_VID) or not os.path.isfile(path):
                        continue
                    if not _stable(path):
                        continue
                    _process(path, f)
                    try:
                        shutil.move(path, os.path.join(done, os.path.basename(path)))
                    except Exception:
                        pass
        except Exception:
            pass
        stop.wait(15)


def start():
    t = _state.get("thread")
    if t and t.is_alive():
        return
    stop = threading.Event()
    _state["stop"] = stop
    th = threading.Thread(target=_loop, args=(stop,), daemon=True)
    _state["thread"] = th
    th.start()


def start_if_enabled():
    """Called at boot so a previously-enabled factory resumes watching."""
    try:
        if _fac().get("enabled"):
            start()
    except Exception:
        pass


@tool("AFK CLIP FACTORY: turn on/off a drop-folder that auto-cuts clips while you're away. Drop any stream, "
      "gameplay or podcast recording into the folder and ORION makes clips from it on its own (to your campaign "
      "brief if one is set). Use for 'start the clip factory', 'turn on afk clipping', 'clip factory status', "
      "'stop the clip factory'.",
      {"action": ("string", "start, stop or status (default status)", False)})
def clip_factory(action="status"):
    f = _fac()
    act = str(action or "status").strip().lower()
    _base, drop, done = _dirs(f)
    if act in ("start", "on", "enable", "run"):
        f["enabled"] = True
        _save()
        start()
        tail = (" I'll cut them to your campaign brief." if f.get("brief")
                else " Set a brief with 'set clip factory brief …' first for paid campaigns, or I'll make general Shorts.")
        return f"Clip Factory is ON, sir. Drop a recording into:\n{drop}\nI'll auto-cut clips from it while you're away." + tail
    if act in ("stop", "off", "disable"):
        f["enabled"] = False
        _save()
        if _state.get("stop"):
            _state["stop"].set()
        return "Clip Factory is OFF, sir."
    pend = len([p for p in glob.glob(os.path.join(drop, "*")) if p.lower().endswith(_VID)])
    return (f"Clip Factory: {'ON' if f.get('enabled') else 'OFF'}, sir. Drop folder: {drop}. "
            f"{pend} clip(s) waiting. Mode: {'campaign brief' if f.get('brief') else 'general Shorts'}.")


@tool("Set the clipping campaign brief the AFK Clip Factory edits every drop to (paste the campaign's rules). "
      "Use for 'set clip factory brief …', 'clip factory campaign …', 'clear the clip factory brief'.",
      {"requirements": ("string", "the campaign rules in plain English, or 'clear' to remove", True)})
def clip_factory_brief(requirements):
    f = _fac()
    r = str(requirements or "").strip()
    if r.lower() in ("clear", "none", "off", ""):
        f["brief"] = ""
        f["mode"] = "shorts"
        _save()
        return "Cleared the Clip Factory brief, sir — new drops become general Shorts."
    f["brief"] = r[:2000]
    f["mode"] = "brief"
    _save()
    return "Clip Factory brief set, sir — every recording you drop will be cut to this campaign's rules."
