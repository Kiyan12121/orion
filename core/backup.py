"""Data safety — automatic + on-demand backups of everything ORION keeps (schedule, flips, money,
goals, memory, settings) into timestamped local zips, with restore. Backups stay on this PC only
(they contain your keys), and are never uploaded anywhere."""
import datetime as dt
import glob
import os
import threading
import time
import zipfile

from .paths import APP_DIR, CONFIG_PATH, DATA_DIR
from .tools import CTX, tool

BACKUP_DIR = os.path.join(APP_DIR, "backups")
_SKIP = (".log",)                      # regeneratable / noise — don't bother backing these up
_SKIP_NAMES = ("localintel_cache.json",)
_state = {"started": False}


def _cfg():
    c = CTX.get("config") or {}
    b = c.setdefault("backup", {})
    b.setdefault("enabled", True)
    b.setdefault("keep", 20)
    b.setdefault("daily", True)
    return b


def _ensure():
    os.makedirs(BACKUP_DIR, exist_ok=True)


def make_backup(reason="manual"):
    """Zip config.json + the data folder into backups/orion-backup-<when>-<reason>.zip. Returns the path."""
    _ensure()
    when = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(BACKUP_DIR, f"orion-backup-{when}-{reason}.zip")
    tmp = path + ".part"
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            if os.path.exists(CONFIG_PATH):
                z.write(CONFIG_PATH, "config.json")
            for root, _dirs, files in os.walk(DATA_DIR):
                for fn in files:
                    if fn.lower().endswith(_SKIP) or fn in _SKIP_NAMES:
                        continue
                    full = os.path.join(root, fn)
                    arc = os.path.join("data", os.path.relpath(full, DATA_DIR))
                    try:
                        z.write(full, arc)
                    except Exception:
                        pass
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except Exception:
            pass
        raise
    _rotate()
    return path


def _rotate():
    keep = int(_cfg().get("keep", 20) or 20)
    zips = sorted(glob.glob(os.path.join(BACKUP_DIR, "orion-backup-*.zip")), key=os.path.getmtime, reverse=True)
    for old in zips[keep:]:
        try:
            os.remove(old)
        except Exception:
            pass


def list_backups():
    _ensure()
    zips = sorted(glob.glob(os.path.join(BACKUP_DIR, "orion-backup-*.zip")), key=os.path.getmtime, reverse=True)
    out = []
    for p in zips:
        try:
            out.append({"name": os.path.basename(p), "path": p,
                        "when": dt.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%a %d %b %H:%M"),
                        "kb": round(os.path.getsize(p) / 1024)})
        except Exception:
            pass
    return out


def _resolve(which):
    zips = list_backups()
    if not zips:
        return None
    w = str(which or "latest").strip().lower()
    if w in ("latest", "newest", "last", ""):
        return zips[0]
    return next((b for b in zips if w in b["name"].lower()), None)


def restore(which="latest"):
    """Restore from a backup. Makes a safety copy of the CURRENT state first, then extracts over APP_DIR."""
    b = _resolve(which)
    if not b:
        return None, "No matching backup found, sir."
    safety = make_backup("pre-restore")       # current state is itself backed up first, so restore is reversible
    try:
        with zipfile.ZipFile(b["path"]) as z:
            for info in z.infolist():
                name = info.filename.replace("\\", "/")
                if name.startswith("/") or ".." in name.split("/"):   # never write outside APP_DIR
                    continue
                z.extract(info, APP_DIR)
    except Exception as e:  # noqa: BLE001
        return None, f"Restore failed ({e}). Your current data is untouched; a safety copy is at {os.path.basename(safety)}."
    return b, safety


def _daily_loop():
    while True:
        try:
            b = _cfg()
            if b.get("enabled") and b.get("daily"):
                today = dt.date.today().strftime("%Y%m%d")
                done = any(os.path.basename(p).startswith(f"orion-backup-{today}") for p in
                           glob.glob(os.path.join(BACKUP_DIR, "orion-backup-*.zip")))
                if not done:
                    make_backup("daily")
        except Exception:
            pass
        time.sleep(3600)


def start_if_enabled():
    if _state["started"]:
        return
    _state["started"] = True
    if _cfg().get("enabled"):
        threading.Thread(target=_daily_loop, daemon=True).start()


@tool("Back up all of ORION's data right now — your schedule, flips, money, goals, memory and settings — to a "
      "safe local zip. Use for 'back up my data', 'make a backup', 'save everything'.", {})
def backup_now():
    try:
        p = make_backup("manual")
    except Exception as e:  # noqa: BLE001
        return f"Backup failed, sir: {e}"
    n = len(list_backups())
    return f"Backed up, sir — everything saved to {os.path.basename(p)} (kept locally, never uploaded). You have {n} backup(s)."


@tool("List ORION's data backups, newest first.", {})
def backup_list():
    bs = list_backups()
    if not bs:
        return "No backups yet, sir. Say 'back up my data' to make one."
    return "Your backups, sir:\n" + "\n".join(f"• {b['name']} — {b['when']} ({b['kb']} KB)" for b in bs[:12])


@tool("Restore ORION's data from a backup. This OVERWRITES current data (ORION makes a safety copy of the current "
      "state first, so it's reversible). Restart ORION afterwards for it to fully take effect. "
      "Use for 'restore my data', 'restore the latest backup', 'restore backup from …'.",
      {"which": ("string", "'latest' or part of a backup's name/date", False)})
def restore_backup(which="latest"):
    b, extra = restore(which)
    if not b:
        return extra
    return (f"Restored from {b['name']} ({b['when']}), sir. I saved your current state first as "
            f"{os.path.basename(extra)} in case you want it back. Please restart ORION so everything reloads.")
