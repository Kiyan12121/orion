"""Settings: loaded from config.json, missing keys filled from defaults."""
import copy
import json
import os

from .paths import CONFIG_PATH

VERSION = "8.30.0"

# Any OpenAI-compatible service can be added here. Each has its OWN free allowance,
# so ORION spreads work across all providers that have a key.
# "fast" models handle quick commands; "smart" models handle real thinking.
# Model names change over time — if one is retired ORION just skips to the next.
DEFAULT_PROVIDERS = [
    {"id": "groq", "label": "Groq", "base_url": "https://api.groq.com/openai/v1", "api_key": "",
     # every model has its OWN free allowance, so more models = more free usage per day
     "fast": ["openai/gpt-oss-20b", "meta-llama/llama-4-scout-17b-16e-instruct", "qwen/qwen3-32b"],
     "smart": ["openai/gpt-oss-120b", "moonshotai/kimi-k2-instruct-0905", "qwen/qwen3-32b", "llama-3.3-70b-versatile"],
     "stt": "whisper-large-v3-turbo", "key_url": "https://console.groq.com/keys",
     "vision": ["meta-llama/llama-4-scout-17b-16e-instruct", "meta-llama/llama-4-maverick-17b-128e-instruct"]},
    {"id": "cerebras", "label": "Cerebras", "base_url": "https://api.cerebras.ai/v1", "api_key": "",
     "fast": ["llama3.1-8b"], "smart": ["gpt-oss-120b"],
     "key_url": "https://cloud.cerebras.ai"},
    {"id": "openrouter", "label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "api_key": "",
     "fast": ["openai/gpt-oss-20b:free", "openrouter/free"], "smart": ["openai/gpt-oss-120b:free", "openrouter/free"],
     # openrouter/free = OpenRouter's router: auto-picks a free model that can handle images
     "vision": ["openrouter/free", "google/gemma-3-27b-it:free", "meta-llama/llama-4-scout:free"],
     "key_url": "https://openrouter.ai/keys"},
    {"id": "gemini", "label": "Gemini", "api_key": "",
     "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
     "fast": ["gemini-2.5-flash-lite"], "smart": ["gemini-2.5-flash"],
     "vision": ["gemini-2.5-flash", "gemini-2.5-flash-lite"],
     "key_url": "https://aistudio.google.com/apikey"},
    # Keyless, free, no signup — EU-hosted (OVHcloud). ORION falls back to this when your keyed
    # providers are out of free usage for the day, so it never goes fully offline. ~2 requests/min, so it's
    # a backup, not the main brain. Needs nothing from you.
    {"id": "ovh", "label": "OVHcloud (free, no key)", "keyless": True,
     "base_url": "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1",
     "fast": ["gpt-oss-20b", "Qwen3.5-9B", "Meta-Llama-3_3-70B-Instruct"],
     "smart": ["gpt-oss-120b", "Meta-Llama-3_3-70B-Instruct", "Qwen3.8-27B"],
     "vision": ["Qwen3.8-27B", "Mistral-Small-3.2-24B-Instruct", "Qwen2.5-VL-72B-Instruct"]},

    # ---- v8 free-brain vault: more providers = more free allowance per day ----
    # Each is its own free account with its own daily limit. ORION spreads work across every one
    # that has a key, and auto-rolls to the next when one is used up — so it basically never runs dry.

    # GitHub Models — FREE with a GitHub token (you already have GitHub!). Make a token at the key_url
    # with the "Models" permission, paste it in Settings. Low daily limit but great models.
    {"id": "github", "label": "GitHub Models (free token)", "api_key": "",
     "base_url": "https://models.github.ai/inference",
     "fast": ["openai/gpt-4.1-mini", "openai/gpt-4o-mini", "mistral-ai/Ministral-3B"],
     "smart": ["openai/gpt-4.1", "meta/Llama-3.3-70B-Instruct", "mistral-ai/Mistral-Large-2411"],
     "vision": ["openai/gpt-4.1-mini", "openai/gpt-4o"],
     "key_url": "https://github.com/settings/personal-access-tokens"},

    # Mistral (La Plateforme) — free "Experiment" tier. Fast, European, genuinely free models.
    {"id": "mistral", "label": "Mistral (free tier)", "api_key": "",
     "base_url": "https://api.mistral.ai/v1",
     "fast": ["mistral-small-latest", "open-mistral-nemo"],
     "smart": ["mistral-large-latest", "mistral-small-latest"],
     "vision": ["pixtral-12b-2409", "mistral-small-latest"],
     "key_url": "https://console.mistral.ai/api-keys"},

    # SambaNova — free tier, VERY fast Llama models (good as a quick-answer brain).
    # Cloudflare Workers AI — 10,000 free "neurons"/day (resets daily), no card, reliable.
    # Needs your Account ID in the URL, so paste the token in the KEY box and the Account ID in the ACCOUNT box.
    {"id": "cloudflare", "label": "Cloudflare Workers AI (free daily)", "api_key": "", "account": "",
     "base_url": "https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1",
     "fast": ["@cf/meta/llama-3.1-8b-instruct-fp8-fast", "@cf/openai/gpt-oss-20b"],
     "smart": ["@cf/openai/gpt-oss-120b", "@cf/openai/gpt-oss-20b"],
     "vision": ["@cf/meta/llama-3.2-11b-vision-instruct"],
     "stt": "@cf/openai/whisper-large-v3-turbo",
     "key_url": "https://dash.cloudflare.com/profile/api-tokens"},

    # Cohere — free trial key, ~1,000 calls/month, no card, OpenAI-compatible (good Command models).
    {"id": "cohere", "label": "Cohere (free trial)", "api_key": "",
     "base_url": "https://api.cohere.ai/compatibility/v1",
     "fast": ["command-r-08-2024", "command-r"],
     "smart": ["command-a-03-2025", "command-r-plus-08-2024"],
     "vision": ["command-a-vision-07-2025"],
     "key_url": "https://dashboard.cohere.com/api-keys"},
]

# Providers whose free tier has been retired or is one-time only — removed from existing configs on load.
RETIRED_PROVIDERS = {"sambanova", "nvidia"}

DEFAULTS = {
    "assistant_name": "ORION",
    "owner_name": "Kiyan",          # used when ORION speaks to your friends
    "user_title": "sir",
    "brief": {"enabled": True, "time": "07:00", "auto_plan": True, "auto_book": True},  # v8.2/8.17: daily brief + auto day-plan
    "hud": {"enabled": False, "monitor": "auto", "auto_open": False, "main_monitor": 1},  # v8.8/8.9: ambient second-screen HUD
    "checkin": {"enabled": True, "from_hour": 10, "to_hour": 22, "every_hours": 3},  # v8.14: "what are you up to?" nudges
    "clipfactory": {"enabled": False, "in_dir": "", "brief": "", "mode": "brief", "count": 3},  # v8.18: AFK clip factory
    "backup": {"enabled": True, "keep": 20, "daily": True},  # v8.20: automatic local data backups
    "jots": {"auto_file": True},             # v8.28: file clear jots straight away (off = everything waits in the inbox)
    "activity": {"enabled": True, "days": 14},   # v8.30: saved notification history behind the bell
    "watchdog": {"auto_restart": True},  # v8.22: relaunch after a crash (crash-loop protected)
    "brain": "auto",            # auto = cloud pool -> local | cloud | local
    "theme": "standby",         # standby | serious | stealth | executive | hacker
    "providers": DEFAULT_PROVIDERS,
    "local": {"label": "Ollama", "base_url": "http://localhost:11434/v1",
              "model": "auto", "vision_model": "", "timeout": 180},
    "voice": {
        "speak_replies": True,
        "engine": "neural",                 # neural (natural, needs internet) | offline
        "neural_voice": "en-GB-SoniaNeural",
        "neural_rate": "+6%",
        "offline_rate": 180,
    },
    "safe_mode": False,          # True = ask before risky actions. Blocklist + backups always on.
    "fullscreen": True,
    "visuals": "auto",           # auto (lite on <=6GB RAM) | full | lite
    "skip_boot": False,
    "max_steps": 12,
    "autopilot_steps": 40,
    "daily_briefing": True,
    "briefing_time": "07:30",
    "hotkey": "ctrl+alt+space",     # global push-to-talk, works inside games
    "lock": {                        # PIN lock when the screensaver arms — keeps people out of your PC
        "enabled": True,
        "pin": "1295",
    },
    "root": {
        "enabled": True,             # master switch — off = ORION never touches Root or controls your PC for it
        "watch": True,               # notice new Root DMs in the background (only when Root is open)
        "gaming_autoreply": True,    # answer DMs while you're in a game
        "gaming_reply": "instant",   # instant = flick to Root and send (≈1s) | queue = send after the game
        "poll_seconds": 25,
    },
    "notify": {"ntfy_topic": ""},   # phone push notifications (set up in Devices)
    "remote": {"enabled": False, "port": 7777, "pin": ""},
    "sync": {"github_token": "", "gist_id": ""},
    "update": {"repo": "Kiyan12121/orion", "check": True},
    "wake": {"enabled": False, "model": "hey_jarvis", "sensitivity": 0.5},
    "voice_id": {"enabled": False, "threshold": 0.72},
    "gaming": {
        "auto": True,
        "games": ["RobloxPlayerBeta.exe", "RobloxPlayer.exe", "Minecraft.Windows.exe", "javaw.exe",
                  "FortniteClient-Win64-Shipping.exe", "VALORANT-Win64-Shipping.exe", "cs2.exe",
                  "RocketLeague.exe", "FiveM.exe", "GTA5.exe"],
        "close_apps": [],            # e.g. ["OneDrive.exe"] — closed when a game starts
        "high_performance": True,
    },
    "retry_when_out": True,       # every brain out of allowance -> queue the request and retry later
    "tesseract_path": r"C:\Program Files\Tesseract-OCR\tesseract.exe",
}

NEURAL_VOICES = [
    ("en-GB-SoniaNeural", "Sonia — British, polished"),
    ("en-GB-LibbyNeural", "Libby — British, warm"),
    ("en-GB-MaisieNeural", "Maisie — British, young"),
    ("en-GB-RyanNeural", "Ryan — British male, authoritative (CEO)"),
    ("en-GB-ThomasNeural", "Thomas — British male, calm"),
    ("en-US-GuyNeural", "Guy — American male, confident"),
    ("en-US-AvaNeural", "Ava — American, natural"),
    ("en-US-JennyNeural", "Jenny — American, friendly"),
    ("en-AU-NatashaNeural", "Natasha — Australian"),
    ("en-IE-EmilyNeural", "Emily — Irish"),
]


def _merge(base, extra):
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def _migrate(data):
    """Bring a v1.0 config.json forward."""
    prov = data.get("providers")
    if isinstance(prov, dict):                       # v1.0 had {"cloud": {...}, "local": {...}}
        key = prov.get("cloud", {}).get("api_key", "")
        lm = (prov.get("local", {}).get("models") or ["qwen2.5:3b"])[0]
        new = copy.deepcopy(DEFAULT_PROVIDERS)
        new[0]["api_key"] = key
        data["providers"] = new
        data.setdefault("local", {})["model"] = lm
    if "mode" in data and "brain" not in data:
        data["brain"] = data.pop("mode")
    data.pop("mode", None)
    # make sure every default provider exists (new ones added in updates) and has new fields
    if isinstance(data.get("providers"), list):
        data["providers"] = [p for p in data["providers"] if p.get("id") not in RETIRED_PROVIDERS]  # drop dead free tiers
        defaults = {p["id"]: p for p in DEFAULT_PROVIDERS}
        have = {p.get("id") for p in data["providers"]}
        for p in data["providers"]:
            for k, v in defaults.get(p.get("id"), {}).items():
                p.setdefault(k, copy.deepcopy(v))
            if p.get("id") == "groq":            # 2.0.2: retired models out, extra free models in
                for k in ("fast", "smart"):
                    lst = [m for m in p.get(k, []) if m != "llama-3.1-8b-instant"]
                    for m in defaults["groq"][k]:
                        if m not in lst:
                            lst.append(m)
                    p[k] = lst
            if p.get("id") == "cloudflare" and not data.get("_cf_tuned"):  # 8.16: best-value verified models, drop pricey 70B
                p["fast"] = ["@cf/meta/llama-3.1-8b-instruct-fp8-fast", "@cf/openai/gpt-oss-20b"]
                p["smart"] = ["@cf/openai/gpt-oss-120b", "@cf/openai/gpt-oss-20b"]
                p["vision"] = ["@cf/meta/llama-3.2-11b-vision-instruct"]
            if p.get("id") == "cloudflare":      # 8.19: enable free Cloudflare Whisper for transcription
                p.setdefault("stt", "@cf/openai/whisper-large-v3-turbo")
            if p.get("id") == "openrouter":      # 2.0.1: use OpenRouter's free auto-router (handles images)
                for k in ("vision", "fast", "smart"):
                    lst = p.setdefault(k, [])
                    if "openrouter/free" not in lst:
                        if k == "vision":
                            lst.insert(0, "openrouter/free")
                        else:
                            lst.append("openrouter/free")
        for p in DEFAULT_PROVIDERS:
            if p["id"] not in have:
                data["providers"].append(copy.deepcopy(p))
    loc = data.get("local", {})
    if loc.get("model") in ("qwen2.5:3b", "", None) and not data.get("_v3"):
        loc["model"] = "auto"                 # 3.0: pick the best installed model automatically
    data["_v3"] = True
    data["_cf_tuned"] = True                   # 8.16: Cloudflare model retune applied once
    v = data.get("voice", {})
    for old in ("rate", "prefer_voice", "stt_model"):
        v.pop(old, None)
    return data


def load():
    data = {}
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
    cfg = _merge(DEFAULTS, _migrate(data))
    save(cfg)
    return cfg


def save(cfg):
    from .safeio import write_json
    write_json(CONFIG_PATH, cfg, indent=2)
