"""7.24 edit assets — royalty-free music & SFX for the styled editor.

Everything here is about keeping a monetised YouTube channel SAFE. Most "meme" images and famous sound
effects are copyrighted, so ORION does NOT scrape them — a claim or strike isn't worth it. Instead:

- MUSIC: you fill a music folder from sources that are free AND cleared for monetised YouTube —
  YouTube Studio's own Audio Library (built for exactly this, no claims) or Pixabay. ORION then lays a
  track under your edits. It won't auto-download music, because licence terms vary track by track and a
  wrong one gets your video claimed.
- SFX: ORION can fetch from Freesound filtered to the CC0 licence (public domain — free for commercial
  use, no attribution). Needs a free Freesound API key. These are safe to monetise.
- Your own packs: drop anything you've got the rights to into the sfx / memes folders and ORION uses it.

Folders live under ~/ORION Assets/{music,sfx,memes} (change with assets_folder).
"""
import os
import random

from .tools import CTX, tool

KINDS = ("music", "sfx", "memes")
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".ogg", ".flac")
IMG_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp")


def _title():
    return CTX.get("config", {}).get("user_title", "sir")


def root_dir():
    cfg = CTX.get("config", {})
    return cfg.get("assets_dir") or os.path.join(os.path.expanduser("~"), "ORION Assets")


def kind_dir(kind, make=False):
    d = os.path.join(root_dir(), kind)
    if make:
        os.makedirs(d, exist_ok=True)
    return d


def list_assets(kind):
    d = kind_dir(kind)
    exts = IMG_EXT if kind == "memes" else AUDIO_EXT
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, f) for f in os.listdir(d) if os.path.splitext(f)[1].lower() in exts]


def pick(kind, hint=""):
    """Pick an asset: match the hint in the filename if possible, else random."""
    files = list_assets(kind)
    if not files:
        return None
    hint = (hint or "").lower()
    if hint:
        hits = [f for f in files if any(w in os.path.basename(f).lower() for w in hint.split())]
        if hits:
            return random.choice(hits)
    return random.choice(files)


@tool("Set where ORION keeps edit assets (music, sound effects, memes). Creates music/sfx/memes subfolders.",
      {"folder": ("string", "Full path to the assets folder", True)})
def assets_folder(folder):
    from .tools import _expand
    f = _expand(folder)
    try:
        for k in KINDS:
            os.makedirs(os.path.join(f, k), exist_ok=True)
    except Exception:
        return f"Couldn't create that folder, {_title()}: {folder}"
    CTX.get("config", {})["assets_dir"] = f
    save = CTX.get("save_config")
    save and save()
    return (f"Edit assets live in '{f}' now, {_title()}. Drop music in the 'music' subfolder "
            f"(from YouTube's Audio Library or Pixabay — both free + safe to monetise), SFX in 'sfx', "
            f"images in 'memes'. Name them by vibe (boom.mp3, bruh.mp3, airhorn.mp3) so I place them well.")


@tool("Show what edit assets ORION has (music, SFX, memes) and where YouTube-safe music comes from.")
def assets_status():
    counts = {k: len(list_assets(k)) for k in KINDS}
    lines = [f"{k}: {counts[k]} file(s)" for k in KINDS]
    tip = ("\nYouTube-safe music (free, no claims): YouTube Studio > Audio Library, or pixabay.com/music. "
           "Download a few tracks into the 'music' folder and I'll lay them under your edits.")
    return (f"Edit assets in '{root_dir()}', {_title()}:\n" + "\n".join(lines) + tip)


@tool("Fetch free sound effects (CC0 — safe to monetise) from Freesound into your sfx folder. "
      "Needs a free Freesound API key (freesound.org/apiv2/apply). Use for 'get a vine boom sfx', 'download sfx'.",
      {"query": ("string", "What sound, e.g. 'boom', 'airhorn', 'bruh', 'record scratch'", True),
       "count": ("integer", "How many to grab (default 3, max 6)", False)})
def sfx_find(query, count=3):
    import requests
    cfg = CTX.get("config", {})
    key = cfg.get("freesound_key")
    if not key:
        return (f"I need a free Freesound API key first, {_title()} — get one at freesound.org/apiv2/apply, "
                f"then tell me 'set freesound key <key>'. Then I'll only pull CC0 (truly free) sounds.")
    n = min(max(int(count or 3), 1), 6)
    out = kind_dir("sfx", make=True)
    try:
        r = requests.get("https://freesound.org/apiv2/search/text/",
                         params={"query": query, "filter": 'license:"Creative Commons 0"',
                                 "fields": "id,name,previews", "page_size": n, "token": key}, timeout=15)
        if r.status_code != 200:
            return f"Freesound said {r.status_code}, {_title()} — key might be wrong or rate-limited."
        results = r.json().get("results", [])[:n]
        got = []
        for it in results:
            prev = (it.get("previews") or {}).get("preview-hq-mp3") or (it.get("previews") or {}).get("preview-lq-mp3")
            if not prev:
                continue
            safe = "".join(c for c in (it.get("name") or f"sfx{it.get('id')}") if c.isalnum() or c in " -_")[:40].strip()
            dest = os.path.join(out, f"{query.split()[0].lower()}_{it.get('id')}_{safe}.mp3")
            d = requests.get(prev, params={"token": key}, timeout=20)
            if d.status_code == 200:
                with open(dest, "wb") as f:
                    f.write(d.content)
                got.append(os.path.basename(dest))
        if not got:
            return f"No CC0 sounds found for '{query}', {_title()} — try a simpler word."
        return f"Got {len(got)} free SFX for '{query}' into your sfx folder, {_title()}: " + ", ".join(got)
    except Exception as e:
        return f"Couldn't reach Freesound, {_title()}: {str(e)[:120]}"


@tool("Save your Freesound API key (for downloading free SFX).",
      {"key": ("string", "Your Freesound API key", True)})
def freesound_key(key):
    k = (key or "").strip()
    if len(k) < 10:
        return "That doesn't look like a valid key."
    CTX.get("config", {})["freesound_key"] = k
    save = CTX.get("save_config")
    save and save()
    return f"Saved your Freesound key, {_title()}. Try 'get a boom sfx' now."
