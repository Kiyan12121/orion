"""7.23 long-form auto-editor — turn a raw ~1hr recording into a tight ~20min edit.

Two ways to use it:
- video_edit(path, target_minutes): edit one video now.
- edit_auto(folder, target_minutes): watch a folder — drop a raw video in and ORION edits it
  automatically, saving the finished cut in an 'edited' subfolder. Great for "record, dump, forget".

How the edit works (all local + free except the free Groq key for the transcript):
1. Transcribe the whole video (word/segment timestamps).
2. The AI reads the transcript in windows and chooses which parts to KEEP to hit the target length —
  dropping dead air, rambling, retakes, "ums", tangents and boring stretches, keeping a coherent video.
3. The kept ranges are stitched back into one video with a single re-encode.

It never deletes your raw file. On a GT 710 (CPU-only) a 1hr 1080p render takes a while — it runs in
the background and tells you when it's done.
"""
import json
import os
import threading
import time

from .paths import DATA_DIR
from .safeio import write_json
from .tools import CTX, tool
from . import video as V
from . import assets as A

STATE = os.path.join(DATA_DIR, "edit_state.json")
VIDEO_EXT = V.VIDEO_EXT


def _title():
    return CTX.get("config", {}).get("user_title", "sir")


def _state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"done": {}}


def _save_state(s):
    write_json(STATE, s, indent=1)


# ---------------------------------------------------------------- the edit
def _merge(ranges, gap=0.4):
    """Sort and merge keep-ranges that touch or overlap."""
    ranges = sorted((max(0.0, a), b) for a, b in ranges if b > a)
    out = []
    for a, b in ranges:
        if out and a - out[-1][1] <= gap:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _edit_plan(segs, target_sec, total):
    """Ask the AI which transcript ranges to keep, window by window, to hit ~target_sec. Returns keep-ranges."""
    brain = CTX.get("brain")
    if not brain:
        raise RuntimeError("The editor needs ORION's brain (an AI provider) set up.")
    keep, win = [], 15 * 60                      # plan in 15-minute windows so prompts stay small
    nwin = max(1, int(total // win) + (1 if total % win else 0))
    ratio = min(1.0, target_sec / total) if total else 1.0
    for w in range(nwin):
        ws, we = w * win, min(total, (w + 1) * win)
        chunk = [s for s in segs if s["start"] < we and s["end"] > ws]
        if not chunk:
            continue
        want = (we - ws) * ratio               # seconds to keep from this window
        lines = "\n".join(f"[{s['start']:.1f}-{s['end']:.1f}] {s['text']}" for s in chunk)[:30000]
        ask = (f"Transcript of a {ws/60:.0f}-{we/60:.0f} min section of a raw video, with second timestamps:\n{lines}\n\n"
               f"Choose the parts to KEEP for a tight edit — about {want:.0f} seconds total from this section. "
               "Keep the clear, engaging, on-topic talking; cut dead air, long pauses, rambling, repeated/retaken "
               "lines, filler and tangents. Keep ranges in time order and don't cut mid-sentence. "
               'Reply with ONLY JSON: [{"start": sec, "end": sec}]')
        try:
            ans = brain.quick("You are a precise long-form video editor.", ask, set(), "smart")
            import re
            m = re.search(r"\[.*\]", ans, re.S)
            picks = json.loads(m.group(0)) if m else []
            for pk in picks:
                a, b = float(pk["start"]), float(pk["end"])
                if we >= a > -1 and b > a:
                    keep.append((a, min(b, total)))
        except Exception:
            keep.append((ws, we))               # if a window fails to plan, keep it whole rather than lose it
    return _merge(keep)


def _render(p, keep, out, total):
    parts = []
    for i, (a, b) in enumerate(keep):
        parts.append(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}];"
                     f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS[a{i}];")
    graph = "".join(parts) + "".join(f"[v{i}][a{i}]" for i in range(len(keep))) + \
            f"concat=n={len(keep)}:v=1:a=1[v][a]"
    import tempfile
    tf = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    tf.write(graph)
    tf.close()
    try:
        V._run(["-i", p, "-filter_complex_script", tf.name, "-map", "[v]", "-map", "[a]"] + V.ENC + [out],
               "Editing", sum(b - a for a, b in keep))
    finally:
        os.unlink(tf.name)


def _dims(p):
    import subprocess
    r = subprocess.run([V.ffmpeg("ffprobe"), "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height", "-of", "json", p],
                       capture_output=True, text=True, creationflags=V.FLAGS)
    import json as _j
    s = (_j.loads(r.stdout or "{}").get("streams") or [{}])[0]
    return int(s.get("width") or 1920), int(s.get("height") or 1080)


def _punch_set(p, keep):
    """Pick which kept segments to zoom-punch: the highest-energy (loudest) ~third, min 3s long."""
    try:
        pts = V._loudness(p)
    except Exception:
        pts = []
    scored = []
    for i, (a, b) in enumerate(keep):
        if b - a < 2.5:
            continue
        inwin = [l for t, l in pts if a <= t <= b]
        scored.append((i, max(inwin) if inwin else -90))
    scored.sort(key=lambda x: x[1], reverse=True)
    return {i for i, _ in scored[:max(1, len(scored) // 3)]}


def _render_styled(p, keep, out, total, music, sfx_files):
    """Concat the kept ranges, zoom-punch the high-energy ones, then lay a ducked music bed + SFX hits."""
    W, H = _dims(p)
    punch = _punch_set(p, keep)
    parts, voff, sfx_at = [], 0.0, []
    for i, (a, b) in enumerate(keep):
        vfx = f"trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS"
        if i in punch:
            vfx += f",scale=iw*1.22:ih*1.22,crop={W}:{H}"      # centre zoom-punch, back to frame size
            sfx_at.append(voff)                                 # a hit lands as the zoom pops in
        vfx += ",setsar=1,format=yuv420p"                       # keep every segment concat-compatible
        parts.append(f"[0:v]{vfx}[v{i}];[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS[a{i}];")
        voff += b - a
    graph = "".join(parts) + "".join(f"[v{i}][a{i}]" for i in range(len(keep))) + \
            f"concat=n={len(keep)}:v=1:a=1[v][a]"
    import tempfile
    tmpvid = out + ".base.mp4"
    tf = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
    tf.write(graph)
    tf.close()
    try:
        V._run(["-i", p, "-filter_complex_script", tf.name, "-map", "[v]", "-map", "[a]"] + V.ENC + [tmpvid],
               "Editing (hype)", voff)
    finally:
        os.unlink(tf.name)

    # audio sweetening pass (video copied, so it's fast): music bed + SFX hits
    hits = sfx_at[:12]
    if not music and not (sfx_files and hits):
        os.replace(tmpvid, out)
        return
    inputs = ["-i", tmpvid]
    fg, mixl = [], ["[0:a]"]
    idx = 1
    if music:
        inputs += ["-stream_loop", "-1", "-i", music]
        fg.append(f"[{idx}:a]volume=0.14[mus]")
        mixl.append("[mus]")
        idx += 1
    for k, t in enumerate(hits):
        sf = sfx_files[k % len(sfx_files)]
        inputs += ["-i", sf]
        fg.append(f"[{idx}:a]volume=0.8,adelay={int(t*1000)}|{int(t*1000)}[sx{k}]")
        mixl.append(f"[sx{k}]")
        idx += 1
    fg.append("".join(mixl) + f"amix=inputs={len(mixl)}:duration=first:normalize=0[a]")
    V._run(inputs + ["-filter_complex", ";".join(fg), "-map", "0:v", "-map", "[a]",
                     "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", out], "Adding music/SFX", voff)
    if os.path.exists(tmpvid):
        os.remove(tmpvid)


def _do_edit(p, target_min, out=None, style="clean"):
    total = V.duration(p)
    target_sec = max(60, float(target_min) * 60)
    if target_sec >= total - 30:
        return None, f"That video's only {total/60:.0f} min — already at or under {target_min} min, nothing to trim."
    segs, _w = V.transcribe(p)                   # raises clearly if no Groq key
    if not segs:
        return None, "No speech found to edit around — is this a talking video?"
    keep = _edit_plan(segs, target_sec, total)
    if not keep:
        return None, "Couldn't work out an edit plan from the transcript."
    out = out or V._out(p, "edited")
    extra = ""
    if (style or "clean").lower() == "hype":
        music = A.pick("music")
        sfx = A.list_assets("sfx")
        _render_styled(p, keep, out, total, music, sfx)
        bits = ["zoom punches"]
        if music:
            bits.append("music bed")
        if sfx:
            bits.append("SFX hits")
        extra = " + " + ", ".join(bits)
        if not music:
            extra += " (no music yet — drop YouTube-safe tracks in your assets 'music' folder)"
    else:
        _render(p, keep, out, total)
    kept = sum(b - a for a, b in keep)
    return out, (f"Edited {total/60:.0f} min down to {kept/60:.0f} min ({(1-kept/total)*100:.0f}% cut) "
                 f"across {len(keep)} kept sections{extra}, {_title()}. Saved: {out}")


@tool("LONG EDIT: cut a long raw video (e.g. an hour) down to a tight edit at a target length, by keeping the "
      "good talking and dropping dead air, rambling, retakes and tangents. style='hype' adds gaming-style zoom "
      "punches on the energetic bits + a royalty-free music bed and SFX from your assets folder. Keeps your raw "
      "file. Needs a Groq key.",
      {"path": ("string", "Video file path or 'latest'", True),
       "target_minutes": ("number", "Roughly how long the finished edit should be (default 20)", False),
       "style": ("string", "'clean' (plain trim, default) or 'hype' (zoom punches + music + SFX)", False)})
def video_edit(path, target_minutes=20, style="clean"):
    p = V._find_video(path)
    emit = CTX.get("emit", lambda *a, **k: None)
    emit("status", text="Transcribing to plan the edit…")
    try:
        out, msg = _do_edit(p, target_minutes or 20, style=style or "clean")
    except RuntimeError as e:
        return f"{e} The long editor needs a free Groq key set in ORION, {_title()}."
    return msg


# ---------------------------------------------------------------- watch folder
class EditWatcher:
    """Watches a folder; auto-edits any new video dropped in, output to <folder>/edited/."""

    def __init__(self, cfg, notify):
        self.cfg, self.notify = cfg, notify
        threading.Thread(target=self._loop, daemon=True).start()

    def _folder(self):
        return self.cfg.get("edit_watch_dir")

    def _loop(self):
        time.sleep(30)
        sizes = {}
        while True:
            try:
                folder = self._folder()
                if folder and os.path.isdir(folder):
                    target = float(self.cfg.get("edit_target_min", 20))
                    st = _state()
                    done = st.setdefault("done", {})
                    outdir = os.path.join(folder, "edited")
                    for name in os.listdir(folder):
                        fp = os.path.join(folder, name)
                        if (not os.path.isfile(fp) or os.path.splitext(name)[1].lower() not in VIDEO_EXT):
                            continue
                        key = f"{fp}:{int(os.path.getmtime(fp))}"
                        if key in done:
                            continue
                        sz = os.path.getsize(fp)
                        if sizes.get(fp) != sz:       # still copying — wait for the size to settle
                            sizes[fp] = sz
                            continue
                        os.makedirs(outdir, exist_ok=True)
                        out = os.path.join(outdir, os.path.splitext(name)[0] + "_edited.mp4")
                        style = self.cfg.get("edit_style", "clean")
                        self.notify(f"Editing your raw video '{name}' down to ~{target:.0f} min…", False)
                        try:
                            res, msg = _do_edit(fp, target, out=out, style=style)
                            done[key] = {"out": res, "at": time.time()}
                            _save_state(st)
                            self.notify(msg if res else f"Couldn't edit '{name}': {msg}", bool(res))
                        except Exception as e:
                            done[key] = {"error": str(e)[:200], "at": time.time()}
                            _save_state(st)
                            self.notify(f"Couldn't edit '{name}': {str(e)[:160]}", False)
            except Exception:
                pass
            time.sleep(20)


@tool("AUTO-EDIT FOLDER: watch a folder so any raw video you drop in gets auto-edited down to a target length, "
      "saved in an 'edited' subfolder. Set it once and forget it.",
      {"folder": ("string", "Full path to the folder to watch (e.g. the one you dump raw recordings in)", True),
       "target_minutes": ("number", "Roughly how long each finished edit should be (default 20)", False),
       "style": ("string", "'clean' (plain trim, default) or 'hype' (zoom punches + music + SFX)", False)})
def edit_auto(folder, target_minutes=20, style="clean"):
    from .tools import _expand
    f = _expand(folder)
    if not os.path.isdir(f):
        try:
            os.makedirs(f, exist_ok=True)
        except Exception:
            return f"I can't find or make that folder, {_title()}: {folder}"
    cfg = CTX.get("config", {})
    cfg["edit_watch_dir"] = f
    cfg["edit_target_min"] = float(target_minutes or 20)
    cfg["edit_style"] = (style or "clean").lower()
    save = CTX.get("save_config")
    save and save()
    sty = " with hype effects (zoom punches + music/SFX)" if cfg["edit_style"] == "hype" else ""
    return (f"Watching '{f}'{sty}, {_title()} — drop any raw video in there and I'll edit it down to about "
            f"{cfg['edit_target_min']:.0f} min, saved in the 'edited' subfolder. Your raws stay untouched.")


@tool("Stop auto-editing the watched folder.")
def edit_auto_off():
    cfg = CTX.get("config", {})
    cfg.pop("edit_watch_dir", None)
    save = CTX.get("save_config")
    save and save()
    return f"Stopped watching the edit folder, {_title()}."


@tool("Show the auto-edit folder setting.")
def edit_auto_status():
    cfg = CTX.get("config", {})
    f = cfg.get("edit_watch_dir")
    if not f:
        return f"No auto-edit folder set, {_title()}. Set one with 'auto-edit folder <path>'."
    return f"Auto-editing videos dropped in '{f}' down to ~{cfg.get('edit_target_min', 20):.0f} min, {_title()}."
