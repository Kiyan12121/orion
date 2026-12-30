"""Quick settings you can change by just telling ORION (or from the box window): the phone-access PIN
and your stacked AI keys. These edit the live config and apply straight away."""
import re

from .tools import CTX, tool

_PROVS = "groq, openrouter, cerebras, gemini, github, mistral, sambanova, nvidia"


def _save():
    (CTX.get("save_config") or (lambda: None))()


@tool("Set the PIN your phone uses to connect to this ORION (4–8 digits). Handy to match another ORION's code "
      "so one PIN works for both. Use for 'set the pin to ...', 'change the connect code'.",
      {"code": ("string", "The new PIN, 4–8 digits", True)})
def set_pin(code):
    c = re.sub(r"\D", "", str(code or ""))
    if not (4 <= len(c) <= 8):
        return "The PIN needs to be 4 to 8 digits."
    cfg = CTX.get("config") or {}
    cfg.setdefault("remote", {})["pin"] = c
    _save()
    return f"Phone-access PIN set to {c}. Put the same PIN in your phone's ORION settings to connect."


@tool("Add one or more AI provider API keys — paste them straight in and ORION stacks + rotates them to multiply "
      "your free allowance. Use for 'add these groq keys ...', 'here are more keys'.",
      {"provider": ("string", f"Which provider: {_PROVS}", True),
       "keys": ("string", "One or more keys, separated by commas or spaces", True)})
def add_keys(provider, keys):
    pid = (provider or "").strip().lower()
    new = [k for k in re.split(r"[,\s]+", keys or "") if k]
    if not new:
        return "Give me at least one key to add."
    cfg = CTX.get("config") or {}
    provs = cfg.get("providers") or []
    p = next((x for x in provs if x.get("id") == pid), None)
    if not p:
        return f"Don't know provider '{pid}'. Options: {', '.join(x.get('id', '?') for x in provs) or _PROVS}."
    merged = [k for k in re.split(r"[,\s]+", str(p.get("api_key", "") or "")) if k]
    added = 0
    for k in new:
        if k not in merged:
            merged.append(k)
            added += 1
    p["api_key"] = ", ".join(merged)
    _save()
    brain = CTX.get("brain")
    if brain and hasattr(brain, "reload_providers"):
        try:
            brain.reload_providers()
        except Exception:
            pass
    return (f"Added {added} key(s) to {pid} — {len(merged)} now stacked and rotating. "
            + ("They're live." if brain else "Restart ORION to load them."))


@tool("Low-RAM mode: a much lighter ORION for small laptops (about half the memory: no animations, wake word or clip "
      "buffer). Use for 'turn on low RAM mode', 'use less memory', 'is low RAM mode on'.",
      {"state": ("string", "on, off or status", True)})
def low_ram_mode(state="status"):
    from .procs import low_ram
    s = str(state).lower().strip()
    if s in ("on", "off") and CTX.get("low_ram_set"):
        if (s == "on") == low_ram():
            return f"Low-RAM mode is already {s}, sir."
        CTX["low_ram_set"](s == "on")
        CTX.get("emit", lambda *a, **k: None)("low_ram", on=s == "on", open=True)
        return f"Low-RAM mode is {s}, sir. Restart me to finish the job; there's a button on screen."
    return f"Low-RAM mode is {'on' if low_ram() else 'off'}, sir."


@tool("List your AI providers and how many keys are stacked on each (so you can see what to top up).")
def keys_status():
    cfg = CTX.get("config") or {}
    out = []
    for p in (cfg.get("providers") or []):
        n = len([k for k in re.split(r"[,\s]+", str(p.get("api_key", "") or "")) if k])
        if p.get("keyless"):
            out.append(f"{p.get('id')}: keyless (free, no key)")
        else:
            out.append(f"{p.get('id')}: {n} key{'s' if n != 1 else ''} stacked" if n else f"{p.get('id')}: no key")
    return "AI brains:\n" + "\n".join(out) + "\n\nStack more free keys with: add keys <provider> <key1, key2>"
