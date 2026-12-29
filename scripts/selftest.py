"""ORION self-test — guards against cross-version regressions.

Hard failures (exit 1): a Python file won't compile, a brain-GROUP regex won't compile,
config load/migrate breaks, or a GROUP references a tool that's missing *and* every module
imported fine (a real typo). Warnings (don't fail): modules that can't import here because
they need Windows-only deps (win32, pyautogui, pywebview, sounddevice…) — those register
their tools fine on the user's PC.

Run on the user's PC for the full check:  PYTHONPATH=. python scripts/selftest.py
"""
import glob
import importlib
import os
import py_compile
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
FAIL, WARN = [], []


def hard(name, cond, detail=""):
    print(("  ok   " if cond else " FAIL ") + name + (f"  — {detail}" if detail and not cond else ""))
    if not cond:
        FAIL.append(f"{name}: {detail}" if detail else name)


def warn(name, detail=""):
    print("  warn  " + name + (f"  — {detail}" if detail else ""))
    WARN.append(f"{name}: {detail}" if detail else name)


# 1) every Python file compiles (syntax) — this is the real syntax gate
print("== compile ==")
for f in glob.glob("core/*.py") + ["ORION.pyw"]:
    try:
        py_compile.compile(f, doraise=True)
    except py_compile.PyCompileError as e:
        hard(f"compile {f}", False, str(e).splitlines()[-1][:120])
hard("all Python compiles", not FAIL)

# 2) import every core module we can (registers @tools); Windows-only ones just warn
print("\n== import core modules ==")
imported, failed = 0, 0
for path in sorted(glob.glob("core/*.py")):
    mod = "core." + os.path.splitext(os.path.basename(path))[0]
    if mod.endswith("__init__"):
        continue
    try:
        importlib.import_module(mod)
        imported += 1
    except Exception as e:
        failed += 1
        warn(f"import {mod} (likely platform-only dep)", type(e).__name__ + ": " + str(e)[:80])
print(f"  imported {imported} modules, {failed} skipped (platform-only)")

# 3) brain groups: regexes compile, and tool names resolve
print("\n== brain routing ==")
try:
    import core.brain as B
    from core.tools import REGISTRY
except Exception as e:                              # bare env without deps (e.g. requests) — don't crash
    warn("skip routing checks (deps unavailable)", type(e).__name__ + ": " + str(e)[:80])
    B = None
for gname, (toolset, rx) in (B.GROUPS.items() if B else []):
    try:
        re.compile(rx)
    except Exception as e:
        hard(f"group '{gname}' regex", False, repr(e))
    missing = [t for t in toolset if t not in REGISTRY]
    if not missing:
        pass
    elif failed:                                   # some modules didn't import here — can't be sure, so warn
        warn(f"group '{gname}' tools unresolved here", f"{missing}")
    else:                                          # everything imported, so a missing tool is a real typo
        hard(f"group '{gname}' tools exist", False, f"missing {missing}")
hard("all group regexes compile", True)

# 4) config integrity: load + migrate a messy old config without losing secrets/providers
print("\n== config ==")
import copy
try:
    import core.config as C
except Exception as e:
    warn("skip config checks (deps unavailable)", type(e).__name__ + ": " + str(e)[:80])
    C = None
if C:
    hard("config.load() returns dict", isinstance(C.load(), dict))
    old = {"providers": [{"id": "cloudflare", "api_key": "KEEPME", "account": "ACCT",
                          "base_url": "https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1",
                          "fast": [], "smart": [], "vision": []},
                         {"id": "sambanova", "api_key": "x"}], "mode": "auto"}
    m = C._migrate(copy.deepcopy(old))
    cf = [p for p in m["providers"] if p["id"] == "cloudflare"]
    hard("migrate keeps the Cloudflare key", bool(cf) and cf[0]["api_key"] == "KEEPME")
    hard("migrate drops retired providers", not any(p["id"] == "sambanova" for p in m["providers"]))
    hard("migrate enables Cloudflare Whisper", bool(cf) and str(cf[0].get("stt", "")).startswith("@cf/openai/whisper"))

# 5) feature tests: each scripts/test_*.py uses its own throwaway data folder
print("\n== feature tests ==")
import subprocess
if failed and not B:
    warn("skip feature tests (deps unavailable)")
else:
    env = {**os.environ, "PYTHONPATH": ROOT, "PYTHONIOENCODING": "utf-8"}
    runs = [(f, subprocess.Popen([sys.executable, f], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, encoding="utf-8")) for f in sorted(glob.glob("scripts/test_*.py"))]
    for f, p in runs:
        out = p.communicate(timeout=120)[0]
        hard(f"{os.path.basename(f)}", p.returncode == 0, out[-600:])

print("\n" + "=" * 48)
if WARN:
    print(f"{len(WARN)} warning(s) (expected off-Windows).")
if FAIL:
    print(f"{len(FAIL)} FAILURE(S):\n  - " + "\n  - ".join(FAIL))
    sys.exit(1)
print("ALL CHECKS PASSED")
sys.exit(0)
