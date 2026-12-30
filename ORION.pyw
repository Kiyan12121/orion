"""ORION — double-click to launch.  (.pyw = no console window)"""
import json
import re
import logging
import os
import sys
import threading
import time
import traceback
import urllib.parse
import uuid
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:   # real pixel coordinates on scaled (125%/150%/175%) screens, so clicks land where they should
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
# let the interface play ORION's voice without needing a click first
_WV = "--autoplay-policy=no-user-gesture-required --disable-background-networking --disable-component-update "
WV_ARGS = _WV + "--disable-features=msSmartScreenProtection,msEdgeShoppingUI,msWebOOUI --renderer-process-limit=2"  # 7.1: lighter
# 8.32 Low-RAM mode: draw without the graphics process (it alone holds ~130 MB) and keep no spare page process.
# Measured on a 4 GB Celeron: the window goes from ~350 MB to ~175 MB and page changes get smoother, not slower.
WV_LOW = _WV + ("--disable-features=msSmartScreenProtection,msEdgeShoppingUI,msWebOOUI,SpareRendererForSitePerProcess,Translate,OptimizationHints,MediaRouter "
                "--disable-gpu --disable-software-rasterizer --renderer-process-limit=1 --js-flags=--optimize-for-size")

from core import config as config_mod                       # noqa: E402
from core import tools                                      # noqa: E402
from core import autopilot, coder, schedule, skills         # noqa: E402,F401  (registers their tools)
from core import browser, root, video, vision               # noqa: E402,F401
from core.jobs import Jobs                                  # noqa: E402
from core import phone, calls                               # noqa: E402
from core import health, learning, life, study, ventures    # noqa: E402
from core.link import Link                                  # noqa: E402
from core import daily                                      # noqa: E402,F401
from core import scholar                                    # noqa: E402
from core import money                                      # noqa: E402
from core import holo                                       # noqa: E402,F401
from core import plus                                       # noqa: E402
from core import skillbook                                  # noqa: E402
from core import saver, pctools, proactive, ironman, gestures, localintel, brain6, skills6, automate, ceo, oslinux, streams, looks, hustle, freeapis, resell, marklets, telegram, clipping, assets, editor, inbox, playbooks, settings_tools, hud, strategist, clipfactory, backup, watchdog, content, guide, jots, today, activity, lazy, pocket, quick, progress, tiktok_auth  # noqa: E402,F401
from core.autonomy import Autonomy                          # noqa: E402
from core import gaming as gaming_mod                        # noqa: E402
from core.routines import NightShift                        # noqa: E402
from core import routines                                   # noqa: E402
from core.devices import Push, Remote, Sync, Updater        # noqa: E402
from core.gaming import Controller, GamingMode, Hotkey      # noqa: E402
from core.listen import VoiceID, WakeListener, extras_status  # noqa: E402
from core.ears import END_CONVO, Ears              # noqa: E402
from core import ducking                                    # noqa: E402
from core.brain import Brain                                # noqa: E402
from core.memory import Memory                              # noqa: E402
from core.paths import LOG_PATH, UI_PATH, DATA_DIR          # noqa: E402
from core.providers import Cancelled                        # noqa: E402
from core.voice import Recorder, SentenceStream, Speaker    # noqa: E402

logging.basicConfig(filename=LOG_PATH, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("orion")

# v8.4: headless "box mode" — run ORION with no window (and so no browser engine), just the brain +
# the phone server + the background watchers. Lets a low-RAM laptop be the always-on box.
HEADLESS = any(a in ("--box", "--headless", "--server") for a in sys.argv)

STOP_WORDS = {"stop", "cancel", "abort", "halt", "stop it", "nevermind", "never mind"}


def _ram_gb():
    try:
        import psutil
        return psutil.virtual_memory().total / 2**30
    except Exception:
        return 8


class Api:
    """Everything here not starting with _ is callable from the interface's JavaScript."""

    def __init__(self):
        self._window = None
        self._locked = False
        self._cfg = config_mod.load()
        from core.safeio import cleanup_temps
        cleanup_temps(DATA_DIR)
        self._memory = Memory()
        self._busy = threading.Lock()
        self._cancel = threading.Event()
        self._pending = {}
        self._started = time.time()
        self._hud = None             # second-screen HUD window (v8.8)
        self._hud_log = []           # recent activity, backfilled into the HUD when it opens
        self._last_model = ""
        self._hud_tele_stop = threading.Event()
        self._hcache = {}            # short-lived cache for HUD data panels
        tools.CTX.update(memory=self._memory, config=self._cfg, notify=self._notify,
                         set_theme=self._set_theme, cancel=self._cancel,
                         emit=self._emit)
        skills.load_all()
        self._toolbox = tools.Toolbox(self._cfg, self._emit, self._confirm)
        self._brain = Brain(self._cfg, self._memory, self._toolbox, self._emit, self._context)
        self._speaker = Speaker(self._cfg, self._emit)
        if not HEADLESS:            # the box has no speakers and nobody listening — skip the TTS warm-up
            self._speaker.prewarm(brain6.all_acks(self._cfg.get("user_title", "sir")) +
                                  [f"Very good, {self._cfg.get('user_title', 'sir')}.", f"Stopped, {self._cfg.get('user_title', 'sir')}."])
        self._recorder = Recorder()
        self._gaming = GamingMode(self._cfg, self._emit, self._notify, self._brain)
        tools.CTX["toolbox_run"] = lambda name, args: self._toolbox.run(name, args)
        tools.CTX["stop_all"] = self.stop
        self._scheduler = schedule.Scheduler(self._cfg, self._sched_notify)
        self._hotkey = Hotkey(self._cfg.get("hotkey", "ctrl+alt+space"), self._hk_start, self._hk_stop)
        try:                                                   # 7.0 quick bar
            import keyboard
            keyboard.add_hotkey(self._cfg.get("quickbar_hotkey", "alt+space"), lambda: self.bar_toggle(), suppress=True)
        except Exception:
            pass
        tools.CTX["brain"] = self._brain
        tools.CTX["lite"] = self.lite_profile
        tools.CTX["low_ram_set"] = self._low_ram_apply
        if not self.lite_profile and not HEADLESS:   # memory to spare: load the voice libraries quietly after start-up
            threading.Timer(12, lazy.warm, args=("numpy", "sounddevice", "edge_tts")).start()
        tools.CTX["hud"] = self.hud_toggle          # v8.8: second-screen HUD open/close/move
        clipfactory.start_if_enabled()              # v8.18: resume AFK clip factory if it was left on
        backup.start_if_enabled()                   # v8.20: daily local data backups
        try:   # instant "clip that" hotkey, works inside games
            import keyboard
            keyboard.add_hotkey(self._cfg.setdefault("gaming", {}).get("clip_hotkey", "ctrl+alt+c"),
                                lambda: threading.Thread(target=self.clip_now, daemon=True).start())
        except Exception:
            pass
        self._push = Push(self._cfg)
        self._root = root.RootWatcher(self._cfg, self._notify, self._brain)
        self._tg = telegram.TgBot(self._cfg, self.ask, lambda: config_mod.save(self._cfg))
        tools.CTX["telegram"] = self._tg
        tools.CTX["save_config"] = lambda: config_mod.save(self._cfg)
        self._editor = editor.EditWatcher(self._cfg, self._notify)
        self._mail = inbox.MailWatcher(self._cfg, self._notify)
        self._remote = Remote(self._cfg, self)
        self._sync = Sync(self._cfg, self._emit)
        self._sync.start()
        self._updater = Updater(self._cfg, self._emit)
        self._updater.start()
        self._jobs = Jobs(self._cfg, self._run_job, lambda t, title=None: self._push.send(t, title), self._emit)
        self._jobs.on_finish = self._job_finished
        self._autonomy = Autonomy(self._cfg, self._jobs, self._emit)
        self._proactive = proactive.Proactive(self._cfg, self._emit, lambda t: self._speaker.say(t), notify=self._notify)
        self._saver = saver.Saver(self._cfg, self._emit, lambda: self._window)
        self._gestures = gestures.Gestures(self._cfg, self._emit)
        self._breaks = pctools.Breaks(self._cfg, lambda t: self._speaker.say(t), lambda t: self._emit("toast", text="🧘 " + t))
        self._bedtime = plus.Bedtime(self._cfg, lambda t: self._speaker.say(t),
                                     lambda t: self._emit("toast", text="🌙 " + t),
                                     lambda: self._sync.enabled and threading.Thread(target=self._sync.sync_now, daemon=True).start())
        tools.CTX["sync"] = self._sync
        self._shift = NightShift(self._cfg, self._jobs, self._shift_notify, self._emit, self._updater)
        self._automate = automate.Engine(self._cfg, self._emit, self._auto_action)
        self._streams = streams.Watcher(self._cfg, self._emit, self._notify)
        self._vinted = resell.VintedWatcher(self._cfg, self._emit, self._notify)
        tools.CTX["ghost"] = self._ghost
        tools.CTX["streams"] = self._streams
        self._weekly = ceo.Weekly(self._cfg, self._notify)
        tools.CTX["push_phone"] = lambda t: self._push.send(t, "ORION", 5, "iphone")
        self._voice_id = VoiceID(self._cfg)
        self._link = Link(self._cfg, self._memory, self._emit)
        self._ears = Ears(self._cfg, self._emit, self._transcribe, self._voice_id)
        self._followup = False          # conversation mode: listen again after ORION answers you by voice
        self._voice_turn = False
        self._wake = WakeListener(self._cfg, self._wake_command, self._emit, self._voice_id,
                                  busy=lambda: self._ears.active or self._busy.locked() or self._speaking,
                                  listen_fn=lambda: self._listen_session("wake"))
        if self._cfg.get("remote", {}).get("enabled"):
            try:
                self._remote.start()
            except Exception as e:
                log.warning(str(e))
        if self._cfg.get("wake", {}).get("enabled") and not self.lite_profile:
            self._wake.start()
        threading.Thread(target=self._health_bg, daemon=True).start()
        Controller(self._cfg, self.mic_start)
        life.ClipWatch()
        life.ScreenTime()
        life.install_scenes(self._cfg)
        config_mod.save(self._cfg)
        self._dictating = False
        tools.CTX["dictate"] = self.dictate_set
        tools.CTX["listen_memo"] = self._memo

    @property
    def lite_profile(self):
        """Laptop lite mode: 4 GB machines skip the heavy extras (wake word, clip buffer, overnight video work)."""
        p = self._cfg.get("profile", "auto")
        return p == "lite" or (p == "auto" and _ram_gb() <= 6.5)

    @property
    def _low_ram(self):
        """Low-RAM mode is the device profile 'lite', chosen by hand; 'auto' on a small laptop stays the milder Lite."""
        return self._cfg.get("profile") == "lite"

    def _low_ram_apply(self, on):
        c = self._cfg
        if bool(on) == self._low_ram:
            return
        if on:
            c["profile_before"] = c.get("profile", "auto")
            c["profile"] = "lite"
            if not HEADLESS:
                self._wake.stop()
        else:
            c["profile"] = c.pop("profile_before", "auto")
        tools.CTX["lite"] = self.lite_profile
        config_mod.save(c)

    def low_ram_get(self):
        """State for the Low-RAM panel, with what ORION and its window are really using right now."""
        mb = 0
        try:
            import psutil
            me = psutil.Process()
            for p in [me] + me.children(recursive=True):
                try:
                    i = p.memory_info()
                    mb += getattr(i, "private", i.rss) / 1e6
                except Exception:
                    pass
        except Exception:
            pass
        return {"on": self._low_ram, "started": getattr(self, "_low_started", False), "profile": self._cfg.get("profile", "auto"),
                "lite": self.init()["lite"], "ram": round(_ram_gb(), 1), "mb": round(mb)}

    def low_ram_set(self, on, restart=False):
        self._low_ram_apply(bool(on))
        if restart:
            threading.Timer(0.4, self._leave, args=(True,)).start()
        return self.low_ram_get()

    def _health_bg(self):
        """Quietly check health a minute after start; flag the dock if something's broken."""
        time.sleep(60)
        try:
            bad = [c for c in health.run_checks(self) if c["state"] == "bad"]
            if bad:
                self._emit("health_badge", count=len(bad))
        except Exception:
            log.exception("health check failed")

    def health_get(self):
        return health.run_checks(self)

    def health_fix(self, fid):
        def run():
            try:
                msg = health.fix(self, fid)
            except Exception as e:
                msg = f"Fix failed: {e}"
            self._emit("health_fixed", id=fid, text=msg)
        threading.Thread(target=run, daemon=True).start()
        return True

    # ---------------------------------------------------------------- 7.0: ghost — ORION gets out of the way while gaming
    def _ghost(self, on):
        g = self._cfg.setdefault("gaming", {})
        if not g.get("ghost", True):
            return
        if on:
            self._ghosted = {"cam": bool(self._gestures.on), "shown": True}
            if self._gestures.on:
                self._gestures.stop()
            self._emit("ghost", on=True)               # UI stops every animation and timer
            if self._window and not getattr(self, "_mini", None):
                try:
                    self._window.hide()
                except Exception:
                    pass
            threading.Timer(3, self._trim_memory).start()
        else:
            gh = getattr(self, "_ghosted", None) or {}
            self._ghosted = None
            self._emit("ghost", on=False)
            if self._window and gh.get("shown"):
                try:
                    self._window.show()
                    self._window.minimize()            # back in the taskbar, never on top of what you're doing
                except Exception:
                    pass
            if gh.get("cam") and self._gestures.gc.get("enabled"):
                self._gestures.start()

    def _trim_memory(self):
        """Hand ORION's spare memory back to Windows (its own process and its WebView windows)."""
        if os.name != "nt":
            return
        try:
            import ctypes
            import psutil
            k32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
            me = psutil.Process()
            procs = [me] + me.children(recursive=True)
            freed = 0
            for p in procs:
                try:
                    before = p.memory_info().rss
                    h = k32.OpenProcess(0x1F0FFF, False, p.pid)
                    if h:
                        psapi.EmptyWorkingSet(h)
                        k32.CloseHandle(h)
                    freed += max(0, before - p.memory_info().rss)
                except Exception:
                    pass
            log.info("ghost: trimmed %.0f MB", freed / 2**20)
        except Exception:
            pass

    def backup_now(self):
        try:
            return health.backup_cloud(self._cfg)
        except Exception as e:
            return f"Backup failed: {e}"

    def restore_now(self):
        try:
            return health.restore_cloud(self._cfg)
        except Exception as e:
            return f"Restore failed: {e}"

    def profile_set(self, p):
        if p in ("auto", "full", "lite"):
            if p == "lite":
                self._low_ram_apply(True)
            else:
                self._cfg["profile"] = p
                self._cfg.pop("profile_before", None)
                tools.CTX["lite"] = self.lite_profile
                config_mod.save(self._cfg)
        return self.lite_profile

    # ---------------------------------------------------------------- plumbing
    def _emit(self, kind, **data):
        ack = getattr(self, "_ack", None)
        if kind == "tool" and ack and ack.get("open") and data.get("status") == "running":
            ack["open"] = False
            g = getattr(self, "_gaming", None)
            if self._cfg["voice"].get("acks", True) and not (g and g.active) and self._speaker.idle:
                a = brain6.ack_for(data.get("name", ""), self._cfg.get("user_title", "sir"))
                if a:
                    self._speaker.say(a)
        if kind == "mission":                      # the phone shows plan cards too
            st = data.get("steps", [])
            self._cards = (getattr(self, "_cards", []) + [(time.time(), {
                "id": "plan6", "kind": "steps", "title": data.get("title", "Plan"), "icon": "🧭",
                "items": [("✓ " if d else "") + s for s, d in zip(st, data.get("done", []))]})])[-12:]
        if kind == "card":
            self._cards = (getattr(self, "_cards", []) + [(time.time(), data.get("card"))])[-12:]
        elif kind == "live":
            self._live = {**data, "t": time.time()}
        mini = getattr(self, "_mini", None)
        if mini and kind in ("state", "speaking", "theme", "toast", "stream_end", "hearing"):
            try:
                mini.evaluate_js(f"window.ui && window.ui.event({json.dumps({'kind': kind, **data})})")
            except Exception:
                self._mini = None
        bar = getattr(self, "_bar", None)
        if bar and getattr(self, "_bar_open", False) and kind in ("state", "stream_start", "delta", "stream_end", "message", "tool"):
            try:
                bar.evaluate_js(f"window.ui && window.ui.event({json.dumps({'kind': kind, **data})})")
            except Exception:
                self._bar = None
        activity.from_event(kind, data)            # v8.30: keep a history behind the bell
        # v8.8: mirror live activity to the second-screen HUD, and keep a short log to backfill it on open
        if kind == "message" and data.get("model"):
            self._last_model = data.get("model")
        if kind in ("tool", "message", "toast", "mission", "live"):
            try:
                self._hud_log = (self._hud_log + [{"kind": kind, **data}])[-12:]
            except Exception:
                pass
        hudw = getattr(self, "_hud", None)
        if hudw and kind in ("state", "speaking", "tool", "message", "toast", "theme", "focus", "gaming", "schedule_changed", "jots_changed", "hud_view", "look"):
            try:
                hudw.evaluate_js(f"window.ui && window.ui.event({json.dumps({'kind': kind, **data})})")
            except Exception:
                self._hud = None
        if not self._window:
            return
        try:
            self._window.evaluate_js(f"window.ui && window.ui.event({json.dumps({'kind': kind, **data})})")
        except Exception:
            log.exception("emit failed")

    def _confirm(self, text):
        cid = uuid.uuid4().hex
        ev = threading.Event()
        self._pending[cid] = {"event": ev, "ok": False}
        self._emit("confirm", id=cid, text=text)
        ev.wait(timeout=90)
        return self._pending.pop(cid, {}).get("ok", False)

    def _notify(self, text, important=True):
        """Proactive messages (timers, reminders, briefings). Non-urgent ones are held during
        Gaming Mode; busy (do-not-disturb) blocks keep it silent but still on screen."""
        g = getattr(self, "_gaming", None)
        if g and g.active and not important:
            g.hold(text)
            return
        self._emit("toast", level="info", text=text, alert=True)
        self._emit("message", id=uuid.uuid4().hex[:8], role="assistant", text=text, tier="reflex")
        if important or not schedule.busy_now():
            self._speaker.say(text)
        if getattr(self, "_push", None):
            threading.Thread(target=self._push.send, args=(text,), daemon=True).start()
        if getattr(self, "_tg", None):
            threading.Thread(target=self._tg.send, args=(text,), daemon=True).start()

    def _context(self):
        bits = []
        b = schedule.busy_now()
        if b:
            bits.append(f"User is currently busy ({b['title']} until {b['until']:%H:%M}) — keep it brief.")
        g = getattr(self, "_gaming", None)
        if g and g.active:
            bits.append(f"GAMING MODE is on ({g.game}): user is mid-game — replies must be one short sentence.")
        r = getattr(self, "_root", None)
        if r and r.afk:
            bits.append("User is AFK; ORION is answering their Root DMs.")
        try:
            s = brain6.situation()
            if s:
                bits.append(s)
        except Exception:
            pass
        return " ".join(bits)

    def _run_job(self, j):
        src = {"phone": "📱", "routine": "⏰", "voice": "🗂", "auto": "🤖", "mission": "🚀"}.get(j["source"], "🗂")
        self._emit("message", id=uuid.uuid4().hex[:8], role="user", text=f"{src} JOB: {j['title']}")
        t0 = time.time()
        out = self._process(j["text"], j.get("autopilot", True), speak=False)
        j["cards"] = [c for t, c in getattr(self, "_cards", []) if t >= t0 and c][:4]
        return out

    def _sched_notify(self, text, important=True):
        self._notify(text, important)
        if important:
            calls.maybe_call(self._cfg, "reminders", text, getattr(self, "_gaming", None))

    def _job_finished(self, j):
        if j["status"] in ("done", "failed") and calls.worth_calling(self._cfg, j):
            calls.maybe_call(self._cfg, "jobs", calls.job_reason(j), self._gaming)

    def _shift_notify(self, text, title=None):
        self._emit("toast", level="info", text=(title + ": " if title else "") + text.split("\n")[0][:140])
        self._push.send(text, title)
        if title == "ORION morning report":
            calls.maybe_call(self._cfg, "morning", "Here's your morning report. " + text[:250], self._gaming)

    def _wake_command(self, wav):
        if not self._brain.stt_chain:
            return
        try:
            text = self._brain.transcribe(wav)
        except Exception:
            return
        if text:
            self._emit("message", id=uuid.uuid4().hex[:8], role="user", text=text)
            self.send(text)

    def _hk_start(self):
        if self._ears.active:
            self._ears.finish()
            return
        self.mic_start()
        self._emit("toast", level="info", text="Listening — just talk. I'll send it when you finish.")

    def _hk_stop(self):
        self._ears.finish()

    # ---------------------------------------------------------------- listening (core/ears.py)
    _speaking = False

    def _transcribe(self, wav, prompt=None):
        if not self._brain.stt_chain:
            raise RuntimeError("Voice input needs a free speech key (Cloudflare or Groq) — add one in Settings.")
        return self._brain.transcribe(wav, prompt=prompt)

    def _listen_session(self, purpose="command", start_timeout=8.0):
        """Listen until the user has finished, then hand the text to the interface to send."""
        self._speaker.stop()
        self._emit("state", state="listening")
        self._emit("listening", on=True, purpose=purpose)
        text = ""
        v = self._cfg["voice"]
        if v.setdefault("duck", True):            # turn music / videos / games down while you talk
            ducking.duck(float(v.setdefault("duck_level", 0.12)))
        try:
            text = self._ears.listen(start_timeout=start_timeout, purpose=purpose)
        except Exception as e:
            self._emit("toast", level="warn", text=f"Couldn't hear that: {e}")
        finally:
            ducking.restore()
        self._emit("listening", on=False, purpose=purpose)
        self._emit("state", state="idle")
        if not text:
            if purpose == "followup":
                self._followup = False
            return ""
        if purpose == "followup" and END_CONVO.match(text):
            self._followup = False
            self._emit("message", id=uuid.uuid4().hex[:8], role="user", text=text)
            self._speaker.say(f"Very good, {self._cfg.get('user_title', 'sir')}.")
            return ""
        self._voice_turn = True
        self._emit("heard", text=text)
        return text

    def _maybe_followup(self):
        """Conversation mode: after a spoken answer, listen for the follow-up (no wake word needed)."""
        if not (self._followup and self._cfg["voice"].get("conversation", True)):
            return
        if self._ears.active or self._busy.locked() or not self._speaker.idle or self._speaking:
            return
        self._followup = False
        threading.Thread(target=self._listen_session, args=("followup", 7.0), daemon=True).start()

    def voice_state(self, speaking):
        """Called by the interface when ORION's voice starts/stops playing."""
        self._speaking = bool(speaking)
        if speaking and self._cfg["voice"].get("barge_in") and not self._ears.active:
            threading.Thread(target=self._barge_watch, daemon=True).start()
        if not speaking:
            threading.Timer(0.35, self._maybe_followup).start()
        return True

    def _barge_watch(self):
        """Barge-in: start talking while ORION is speaking and it stops to listen."""
        if getattr(self, "_barging", False):
            return
        self._barging = True
        try:
            if self._ears.wait_for_voice(lambda: not self._speaking):
                self._speaker.stop()
                self._followup = False
                self._listen_session("command")
        finally:
            self._barging = False

    # ---------------------------------------------------------------- dictation + voice memos
    def dictate_set(self, on=True):
        """Dictation: everything you say gets typed into whatever window you're in. Say 'stop dictation' to end."""
        on = bool(on)
        if on == self._dictating:
            return on
        self._dictating = on
        if on:
            threading.Thread(target=self._dictate_loop, daemon=True).start()
        else:
            self._ears.finish()
        self._emit("dictation", on=on)
        return on

    def _dictate_loop(self):
        import pyautogui
        import pyperclip
        self._emit("toast", level="info", text="✍ Dictation on — click where you want the words to go. Say “stop dictation” to finish.")
        time.sleep(2.5)
        while self._dictating:
            v = self._cfg["voice"]
            if v.get("duck", True):
                ducking.duck(float(v.get("duck_level", 0.12)))
            try:
                text = self._ears.listen(start_timeout=45, purpose="dictate")
            except Exception as e:
                self._emit("toast", level="warn", text=str(e))
                break
            finally:
                ducking.restore()
            if not self._dictating:
                break
            if not text:
                continue
            if re.search(r"\b(stop|end|finish) (dictation|dictating|typing)\b", text, re.I):
                break
            text = re.sub(r"\s*\b(new line|newline)\b\s*", "\n", text, flags=re.I)
            text = re.sub(r"\s*\bnew paragraph\b\s*", "\n\n", text, flags=re.I)
            try:
                old = pyperclip.paste()
            except Exception:
                old = None
            pyperclip.copy(text + ("" if text.endswith("\n") else " "))
            pyautogui.hotkey("ctrl", "v")
            time.sleep(0.25)
            if old is not None:
                try:
                    pyperclip.copy(old)
                except Exception:
                    pass
            self._emit("hearing", text="✍ " + text)
        self._dictating = False
        self._emit("dictation", on=False)
        self._emit("toast", level="info", text="Dictation off.")

    def _memo(self):
        """Voice memo: record a long message (up to 5 min) and save it as a note."""
        self._speaker.stop()
        self._emit("toast", level="info", text="🎙 Recording your memo — talk as long as you like. Pause for a few seconds to finish.")
        v = self._cfg["voice"]
        old = v.get("patience", "normal")
        v["patience"] = "relaxed"
        if v.get("duck", True):
            ducking.duck(float(v.get("duck_level", 0.12)))
        self._emit("state", state="listening")
        try:
            text = self._ears.listen(start_timeout=10, purpose="memo")
        finally:
            v["patience"] = old
            ducking.restore()
            self._emit("state", state="thinking")
        if not text:
            return ""
        life.note_add_raw(text, "memo")
        return text

    def dictate_toggle(self):
        return self.dictate_set(not self._dictating)

    # ---------------------------------------------------------------- life page data
    _wx = (0, None)

    def life_get(self):
        if time.time() - self._wx[0] > 900 or not self._wx[1]:
            try:
                self._wx = (time.time(), life.forecast(self._cfg.get("home_place", "")))
            except Exception:
                pass
        return {"weather": self._wx[1], "homework": life.homework(), "notes": list(reversed(life.notes()))[:40],
                "clips": life.clip_history()[:20], "screen": life.screen_day(), "screen_week": life.screen_week(),
                "home_place": self._cfg.get("home_place", "Leicester"), "dictating": self._dictating}

    def life_action(self, b):
        a = b.get("action")
        if a == "hw_add":
            life.hw_add(b.get("subject", ""), b.get("task", ""), b.get("due", ""))
        elif a == "hw_done":
            life.hw_set(b.get("id"), b.get("done", True))
        elif a == "hw_del":
            life.hw_remove(b.get("id"))
        elif a == "note_add":
            life.note_add_raw(b.get("text", ""), b.get("tag", ""))
        elif a == "note_del":
            life.note_remove(b.get("id"))
        elif a == "clip_copy":
            import pyperclip
            pyperclip.copy(b.get("text", ""))
        elif a == "place":
            self._cfg["home_place"] = (b.get("place") or "Leicester").strip()[:60]
            config_mod.save(self._cfg)
            self._wx = (0, None)
        elif a == "news":
            try:
                return {"news": life.headlines(b.get("topic", "top"), 8)}
            except Exception as e:
                return {"news": [], "error": str(e)}
        return self.life_get()

    def voice_settings(self, b=None):
        v = self._cfg["voice"]
        self._ears.vc            # fills defaults
        if b:
            if b.get("patience") in ("quick", "normal", "relaxed"):
                v["patience"] = b["patience"]
            for k in ("conversation", "barge_in", "duck"):
                if k in b:
                    v[k] = bool(b[k])
            if "mic_sensitivity" in b:
                v["mic_sensitivity"] = max(0.4, min(2.0, float(b["mic_sensitivity"])))
            config_mod.save(self._cfg)
        v.setdefault("duck", True)
        return {k: v.get(k) for k in ("patience", "conversation", "barge_in", "mic_sensitivity", "max_talk_seconds", "duck")}

    def _set_theme(self, theme):
        self._cfg["theme"] = theme
        config_mod.save(self._cfg)
        self._emit("theme", theme=theme)

    # ---------------------------------------------------------------- startup
    def init(self):
        c = self._cfg
        vis = c.get("visuals", "auto")
        lite = self._low_ram or vis == "lite" or (vis == "auto" and (self.lite_profile or c.get("auto_lite")))
        return {"os": oslinux.ACTIVE, "os_sky": c.get("os_sky", "night"), "os_dnd": c.get("os_dnd", False), "visuals": vis, "custom_modes": c.get("custom_modes", {}), "owner": c.get("owner_name", ""), "name": c["assistant_name"], "title": c["user_title"], "version": config_mod.VERSION,
                "theme": c["theme"], "brain": c["brain"], "speak": c["voice"]["speak_replies"],
                "safe_mode": c["safe_mode"], "lite": lite, "low": self._low_ram, "skip_boot": c.get("skip_boot", False),
                "has_key": bool(self._brain.cloud), "mic": self._recorder.available,
                "neural": self._speaker.neural_ok, "hotkey": self._cfg.get("hotkey") if self._hotkey.ok else None,
                "gaming": self._gaming.active, "game": self._gaming.game,
                "afk": getattr(self, "_root", None) and self._root.afk,
                "afk_note": getattr(self, "_root", None) and self._root.afk_note,
                "history": self._memory.recent(16), "facts": len(self._memory.facts),
                "boot_checks": self._boot_checks()}

    def _boot_checks(self):
        """Real system checks shown during the boot-up sequence."""
        out = []
        try:
            b = self._brain.status()
            labels = b.get("cloud", {}).get("labels", [])
            out.append(["Neural core", " + ".join(labels[:3]) or "local only", bool(labels) or b.get("local", {}).get("ok")])
            out.append(["Local brain", b.get("local", {}).get("model") or "offline", bool(b.get("local", {}).get("ok"))])
        except Exception:
            out.append(["Neural core", "unknown", False])
        out.append(["Long-term memory", f"{len(self._memory.facts)} facts", True])
        out.append(["Voice", "neural" if self._speaker.neural_ok else "Windows voice", True])
        out.append(["Microphone", "ready" if self._recorder.available else "not found", bool(self._recorder.available)])
        try:
            out.append(["Phone link", "online" if self._cfg.get("remote", {}).get("enabled") else "off",
                        bool(self._cfg.get("remote", {}).get("enabled"))])
            out.append(["Cloud sync", self._sync.status or ("on" if self._sync.enabled else "off"), bool(self._sync.enabled)])
        except Exception:
            pass
        try:
            hw = [h for h in life.homework() if not h.get("done")]
            out.append(["Homework", f"{len(hw)} due" if hw else "all clear", True])
        except Exception:
            pass
        try:
            out.append(["Jobs", f"{sum(1 for j in self._jobs.jobs if j['status'] in ('queued', 'waiting'))} queued", True])
        except Exception:
            pass
        return out

    def status(self):
        return self._brain.status()

    def meters(self):
        return self._brain.meters()

    def stats(self):
        try:
            import psutil
            vm = psutil.virtual_memory()
            disk = psutil.disk_usage(os.path.abspath(os.sep))
            net = psutil.net_io_counters()
            bat = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
            return {"cpu": psutil.cpu_percent(), "ram": vm.percent,
                    "ram_used": round(vm.used / 2**30, 1), "ram_total": round(vm.total / 2**30, 1),
                    "disk": disk.percent, "disk_free": round(disk.free / 2**30),
                    "procs": len(psutil.pids()), "net": net.bytes_recv + net.bytes_sent,
                    "uptime": int(time.time() - psutil.boot_time()),
                    "battery": round(bat.percent) if bat else None,
                    "plugged": bool(bat.power_plugged) if bat else None}
        except Exception:
            return {}

    # ---------------------------------------------------------------- conversation
    def send(self, text, autopilot=False):
        text = (text or "").strip()
        if not text:
            return False
        if text.lower().strip(" .!") in STOP_WORDS:
            self.stop()
            return True
        voice, self._voice_turn = self._voice_turn, False
        threading.Thread(target=self._process_voice if voice else self._process, args=(text, autopilot),
                         daemon=True).start()
        return True

    def _process_voice(self, text, autopilot=False):
        out = self._process(text, autopilot)
        if out[1] != "none" and not autopilot:
            self._followup = True
            if not self._speaker.enabled:
                threading.Timer(0.3, self._maybe_followup).start()
            else:
                threading.Timer(1.5, self._maybe_followup).start()   # in case nothing was spoken
        return out

    def autopilot(self, goal):
        tools.CTX["plan"] = {"steps": [], "current": 0, "done": False, "note": ""}
        self._emit("plan", **tools.CTX["plan"])
        return self.send(goal, autopilot=True)

    def stop(self):
        self._cancel.set()
        tools.CTX["cancel"].set()
        self._speaker.stop()
        self._emit("stopped")
        return True

    def ask(self, text, source="phone"):
        """Used by the phone/laptop remote: runs the request and returns the reply."""
        text = (text or "").strip()
        if not text:
            return {"reply": "", "tier": None}
        if text.lower().strip(" .!") in STOP_WORDS:
            self.stop()
            return {"reply": "Stopped.", "tier": "reflex"}
        self._emit("message", id=uuid.uuid4().hex[:8], role="user", text=("💻 " if source == "laptop" else "📱 ") + text)
        t0 = time.time()
        reply, tier, model = self._process(text, False, speak=False)
        cards = [c for t, c in getattr(self, "_cards", []) if t >= t0 and c]
        return {"reply": reply, "tier": tier, "model": model, "cards": cards}

    def _process(self, text, autopilot=False, speak=True):
        with self._busy:
            ev = threading.Event()               # a fresh stop button for every task — one click always works
            self._cancel = ev
            tools.CTX["cancel"] = ev
            mid = uuid.uuid4().hex[:8]
            self._emit("state", state="thinking")
            self._emit("stream_start", id=mid)
            buf, last = [], [time.time()]
            speech = SentenceStream(self._speaker.say if speak else (lambda *_: None))
            self._ack = {"open": bool(speak), "t": time.time()}   # say "One moment, sir." as soon as real work starts

            def flush():
                if buf:
                    self._emit("delta", id=mid, text="".join(buf))
                    buf.clear()
                last[0] = time.time()

            def on_delta(chunk):
                if ev.is_set():
                    raise Cancelled()
                self._ack["open"] = False
                buf.append(chunk)
                speech.feed(chunk)
                if time.time() - last[0] > 0.06:
                    flush()

            def think():
                tools.TL.ev = ev
                hit = skillbook.slash(text) if text.strip().startswith("/") else None
                if hit:                                  # /skillname input → run that skill directly
                    on_delta(hit[1])
                    return hit[1], "skill", hit[0]
                if self._link.enabled and self._link.online and not autopilot:
                    try:                       # laptop: hand it to the gaming PC — one brain, one conversation
                        self._emit("status", text="asking your gaming PC…")
                        out = self._link.ask(text)
                        on_delta(out[0])
                        threading.Thread(target=self._link.sync_history, daemon=True).start()
                        return out
                    except Cancelled:
                        raise
                    except Exception:
                        pass
                return self._brain.handle(text, on_delta, ev, autopilot)

            try:
                # the thinking runs on its own thread so Stop works INSTANTLY — even mid-reply or mid-tool
                box = {}

                def work():
                    try:
                        box["r"] = think()
                    except BaseException as e:
                        box["e"] = e
                th = threading.Thread(target=work, daemon=True)
                th.start()
                while th.is_alive() and not ev.wait(0.15):
                    pass
                if ev.is_set():
                    raise Cancelled()
                if "e" in box:
                    raise box["e"]
                reply, tier, model = box["r"]
                flush()
                self._emit("stream_end", id=mid, text=reply, tier=tier, model=model)
                if speak and not speech.flush():
                    self._speaker.say(reply)
                if autopilot:
                    self._push.send(f"Mission complete: {reply[:300]}", "ORION Autopilot")
            except Cancelled:
                buf.clear()
                self._speaker.stop()
                reply, tier, model = "Stopped.", "none", None
                self._emit("stream_end", id=mid, text=None, tier="none", model=None, stopped=True)
            except Exception as e:
                log.exception("handle failed")
                reply, tier, model = f"Something went wrong in my core: {e}", "none", None
                self._emit("stream_end", id=mid, text=reply, tier="none", model=None)
            self._emit("state", state="idle")
            return reply, tier, model

    def confirm_reply(self, cid, ok):
        p = self._pending.get(cid)
        if p:
            p["ok"] = bool(ok)
            p["event"].set()
        return True

    def audio_failed(self, text):
        """The interface couldn't play neural audio -> use the Windows voice instead."""
        threading.Thread(target=self._speaker.offline_say, args=(text,), daemon=True).start()
        return True

    # ---------------------------------------------------------------- voice in
    def mic_start(self):
        """Tap the mic: ORION listens until you've finished talking (tap again to send early)."""
        if self._ears.active:
            self._ears.finish()
            return True
        if not self._ears.available:
            self._emit("toast", level="warn", text="Microphone support isn't installed (sounddevice) — run 1_SETUP.bat.")
            return False
        if not self._brain.stt_chain:
            self._emit("toast", level="warn", text="Voice input needs a free speech key (Cloudflare or Groq) — add one in Settings.")
            return False
        self._followup = False
        threading.Thread(target=self._listen_session, daemon=True).start()
        return True

    def mic_level(self):
        return self._ears.level if self._ears.active else 0

    def mic_stop(self):
        self._ears.finish()
        return ""

    def mic_cancel(self):
        self._dictating = False
        self._ears.cancel()
        self._followup = False
        return True

    # ---------------------------------------------------------------- controls
    def set_brain(self, mode):
        if mode in ("auto", "cloud", "local"):
            self._cfg["brain"] = mode
            config_mod.save(self._cfg)
        return self._brain.status()

    def set_theme(self, theme):
        tools.set_theme(theme)
        return theme

    def mode_custom(self, b):
        """Make your own mode: name, colour, personality/job."""
        key = re.sub(r"[^a-z0-9]", "", (b.get("name") or "").lower())[:20]
        if key:
            self._cfg.setdefault("custom_modes", {})[key] = {"label": b.get("name", key).strip()[:24],
                                                            "colour": b.get("colour") or "#ff8bd1",
                                                            "persona": (b.get("persona") or "").strip()[:600],
                                                            "groups": ["life", "web", "browser", "memory"]}
            config_mod.save(self._cfg)
        return self._cfg.get("custom_modes", {})

    def toggle_speak(self):
        v = self._cfg["voice"]
        v["speak_replies"] = not v.get("speak_replies", True)
        config_mod.save(self._cfg)
        if not v["speak_replies"]:
            self._speaker.stop()
        return v["speak_replies"]

    def preview_voice(self, voice):
        self._speaker.stop()
        t = self._cfg["user_title"]
        self._speaker.say(f"Good evening, {t}. This is how I'll sound. All systems are at your disposal.",
                          voice=voice, force=True)
        return True

    def undo(self):
        r = self._toolbox.run("undo_last_change", {})
        self._emit("toast", level="info", text=r)
        return r

    def get_settings(self):
        c = self._cfg
        return {"name": c["assistant_name"], "title": c["user_title"], "owner": c.get("owner_name", ""),
                "about": c.get("about_me", ""),
                "local_vision": c["local"].get("vision_model", ""),
                "providers": [{"id": p["id"], "label": p["label"], "key": p.get("api_key", ""),
                               "keys": len([k for k in str(p.get("api_key", "") or "").replace(",", " ").split() if k]),
                               "needs_account": "account" in p, "account": p.get("account", ""),
                               "key_url": p.get("key_url", "")} for p in c["providers"]],
                "local_model": c["local"]["model"], "speak": c["voice"]["speak_replies"],
                "engine": c["voice"]["engine"], "voice": c["voice"]["neural_voice"],
                "voices": config_mod.NEURAL_VOICES, "safe_mode": c["safe_mode"],
                "fullscreen": c["fullscreen"], "visuals": c["visuals"], "skip_boot": c.get("skip_boot", False),
                "auto_mode": c.get("auto_mode", True), "per_mode": c["voice"].get("per_mode", True),
                "custom_modes": c.get("custom_modes", {}),
                "hud": c.get("hud", {"enabled": False, "monitor": "auto", "auto_open": False, "main_monitor": 1}),
                "automation": {"auto_plan": c.get("brief", {}).get("auto_plan", True),
                               "auto_book": c.get("brief", {}).get("auto_book", True),
                               "checkin": c.get("checkin", {}).get("enabled", True),
                               "clipfactory": c.get("clipfactory", {}).get("enabled", False),
                               "backup": c.get("backup", {}).get("enabled", True),
                               "auto_restart": c.get("watchdog", {}).get("auto_restart", True),
                               "jots": c.get("jots", {}).get("auto_file", True)},
                "monitors": self.list_monitors()}

    def save_settings(self, s):
        c = self._cfg
        c["assistant_name"] = (s.get("name") or "ORION").strip()[:24]
        c["user_title"] = (s.get("title") or "sir").strip()[:24]
        keys = s.get("keys") or {}
        accounts = s.get("accounts") or {}
        for p in c["providers"]:
            if p["id"] in keys:
                p["api_key"] = (keys[p["id"]] or "").strip()
            if "account" in p and p["id"] in accounts:
                p["account"] = (accounts[p["id"]] or "").strip()
        if (s.get("local_model") or "").strip():
            c["local"]["model"] = s["local_model"].strip()
        c["local"]["vision_model"] = (s.get("local_vision") or "").strip()
        if (s.get("owner") or "").strip():
            c["owner_name"] = s["owner"].strip()[:30]
        if "about" in s:
            c["about_me"] = (s.get("about") or "").strip()[:600]
        v = c["voice"]
        v["speak_replies"] = bool(s.get("speak"))
        v["engine"] = s.get("engine") if s.get("engine") in ("neural", "offline") else "neural"
        v["neural_voice"] = s.get("voice") or v["neural_voice"]
        c["safe_mode"] = bool(s.get("safe_mode"))
        c["fullscreen"] = bool(s.get("fullscreen"))
        c["skip_boot"] = bool(s.get("skip_boot"))
        if "auto_mode" in s:
            c["auto_mode"] = bool(s["auto_mode"])
        if "per_mode" in s:
            v["per_mode"] = bool(s["per_mode"])
        nv = s.get("visuals") if s.get("visuals") in ("auto", "full", "lite") else "auto"
        if nv != c.get("visuals"):
            c.pop("auto_lite", None)                 # choosing visuals by hand resets the automatic smooth mode
        c["visuals"] = nv
        h = s.get("hud")
        if isinstance(h, dict):                          # v8.9: HUD + display preferences
            hc = c.setdefault("hud", {})
            if "enabled" in h:
                hc["enabled"] = bool(h["enabled"])
            if "auto_open" in h:
                hc["auto_open"] = bool(h["auto_open"])
            if "monitor" in h:
                m = h["monitor"]
                hc["monitor"] = int(m) if str(m).isdigit() else "auto"
            if "main_monitor" in h:
                try:
                    hc["main_monitor"] = int(h["main_monitor"])
                    self._move_main_to(hc["main_monitor"])
                except Exception:
                    pass
        a = s.get("automation")
        if isinstance(a, dict):                          # v8.24: automation & safety toggles
            if "auto_plan" in a:
                c.setdefault("brief", {})["auto_plan"] = bool(a["auto_plan"])
            if "auto_book" in a:
                c.setdefault("brief", {})["auto_book"] = bool(a["auto_book"])
            if "checkin" in a:
                c.setdefault("checkin", {})["enabled"] = bool(a["checkin"])
            if "clipfactory" in a:
                c.setdefault("clipfactory", {})["enabled"] = bool(a["clipfactory"])
            if "backup" in a:
                c.setdefault("backup", {})["enabled"] = bool(a["backup"])
            if "auto_restart" in a:
                c.setdefault("watchdog", {})["auto_restart"] = bool(a["auto_restart"])
            if "jots" in a:
                c.setdefault("jots", {})["auto_file"] = bool(a["jots"])
        config_mod.save(c)
        try:                                             # apply start/stop for the background workers right away
            if c.get("clipfactory", {}).get("enabled"):
                clipfactory.start()
            if c.get("backup", {}).get("enabled"):
                backup.start_if_enabled()
        except Exception:
            pass
        self._brain.reload_providers()
        return self.init()

    def _move_main_to(self, n):
        """Move ORION's main window onto display n (1-based), if that monitor exists."""
        import webview
        try:
            screens = list(webview.screens)
            i = int(n) - 1
            if self._window and 0 <= i < len(screens):
                s = screens[i]
                self._window.move(int(getattr(s, "x", 0) or 0), int(getattr(s, "y", 0) or 0))
        except Exception:
            pass

    # ---------------------------------------------------------------- schedule / skills / gaming panels
    def schedule_get(self, days=14):
        out = []
        for o in schedule.upcoming(int(days)):
            out.append({"id": o["id"], "title": o["title"], "date": o["at"].strftime("%Y-%m-%d"),
                        "day": o["at"].strftime("%a %d %b"), "time": o["at"].strftime("%H:%M"),
                        "until": o["until"].strftime("%H:%M"), "repeat": o.get("repeat", "none"),
                        "busy": o.get("busy", False), "with": o.get("with", ""),
                        "type": o.get("type", "event"), "location": o.get("location", "")})
        b = schedule.busy_now()
        return {"items": out, "busy": b["title"] if b else None}

    def schedule_week(self, start=None, days=7):
        import datetime as _dt
        d = _dt.date.fromisoformat(start) if start else _dt.date.today()
        from core import daily as _daily
        return {"events": schedule.week(d, int(days)), "start": d.isoformat(), "day": _daily.day_cfg(self._cfg),
                "timetable": scholar._load().get("timetable", {})}

    def schedule_move(self, eid, start, duration=None):
        return bool(schedule.move_event(eid, start, duration))

    def schedule_add(self, e):
        try:
            schedule.add_event(e.get("title") or "Event", f"{e.get('date')} {e.get('time') or '12:00'}",
                               int(e.get("duration") or 60), e.get("repeat") or "none", 10,
                               bool(e.get("busy")), e.get("with") or "")
            return True
        except Exception as ex:
            self._emit("toast", level="warn", text=str(ex))
            return False

    def schedule_remove(self, eid):
        schedule.remove_event(eid)
        return True

    def skills_get(self):
        return skills.all_skills()

    def skill_toggle(self, name, on):
        skills.set_enabled(name, on)
        return True

    def skill_remove(self, name):
        return skills.skill_delete(name)

    def gaming_toggle(self):
        if self._gaming.active:
            self._gaming.exit()
        else:
            self._gaming.enter("manual", manual=True)
        return self._gaming.active

    def plan_get(self):
        return tools.CTX.get("plan") or {"steps": [], "current": 0, "done": False, "note": ""}

    def projects_open(self):
        from core.paths import PROJECTS_DIR
        webbrowser.open(PROJECTS_DIR)
        return True

    # ---------------------------------------------------------------- Root panel
    def root_state(self):
        r = self._root
        return {"running": bool(root.root_window(launch=False)) if os.name == "nt" else False,
                "afk": r.afk, "note": r.afk_note, "status": r.status, "queue": len(r.queue),
                "settings": self._cfg.get("root", {}), "log": root.recent_log(40)}

    def root_check(self):
        def run():
            r = self._toolbox.run("root_check_messages", {})
            self._emit("toast", level="info", text="Root checked.")
            self._emit("root_text", text=r)
        threading.Thread(target=run, daemon=True).start()
        return True

    def root_afk(self, on, note=""):
        return tools.REGISTRY["root_afk"]["fn"](on=bool(on), note=note or "")

    def root_settings(self, s):
        rc = self._cfg.setdefault("root", {})
        for k in ("enabled", "watch", "gaming_autoreply"):
            if k in s:
                rc[k] = bool(s[k])
        if s.get("gaming_reply") in ("instant", "queue"):
            rc["gaming_reply"] = s["gaming_reply"]
        if s.get("owner_name"):
            self._cfg["owner_name"] = s["owner_name"][:30]
        config_mod.save(self._cfg)
        return True

    # ---------------------------------------------------------------- Studio panel
    def studio_pick(self):
        import webview
        r = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=(
            "Videos (*.mp4;*.mkv;*.mov;*.webm;*.avi;*.flv)", "All files (*.*)"))
        return r[0] if r else ""

    def studio_run(self, action, path):
        prompts = {"autocut": f"Use video_autocut on {path}", "captions": f"Use video_captions on {path}",
                   "shorts": f"Use video_shorts on {path} and make 3 shorts",
                   "metadata": f"Use video_metadata on {path}", "info": f"Use video_info on {path}"}
        if action not in prompts:
            return False
        tool = {"autocut": "video_autocut", "captions": "video_captions", "shorts": "video_shorts",
                "metadata": "video_metadata", "info": "video_info"}[action]

        def run():
            self._cancel.clear()
            self._emit("state", state="thinking")
            self._emit("message", id=uuid.uuid4().hex[:8], role="user", text=f"🎬 {action}: {os.path.basename(path)}")
            res = self._toolbox.run(tool, {"path": path})
            self._emit("message", id=uuid.uuid4().hex[:8], role="assistant", text=res, tier="reflex")
            self._emit("studio_done", action=action, result=res)
            self._emit("state", state="idle")
            self._push.send(f"Studio {action} finished: {res[:200]}", "ORION Studio")
        threading.Thread(target=run, daemon=True).start()
        return True

    # ---------------------------------------------------------------- Devices panel
    def devices_info(self):
        ex = extras_status()
        return {"extras": {"python": ex["python"], "frozen": ex["frozen"], "wake_err": ex["wake"],
                           "vid_err": ex["voice_id"], "installing": getattr(self, "_installing", False)},"remote": self._remote.info(), "remote_enabled": self._cfg.get("remote", {}).get("enabled", False),
                "ntfy": self._push.topic, "sync": {"enabled": self._sync.enabled, "status": self._sync.status,
                                                   "token": bool(self._cfg.get("sync", {}).get("github_token"))},
                "update": self._updater.latest, "version": config_mod.VERSION,
                "repo": self._cfg.get("update", {}).get("repo", ""),
                "wake": {"available": self._wake.available, "enabled": self._cfg.get("wake", {}).get("enabled", False),
                         "running": self._wake.running, "error": self._wake.error,
                         "phrase": self._cfg.get("wake", {}).get("model", "hey_jarvis").replace("_", " ")},
                "voice_id": {"available": self._voice_id.available, "enrolled": self._voice_id.print is not None,
                             "enabled": self._cfg.get("voice_id", {}).get("enabled", False)}}

    def devices_action(self, action, value=None):
        c = self._cfg
        try:
            if action == "remote_on":
                c.setdefault("remote", {})["enabled"] = True
                self._remote.start()
            elif action == "remote_off":
                c.setdefault("remote", {})["enabled"] = False
                self._remote.stop()
            elif action == "new_pin":
                c["remote"]["pin"] = ""
                self._remote.ensure_pin()
            elif action == "push_on":
                self._push.enable()
                self._push.send("ORION push notifications are working, sir.", "ORION", 4, "white_check_mark")
            elif action == "push_off":
                c["notify"]["ntfy_topic"] = ""
            elif action == "push_test":
                self._push.send("Test notification from ORION.", "ORION", 4, "bell")
            elif action == "sync_token":
                c.setdefault("sync", {})["github_token"] = (value or "").strip()
                config_mod.save(c)
                if value:
                    self._sync.sync_now()
            elif action == "sync_now":
                self._sync.sync_now()
            elif action == "update_check":
                if not self._updater.check():
                    self._emit("toast", level="info", text=f"ORION {config_mod.VERSION} is up to date.")
            elif action == "update_install":
                threading.Thread(target=self._do_update, daemon=True).start()
            elif action == "install_extras":
                self._install_extras(bool(value))
            elif action == "wake_on":
                c.setdefault("wake", {})["enabled"] = True
                if not self._wake.start() and not self._wake.available:
                    raise RuntimeError("Wake word needs the voice extras — run 4_INSTALL_VOICE_EXTRAS.bat.")
            elif action == "wake_off":
                c.setdefault("wake", {})["enabled"] = False
                self._wake.stop()
            elif action == "voiceid_on":
                c.setdefault("voice_id", {})["enabled"] = True
            elif action == "voiceid_off":
                c.setdefault("voice_id", {})["enabled"] = False
            config_mod.save(c)
        except Exception as e:
            self._emit("toast", level="warn", text=str(e))
        return self.devices_info()

    def _do_update(self):
        def say(m):
            log.info("update: %s", m)
            self._emit("toast", level="info", text=m)
            self._emit("status", text=m)
        try:
            self._emit("state", state="thinking")
            self._updater.install(say)
            time.sleep(1.5)
            self.quit()
        except Exception as e:
            log.exception("update failed")
            self._emit("state", state="idle")
            self._emit("message", id=uuid.uuid4().hex[:8], role="system",
                       text=f"Update failed: {e}\n\nManual fix: download the ORION zip from "
                            f"github.com/Kiyan12121/orion/releases/latest, close ORION, unzip it over your "
                            f"ORION folder (Replace all), then open ORION from the Desktop shortcut.")

    def _install_extras(self, voice_id=False):
        """Installs the voice extras into the EXACT Python ORION is running on (fixes 'not installed'
        when the .bat used a different Python)."""
        import subprocess
        if extras_status()["frozen"]:
            raise RuntimeError("ORION.exe can't use the voice extras — launch from the Desktop shortcut.")
        py = sys.executable.replace("pythonw.exe", "python.exe")
        pkgs = [["openwakeword", "onnxruntime", "sounddevice"]]
        if voice_id:
            pkgs += [["torch", "--index-url", "https://download.pytorch.org/whl/cpu"],
                     ["webrtcvad-wheels", "librosa", "scipy"], ["resemblyzer", "--no-deps"]]

        def run():
            self._installing = True
            self._emit("toast", level="info", text="Installing voice extras… (a few minutes)")
            log_lines = []
            for p in pkgs:
                r = subprocess.run([py, "-m", "pip", "install", *p], capture_output=True, text=True,
                                   creationflags=0x08000000 if os.name == "nt" else 0)
                log_lines.append((r.stdout + r.stderr)[-1500:])
                if r.returncode != 0:
                    self._installing = False
                    log.error("extras install failed: %s", log_lines[-1])
                    self._emit("toast", level="warn", text=f"Install failed on {p[0]} — details in data/orion.log")
                    self._emit("devices_changed")
                    return
            try:
                import openwakeword
                openwakeword.utils.download_models([self._cfg.get("wake", {}).get("model", "hey_jarvis")])
            except Exception as e:
                log.warning("wake model download: %s", e)
            self._installing = False
            import importlib
            importlib.invalidate_caches()
            self._emit("toast", level="info", text="Voice extras installed ✓")
            self._emit("devices_changed")
        threading.Thread(target=run, daemon=True).start()

    def voice_enroll(self):
        """Records 3 short clips of the user's voice for Voice ID."""
        if not self._voice_id.available:
            self._emit("toast", level="warn", text="Voice ID needs the voice extras — run 4_INSTALL_VOICE_EXTRAS.bat.")
            return False

        def run():
            import numpy as np
            lines = ["ORION, open my schedule and tell me what's on today.",
                     "Turn the volume down and check my messages on Root.",
                     "This is my voice — only listen to me."]
            clips = []
            for i, line in enumerate(lines, 1):
                self._emit("enroll", step=i, line=line)
                time.sleep(1.2)
                self._recorder.start()
                time.sleep(4.5)
                wav = self._recorder.stop()
                if wav:
                    import io as _io
                    import wave as _wave
                    with _wave.open(_io.BytesIO(wav)) as w:
                        clips.append(np.frombuffer(w.readframes(w.getnframes()), dtype="int16"))
            try:
                self._voice_id.enroll(clips)
                self._cfg.setdefault("voice_id", {})["enabled"] = True
                config_mod.save(self._cfg)
                self._emit("enroll", step=0, line="Voice learned. I'll only respond to you now.")
            except Exception as e:
                self._emit("enroll", step=-1, line=str(e))
        threading.Thread(target=run, daemon=True).start()
        return True

    # ---------------------------------------------------------------- used by the phone remote
    def remote_state(self):
        b = schedule.busy_now()
        today = [o for o in schedule.upcoming(1) if o["at"].strftime("%Y-%m-%d") == time.strftime("%Y-%m-%d")]
        nxt = schedule.upcoming(7)[:1]
        cards = [{**c, "t": t} for t, c in getattr(self, "_cards", [])[-6:] if c and c.get("kind") not in ("image",)]
        return {"cards": cards, "name": self._cfg["assistant_name"], "theme": self._cfg["theme"], "brain": self._cfg["brain"],
                "busy": self._busy.locked(), "gaming": self._gaming.active, "game": self._gaming.game,
                "afk": self._root.afk, "busy_now": b["title"] if b else None,
                "next": f"{nxt[0]['title']} · {nxt[0]['at']:%a %H:%M}" if nxt else None,
                "today": [{"time": o["at"].strftime("%H:%M"), "title": o["title"]} for o in today],
                "version": config_mod.VERSION, "title": self._cfg.get("user_title", "sir"),
                "jobs_active": sum(1 for j in self._jobs.jobs if j["status"] in ("queued", "running", "waiting")),
                "job_running": (self._jobs.current or {}).get("title"),
                "phone_actions": phone.take(),
                "want_cam": bool(self._gestures.gc.get("enabled")) and not self._gestures.on,
                "stats": self.stats(), "root_unread": sum(1 for e in root.recent_log(20) if e["kind"] == "received")}

    def remote_action(self, action, value=None):
        if action == "stop":
            self.stop()
            return "Stopped."
        if action == "afk":
            return self.root_afk(not self._root.afk)
        if action == "gaming":
            return "Gaming Mode on." if self.gaming_toggle() else "Gaming Mode off."
        if action == "lock":
            return self._toolbox.run("lock_pc", {})
        if action == "theme" and value:
            return self.set_theme(value)
        simple = {"vol_up": ("media", {"action": "volume_up", "steps": 3}), "vol_down": ("media", {"action": "volume_down", "steps": 3}),
                  "mute": ("media", {"action": "mute"}), "play": ("media", {"action": "play_pause"}),
                  "next": ("media", {"action": "next"}), "prev": ("media", {"action": "previous"}),
                  "screenshot": ("save_screenshot", {}), "sleep": ("power", {"action": "sleep"}),
                  "restart": ("power", {"action": "restart"}), "shutdown": ("power", {"action": "shutdown"})}
        if action in simple:
            t, a = simple[action]
            return self._toolbox.run(t, a)
        if action == "open" and value:
            return self._toolbox.run("open_app", {"name": value})
        if action == "report":
            return self._shift.morning_report()
        if action == "routine" and value:
            self._shift.run_builtin(value)
            return f"Running {value}."
        return "Unknown action."

    def screen_jpeg(self):
        try:
            import io
            import pyautogui
            img = pyautogui.screenshot()
            img.thumbnail((1280, 1280))
            buf = io.BytesIO()
            img.convert("RGB").save(buf, "JPEG", quality=70)
            return buf.getvalue()
        except Exception:
            return None

    def remote_get(self, path):
        if path.startswith("/api/jobs/"):
            j = self._jobs.get(path.split("/")[3])
            if not j:
                raise KeyError(path)
            return j
        if path == "/api/jobs":
            return {"jobs": self._jobs.list(40)}
        if path == "/api/schedule":
            return self.schedule_get(14)
        if path.startswith("/api/week"):
            return self.schedule_week()
        if path == "/api/routines":
            return self._shift.listing()
        if path == "/api/root":
            return {"afk": self._root.afk, "note": self._root.afk_note, "log": root.recent_log(30)}
        if path == "/api/stats":
            return {**self.stats(), "meters": self._brain.meters()}
        if path == "/api/history":
            return {"turns": self._memory.recent_full(60), "device": "pc"}
        if path == "/api/wake":
            return {"actions": phone.wake(), "title": self._cfg.get("user_title", "sir")}
        if path == "/api/clip":
            try:
                import pyperclip
                return {"text": pyperclip.paste()[:20000]}
            except Exception:
                return {"text": ""}
        if path == "/api/calls":
            return calls.settings(self._cfg)
        if path == "/api/scholar":
            return self.scholar_get()
        if path.startswith("/api/scholar/paper/"):
            return self.scholar_paper(path.rsplit("/", 1)[1])
        if path == "/api/live":
            lv = getattr(self, "_live", None)
            return lv if lv and time.time() - lv["t"] < 120 else {"img": None}
        if path == "/api/morning":
            pk = daily.load_pack() or {}
            if pk.get("date", "") <= time.strftime("%Y-%m-%d"):
                pk = daily.morning_pack(self._cfg)
            return pk
        if path == "/api/autonomy":
            return self.autonomy_get()
        simple = {"/api/local": self.globe_local, "/api/local_map": self.globe_local_map, "/api/skilllib": self.skilllib_get, "/api/plus": self.plus_get, "/api/life": self.life_get, "/api/health": self.health_get, "/api/study": self.study_get, "/api/ventures": self.ventures_get,
                  "/api/gaming": self.gaming_get, "/api/brain": self.brain_get, "/api/streams": self.streams_get,
                  "/api/automations": self.automations_get,
                  "/api/look": lambda: {"skin": self._cfg.get("ui", {}).get("skin", "core"), "glance": self.look_data(),
                                        "ghost": bool(getattr(self, "_ghosted", None))}}
        if path.split("?")[0] in simple:
            return simple[path.split("?")[0]]()
        if path.startswith("/api/study/cards"):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(path).query)
            return {"cards": self.study_cards((q.get("deck") or [""])[0])}
        raise KeyError(path)

    def remote_post(self, path, body):
        if path == "/api/jobs":
            j = self._jobs.add(body.get("text", ""), source="phone", heavy=bool(body.get("heavy")),
                               autopilot=bool(body.get("autopilot", True)))
            return j
        if path.startswith("/api/jobs/") and path.endswith("/cancel"):
            return {"ok": self._jobs.cancel(path.split("/")[3])}
        if path == "/api/jobs/clear":
            self._jobs.clear_done()
            return {"ok": True}
        if path == "/api/schedule":
            return {"ok": self.schedule_add(body)}
        if path == "/api/schedule/remove":
            return {"ok": self.schedule_remove(body.get("id"))}
        if path == "/api/routines":
            return self.routines_action(body)
        if path == "/api/call":
            return self.call_turn(body.get("text", ""), body.get("first", False))
        if path == "/api/tts":
            return {"audio": self._tts(body.get("text", ""))}
        if path == "/api/clip":
            try:
                import pyperclip
                pyperclip.copy(body.get("text", ""))
                self._emit("toast", level="info", text="📋 Clipboard received from your phone.")
                return {"ok": True}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        if path == "/api/calls":
            return self.calls_save(body)
        if path == "/api/study/mark":
            return {"ok": self.study_mark(body.get("deck"), int(body.get("i", 0)), body.get("ok"))}
        if path == "/api/study/make":
            return {"ok": self.study_make(body.get("topic", ""), body.get("notes", ""), int(body.get("count", 12)))}
        if path == "/api/study":
            return self.study_action(body)
        if path == "/api/ventures":
            return self.ventures_action(body)
        if path == "/api/brain":
            return self.brain_action(body)
        if path == "/api/gaming":
            return self.gaming_set(body)
        if path == "/api/streams":
            return self.streams_action(body)
        if path == "/api/automations":
            return self.automations_action(body)
        if path == "/api/clipnow":
            return {"result": self.clip_now()}
        if path == "/api/life":
            return self.life_action(body)
        if path == "/api/autonomy":
            return self.autonomy_set(body)
        if path == "/api/scholar":
            if body.get("action") in ("paper", "mark", "plan", "topics"):     # phone: wait for the result
                fn = {"paper": lambda: scholar.make_paper(body.get("subject", ""), body.get("topics", ""), body.get("marks", 30)),
                      "mark": lambda: scholar.mark_paper(body.get("id"), body.get("answers") or {}, body.get("photos") or [],
                                                         body.get("minutes")),
                      "plan": lambda: scholar.revision_plan(14, 60, 120),
                      "topics": lambda: scholar.gen_topics(body.get("name", ""))}[body["action"]]
                return {"result": fn()}
            return self.scholar_action(body)
        if path == "/api/plus":
            return self.plus_action(body)
        if path == "/api/skilllib":
            return self.skilllib_run(body.get("name", ""), body.get("text", ""))
        if path == "/api/history":
            n = self._memory.merge_turns(body.get("turns", []))
            if n:
                self._emit("history_merged", count=n)
            return {"turns": self._memory.recent_full(60), "merged": n}
        if path == "/api/health/fix":
            return {"ok": self.health_fix(body.get("id", ""))}
        raise KeyError(path)

    def file_drop(self, name, raw):
        """Phone -> PC file drop: saved to Downloads\\ORION Drop."""
        name = re.sub(r"[^\w.\- ]", "_", os.path.basename(name or "file"))[:120] or "file"
        folder = os.path.join(os.path.expanduser("~"), "Downloads", "ORION Drop")
        os.makedirs(folder, exist_ok=True)
        fp = os.path.join(folder, name)
        base, ext = os.path.splitext(fp)
        n = 1
        while os.path.exists(fp):
            fp = f"{base} ({n}){ext}"
            n += 1
        with open(fp, "wb") as f:
            f.write(raw)
        self._emit("toast", level="info", text=f"📁 {os.path.basename(fp)} arrived from your phone.")
        return {"ok": True, "path": fp}

    def link_get(self):
        return {**{k: v for k, v in self._link.lc.items() if k != "pin"}, "has_pin": bool(self._link.lc.get("pin")),
                "online": self._link.online, "device": __import__("core.memory", fromlist=["DEVICE"]).DEVICE}

    def link_set(self, b):
        lc = self._link.lc
        if "addr" in b:
            lc["addr"] = (b.get("addr") or "").strip()
        if b.get("pin"):
            lc["pin"] = str(b["pin"]).strip()
        if "enabled" in b:
            lc["enabled"] = bool(b["enabled"])
        config_mod.save(self._cfg)
        return self.link_get()

    def autonomy_get(self):
        from core import autonomy as amod
        a = self._autonomy.ac
        return {**a, "log": amod.recent(40), "day": daily.day_cfg(self._cfg)}

    def autonomy_set(self, b):
        a = self._autonomy.ac
        for k in ("enabled",):
            if k in b:
                a[k] = bool(b[k])
        for k in ("idle_minutes", "every_minutes", "tasks_per_run"):
            if k in b:
                a[k] = max(1, int(b[k]))
        if b.get("run_now"):
            self._autonomy.run(0, "you asked")
        d = daily.day_cfg(self._cfg)
        for k in ("wake", "school_start", "school_end", "pc_off"):
            if b.get(k):
                d[k] = b[k]
        if "holiday" in b:
            d["holiday"] = bool(b["holiday"])
        config_mod.save(self._cfg)
        return self.autonomy_get()

    def calls_get(self):
        return calls.settings(self._cfg)

    def calls_save(self, b):
        c = calls.settings(self._cfg)
        for k in ("jobs", "reminders", "morning", "dms", "not_while_gaming"):
            if k in b:
                c[k] = bool(b[k])
        for k in ("quiet_from", "quiet_to"):
            if re.match(r"^\d{2}:\d{2}$", str(b.get(k, ""))):
                c[k] = b[k]
        config_mod.save(self._cfg)
        return c

    def call_me(self, reason=""):
        phone.push("call", reason=reason)
        return True

    def ring_phone(self):
        phone.push("ring")
        return True

    # ---------------------------------------------------------------- phone call mode
    def _tts(self, text):
        """Natural voice (same as the PC's) as base64 mp3 for the phone."""
        if not text or not self._speaker.neural_ok:
            return None
        try:
            import asyncio
            import base64
            from core.modes import voice as mode_voice
            mv, rate, pitch = mode_voice(self._cfg.get("theme", "standby"), self._cfg)
            audio = asyncio.run(self._speaker._neural(text[:900], mv, rate, pitch))
            return base64.b64encode(audio).decode() if audio else None
        except Exception:
            return None

    def call_turn(self, text, first=False):
        title = self._cfg.get("user_title", "sir")
        if first:
            reason = text.strip()
            hr = time.localtime().tm_hour
            g = "Morning" if hr < 12 else "Afternoon" if hr < 18 else "Evening"
            reply = f"{g}, {title}. {reason}" if reason else f"{g}, {title}. What can I do for you?"
        else:
            self._emit("message", id=uuid.uuid4().hex[:8], role="user", text=f"📞 {text}")
            reply, _tier, _model = self._process(
                "[PHONE CALL — the user is talking to you out loud on a voice call. Reply in 1-2 short spoken "
                "sentences, no lists, no markdown, no code.]\n" + text, False, speak=False)
        clean = re.sub(r"```.*?```", " ", reply, flags=re.S)
        clean = re.sub(r"[*_#`>]", "", clean)
        return {"reply": clean.strip(), "audio": self._tts(clean.strip())}

    # ---------------------------------------------------------------- Night Shift panel
    def jobs_get(self):
        return {"jobs": self._jobs.list(60)}

    def job_add(self, text, heavy=False):
        return self._jobs.add(text, source="pc", heavy=bool(heavy))

    def job_cancel(self, jid):
        return self._jobs.cancel(jid)

    def jobs_clear(self):
        self._jobs.clear_done()
        return True

    def routines_get(self):
        return self._shift.listing()

    def routines_action(self, b):
        a = b.get("action")
        if a == "toggle_builtin":
            self._shift.set_builtin(b["id"], on=b.get("on"))
        elif a == "time_builtin":
            self._shift.set_builtin(b["id"], hhmm=b.get("time"))
        elif a == "run":
            if b["id"] in __import__("core.routines", fromlist=["BUILTIN"]).BUILTIN:
                self._shift.run_builtin(b["id"])
            else:
                c = next((c for c in self._shift.ns["custom"] if c["id"] == b["id"]), None)
                if c:
                    self._jobs.add(c["prompt"], source="routine", title=f"⏰ {c['name']}", heavy=c.get("heavy", False))
        elif a == "add":
            self._shift.add_custom(b.get("name", ""), b.get("prompt", ""), b.get("time", "09:00"),
                                   b.get("days", "daily"), b.get("heavy", False))
        elif a == "remove":
            self._shift.remove_custom(b["id"])
        elif a == "toggle_custom":
            for c in self._shift.ns["custom"]:
                if c["id"] == b["id"]:
                    c["on"] = bool(b.get("on"))
            self._shift._persist()
        elif a == "settings":
            ns = self._shift.ns
            if "enabled" in b:
                ns["enabled"] = bool(b["enabled"])
            if b.get("idle_minutes"):
                ns["idle_minutes"] = max(1, int(b["idle_minutes"]))
            self._shift._persist()
        return self._shift.listing()

    def transcribe_bytes(self, raw):
        if not self._brain.stt_chain or not raw:
            return ""
        head = raw[:12]
        name, mime = ("speech.webm", "audio/webm")
        if head[:4] == b"OggS":
            name, mime = "speech.ogg", "audio/ogg"
        elif b"ftyp" in head:
            name, mime = "speech.m4a", "audio/mp4"
        elif head[:4] == b"RIFF":
            name, mime = "speech.wav", "audio/wav"
        try:
            return self._brain.transcribe(raw, name, mime, prompt=self._ears.vocab())
        except Exception:
            return ""

    def open_link(self, url):
        webbrowser.open(url)
        return True

    def memories(self):
        return [f["text"] for f in self._memory.facts]

    # ---------------------------------------------------------------- brain page (memory, shortcuts, habits)
    def brain_get(self):
        return {"facts": [{"i": i, "text": f["text"], "cat": f.get("cat", "fact"), "t": f.get("t", ""),
                           "src": f.get("src", "you")} for i, f in enumerate(self._memory.facts)],
                "shortcuts": learning.shortcuts(), "suggest": learning.suggestions(), "habits": learning.habits(),
                "local": self._brain.local.fast[0], "auto_learn": self._cfg.get("auto_learn", True), "archive": brain6.stats()}

    def brain_action(self, b):
        a = b.get("action")
        if a == "fact_add":
            self._memory.add_fact(b.get("text", ""), b.get("cat", "fact"))
        elif a == "fact_del":
            self._memory.remove(int(b.get("i", -1)))
        elif a == "short_add":
            learning.add_shortcut(b.get("phrase", ""), b.get("does", ""))
        elif a == "short_del":
            learning.remove_shortcut(b.get("phrase", ""))
        elif a == "auto_learn":
            self._cfg["auto_learn"] = bool(b.get("on"))
            config_mod.save(self._cfg)
        elif a == "learn_now":
            threading.Thread(target=lambda: self._emit(
                "toast", level="info", text=f"🧠 Learned {self._memory.learn_from_chat(self._brain)} new thing(s).")).start()
        return self.brain_get()

    def brain_graph(self):
        """Everything ORION holds — memory, reminders, money, skills, vitals — as one living graph."""
        nodes, links, seen = [], [], set()

        def add(nid, label, group, val=1, meta=""):
            if nid in seen:
                return nid
            seen.add(nid)
            nodes.append({"id": nid, "label": (str(label) or "")[:60], "group": group,
                          "val": round(float(val), 2), "meta": str(meta)[:90]})
            return nid

        def link(a, b):
            if a and b and a in seen and b in seen:
                links.append({"a": a, "b": b})

        add("orion", "ORION", "core", 9)
        for g, lbl in (("memory", "Memory"), ("reminders", "Reminders"), ("money", "Money"),
                       ("skills", "Skills"), ("shortcuts", "Reflexes"), ("system", "Vitals")):
            add("hub_" + g, lbl, g, 5)
            link("orion", "hub_" + g)

        try:
            for f in self.brain_get().get("facts", [])[:70]:
                nid = add("f%d" % f["i"], f["text"], "memory", 1 + (len(f["text"]) > 45), f.get("cat", ""))
                link("hub_memory", nid)
        except Exception:
            pass
        try:
            for n in list(reversed(life.notes()))[:22]:
                nid = add("nt%s" % n.get("id"), n.get("text", ""), "memory", 1, "note")
                link("hub_memory", nid)
        except Exception:
            pass
        try:
            for i, s in enumerate(learning.shortcuts()[:30]):
                nid = add("sc%d" % i, s.get("phrase", ""), "shortcuts", 2, "→ " + s.get("does", ""))
                link("hub_shortcuts", nid)
        except Exception:
            pass
        try:
            for e in self.schedule_get(21).get("items", [])[:30]:
                nid = add("ev%s" % e["id"], e["title"], "reminders", 2, (e.get("day", "") + " " + e.get("time", "")).strip())
                link("hub_reminders", nid)
        except Exception:
            pass
        try:
            for h in life.homework()[:25]:
                if h.get("done"):
                    continue
                nid = add("hw%s" % h["id"], "%s: %s" % (h.get("subject", ""), h.get("task", "")), "reminders", 2, "homework")
                link("hub_reminders", nid)
        except Exception:
            pass
        try:
            for v, amt in ventures.earn_summary().get("by_venture", [])[:12]:
                nid = add("ven_%s" % v, "%s · £%g" % (v, amt), "money", 2 + min(4, amt / 50.0), "venture")
                link("hub_money", nid)
        except Exception:
            pass
        try:
            for i, g in enumerate(money.goals()[:8]):
                name = g.get("name") or g.get("label") or g.get("venture") or "goal"
                nid = add("goal%d" % i, "%s · %d%%" % (name, g.get("pct", 0)), "money", 3, "goal")
                link("hub_money", nid)
        except Exception:
            pass
        try:
            for f in self.resell_get().get("stock", [])[:20]:
                nid = add("flip%s" % f["id"], f["item"], "money", 2, "flip £%g" % f.get("cost", 0))
                link("hub_money", nid)
        except Exception:
            pass
        try:
            sk = skills.all_skills()
            items = sk if isinstance(sk, list) else (sk.get("skills", []) if isinstance(sk, dict) else [])
            for i, s in enumerate(items[:26]):
                nm = s.get("name") if isinstance(s, dict) else str(s)
                nid = add("sk%d" % i, nm, "skills", 2, "skill")
                link("hub_skills", nid)
        except Exception:
            pass
        try:
            st = self.stats()
            for key, lbl in (("cpu", "CPU"), ("ram", "RAM"), ("disk", "Disk")):
                if key in st:
                    nid = add("sys_%s" % key, "%s %g%%" % (lbl, st[key]), "system", 2 + st[key] / 35.0, "live")
                    link("hub_system", nid)
            if st.get("battery") is not None:
                link("hub_system", add("sys_bat", "Battery %g%%" % st["battery"], "system", 2.5, "live"))
        except Exception:
            pass

        counts = {}
        for n in nodes:
            counts[n["group"]] = counts.get(n["group"], 0) + 1
        return {"nodes": nodes, "links": links, "counts": counts, "total": len(nodes)}

    # ---------------------------------------------------------------- ventures + gaming pages
    def ventures_get(self):
        return {"hq": ceo.hq(), "dev": ventures.dev_sync(self._jobs), "earn": ventures.earn_summary(), "goals": money.goals(),
                "crm": money.crm(), "followups": [x["id"] for x in money.crm_followups()], "stages": money.STAGES,
                "ideas": list(reversed(money.ideas()))[:20], "per_hour": money.per_hour(),
                "centre": money.centre(),
                "content": self._shift.ns["builtin"].get("content", {}).get("on", False)}

    def ventures_action(self, b):
        a = b.get("action")
        if a == "dev_add":
            try:
                ventures.dev_add(b.get("task", ""), b.get("project") or "Projects")
            except ValueError as e:
                self._emit("toast", level="warn", text=str(e))
        elif a == "dev_del":
            ventures.dev_remove(b.get("id"))
        elif a == "dev_now":
            ventures.queue_dev_tasks(self._jobs, [b.get("id")])
        elif a == "earn_add":
            ventures.earn_add(b.get("venture", "Other"), float(b.get("amount") or 0), b.get("note", ""), b.get("date") or None)
        elif a == "earn_del":
            ventures.earn_remove(b.get("id"))
        elif a == "spend_add":
            ceo.expense_add(b.get("venture", "Other"), float(b.get("amount") or 0), b.get("note", ""))
        elif a == "spend_del":
            ceo.expense_remove(b.get("id"))
        elif a == "followups":
            def fu():
                fp, n = ceo.draft_followups(self._brain)
                self._emit("toast", level="info", text=f"📨 {n} follow-up draft(s) saved to Documents › ORION Leads." if fp else "No leads need a follow-up right now.")
                if fp and os.name == "nt":
                    os.startfile(fp)
            threading.Thread(target=fu, daemon=True).start()
        elif a == "report":
            threading.Thread(target=lambda: self._notify(ceo.board_report(), important=False), daemon=True).start()
        elif a == "leads":
            self._toolbox.run("leads_find", {"business_type": b.get("type", ""), "area": b.get("area", ""),
                                             "offer": b.get("offer", "")})
        elif a == "content":
            self._shift.set_builtin("content", on=bool(b.get("on")))
        elif a == "goal":
            money.add_goal(b.get("name", "Goal"), float(b.get("target") or 0), b.get("by") or "2027-07-31", b.get("venture", ""))
        elif a == "goal_del":
            money._save(money.GOALS, [g for g in money._load(money.GOALS, []) if g["id"] != b.get("id")])
        elif a == "crm":
            money.crm_upsert(b.get("name", ""), b.get("stage", "lead"), note=b.get("note", ""), value=b.get("value"),
                             next=b.get("next", ""), next_date=b.get("next_date", ""))
        elif a == "crm_del":
            money._save(money.CRM, [x for x in money.crm() if x["id"] != b.get("id")])
        elif a == "idea":
            return self._bg(money.score_idea, "idea_scored", b.get("idea", ""))
        elif a == "hours":
            money.log_hours(b.get("venture", "Other"), int(b.get("minutes") or 0))
        elif a == "invoice":
            path, total, num = money.make_invoice(b.get("client", ""), b.get("items", []), int(b.get("due_days", 14)))
            try:
                os.startfile(path)
            except Exception:
                pass
            self._emit("toast", level="info", text=f"🧾 Invoice {num} — £{total:.2f}")
        elif a == "meeting":
            self._emit("message", id=uuid.uuid4().hex[:8], role="assistant", text=money.money_meeting_text(), tier="reflex")
        return self.ventures_get()

    def gaming_get(self):
        g = self._cfg.setdefault("gaming", {})
        live = {}
        if self._gaming.active:
            st = self.stats()
            live = {"cpu": st.get("cpu"), "ram": st.get("ram"), "mins": int((time.time() - self._gaming.started) // 60),
                    "clips": getattr(self._gaming, "session_clips", 0), "held": len(self._gaming.held),
                    "held_items": self._gaming.held[-5:], "doctor": getattr(self._gaming, "doctor_notes", [])[-3:]}
        return {**gaming_mod.game_stats(int(7)), "active": self._gaming.active, "live": live,
                "profiles": g.get("profiles", {}),
                "game": gaming_mod.nice_name(self._gaming.game) if self._gaming.active else None,
                "settings": {"auto": g.get("auto", True), "boost": g.get("boost", True),
                             "clip_buffer": g.get("clip_buffer", False), "break_every_min": g.get("break_every_min", 120),
                             "high_performance": g.get("high_performance", True),
                             "controller_talk": g.get("controller_talk", True),
                             "stealth_while_gaming": g.get("stealth_while_gaming", True)}}

    def gaming_set(self, b):
        g = self._cfg.setdefault("gaming", {})
        if "profile" in b:
            pr = b["profile"]
            g.setdefault("profiles", {})[pr["game"]] = {"open": pr.get("open", []), "close": pr.get("close", [])}
        if "profile_del" in b:
            g.setdefault("profiles", {}).pop(b["profile_del"], None)
        for k in ("auto", "boost", "clip_buffer", "high_performance", "controller_talk", "stealth_while_gaming"):
            if k in b:
                g[k] = bool(b[k])
        if "break_every_min" in b:
            g["break_every_min"] = max(0, int(b["break_every_min"] or 0))
        config_mod.save(self._cfg)
        return self.gaming_get()

    def clip_now(self):
        r = self._gaming.clip(30)
        self._emit("toast", level="info", text="🎬 " + r)
        return r

    # ---------------------------------------------------------------- scholar (Study 2.0)
    def scholar_get(self):
        o = scholar.overview()
        o["mistakes"] = scholar.mistakes_due(10)
        return o

    def scholar_paper(self, pid):
        return scholar.get_paper(pid)

    def _bg(self, fn, event, *a):
        def run():
            try:
                self._emit(event, ok=True, data=fn(*a))
            except Exception as e:
                self._emit(event, ok=False, error=str(e))
        threading.Thread(target=run, daemon=True).start()
        return True

    def scholar_action(self, b):
        a = b.get("action")
        if a == "subject":
            scholar.add_subject(b.get("name", ""), b.get("board", ""), b.get("target", ""))
            threading.Thread(target=scholar.gen_topics, args=(b.get("name", ""),), daemon=True).start()
        elif a == "subject_del":
            with scholar._lock:
                d = scholar._load()
                d["subjects"] = [x for x in d["subjects"] if x["name"] != b.get("name")]
                scholar._save(d)
        elif a == "topics":
            return self._bg(scholar.gen_topics, "scholar_topics", b.get("name", ""))
        elif a == "rate":
            scholar.rate_topic(b.get("subject", ""), b.get("topic", ""), b.get("rating", "amber"))
        elif a == "paper":
            return self._bg(scholar.make_paper, "exam_paper", b.get("subject", ""), b.get("topics", ""), b.get("marks", 30))
        elif a == "mark":
            return self._bg(scholar.mark_paper, "exam_marked", b.get("id"), b.get("answers") or {},
                            b.get("photos") or [], b.get("minutes"))
        elif a == "mistake":
            scholar.mistake_done(b.get("id"), bool(b.get("correct")))
        elif a == "timetable":
            scholar.set_timetable(b.get("day", ""), b.get("lessons", []))
        elif a == "plan":
            return self._bg(scholar.revision_plan, "revision_planned", int(b.get("days", 14)),
                            int(b.get("weekday", 60)), int(b.get("weekend", 120)))
        elif a == "tutor":
            self.send(f"Teach me {b.get('topic', '')}" + (f" ({b.get('subject')})" if b.get("subject") else ""))
        return self.scholar_get()

    # ---------------------------------------------------------------- study page
    def study_get(self):
        return study.overview()

    def study_cards(self, deck=""):
        return study.due_cards(deck or None, 30)

    def study_mark(self, deck, i, ok):
        study.mark(deck, i, bool(ok))
        return True

    def study_make(self, topic, notes="", count=12):
        def run():
            try:
                cards = study.make_cards(topic, notes, count)
                n = study.add_deck(topic.strip()[:60], cards)
                self._emit("study", ok=True, text=f"Made {len(cards)} cards — '{topic[:60]}' now has {n}.")
            except Exception as e:
                self._emit("study", ok=False, text=f"Couldn't make cards: {e}")
        threading.Thread(target=run, daemon=True).start()
        return True

    def study_action(self, b):
        a = b.get("action")
        if a == "focus":
            study.FOCUS.start(int(b.get("minutes", 25)), b.get("subject", ""), int(b.get("brk", 5)), b.get("total") or None)
        elif a == "unfocus":
            study.FOCUS.stop()
        elif a == "exam":
            study.exam_add(b.get("subject", ""), b.get("date", ""))
        elif a == "exam_del":
            with study._lock:
                d = study._load()
                d["exams"] = [e for e in d["exams"] if e["subject"] != b.get("subject")]
                study._save(d)
        elif a == "deck_del":
            with study._lock:
                d = study._load()
                d["decks"].pop(b.get("deck", ""), None)
                study._save(d)
        return study.overview()

    def clear_chat(self):
        self._memory.clear_history()
        return True

    def mini_toggle(self):
        """Mini mode: ORION shrinks to a small always-on-top orb in the corner (click it to talk)."""
        import webview
        if getattr(self, "_mini", None):
            try:
                self._mini.destroy()
            except Exception:
                pass
            self._mini = None
            if self._window:
                self._window.restore()
            return False
        x, y = 40, 40
        try:
            import ctypes
            x = ctypes.windll.user32.GetSystemMetrics(0) - 190
            y = ctypes.windll.user32.GetSystemMetrics(1) - 240
        except Exception:
            pass
        self._mini = webview.create_window("ORION mini", url=os.path.join(os.path.dirname(UI_PATH), "mini.html"),
                                           js_api=self, width=140, height=150, x=x, y=y, frameless=True,
                                           on_top=True, easy_drag=True, resizable=False, background_color="#02060b")
        if self._window:
            self._window.minimize()
        return True

    # ---------------------------------------------------------------- 7.0 quick bar (Alt+Space)
    def bar_toggle(self, on=None):
        import webview
        want = (not getattr(self, "_bar_open", False)) if on is None else bool(on)
        look = self._cfg.get("ui", {}).get("skin", "core")
        if want:
            if not getattr(self, "_bar", None):
                sw, sh = 1920, 1080
                try:
                    import ctypes
                    sw, sh = ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
                except Exception:
                    pass
                self._bar_pos = ((sw - 720) // 2, int(sh * .22))
                self._bar = webview.create_window("ORION bar", url=os.path.join(os.path.dirname(UI_PATH), "bar.html"), js_api=self,
                                                  width=720, height=74, x=self._bar_pos[0], y=self._bar_pos[1], frameless=True,
                                                  on_top=True, resizable=False, transparent=True, focus=True, background_color="#060e1c")
                self._bar_open = True
                threading.Timer(1.2, lambda: self._bar_event("bar_show", look=look)).start()
                return True
            self._bar_open = True
            try:
                self._bar.resize(720, 74)
                self._bar.show()
            except Exception:
                self._bar = None
                return self.bar_toggle(True)
            self._bar_event("bar_show", look=look)
        else:
            self._bar_open = False
            if getattr(self, "_bar", None):
                self._bar_event("bar_hide")
                try:
                    self._bar.hide()
                except Exception:
                    pass
        return self._bar_open

    def _bar_event(self, kind, **data):
        try:
            self._bar.evaluate_js(f"window.ui && window.ui.event({json.dumps({'kind': kind, **data})})")
        except Exception:
            pass

    def bar_size(self, h):
        try:
            self._bar.resize(720, max(74, min(480, int(h))))
        except Exception:
            pass
        return True

    def bar_open_full(self):
        self.bar_toggle(False)
        if self._window:
            try:
                self._window.show()
                self._window.restore()
            except Exception:
                pass
        return True

    def toggle_fullscreen(self):
        if self._window:
            self._window.toggle_fullscreen()
        return True

    # ---------------------------------------------------------------- 8.8 second-screen HUD
    def hud_toggle(self, on=None, monitor=None):
        """Open / close / move the ambient HUD on a second monitor. Returns {open, msg}."""
        import webview
        title = self._cfg.get("user_title", "sir")
        have = bool(getattr(self, "_hud", None))
        want = (not have) if on is None else bool(on)
        if not want:                                   # close
            self._hud_tele_stop.set()
            if have:
                try:
                    self._hud.destroy()
                except Exception:
                    pass
            self._hud = None
            self._cfg.setdefault("hud", {})["enabled"] = False
            try:
                config_mod.save(self._cfg)
            except Exception:
                pass
            return {"open": False, "msg": f"Taken the HUD off your second monitor, {title}."}
        if have:
            return {"open": True, "msg": "The HUD's already up on your second monitor."}
        window = monitor == "window"                    # v8.33: try it on one screen, in an ordinary window
        try:
            screens = [] if window else list(webview.screens)
        except Exception:
            screens = []
        hcfg = self._cfg.get("hud", {})
        want_mon = monitor if monitor is not None else hcfg.get("monitor", "auto")
        explicit = isinstance(want_mon, int) or (isinstance(want_mon, str) and str(want_mon).isdigit())
        main_i = hcfg.get("main_monitor")
        main_set = isinstance(main_i, int) or (isinstance(main_i, str) and str(main_i).isdigit())
        idx = target = None
        if len(screens) >= 2:
            if explicit:
                idx = min(max(int(want_mon) - 1, 0), len(screens) - 1)
            elif main_set:                              # auto = whichever screen isn't your main one
                mi = min(max(int(main_i) - 1, 0), len(screens) - 1)
                idx = next((j for j in range(len(screens)) if j != mi), len(screens) - 1)
            else:
                idx = len(screens) - 1                  # no main set yet — assume the secondary is last
            target = screens[idx]
        elif len(screens) == 1 and not explicit:
            return {"open": False,
                    "msg": f"I can only see one monitor, {title}. Settings, Second screen has a preview in a window."}
        hud_url = os.path.join(os.path.dirname(UI_PATH), "hud.html")
        kw = dict(js_api=self, fullscreen=True, background_color="#02050a", text_select=False)
        if window:
            kw.update(fullscreen=False, width=1100, height=640)
        try:
            if target is not None:
                self._hud = webview.create_window("ORION HUD", url=hud_url, screen=target, **kw)
            else:
                self._hud = webview.create_window("ORION HUD", url=hud_url, **kw)
        except TypeError:                              # older pywebview has no screen= kwarg — position by coords
            x = int(getattr(target, "x", 0) or 0)
            y = int(getattr(target, "y", 0) or 0)
            w = int(getattr(target, "width", 1920) or 1920)
            h = int(getattr(target, "height", 1080) or 1080)
            kw.pop("fullscreen", None)
            self._hud = webview.create_window("ORION HUD", url=hud_url, x=x, y=y, width=w, height=h,
                                              frameless=True, **kw)
        except Exception as e:                         # noqa: BLE001
            self._hud = None
            return {"open": False, "msg": f"Couldn't open the HUD window: {e}"}
        self._cfg.setdefault("hud", {})["enabled"] = not window
        try:
            config_mod.save(self._cfg)
        except Exception:
            pass
        self._hud_tele_stop.clear()
        threading.Thread(target=self._hud_telemetry_loop, daemon=True).start()
        where = f" (display {idx + 1})" if idx is not None else ""
        if window:
            return {"open": True, "msg": f"Here's a preview, {title}. Press Esc to close it."}
        return {"open": True, "msg": f"Done — I've put the HUD on your second monitor{where}, {title}."}

    def _hud_telemetry_loop(self):
        """While the HUD is open, stream real CPU / RAM / network to it so it feels alive."""
        try:
            import psutil
        except Exception:
            psutil = None
        last = None
        while getattr(self, "_hud", None) and not self._hud_tele_stop.is_set():
            d = {"kind": "telemetry"}
            if psutil:
                try:
                    cores = psutil.cpu_percent(interval=None, percpu=True)
                    d["cores"] = [round(x) for x in cores][:12]
                    d["cpu"] = round(sum(cores) / len(cores)) if cores else 0
                    d["ram"] = round(psutil.virtual_memory().percent)
                    try:
                        d["disk"] = round(psutil.disk_usage(os.path.abspath(os.sep)).percent)
                    except Exception:
                        pass
                    try:
                        b = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
                        if b is not None:
                            d["batt"] = round(b.percent)
                            d["plug"] = bool(b.power_plugged)
                    except Exception:
                        pass
                    n = psutil.net_io_counters()
                    if last:
                        d["net_dn"] = max(0, n.bytes_recv - last[0]) / (4 if self._low_ram else 2)
                        d["net_up"] = max(0, n.bytes_sent - last[1]) / (4 if self._low_ram else 2)
                    last = (n.bytes_recv, n.bytes_sent)
                except Exception:
                    pass
            h = getattr(self, "_hud", None)
            if not h:
                break
            try:
                h.evaluate_js("window.ui&&window.ui.event(%s)" % json.dumps(d))
            except Exception:
                break
            self._hud_tele_stop.wait(4 if self._low_ram else 2)

    def hud_boot(self):
        """Initial snapshot the HUD page pulls when it opens."""
        c = self._cfg
        keys = 0
        for p in (c.get("providers") or []):
            keys += len([k for k in re.split(r"[,\s]+", str(p.get("api_key", "") or "")) if k])
        brainmode = {"auto": "cloud pool", "cloud": "cloud", "local": "local"}.get(c.get("brain", "auto"),
                                                                                    c.get("brain", "auto"))
        return {
            "name": c.get("assistant_name", "ORION"),
            "title": c.get("user_title", "sir"),
            "version": f"MK VIII · {config_mod.VERSION}",
            "theme": c.get("theme", "standby"),
            "skin": c.get("ui", {}).get("skin", "core"),
            "calm": self._low_ram,
            "brain": brainmode,
            "model": getattr(self, "_last_model", "") or "",
            "keys": keys,
            "started": int(getattr(self, "_started", time.time())),
            "online": True,
            "today": self._hud_today(),              # straight away; weather and money follow when they're ready
            "feed": list(getattr(self, "_hud_log", []))[-8:],
        }

    def _hud_today(self):
        try:
            return today.snapshot(self._cfg)
        except Exception:
            return None

    def _hcache_get(self, key, ttl, fn):
        """Return cached value for key, refreshing with fn() when older than ttl seconds."""
        now = time.time()
        v = self._hcache.get(key)
        if v and now - v[0] < ttl:
            return v[1]
        try:
            val = fn()
        except Exception:
            val = v[1] if v else None
        self._hcache[key] = (now, val)
        return val

    def hud_data(self):
        """Rich data bundle the HUD polls for its cycling panels (money, weather, world, keys, usage)."""
        out = {}
        try:
            provs = []
            for p in getattr(self._brain, "cloud", []):
                provs.append({"label": getattr(p, "label", getattr(p, "id", "?")),
                              "keys": int(getattr(p, "key_count", 1) or 1),
                              "ok": bool(getattr(p, "configured", True))})
            out["providers"] = provs[:10]
        except Exception:
            pass
        out["money"] = self._hcache_get("money", 240, self._hud_money)
        out["weather"] = self._hcache_get("weather", 900, self._hud_weather)
        out["usage"] = self._hcache_get("usage", 45, self._hud_usage)
        out["agenda"] = self._hcache_get("agenda", 120, self._hud_agenda)
        out["creator"] = self._hcache_get("creator", 180, self._hud_creator)
        try:
            out["today"] = today.snapshot(self._cfg)
        except Exception:
            pass
        out["focus"] = study.FOCUS.status()
        try:
            from core.streams import overview as live_now
            ls = (live_now().get("live") or {}).get("start")
            out["live_since"] = ls or None
        except Exception:
            out["live_since"] = None
        g = self._gaming
        out["game"] = {"game": re.sub(r"\.exe$", "", str(g.game or ""), flags=re.I) or "Game mode", "since": g.started or time.time()} if g.active else None
        return out

    def _hud_agenda(self):
        s = self.schedule_get(14)
        its = s.get("items") or []
        return {"busy": s.get("busy"),
                "next": [{"title": x["title"], "day": x["day"], "time": x["time"],
                          "with": x.get("with", ""), "type": x.get("type", "event"),
                          "location": x.get("location", "")} for x in its[:5]]}

    def _hud_creator(self):
        o = self.streams_get() or {}
        last = o.get("last") or {}
        return {"followers": last.get("followers"), "likes": last.get("likes"),
                "videos": last.get("videos"), "d7": o.get("d7"), "live": bool(o.get("live"))}

    def _hud_money(self):
        from core import money
        c = money.centre()
        bv = c.get("by_venture") or []
        best = None
        if bv:
            b0 = bv[0]
            best = {"name": b0[0], "amount": b0[1]} if isinstance(b0, (list, tuple)) and len(b0) >= 2 else {"name": str(b0)}
        return {"last7": c.get("last7"), "last30": c.get("last30"), "this_month": c.get("this_month"),
                "total": c.get("total"), "trend": c.get("trend"), "spark": c.get("spark"),
                "next": c.get("next_action"), "best": best}

    def _hud_weather(self):
        from core import localintel
        a = localintel.area() or {}
        w = a.get("weather") or {}
        if not w and not a.get("sunrise"):
            return None
        r = a.get("river") or {}
        return {"temp": w.get("temp"), "sky": w.get("sky"), "wind": w.get("wind"),
                "rain_at": w.get("rain_at"), "sunrise": a.get("sunrise"), "sunset": a.get("sunset"),
                "river": r.get("name"), "river_state": r.get("state") or r.get("trend")}

    def _hud_usage(self):
        from core import providers as P
        try:
            u = P._load_usage()
        except Exception:
            return None
        req = tok = 0
        for pid, v in (u.get("providers") or {}).items():
            req += int(v.get("requests", 0) or 0)
            tok += int(v.get("tokens", 0) or 0)
        return {"requests": req, "tokens": tok, "model": getattr(self, "_last_model", "") or ""}

    def list_monitors(self):
        """Detect connected displays for the Settings panel. Returns [{n, w, h, x, y, primary, main, hud}]."""
        import webview
        try:
            screens = list(webview.screens)
        except Exception:
            screens = []
        hcfg = self._cfg.get("hud", {})
        try:
            main_i = int(hcfg.get("main_monitor") or 1)
        except Exception:
            main_i = 1
        out = []
        for j, s in enumerate(screens):
            w = int(getattr(s, "width", 0) or 0)
            h = int(getattr(s, "height", 0) or 0)
            x = int(getattr(s, "x", 0) or 0)
            y = int(getattr(s, "y", 0) or 0)
            out.append({"n": j + 1, "w": w, "h": h, "x": x, "y": y,
                        "primary": (x == 0 and y == 0),
                        "main": (j + 1 == main_i),
                        "hud": bool(getattr(self, "_hud", None)) and False})
        return out

    def minimize(self):
        if self._window:
            self._window.minimize()
        return True

    # ---------------------------------------------------------------- screensaver + PC tools
    def saver_data(self):
        d = saver.saver_data()
        d["on"] = self._saver.on
        return d

    def saver_show(self):
        threading.Timer(0.6, lambda: self._saver.show(auto=False)).start()
        return True

    def saver_exit(self):
        self._saver.hide()
        return True

    # ---------------------------------------------------------------- PIN lock
    def lock_get(self):
        l = self._cfg.setdefault("lock", {"enabled": True, "pin": "1295"})
        return {"enabled": bool(l.get("enabled", True))}   # never expose the PIN to the UI

    def lock_arm(self):
        l = self._cfg.setdefault("lock", {"enabled": True, "pin": "1295"})
        if l.get("enabled", True):
            self._locked = True
        return self._locked

    def lock_check(self, pin):
        l = self._cfg.setdefault("lock", {"enabled": True, "pin": "1295"})
        ok = str(pin) == str(l.get("pin", "1295"))
        if ok:
            self._locked = False
        return ok

    def lock_set(self, b):
        l = self._cfg.setdefault("lock", {"enabled": True, "pin": "1295"})
        if "enabled" in b:
            l["enabled"] = bool(b["enabled"])
        pin = str(b.get("pin", "")).strip()
        if pin.isdigit() and 4 <= len(pin) <= 8:
            l["pin"] = pin
        config_mod.save(self._cfg)
        return {"enabled": l.get("enabled", True)}

    def _on_closing(self):
        # Veto window close (Alt+F4 / the X) while the PIN lock is armed.
        if getattr(self, "_locked", False):
            try:
                self._emit("lock_denied")
            except Exception:
                pass
            return False
        return None

    # ---------------------------------------------------------------- iron man moments
    def threat_scan(self):
        return ironman.threat_scan()

    def globe_feeds(self):
        return ironman.globe_feeds()

    def globe_events(self):
        return localintel.world_events()

    def globe_local(self):
        return localintel.local_all()

    def globe_local_map(self, force=False):
        try:
            return localintel.local_map(force=bool(force))
        except Exception as e:
            return {"error": str(e)}

    def local_place(self, name=None):
        if name is not None:
            self._cfg["local_place"] = str(name).strip()[:60]
            config_mod.save(self._cfg)
        return localintel.place_name()

    def auto_lite(self, on=True):
        """The interface measured a low frame rate on this machine: remember to start in smooth mode."""
        self._cfg["auto_lite"] = bool(on)
        config_mod.save(self._cfg)
        return True

    # ---------------------------------------------------------------- automations (when → then)
    def _auto_action(self, r, ctx):
        steps = [r["action"]] + list(r.get("then") or [])
        for i, st in enumerate(steps):
            if i:
                time.sleep(1.5)
            try:
                self._auto_one(r, st, ctx)
            except Exception as e:
                self._emit("toast", level="warn", text=f"⚡ {r['name']}: step {i + 1} failed ({e})")

    def _auto_one(self, r, step, ctx):
        a, v = step["type"], str(step.get("value") or "")
        if self._auto_extra(r, a, v, ctx):
            return
        if a == "say":
            self._speaker.say(v or r["name"])
        elif a == "notify":
            self._notify(v or r["name"], important=True)
        elif a == "do":
            extra = f" (Context: {', '.join(f'{k}={x}' for k, x in ctx.items())})" if ctx else ""
            self._jobs.add(v + extra, source="automation", title=f"⚡ {r['name']}", notify=True)
        elif a == "open_app" and oslinux.ACTIVE:
            oslinux.open_by_name(v)
        elif a == "open_app":
            threading.Thread(target=self._toolbox.run, args=("open_app", {"name": v}), daemon=True).start()
        elif a in automate.OS_ONLY and not oslinux.ACTIVE:
            self._emit("toast", level="warn", text=f"'{r['name']}' only works on ORION OS.")
        elif a == "volume":
            oslinux.set_volume(int(float(v or 30)))
        elif a == "lock":
            self._emit("os_lock")
        elif a == "power":
            act = v if v in ("shutdown", "restart", "sleep") else "shutdown"
            self._emit("os_power_countdown", action=act, seconds=60, name=r["name"])
            try:
                self._speaker.say(f"{r['name']}, {self._cfg.get('user_title', 'sir')}. {'Shutting down' if act == 'shutdown' else 'Restarting' if act == 'restart' else 'Going to sleep'} in one minute unless you cancel.")
            except Exception:
                pass
        elif a == "sky":
            self._cfg["os_sky"] = v if v in oslinux.SKIES else "night"
            config_mod.save(self._cfg)
            self._emit("os_sky", sky=self._cfg["os_sky"])
        elif a == "theme":
            self.set_theme(v or "standby")
        elif a == "routine":
            if v in routines.BUILTIN:
                self._shift.run_builtin(v)
            else:
                c = next((c for c in self._shift.ns["custom"] if c["name"].lower() == v.lower()), None)
                if c:
                    self._jobs.add(c["prompt"], source="automation", title=f"⚡ {c['name']}", notify=True)
        elif a == "gaming":
            if (v.lower() != "off") != self._gaming.active:
                self.gaming_toggle()
        elif a == "focus":
            study.focus_start(int(float(v or 25)))

    def _auto_extra(self, r, a, v, ctx):
        """7.0 actions. Returns True if handled. None of these use AI except 'followups'."""
        title = self._cfg.get("user_title", "sir")
        if a == "open_url" and v.startswith("https://"):
            webbrowser.open(v)
        elif a == "webhook" and v.startswith("https://"):
            import requests
            msg = (f"⚡ {r['name']}" + (": " + ", ".join(f"{k} {x}" for k, x in ctx.items() if k != "test") if ctx else ""))[:1900]
            requests.post(v, json={"content": msg, "text": msg}, timeout=15)
        elif a == "report":
            self._notify(ceo.board_report(), important=True)
        elif a == "followups":
            def run():
                fp, n = ceo.draft_followups(self._brain)
                self._notify(f"Drafted {n} follow-up(s) — they're in Documents › ORION Leads. Nothing was sent." if fp
                             else "No leads need a follow-up right now.", important=False)
            threading.Thread(target=run, daemon=True).start()
        elif a == "backup":
            self._notify(f"Backed up ORION, {title}: {self._backup_local()} (in Documents › ORION Backups).", important=False)
        elif a == "note":
            fp = os.path.join(os.path.expanduser("~"), "Documents", "ORION notes.txt")
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M')}  {v or r['name']}\n")
        elif a == "remind":
            mins = max(1, min(1440, int(float(v or 30))))
            threading.Timer(mins * 60, lambda: self._notify(f"⏰ Reminder ({r['name']})", important=True)).start()
        elif a == "stream_recap":
            last = next((x for x in sorted(streams.sessions(), key=lambda x: x["start"], reverse=True) if x.get("end")), None)
            self._notify(streams.recap_text(last) if last else "No stream logged yet.", important=False)
        else:
            return False
        return True

    def _backup_local(self):
        """Zip ORION's memory, settings and data into Documents/ORION Backups (keeps the last 8). Keys are left out."""
        import zipfile
        from core.paths import DATA_DIR
        out = os.path.join(os.path.expanduser("~"), "Documents", "ORION Backups")
        os.makedirs(out, exist_ok=True)
        fp = os.path.join(out, time.strftime("ORION backup %Y-%m-%d %H%M.zip"))
        safe = {k: v for k, v in self._cfg.items() if "key" not in k.lower() and "token" not in k.lower() and "pin" not in k.lower()}
        with zipfile.ZipFile(fp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("settings (no keys).json", json.dumps(safe, indent=1, default=str))
            for root_, _, files in os.walk(DATA_DIR):
                for f in files:
                    full = os.path.join(root_, f)
                    if os.path.getsize(full) < 50_000_000 and not f.endswith((".mp3", ".wav", ".mp4")):
                        z.write(full, os.path.relpath(full, DATA_DIR))
        olds = sorted(x for x in os.listdir(out) if x.startswith("ORION backup"))
        for x in olds[:-8]:
            try:
                os.remove(os.path.join(out, x))
            except Exception:
                pass
        return os.path.basename(fp)

    # ---------------------------------------------------------------- 7.0: streams
    def streams_get(self):
        return streams.overview()

    # ---- 7.1: merch hub + week balance
    def resell_get(self):
        from core import resell
        d = resell._load()
        flips = d["flips"]
        stock = [f for f in flips if not f["sold"]]
        sold = [f for f in flips if f["sold"]]
        profit = sum(f["sale"] - f["cost"] - f["fees"] for f in sold)
        return {"profit": round(profit, 2), "stock": [{"id": f["id"], "item": f["item"], "cost": f["cost"]} for f in stock],
                "sold_count": len(sold),
                "watches": [{"id": w["id"], "label": w["label"], "max": w.get("price_to")} for w in d["watches"]]}

    def resell_action(self, b):
        from core import resell
        a = (b or {}).get("action")
        R = tools.REGISTRY
        try:
            if a == "buy":
                r = R["flip_add"]["fn"](item=b.get("item", ""), cost=b.get("cost") or 0, where=b.get("where", "Vinted"))
            elif a == "sold":
                r = R["flip_sold"]["fn"](item=b.get("item", ""), price=b.get("price") or 0, fees=b.get("fees") or 0)
            elif a == "watch":
                r = R["vinted_watch"]["fn"](query=b.get("query", ""), max_price=b.get("max") or 0)
            elif a == "unwatch":
                r = R["vinted_unwatch"]["fn"](which=b.get("which", ""))
            elif a == "check":
                r = R["vinted_now"]["fn"](which=b.get("which", ""))
            elif a == "price":
                r = R["vinted_research"]["fn"](query=b.get("query", ""), target_profit=b.get("target") or 8)
            else:
                return {"error": "Unknown action."}
        except Exception as e:
            return {"error": str(e)[:160]}
        return {"error": r[7:]} if isinstance(r, str) and r.startswith("ERROR: ") else {"text": r}

    def hustle_get(self):
        w = hustle.week_balance_data()
        t = self._cfg.get("user_title", "sir")
        if w["exam"] and w["exam"]["days"] <= 30 and w["study_mins"] < 120:
            tip = f"Under 2 hours of revision with an exam this close — a focus round a day would help, {t}."
        elif w["study_mins"] == 0:
            tip = f"No revision logged yet this week. One 25-minute focus round before you go live, {t}?"
        elif w["study_mins"] >= w["play_only_mins"]:
            tip = "Good balance — revision is keeping up with gaming."
        else:
            tip = "Gaming's ahead of revision this week."
        return {"merch": hustle.merch_overview(), "week": {**w, "tip": tip}}

    def hustle_action(self, b):
        a = (b or {}).get("action")
        try:
            if a == "shop":
                r = hustle.merch_shop(b.get("url") or "")
            elif a in ("sale", "order", "idea", "done"):
                r = hustle.merch_log(a, b.get("amount") or 0, b.get("item") or "")
            else:
                return {"error": "Unknown action."}
        except Exception as e:
            return {"error": str(e)[:160]}
        return {"error": r[7:]} if r.startswith("ERROR: ") else {"text": r}

    def streams_action(self, b):
        a = b.get("action")
        try:
            if a == "user":
                self._cfg["tiktok_user"] = str(b.get("user", "")).strip().lstrip("@")[:30]
                config_mod.save(self._cfg)
            elif a == "refresh":
                streams.snapshot(force=True)
            elif a == "skip":
                streams.skip_ask()
            elif a == "tt_keys":
                tiktok_auth.set_keys(b.get("key"), b.get("secret"))
            elif a == "tt_connect":
                tiktok_auth.connect(self._tiktok_done)
            elif a == "tt_cancel":
                tiktok_auth.cancel()
            elif a == "tt_disconnect":
                tiktok_auth.disconnect()
            elif a == "tt_portal":
                webbrowser.open(tiktok_auth.PORTAL)
            elif a == "manual":
                streams.add_manual(b.get("followers"), b.get("likes"))
            elif a == "start":
                self._streams.start("manual")
            elif a == "stop":
                self._streams.stop()
            elif a == "update":
                streams.session_update(b.get("id"), **(b.get("data") or {}))
            elif a == "delete":
                streams.session_delete(b.get("id"))
            elif a == "auto":
                self._cfg["streams_auto"] = bool(b.get("on"))
                config_mod.save(self._cfg)
            elif a == "studio":
                webbrowser.open(streams.STUDIO_URL)
        except Exception as e:
            return {**streams.overview(), "error": str(e)}
        return streams.overview()

    def _tiktok_done(self, ok, msg):
        if ok:
            try:
                streams.snapshot(force=True)
            except Exception as e:
                log.info("tiktok first read: %s", e)
        self._emit("tiktok_auth", ok=ok, text=msg)

    # ---------------------------------------------------------------- 7.0: the new looks' at-a-glance data
    def look_data(self):
        return looks.glance(self._cfg)

    def automations_get(self):
        rs = automate.load()
        return {"on": self._cfg.get("automations_on", True), "rules": [{**r, "text": automate.describe(r)} for r in rs],
                "triggers": automate.TRIGGERS, "actions": automate.ACTIONS,
                "presets": [{**p, "text": automate.describe({**p, "on": True})} for p in automate.PRESETS if oslinux.ACTIVE or not p.get("os")],
                "budget": automate.budget_state(self._cfg), "no_ai": sorted(automate.NO_AI), "ai_actions": sorted(automate.AI_ACTIONS),
                "goals": self._cfg.get("autonomy_goals", "")}

    def automations_action(self, b):
        a = b.get("action")
        rs = automate.load()
        if a == "add":
            try:
                automate.add(b.get("name", ""), b.get("trigger") or {}, b.get("act") or {}, then=b.get("then"), only=b.get("only"))
            except ValueError as e:
                self._emit("toast", level="warn", text=str(e))
        elif a == "preset":
            p = next((p for p in automate.PRESETS if p["name"] == b.get("name")), None)
            if p and not any(r["name"] == p["name"] for r in rs):
                automate.add(p["name"], dict(p["trigger"]), dict(p["action"]), p.get("cooldown"), then=p.get("then"))
        elif a in ("toggle", "delete"):
            for r in rs:
                if r["id"] == b.get("id"):
                    r["on"] = not r.get("on", True)
            if a == "delete":
                rs = [r for r in rs if r["id"] != b.get("id")]
            automate.save(rs)
        elif a == "test":
            r = next((r for r in rs if r["id"] == b.get("id")), None)
            if r:
                self._automate._fire(r, {"test": True})
        elif a == "budget":
            self._cfg["ai_budget_auto"] = max(0, min(200, int(b.get("limit", 15))))
            config_mod.save(self._cfg)
        elif a == "master":
            self._cfg["automations_on"] = bool(b.get("on"))
            config_mod.save(self._cfg)
        elif a == "goals":
            self._cfg["autonomy_goals"] = str(b.get("text", ""))[:1500]
            config_mod.save(self._cfg)
        return self.automations_get()

    def voice_extras(self, v=None):
        vc = self._cfg["voice"]
        if v:
            vc["acks"], vc["greetings"] = bool(v.get("acks", True)), bool(v.get("greetings", True))
            config_mod.save(self._cfg)
        return {"acks": vc.get("acks", True), "greetings": vc.get("greetings", True)}

    def local_home(self, address=None):
        """Your house for Local Intel — stored only in your local config.json (never uploaded)."""
        if address is None:
            return {"address": self._cfg.get("home_address", ""), "you": self._cfg.get("home_ll")}
        self._cfg["home_address"] = str(address).strip()[:120]
        self._cfg.pop("home_ll", None)
        config_mod.save(self._cfg)
        return {"address": self._cfg["home_address"], "you": localintel.your_home() if self._cfg["home_address"] else None}

    def globe_flights(self):
        return localintel.flights()

    def globe_find(self, place):
        try:
            return ironman.geocode(place)
        except Exception as e:
            return {"error": str(e)}

    def suit_up(self):
        threading.Thread(target=lambda: self._speaker.say(ironman.suit_up()), daemon=True).start()
        return True

    def suitup_apps(self, apps=None):
        if apps is not None:
            self._cfg["suitup_apps"] = [a.strip() for a in apps if a and a.strip()][:6]
            config_mod.save(self._cfg)
        return self._cfg.get("suitup_apps", [])

    def ui_prefs(self, b=None):
        """Interface style: skin (hud/aurora), text size, simple layout, proactive pop-ups."""
        u = self._cfg.setdefault("ui", {"skin": "core", "text": "m", "simple": True})
        if not self._cfg.get("look7_seen"):              # 7.0: show off the new look once; the old ones are a click away
            self._cfg["look7_seen"] = True
            u["skin"] = "core"
            config_mod.save(self._cfg)
        if b:
            for k in ("skin", "text"):
                if k in b:
                    u[k] = str(b[k])[:10]
            if "simple" in b:
                u["simple"] = bool(b["simple"])
            if isinstance(b.get("recent"), list):          # v8.30: last commands used in Ctrl+K
                u["recent"] = [str(x)[:80] for x in b["recent"][:6]]
            if b.get("saver") in ("auto", "sky", "globe"):
                u["saver"] = b["saver"]
            if "sky" in b:                                 # v8.33: northern lights behind Aurora
                u["sky"] = bool(b["sky"])
            if b.get("start") in ("comms", "today"):       # v8.29: which page ORION opens on
                u["start"] = b["start"]
            if "proactive" in b:
                self._cfg["proactive"] = bool(b["proactive"])
            config_mod.save(self._cfg)
            if "skin" in b:
                self._emit("look", skin=u["skin"], calm=self._low_ram)     # the second screen follows
        return {**u, "proactive": self._cfg.get("proactive", True)}

    # ---------------------------------------------------------------- hand gestures (opt-in)
    def gestures_get(self):
        g = self._gestures
        return {"enabled": bool(g.gc.get("enabled")), "on": g.on, "mode": g.mode, "err": g.err, "cam": g.cam, "waiting": g.waiting(), "have": gestures.available()}

    def gestures_set(self, on):
        g = self._gestures
        g.gc["enabled"] = bool(on)
        config_mod.save(self._cfg)
        if on:
            g.start()
        else:
            g.stop()
        return self.gestures_get()

    def cam_frame(self, raw):
        """A frame from the phone's 'ORION's eyes' camera (JPEG). Only used for gestures; never saved."""
        if not self._gestures.gc.get("enabled") or not raw or len(raw) > 400_000:
            return {"ok": False, "want": False}
        gestures.PHONE.push(raw)
        return {"ok": True, "want": True}

    def gestures_install(self):
        import subprocess
        py = sys.executable.replace("pythonw.exe", "python.exe")

        def run():
            self._emit("toast", level="info", text="Installing hand-gesture support… (a minute or two)")
            r = subprocess.run([py, "-m", "pip", "install", "opencv-python"], capture_output=True, text=True,
                               creationflags=0x08000000 if os.name == "nt" else 0)
            if r.returncode != 0:
                self._emit("toast", level="warn", text="OpenCV install failed — details in data/orion.log")
                log.error("gestures install: %s", (r.stdout + r.stderr)[-1500:])
                return
            r2 = subprocess.run([py, "-m", "pip", "install", "mediapipe"], capture_output=True, text=True,
                                creationflags=0x08000000 if os.name == "nt" else 0)
            import importlib
            importlib.invalidate_caches()
            self._emit("toast", level="info", text="Gestures installed ✓" + ("" if r2.returncode == 0 else
                       " (basic mode — MediaPipe isn't available for your Python yet, so palm and pinch are off)"))
            self._emit("gesture_state", on=self._gestures.on)
        threading.Thread(target=run, daemon=True).start()
        return True

    def saver_get(self):
        return {**self._saver.sc, "autonomy_idle": self._cfg.get("autonomy", {}).get("idle_minutes", 30),
                "break_minutes": self._cfg.get("break_minutes", 50), "break_voice": self._cfg.get("break_voice", False)}

    def saver_set(self, b):
        sc = self._saver.sc
        for k in ("enabled", "only_autonomy"):
            if k in b:
                sc[k] = bool(b[k])
        if "idle_minutes" in b:
            sc["idle_minutes"] = max(0, int(b["idle_minutes"] or 0))
        if "break_minutes" in b:
            self._cfg["break_minutes"] = max(0, int(b["break_minutes"] or 0))
        if "break_voice" in b:
            self._cfg["break_voice"] = bool(b["break_voice"])
        config_mod.save(self._cfg)
        return self.saver_get()

    def pc_tool(self, name, args=None):
        """Buttons on the dashboard run PC tools directly."""
        allowed = {"tidy_downloads", "tidy_undo", "big_files", "find_duplicates", "screen_text", "pick_colour", "speed_test",
                   "startup_apps", "habit", "ambient", "window_layout", "screensaver_show"}
        if name not in allowed:
            return {"ok": False, "result": "Not allowed."}
        return {"ok": True, "result": self._toolbox.run(name, args or {})}

    def habits_get(self):
        return pctools.habits()

    # ---------------------------------------------------------------- pocket, progress and quick sums (v8.34)
    def pocket_get(self):
        return pocket.overview()

    def pocket_do(self, b):
        return pocket.do(b or {})

    def progress_get(self):
        return progress.overview()

    def journal_save(self, b):
        progress.journal_save(b.get("text", ""), b.get("mood", 0))
        return progress.overview()

    def quick_calc(self, text):
        return quick.calc(text)

    # ---------------------------------------------------------------- activity centre (v8.30)
    def activity_get(self):
        return activity.overview()

    def activity_action(self, b):
        a = b.get("action")
        if a == "read":
            activity.mark_read()
        elif a == "remove" and b.get("id"):
            activity.remove(b["id"])
        elif a == "clear":
            activity.remove()
        return activity.overview()

    # ---------------------------------------------------------------- today page (v8.29)
    def today_get(self):
        """The whole day in one call. Weather only if it's already known: this page never waits on the internet."""
        if time.time() - self._wx[0] > 900:
            threading.Thread(target=self.life_get, daemon=True).start()
        snap = {**today.snapshot(self._cfg), "weather": self._wx[1]}
        try:
            p = progress.overview()
            snap["level"] = {"level": p["level"], "quests": [q["done"] for q in p["quests"]]}
        except Exception:
            pass
        return snap

    # ---------------------------------------------------------------- jots (v8.28)
    def jots_get(self):
        return jots.overview()

    def jot_preview(self, text):
        return jots.preview(text)

    def jot_action(self, b):
        """add / file / undo / done / edit. Always returns the fresh lists, plus an error to show if it couldn't."""
        a, out = b.get("action"), {"ok": True}
        try:
            if a == "add":
                out["jot"] = jots.add(b.get("text", ""), b.get("kind", ""), source="app")
            elif a == "file":
                out["jot"] = jots.move(b.get("id"), b.get("kind"))
            elif a == "undo":
                out["jot"] = jots.move(b.get("id"), "inbox")
            elif a == "done":
                jots.done(b.get("id"))
            elif a == "edit":
                out["jot"] = jots.edit(b.get("id"), b.get("text", ""))
        except ValueError as e:
            out = {"ok": False, "error": str(e)}
        return {**out, **jots.overview()}

    # ---------------------------------------------------------------- skill library
    def skilllib_get(self):
        return skillbook.catalog()

    def skilllib_run(self, name, text=""):
        try:
            return {"ok": True, "result": skillbook.run(name, text)}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    # ---------------------------------------------------------------- 4.2 extras (grades, marking, wrapped, quotes)
    def plus_get(self):
        out = {}
        for k, fn in (("grades", plus.predict_grades), ("money", plus.money_wrapped), ("gaming", plus.gaming_wrapped)):
            try:
                out[k] = fn()
            except Exception as e:
                out[k] = {"error": str(e)} if k != "grades" else []
        return out

    def plus_action(self, body):
        a = (body or {}).get("action", "")
        try:
            if a == "essay":
                r = plus.mark_writing(body.get("text", ""), body.get("question", ""), body.get("subject") or "English Literature",
                                      body.get("board", ""))
            elif a == "working":
                r = plus.check_working(body.get("question", ""), body.get("working", ""), (body.get("photos") or [None])[0])
            elif a == "photo_cards":
                r = plus.cards_from_photo(body.get("photos") or [], body.get("deck", ""), int(body.get("count") or 12))
            elif a == "price":
                r = plus.price_job(body.get("kind", "other"), body.get("hours") or None, body.get("client") or "small business",
                                   bool(body.get("rush")))
            else:
                return {"ok": False, "error": "unknown action"}
            return {"ok": True, "result": r}
        except Exception as e:
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def power_down(self, action=None):
        """Plays the power-down sequence (UI animation + voice), then quits — or, on ORION OS, shuts down / restarts the PC."""
        self._emit("powerdown", title=self._cfg.get("user_title", "sir"), action=action or "shutdown")
        try:
            if self._cfg["voice"]["speak_replies"]:
                self._speaker.say(f"{'Restarting' if action == 'restart' else 'Powering down'}. Goodbye, {self._cfg.get('user_title', 'sir')}.")
        except Exception:
            pass
        if oslinux.ACTIVE and action in ("shutdown", "restart"):
            threading.Timer(3.4, oslinux.power, args=(action,)).start()
        else:
            threading.Timer(3.2, self.quit).start()
        return True

    # ---------------------------------------------------------------- ORION OS (ORION is the desktop)
    def os_status(self):
        return oslinux.status() if oslinux.ACTIVE else {"os": False}

    def os_apps(self):
        return oslinux.apps()

    def os_launch(self, app_id):
        return oslinux.launch(app_id)

    def os_window(self, wid, action="focus"):
        return oslinux.window_action(wid, action)

    def os_wifi(self, ssid=None, password=""):
        if ssid is None:
            return oslinux.wifi_list()
        return oslinux.wifi_connect(ssid, password)

    def os_set(self, b):
        if "volume" in b:
            oslinux.set_volume(b["volume"])
        if "mute" in b:
            oslinux.set_volume(mute=bool(b["mute"]))
        if "brightness" in b:
            oslinux.set_brightness(b["brightness"])
        if "wifi" in b:
            oslinux.wifi_power(bool(b["wifi"]))
        return oslinux.status()

    def os_power(self, action):
        if action == "sleep":
            return oslinux.power("sleep")
        return self.power_down(action)

    def os_lock(self, action="status", pin="", old="", minutes=None):
        if not hasattr(self, "_lock"):
            self._lock = oslinux.Lock(self._cfg, config_mod.save)
        L = self._lock
        if action == "check":
            return L.check(pin)
        if action == "set":
            return L.set_pin(pin, old)
        if action == "idle":
            return L.set_idle(minutes or 0)
        if action == "front":
            oslinux.focus_orion()
            return True
        st = L.status()
        st["idle_now"] = oslinux.idle_seconds()
        return st

    def os_signal(self, kind):
        if kind in ("os_start", "unlock") and getattr(self, "_automate", None):
            self._automate.signal(kind)
        return True

    def os_sysinfo(self):
        return oslinux.sysinfo()

    def os_screenshot(self):
        return oslinux.screenshot()

    def os_pref(self, key, value=None):
        allowed = {"os_sky": oslinux.SKIES, "os_dnd": (True, False)}
        if key not in allowed:
            return None
        if value is not None and value in allowed[key]:
            self._cfg[key] = value
            config_mod.save(self._cfg)
        return self._cfg.get(key)

    def os_files(self, path=""):
        return oslinux.files(path)

    def os_open(self, path):
        return oslinux.open_path(path)

    # ---------------------------------------------------------------- holo browser windows (click to drive it yourself)
    def _bshot(self, delay=0.0):
        from core.browser import B
        import base64 as _b64

        def grab(p):
            if delay:
                p.wait_for_timeout(int(delay * 1000))
            return _b64.b64encode(p.screenshot(type="jpeg", quality=60)).decode(), p.url, p.title()
        img, url, title = B.call(grab, 30)
        return {"img": img, "url": url, "title": title}

    def browser_shot(self):
        try:
            return self._bshot()
        except Exception as e:
            return {"error": str(e)}

    def browser_click_at(self, fx, fy):
        from core.browser import B
        try:
            B.call(lambda p: p.mouse.click(float(fx) * p.viewport_size["width"], float(fy) * p.viewport_size["height"]), 20)
            return self._bshot(0.9)
        except Exception as e:
            return {"error": str(e)}

    def browser_scroll(self, dy):
        from core.browser import B
        try:
            B.call(lambda p: p.mouse.wheel(0, int(dy)), 15)
            return self._bshot(0.35)
        except Exception as e:
            return {"error": str(e)}

    def browser_go(self, text):
        from core.browser import B
        import urllib.parse as _u
        t = (text or "").strip()
        if not t:
            return {"error": "empty"}
        if t.lower() == "back":
            fn = lambda p: p.go_back(timeout=15000)
        else:
            url = t if "://" in t else (f"https://{t}" if "." in t and " " not in t else
                                         "https://duckduckgo.com/?q=" + _u.quote_plus(t))
            fn = lambda p: p.goto(url, timeout=20000, wait_until="domcontentloaded")
        try:
            B.call(fn, 30)
            return self._bshot(0.6)
        except Exception as e:
            return {"error": str(e)}

    def browser_type_text(self, text, enter=False):
        from core.browser import B
        try:
            def go(p):
                p.keyboard.type(str(text)[:2000], delay=8)
                if enter:
                    p.keyboard.press("Enter")
            B.call(go, 20)
            return self._bshot(0.8 if enter else 0.2)
        except Exception as e:
            return {"error": str(e)}

    def browser_show_real(self, url):
        import webbrowser
        if str(url).startswith("http"):
            webbrowser.open(url)
        return True

    def quit(self):
        self._leave()

    def _leave(self, relaunch=False):
        self._speaker.stop()
        try:
            activity.flush()
        except Exception:
            pass
        try:
            if self._sync.enabled:
                self._sync.sync_now()          # so the laptop/phone carry on from exactly here
        except Exception:
            pass
        if relaunch:
            try:
                import subprocess
                if getattr(sys, "frozen", False):
                    subprocess.Popen([sys.executable] + sys.argv[1:], close_fds=True)
                else:
                    Updater._relaunch(Updater.source_root(), Updater._python())
            except Exception:
                log.exception("restart failed")
                return self._emit("toast", level="warn", text="I couldn't restart myself, sir. Please close and open ORION.")
        if self._window:
            self._window.destroy()
        os._exit(0)


def _fatal(msg):
    log.error(msg)
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, msg[:1500] + f"\n\nFull log: {LOG_PATH}",
                                         "ORION failed to start", 0x10)
    except Exception:
        print(msg)


def _box_main():
    """Headless box mode: full ORION (brain + phone server + watchers), no window, no browser engine.
    Light enough for a 4 GB laptop to be the always-on box. The phone reaches it over Tailscale."""
    print("=== ORION box mode ===  (no window — your phone is the screen)")
    api = Api()
    watchdog.set_notify(api._notify)
    try:
        api._cfg["brain"] = "cloud"                     # never load a local model on a low-RAM box
        r = api._cfg.setdefault("remote", {})
        r["enabled"] = True
        config_mod.save(api._cfg)
    except Exception as e:
        log.warning("box cfg: %s", e)
    try:
        api._remote.start()
    except Exception as e:
        log.warning("box remote: %s", e)
    try:
        from core.devices import local_ips
        nets = local_ips()
    except Exception:
        nets = {}
    port = (api._cfg.get("remote", {}) or {}).get("port", 7777)
    ts = (nets.get("tailscale") or [None])[0]
    lan = (nets.get("lan") or [None])[0]
    pin_set = bool((api._cfg.get("remote", {}) or {}).get("pin"))
    print("ORION box is running. Leave this minimised.")
    if ts:
        print(f"  Phone (anywhere, Tailscale):  http://{ts}:{port}")
    if lan:
        print(f"  Phone (home Wi-Fi):           http://{lan}:{port}")
    if not pin_set:
        print("  NOTE: set an access PIN in Settings so the phone can connect.")
    print("  Close this window (or run STOP-BOX.bat) to switch the box off.")
    log.info("ORION headless box mode running on port %s", port)
    if not _box_window(api, port):               # tiny status window; falls back to console if no display
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            print("ORION box stopping.")


def _box_window(api, port):
    """A tiny, light Tkinter status panel for the box — shows the connect PIN and lets you change it.
    No browser engine, a few MB of RAM. Returns True if it ran, False if there's no display (console fallback)."""
    try:
        import tkinter as tk
    except Exception:
        return False
    try:
        from core.devices import local_ips
    except Exception:
        local_ips = lambda: {}
    try:
        root = tk.Tk()
    except Exception:
        return False
    try:
        BG, FG, AC, DIM = "#070e16", "#dff3ff", "#49d6ff", "#6b8299"
        root.title("ORION Box")
        root.configure(bg=BG)
        root.geometry("460x360")
        try:
            root.minsize(420, 320)
        except Exception:
            pass

        def rc():
            return (api._cfg.get("remote", {}) or {})

        tk.Label(root, text="◆ ORION  BOX", bg=BG, fg=AC, font=("Consolas", 20, "bold")).pack(pady=(18, 2))
        status = tk.Label(root, text="", bg=BG, fg=DIM, font=("Consolas", 10))
        status.pack()
        nets = tk.Label(root, text="", bg=BG, fg=FG, font=("Consolas", 10), justify="left")
        nets.pack(pady=(10, 4))

        tk.Label(root, text="PHONE CONNECT PIN", bg=BG, fg=DIM, font=("Consolas", 9, "bold")).pack(pady=(14, 0))
        pin_lbl = tk.Label(root, text="----", bg=BG, fg=AC, font=("Consolas", 30, "bold"))
        pin_lbl.pack()

        row = tk.Frame(root, bg=BG)
        row.pack(pady=(6, 2))
        ent = tk.Entry(row, width=10, justify="center", font=("Consolas", 14), bg="#0e1a26", fg=FG,
                       insertbackground=FG, relief="flat")
        ent.pack(side="left", padx=(0, 6), ipady=3)
        msg = tk.Label(root, text="", bg=BG, fg=DIM, font=("Consolas", 9))

        def set_pin():
            import re as _re
            c = _re.sub(r"\D", "", ent.get())
            if 4 <= len(c) <= 8:
                api._cfg.setdefault("remote", {})["pin"] = c
                try:
                    config_mod.save(api._cfg)
                except Exception:
                    pass
                ent.delete(0, "end")
                msg.config(text="PIN updated \u2713", fg=AC)
            else:
                msg.config(text="4\u20138 digits, please", fg="#ff7a8a")

        tk.Button(row, text="SET PIN", command=set_pin, bg=AC, fg="#02101c", font=("Consolas", 10, "bold"),
                  relief="flat", padx=10, pady=2, cursor="hand2").pack(side="left")
        msg.pack()
        tk.Button(root, text="Stop box", command=root.destroy, bg="#1a2733", fg=DIM, font=("Consolas", 9),
                  relief="flat", padx=12, pady=4, cursor="hand2").pack(side="bottom", pady=14)

        def refresh():
            running = bool(getattr(getattr(api, "_remote", None), "server", None))
            status.config(text=("\u25cf  Running on port %s \u2014 leave me on" % port) if running else "\u25cb  Server not reachable")
            n = local_ips()
            ts = (n.get("tailscale") or [None])[0]
            lan = (n.get("lan") or [None])[0]
            lines = []
            if ts:
                lines.append("Anywhere (Tailscale):  http://%s:%s" % (ts, port))
            if lan:
                lines.append("Home Wi-Fi:            http://%s:%s" % (lan, port))
            nets.config(text="\n".join(lines) or "Connect Tailscale to reach this box from your phone.")
            pin_lbl.config(text=rc().get("pin") or "set one \u2192")
            root.after(4000, refresh)

        refresh()
        root.mainloop()
        return True
    except Exception as e:
        log.warning("box window: %s", e)
        try:
            root.destroy()
        except Exception:
            pass
        return False


def main():
    watchdog.install()                 # v8.22: log unhandled errors (incl. background threads) instead of dying silently
    if HEADLESS:
        _box_main()
        return
    try:
        import webview
    except ImportError:
        _fatal("pywebview isn't installed. Double-click 1_SETUP.bat first.")
        return
    api = Api()
    api._low_started = api._low_ram
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = WV_LOW if api._low_ram else WV_ARGS   # set, not setdefault: a restart inherits the old value
    watchdog.set_notify(api._notify)
    # warm up the app index in the background so the first "open X" is instant
    threading.Thread(target=tools._start_menu_index, daemon=True).start()
    if oslinux.ACTIVE:
        # ORION OS: the whole screen is ORION. Served over a local web server so the shell (os.html) and the full
        # ORION interface inside it share one connection to the backend.
        window = webview.create_window("ORION", url=os.path.join(os.path.dirname(UI_PATH), "os.html"), js_api=api,
                                       fullscreen=True, background_color="#050a16", text_select=False)
        api._window = window
        try:
            window.events.closing += api._on_closing
        except Exception:
            pass
        log.info("starting ORION OS shell")
        webview.start(debug=False, http_server=True, gui="gtk")
        return
    window = webview.create_window(
        api._cfg.get("assistant_name", "ORION"), url=UI_PATH, js_api=api,
        fullscreen=api._cfg.get("fullscreen", True), width=1366, height=820,
        min_size=(900, 600), background_color="#03060c", text_select=True)
    api._window = window
    try:
        window.events.closing += api._on_closing
    except Exception:
        pass
    if api._low_ram:
        try:
            window.events.minimized += lambda: threading.Timer(3, api._trim_memory).start()
        except Exception:
            pass
    _h = api._cfg.get("hud", {})
    if _h.get("enabled") and _h.get("auto_open"):      # v8.8: reopen the HUD on the second screen at launch
        threading.Timer(2.5, lambda: api.hud_toggle(True)).start()
    log.info("starting UI")
    webview.start(debug=False)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        tb = traceback.format_exc()
        watchdog.record_crash("startup", tb)
        _fatal(tb)
        try:                                           # v8.22: auto-restart on crash, unless crash-looping or disabled
            auto = config_mod.load().get("watchdog", {}).get("auto_restart", True)
        except Exception:
            auto = True
        if auto and watchdog.record_and_should_restart():
            try:
                import subprocess
                subprocess.Popen([sys.executable, os.path.abspath(__file__)] + sys.argv[1:],
                                 close_fds=True)
            except Exception:
                pass
