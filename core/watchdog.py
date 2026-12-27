"""Crash resilience — log every unhandled error (main thread AND background threads) instead of dying
silently, notify, and decide whether to auto-restart (with crash-loop protection so a broken build
doesn't relaunch forever)."""
import logging
import os
import sys
import threading
import time
import traceback

from .paths import DATA_DIR

CRASH_LOG = os.path.join(DATA_DIR, "crashes.log")
MARK = os.path.join(DATA_DIR, ".crashmark")
log = logging.getLogger("orion")
_notify = None


def set_notify(fn):
    global _notify
    _notify = fn


def record_crash(kind, text):
    """Append a crash to crashes.log and notify (best-effort)."""
    try:
        with open(CRASH_LOG, "a", encoding="utf-8") as f:
            f.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} [{kind}] =====\n{text}\n")
    except Exception:
        pass
    if _notify:
        try:
            first = (text.strip().splitlines() or ["error"])[-1][:160]
            _notify(f"ORION caught an error ({kind}) — logged. {first}")
        except Exception:
            pass


def _sys_hook(exc_type, exc, tb):
    record_crash("main", "".join(traceback.format_exception(exc_type, exc, tb)))


def _thread_hook(args):
    nm = getattr(args.thread, "name", "?")
    record_crash("thread:" + nm, "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))


def install(notify=None):
    """Install global crash handlers. Safe to call once at startup."""
    if notify is not None:
        set_notify(notify)
    sys.excepthook = _sys_hook
    try:
        threading.excepthook = _thread_hook      # Python 3.8+: catches crashes in unguarded threads
    except Exception:
        pass


def record_and_should_restart(window_sec=120, max_crashes=3):
    """Record a crash timestamp and return True unless we've crashed too many times recently."""
    now = time.time()
    times = []
    try:
        if os.path.exists(MARK):
            times = [float(x) for x in open(MARK).read().split() if x]
    except Exception:
        times = []
    times = [t for t in times if now - t < window_sec] + [now]
    try:
        with open(MARK, "w") as f:
            f.write(" ".join(f"{t:.0f}" for t in times[-10:]))
    except Exception:
        pass
    return len(times) < max_crashes
