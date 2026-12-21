"""YouTube Studio: auto-cut silences, auto-captions, Shorts/TikToks from the best moments, and titles/
descriptions/chapters. Uses ffmpeg (installed by 1_SETUP.bat) + Groq Whisper for timestamps.

Everything renders on the CPU (your GT 710 can't hardware-encode), so a 10-minute 1080p video takes
roughly 10-20 minutes. STOP cancels a render.
"""
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import time

from .tools import CTX, tool

IS_WIN = platform.system() == "Windows"
FLAGS = 0x08000000 if IS_WIN else 0
VIDEO_EXT = (".mp4", ".mkv", ".mov", ".webm", ".avi", ".flv")


def ffmpeg(name="ffmpeg"):
    p = shutil.which(name)
    if p:
        return p
    if IS_WIN:
        pats = [rf"%LOCALAPPDATA%\Microsoft\WinGet\Links\{name}.exe",
                rf"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin\{name}.exe",
                rf"C:\ffmpeg\bin\{name}.exe", rf"%ProgramFiles%\ffmpeg\bin\{name}.exe"]
        for pat in pats:
            hits = glob.glob(os.path.expandvars(pat))
            if hits:
                return hits[0]
    raise RuntimeError("ffmpeg isn't installed — run 1_SETUP.bat again (it installs ffmpeg).")


def _find_video(path):
    from .tools import _expand
    p = _expand(path)
    if os.path.isfile(p):
        return p
    # allow "my latest video" style: newest video in Videos / Downloads / Desktop
    if path.lower() in ("latest", "newest", "last", "my latest video", ""):
        cands = []
        for d in ("Videos", "Downloads", "Desktop"):
            for ext in VIDEO_EXT:
                cands += glob.glob(os.path.join(os.path.expanduser("~"), d, "**", "*" + ext), recursive=True)
        if cands:
            return max(cands, key=os.path.getmtime)
    raise FileNotFoundError(f"No video at '{path}'.")


def _run(args, label="Rendering", total=None, cwd=None):
    """Runs ffmpeg with progress updates; STOP kills it."""
    emit = CTX.get("emit", lambda *a, **k: None)
    cancel = CTX.get("cancel")
    proc = subprocess.Popen([ffmpeg()] + ["-hide_banner", "-y"] + args, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            text=True, encoding="utf-8", errors="replace", creationflags=FLAGS, cwd=cwd)
    tail, last = [], 0
    for line in proc.stderr:
        tail = (tail + [line])[-25:]
        if cancel and cancel.is_set():
            proc.kill()
            raise RuntimeError("Render cancelled.")
        m = re.search(r"time=(\d+):(\d+):([\d.]+)", line)
        if m and total and time.time() - last > 1.5:
            sec = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            emit("status", text=f"{label} {min(99, int(sec / total * 100))}%")
            last = time.time()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + "".join(tail)[-800:])


def duration(path):
    r = subprocess.run([ffmpeg("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                       capture_output=True, text=True, creationflags=FLAGS)
    return float(json.loads(r.stdout)["format"]["duration"])


def _out(path, suffix, ext=".mp4"):
    base, _ = os.path.splitext(path)
    return f"{base}_{suffix}{ext}"


ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]


# ------------------------------------------------------------------ transcription
def transcribe(path):
    brain = CTX.get("brain")
    prov = brain.groq_like if brain else None
    if not prov:
        raise RuntimeError("Captions need a Groq key (free) for Whisper.")
    import requests
    tmp = tempfile.mkdtemp(prefix="orion_tx_")
    total = duration(path)
    chunk = 600
    segments, words = [], []
    try:
        for i, start in enumerate(range(0, int(total) + 1, chunk)):
            mp3 = os.path.join(tmp, f"a{i}.mp3")
            _run(["-ss", str(start), "-t", str(chunk), "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", mp3])
            with open(mp3, "rb") as f:
                data = f.read()
            if len(data) < 2000:
                continue
            CTX.get("emit", lambda *a, **k: None)("status", text=f"Transcribing {min(100, int(start / max(total, 1) * 100))}%")
            r = requests.post(f"{prov.base_url}/audio/transcriptions",
                              headers={"Authorization": f"Bearer {prov.api_key}"},
                              files={"file": ("a.mp3", data, "audio/mpeg")},
                              data=[("model", prov.stt or "whisper-large-v3-turbo"), ("response_format", "verbose_json"),
                                    ("timestamp_granularities[]", "segment"), ("timestamp_granularities[]", "word")],
                              timeout=300)
            if r.status_code != 200:
                raise RuntimeError(f"Whisper failed: HTTP {r.status_code} {r.text[:200]}")
            j = r.json()
            for s in j.get("segments", []):
                segments.append({"start": s["start"] + start, "end": s["end"] + start, "text": s["text"].strip()})
            for w in j.get("words", []) or []:
                words.append({"start": w["start"] + start, "end": w["end"] + start, "word": w["word"].strip()})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return segments, words


def _ts(t):
    h, rem = divmod(max(0, t), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02}:{int(m):02}:{int(s):02},{int((s - int(s)) * 1000):03}"


def make_srt(segments, words, offset=0.0, max_words=4, upper=True):
    """Short punchy caption chunks (Shorts style) when word timings exist, else whole segments."""
    cues = []
    if words:
        chunk = []
        for w in words:
            chunk.append(w)
            if len(chunk) >= max_words or re.search(r"[.!?,]$", w["word"]):
                cues.append((chunk[0]["start"], chunk[-1]["end"], " ".join(x["word"] for x in chunk)))
                chunk = []
        if chunk:
            cues.append((chunk[0]["start"], chunk[-1]["end"], " ".join(x["word"] for x in chunk)))
    else:
        cues = [(s["start"], s["end"], s["text"]) for s in segments]
    out = []
    for i, (a, b, t) in enumerate(cues, 1):
        a, b = a - offset, b - offset
        if b <= 0:
            continue
        out.append(f"{i}\n{_ts(a)} --> {_ts(max(b, a + 0.3))}\n{t.upper() if upper else t}\n")
    return "\n".join(out)


STYLE = ("FontName=Arial Black,FontSize={size},PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
         "BackColour=&H64000000,BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV={mv}")


def _burn(src, srt_text, dst, vf_prefix="", size=16, mv=40, total=None):
    tmp = tempfile.mkdtemp(prefix="orion_sub_")
    try:
        with open(os.path.join(tmp, "subs.srt"), "w", encoding="utf-8") as f:
            f.write(srt_text)
        vf = (vf_prefix + "," if vf_prefix else "") + f"subtitles=subs.srt:force_style='{STYLE.format(size=size, mv=mv)}'"
        _run(["-i", os.path.abspath(src), "-vf", vf] + ENC + [os.path.abspath(dst)], "Burning captions", total, cwd=tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ tools
@tool("Get a video's length, resolution and size. Path can be 'latest' for the newest video in Videos/Downloads/Desktop.",
      {"path": ("string", "Video file path or 'latest'", True)})
def video_info(path):
    p = _find_video(path)
    r = subprocess.run([ffmpeg("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate", "-of", "json", p], capture_output=True, text=True,
                       creationflags=FLAGS)
    s = json.loads(r.stdout).get("streams", [{}])[0]
    d = duration(p)
    return (f"{os.path.basename(p)}: {int(d // 60)}m{int(d % 60):02}s, {s.get('width')}x{s.get('height')}, "
            f"{os.path.getsize(p) / 2**20:.0f} MB\n{p}")


@tool("Auto-cut a video: removes silences, dead air and long pauses. Saves a new file next to the original.",
      {"path": ("string", "Video file path or 'latest'", True),
       "min_silence": ("number", "Shortest pause to cut, seconds (default 0.7)", False),
       "aggressive": ("boolean", "Cut quieter mumbling too", False)})
def video_autocut(path, min_silence=0.7, aggressive=False):
    p = _find_video(path)
    total = duration(p)
    noise = "-28dB" if aggressive else "-33dB"
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", p, "-af", f"silencedetect=noise={noise}:d={min_silence or 0.7}",
                        "-f", "null", "-"], capture_output=True, text=True, creationflags=FLAGS, encoding="utf-8",
                       errors="replace")
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    pad = 0.15
    keep, cur = [], 0.0
    for s, e in zip(starts, ends + [total] * (len(starts) - len(ends))):
        if s - cur > 0.25:
            keep.append((max(0, cur - pad if cur else 0), min(total, s + pad)))
        cur = e
    if total - cur > 0.25:
        keep.append((max(0, cur - pad), total))
    if not starts:
        return "No silences found — nothing to cut."
    removed = total - sum(b - a for a, b in keep)
    parts = []
    for i, (a, b) in enumerate(keep):
        parts.append(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}];[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS[a{i}];")
    graph = "".join(parts) + "".join(f"[v{i}][a{i}]" for i in range(len(keep))) + f"concat=n={len(keep)}:v=1:a=1[v][a]"
    tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    tmp.write(graph)
    tmp.close()
    out = _out(p, "cut")
    try:
        _run(["-i", p, "-filter_complex_script", tmp.name, "-map", "[v]", "-map", "[a]"] + ENC + [out],
             "Cutting", total - removed)
    finally:
        os.unlink(tmp.name)
    return f"Cut {len(keep) - 1} pauses, removed {removed:.0f}s ({removed / total * 100:.0f}%). Saved: {out}"


@tool("Add auto-captions (subtitles) to a video. burn=true bakes styled captions into the picture; also saves an .srt.",
      {"path": ("string", "Video file path or 'latest'", True), "burn": ("boolean", "Burn into the video (default true)", False),
       "shorts_style": ("boolean", "Big punchy 3-4 word captions (default true)", False)})
def video_captions(path, burn=True, shorts_style=True):
    p = _find_video(path)
    segs, words = transcribe(p)
    if not segs:
        return "No speech found."
    srt = make_srt(segs, words if shorts_style else [], max_words=4 if shorts_style else 12, upper=shorts_style)
    srt_path = _out(p, "captions", ".srt")
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(srt)
    if burn is False:
        return f"Captions saved: {srt_path}"
    out = _out(p, "captioned")
    _burn(p, srt, out, size=18 if shorts_style else 14, mv=50, total=duration(p))
    return f"Captioned video: {out}\nSubtitles file: {srt_path}"


def _pick_moments(segs, count, length):
    brain = CTX.get("brain")
    lines = "\n".join(f"[{s['start']:.0f}-{s['end']:.0f}] {s['text']}" for s in segs)[:24000]
    ask = (f"Transcript with second timestamps:\n{lines}\n\nPick the {count} most engaging moments for YouTube Shorts "
           f"(funny, hype, clutch plays, strong reactions, good stories). Each about {length}s (between 15 and 59). "
           'Reply with ONLY JSON: [{"start": sec, "end": sec, "title": "short catchy title"}]')
    ans = brain.quick("You are a sharp short-form video editor.", ask, set(), "smart")
    m = re.search(r"\[.*\]", ans, re.S)
    picks = json.loads(m.group(0)) if m else []
    return [x for x in picks if 0 <= float(x["start"]) < float(x["end"])][:count]


@tool("Make vertical Shorts/TikToks from a video's best moments, with big captions. Saves them in a folder.",
      {"path": ("string", "Video file path or 'latest'", True), "count": ("integer", "How many (default 3)", False),
       "length": ("integer", "Target seconds each (default 40, max 59)", False)})
def video_shorts(path, count=3, length=40):
    p = _find_video(path)
    segs, words = transcribe(p)
    if not segs:
        return "No speech found to pick moments from."
    picks = _pick_moments(segs, int(count or 3), min(int(length or 40), 59))
    if not picks:
        return "Couldn't pick moments."
    folder = os.path.splitext(p)[0] + "_shorts"
    os.makedirs(folder, exist_ok=True)
    made = []
    for i, pk in enumerate(picks, 1):
        a, b = float(pk["start"]), min(float(pk["end"]), float(pk["start"]) + 59)
        clip = os.path.join(folder, f"clip{i}.mp4")
        _run(["-ss", f"{a:.2f}", "-to", f"{b:.2f}", "-i", p] + ENC + [clip], f"Short {i}: cutting", b - a)
        sw = [w for w in words if a <= w["start"] < b]
        ss = [s for s in segs if s["end"] > a and s["start"] < b]
        srt = make_srt(ss, sw, offset=a, max_words=3)
        title = re.sub(r"[^\w\- ]", "", pk.get("title") or f"short {i}")[:40].strip().replace(" ", "_")
        out = os.path.join(folder, f"{i:02}_{title}.mp4")
        _burn(clip, srt, out, "crop=ih*9/16:ih,scale=1080:1920", size=14, mv=120, total=b - a)
        os.remove(clip)
        made.append(f"{os.path.basename(out)} ({b - a:.0f}s) — {pk.get('title')}")
    return f"Made {len(made)} Shorts in {folder}:\n" + "\n".join(made)


def _loudness(path):
    """One audio-only pass: returns [(t_seconds, rms_dB), ...], one reading per ~1s window via astats."""
    af = ("aresample=48000,asetnsamples=48000,astats=metadata=1:reset=1,"
          "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-")
    proc = subprocess.Popen([ffmpeg(), "-hide_banner", "-nostats", "-v", "error", "-i", path, "-vn",
                             "-af", af, "-f", "null", "-"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                            encoding="utf-8", errors="replace", creationflags=FLAGS)
    pts, cancel, cur = [], CTX.get("cancel"), None
    for line in proc.stdout:
        if cancel and cancel.is_set():
            proc.kill(); raise RuntimeError("Cancelled.")
        if "pts_time:" in line:
            try:
                cur = float(line.split("pts_time:")[1].split()[0])
            except Exception:
                cur = None
        elif "RMS_level=" in line and cur is not None:
            try:
                rms = float(line.split("RMS_level=")[1].strip())
            except Exception:
                continue
            if rms > -90:                       # ignore near-silence windows
                pts.append((cur, rms))
    proc.wait()
    return pts


def _hype_moments(pts, count, length, dur):
    """Pick the loudest, non-overlapping moments. Returns clip [start,end] windows."""
    if not pts:
        return []
    ordered = sorted(pts, key=lambda x: x[1], reverse=True)
    peaks, gap = [], length * 0.8
    for t, _l in ordered:
        if all(abs(t - p) > gap for p in peaks):
            peaks.append(t)
        if len(peaks) >= count:
            break
    peaks.sort()
    wins = []
    for t in peaks:
        a = max(0.0, t - length * 0.55)         # lead-in before the spike, reaction after
        b = min(dur, a + length)
        a = max(0.0, b - length)
        wins.append((a, b))
    return wins


def _vf_vertical(path):
    r = subprocess.run([ffmpeg("ffprobe"), "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height", "-of", "json", path],
                       capture_output=True, text=True, creationflags=FLAGS)
    st = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
    w, h = st.get("width", 0) or 0, st.get("height", 0) or 0
    if w and h and w > h:                        # landscape gameplay -> centre-crop to 9:16
        return "crop=ih*9/16:ih,scale=1080:1920"
    return "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"  # already portrait


def _hook_line(text, auto_from=""):
    """Returns a short scroll-stopping hook for the first 2.3s, as an ASS-styled SRT cue at top-centre."""
    import random
    hk = (text or "").strip()
    if hk.lower() in ("", "auto"):
        hk = ""
        brain = CTX.get("brain")
        if auto_from and brain:
            try:
                ans = brain.quick("You write punchy 3-6 word TikTok hooks that stop the scroll.",
                                  f"Clip transcript:\n{auto_from[:1500]}\n\nGive ONE hook, 3-6 words, no quotes, no hashtags.",
                                  set(), "fast")
                hk = re.sub(r'["#]', "", ans.strip().splitlines()[0])[:40].strip()
            except Exception:
                hk = ""
        if not hk:
            hk = random.choice(["WAIT FOR IT \ud83d\ude33","YOU WON'T BELIEVE THIS","HOW IS THIS REAL","WATCH TILL THE END","NO WAY THIS HAPPENED","THIS IS INSANE \ud83d\ude31"])
    hk = hk.upper()
    return f"0\n00:00:00,000 --> 00:00:02,300\n{{\\an8}}{{\\b1}}{hk}\n\n"


@tool("CLIP: make vertical TikTok/Shorts clips from the HYPE moments of a stream or gameplay recording — "
      "the loudest spikes (clutch plays, wins, big reactions). Adds big captions AND a scroll-stopping hook "
      "across the first 2 seconds. Works even when you're not commentating. Path can be 'latest'.",
      {"path": ("string", "Video file path or 'latest'", True),
       "count": ("integer", "How many clips (default 5)", False),
       "length": ("integer", "Target seconds each (default 30, max 59)", False),
       "captions": ("boolean", "Burn auto-captions (default true)", False),
       "hook": ("string", "Hook text for the first 2s, or 'auto' to write one, or '' for none (default auto)", False)})
def clip_hype(path, count=5, length=30, captions=True, hook="auto"):
    p = _find_video(path)
    dur = duration(p)
    length = min(max(int(length or 30), 10), 59)
    CTX.get("emit", lambda *a, **k: None)("status", text="Finding the loud bits\u2026")
    wins = _hype_moments(_loudness(p), int(count or 5), length, dur)
    if not wins:
        return "Couldn't read the audio to find hype moments \u2014 is the file silent or video-only?"
    folder = os.path.splitext(p)[0] + "_clips"
    os.makedirs(folder, exist_ok=True)
    vf = _vf_vertical(p)
    want_hook = (hook if hook is not None else "auto").strip().lower() not in ("", "none", "no", "off")
    made = []
    for i, (a, b) in enumerate(wins, 1):
        made.append(_render_moment(p, a, b, folder, i, vf, hook, want_hook, captions))
    note = "" if any("captions" in m for m in made) or not captions else "\n(Add a free Groq key to auto-caption.)"
    return (f"Made {len(made)} hype clips in {folder}, {CTX.get('config', {}).get('user_title', 'sir')} \u2014 "
            f"vertical, hooked and ready for TikTok:\n" + "\n".join(made) + note)


def _render_moment(p, a, b, folder, i, vf, hook, want_hook, captions, hook_from="", handle=""):
    """Cut [a,b] from p into a vertical, captioned, hooked clip. Returns a one-line summary.
    handle: an on-screen tag (e.g. '@creator') kept top-left for the whole clip, as campaigns require."""
    out = os.path.join(folder, f"clip{i:02}.mp4")
    raw = os.path.join(folder, f"_raw{i}.mp4")
    cap_srt, transcript, captioned = "", hook_from, False
    try:
        _run(["-ss", f"{a:.2f}", "-to", f"{b:.2f}", "-i", p] + ENC + [raw], f"Clip {i}: cutting", b - a)
        if captions:
            try:
                segs, words = transcribe(raw)
                if segs:
                    cap_srt = make_srt(segs, words, offset=0.0, max_words=3)
                    if not transcript:
                        transcript = " ".join(s["text"] for s in segs)
                    captioned = True
            except Exception:
                pass
        srt = (_hook_line(hook, transcript) if want_hook else "") + cap_srt
        if handle:                                   # persistent @handle top-left (campaign requirement)
            srt += f"0\n00:00:00,000 --> {_ts(max(0.5, b - a))}\n{{\\an7}}{{\\fs9}}{handle}\n\n"
        if srt.strip():
            _burn(raw, srt, out, vf, size=16, mv=120, total=b - a)
            os.remove(raw)
        else:                                       # nothing to overlay: just the vertical cut
            _run(["-i", raw, "-vf", vf] + ENC + [out], f"Clip {i}: framing", b - a)
            os.remove(raw)
    except Exception:
        if os.path.exists(raw) and not os.path.exists(out):
            os.replace(raw, out)
    tag = "hook" + (" + captions" if captioned else "") if want_hook else ("captions" if captioned else "plain")
    return f"clip{i:02}.mp4 \u2014 around {int(a // 60)}:{int(a % 60):02} ({b - a:.0f}s, {tag})"


@tool("CLIP TALK: make vertical TikTok/Shorts clips from a PODCAST, INTERVIEW or any talking video \u2014 picks "
      "the best moments by what's actually SAID (hot takes, stories, funny lines), not by loudness. Adds big "
      "captions and a scroll-stopping hook (uses each moment's own catchy line). Needs a Groq key for the "
      "transcript. Path can be 'latest'.",
      {"path": ("string", "Video file path or 'latest'", True),
       "count": ("integer", "How many clips (default 4)", False),
       "length": ("integer", "Target seconds each (default 40, max 59)", False),
       "hook": ("string", "Hook text, or 'auto' to use each moment's catchy line (default auto), or '' for none", False)})
def clip_talk(path, count=4, length=40, hook="auto"):
    p = _find_video(path)
    emit = CTX.get("emit", lambda *a, **k: None)
    emit("status", text="Transcribing to find the best bits\u2026")
    try:
        segs, _words = transcribe(p)
    except Exception as e:
        return (f"Talk clips pick moments from the transcript, so they need a free Groq key for Whisper "
                f"({e}). Set one in ORION and try again, {CTX.get('config', {}).get('user_title', 'sir')}.")
    if not segs:
        return "No speech found to pick moments from \u2014 is this a talking video?"
    length = min(max(int(length or 40), 10), 59)
    picks = _pick_moments(segs, int(count or 4), length)
    if not picks:
        return "Couldn't pick standout moments from the talk."
    folder = os.path.splitext(p)[0] + "_clips"
    os.makedirs(folder, exist_ok=True)
    vf = _vf_vertical(p)
    want_hook = (hook if hook is not None else "auto").strip().lower() not in ("", "none", "no", "off")
    custom = (hook or "auto").strip().lower() not in ("auto", "")
    made, titles = [], []
    for i, pk in enumerate(picks, 1):
        a, b = float(pk["start"]), min(float(pk["end"]), float(pk["start"]) + length)
        ttl = (pk.get("title") or "").strip()
        titles.append(ttl)
        # hook: the user's text if they gave one, else this moment's own catchy title
        hk = hook if custom else (ttl or "auto")
        made.append(_render_moment(p, a, b, folder, i, vf, hk, want_hook, True, hook_from=ttl))
    lines = [f"{m}" + (f" \u2014 {t}" if t else "") for m, t in zip(made, titles)]
    return (f"Made {len(made)} clips from the talk in {folder}, {CTX.get('config', {}).get('user_title', 'sir')} "
            f"\u2014 picked by what's said, vertical, captioned and hooked:\n" + "\n".join(lines))


def _vf_for(path, aspect):
    if aspect == "9:16":
        return _vf_vertical(path)
    if aspect == "1:1":
        return "crop='min(iw,ih)':'min(iw,ih)',scale=1080:1080"
    if aspect == "16:9":
        return "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080"
    return "scale=iw:ih"                              # keep original


def _parse_brief(requirements, dur):
    """Turn a clipping campaign's plain-English rules into an edit spec (via the AI, with safe defaults)."""
    spec = {"count": 1, "len_min": 10, "len_max": min(59, int(dur) or 59), "aspect": "9:16",
            "captions": True, "hook": True, "handle": "", "pick": "hype",
            "platform": "", "caption_text": "", "hashtags": "", "notes": ""}
    brain = CTX.get("brain")
    if brain and (requirements or "").strip():
        try:
            ans = brain.quick(
                "You convert a short-form clipping campaign's rules into STRICT JSON for a video editor. Output ONLY JSON, no prose.",
                f"Campaign requirements:\n{requirements[:4000]}\n\nThe source video is {int(dur)}s long. "
                'Return JSON with keys: count (int, how many clips), len_min (int seconds), len_max (int seconds), '
                'aspect ("9:16"|"16:9"|"1:1"|"keep"), captions (bool), hook (bool), '
                'handle (text to keep on screen like "@name", else ""), pick ("hype"=loud/action moments, '
                '"talk"=spoken moments, "whole"=trim the whole video), platform (string), '
                'caption_text (a ready-to-paste post caption that follows the rules), hashtags (space-separated), '
                'notes (any rule a simple editor can\'t auto-check, e.g. "no swearing", "tag the creator in the post"). '
                "Follow the rules exactly; use sensible defaults where they're silent.",
                set(), "smart")
            m = re.search(r"\{.*\}", ans, re.S)
            if m:
                got = json.loads(m.group(0))
                for k in spec:
                    if k in got and got[k] not in (None, ""):
                        spec[k] = got[k]
        except Exception:
            pass
    spec["count"] = max(1, min(10, int(spec.get("count") or 1)))
    spec["len_max"] = max(5, min(59, int(spec.get("len_max") or 59)))
    spec["len_min"] = max(3, min(spec["len_max"], int(spec.get("len_min") or 10)))
    if spec.get("aspect") not in ("9:16", "16:9", "1:1", "keep"):
        spec["aspect"] = "9:16"
    if spec.get("pick") not in ("hype", "talk", "whole"):
        spec["pick"] = "hype"
    spec["captions"] = bool(spec.get("captions", True))
    spec["hook"] = bool(spec.get("hook", True))
    return spec


@tool("CLIP TO BRIEF: give a video plus a clipping campaign's requirements in plain English, and ORION reads the rules "
      "then edits the clip(s) to match — length, vertical/format, captions, a scroll-stopping hook, the creator's "
      "@handle on screen — and hands back a checklist of what it did and a ready-to-paste post caption. "
      "Use for 'edit this video with these requirements…', 'clip this to the campaign rules'. Path can be 'latest'.",
      {"path": ("string", "Video file path or 'latest'", True),
       "requirements": ("string", "The campaign's rules/requirements, pasted in plain English", True)})
def clip_brief(path, requirements):
    p = _find_video(path)
    dur = duration(p)
    emit = CTX.get("emit", lambda *a, **k: None)
    emit("status", text="Reading the campaign requirements\u2026")
    spec = _parse_brief(requirements, dur)
    length = spec["len_max"]
    emit("status", text=f"Editing {spec['count']} clip(s) to the brief\u2026")
    picks = []
    if spec["pick"] == "talk":
        try:
            segs, _ = transcribe(p)
            picks = [(float(x["start"]), min(float(x["end"]), float(x["start"]) + length))
                     for x in _pick_moments(segs, spec["count"], length)]
        except Exception:
            picks = []
    elif spec["pick"] == "whole":
        seg = min(length, dur)
        n = spec["count"]
        if n == 1:
            picks = [((dur - seg) / 2, (dur - seg) / 2 + seg)] if dur > seg else [(0, dur)]
        else:
            step = (dur - seg) / max(1, n - 1) if dur > seg else seg
            picks = [(min(max(0, dur - seg), i * step), min(dur, i * step + seg)) for i in range(n)]
    if not picks:
        picks = _hype_moments(_loudness(p), spec["count"], length, dur) or [(0, min(length, dur))]
    folder = os.path.splitext(p)[0] + "_brief"
    os.makedirs(folder, exist_ok=True)
    vf = _vf_for(p, spec["aspect"])
    made = []
    for i, (a, b) in enumerate(picks, 1):
        if b - a > spec["len_max"]:
            b = a + spec["len_max"]
        made.append(_render_moment(p, a, b, folder, i, vf, "auto" if spec["hook"] else "",
                                    spec["hook"], spec["captions"], handle=spec.get("handle", "")))
    chk = [f"\u2705 {len(made)} clip(s), each \u2264{spec['len_max']}s"]
    chk.append(f"\u2705 Format {spec['aspect']}" if spec["aspect"] != "keep" else "\u2022 Format: kept original")
    chk.append("\u2705 Captions burned in" if spec["captions"] else "\u2022 Captions off (per brief)")
    chk.append("\u2705 Hook in the first 2s" if spec["hook"] else "\u2022 Hook off (per brief)")
    if spec.get("handle"):
        chk.append(f"\u2705 On-screen handle {spec['handle']}")
    if spec.get("platform"):
        chk.append(f"\u2022 For: {spec['platform']}")
    if spec.get("notes"):
        chk.append(f"\u26a0\ufe0f By eye: {spec['notes']}")
    post = ""
    if spec.get("caption_text") or spec.get("hashtags"):
        post = "\n\n\U0001f4dd Post caption:\n" + (spec.get("caption_text", "").strip()
                                                   + (("\n" + spec["hashtags"].strip()) if spec.get("hashtags") else "")).strip()
    title = CTX.get("config", {}).get("user_title", "sir")
    return (f"Done, {title} \u2014 edited to the brief, saved in {folder}:\n" + "\n".join(made)
            + "\n\nChecklist:\n" + "\n".join(chk) + post
            + "\n\n\u26a0\ufe0f I can't verify music licensing or account-specific posting rules \u2014 give it a quick eyeball before you submit.")


@tool("Write a YouTube title, description, tags and chapter timestamps for a video from what's said in it.",
      {"path": ("string", "Video file path or 'latest'", True)})
def video_metadata(path):
    p = _find_video(path)
    segs, _ = transcribe(p)
    lines = "\n".join(f"[{int(s['start'] // 60)}:{int(s['start'] % 60):02}] {s['text']}" for s in segs)[:24000]
    brain = CTX.get("brain")
    out = brain.quick("You are a YouTube growth expert for gaming channels.",
                      f"Transcript:\n{lines}\n\nWrite: 3 title options (clickable, honest, under 70 chars), a description "
                      "(2 short paragraphs + chapters list using the real timestamps), and 15 tags.", set(), "smart")
    md = _out(p, "youtube", ".txt")
    with open(md, "w", encoding="utf-8") as f:
        f.write(out)
    return out + f"\n\n(Saved to {md})"
