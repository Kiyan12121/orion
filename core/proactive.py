"""ORION speaks up on its own: holographic pop-ups when something is worth knowing — an event starting soon,
homework due tomorrow, rain on the way, a job finished, what happened while you were away, a nudge when
YouTube has eaten the evening. Each thing pops up once; never while gaming or with the screensaver on."""
import datetime as dt
import threading
import time

from .tools import CTX, tool


def _nap(sec):
    from .procs import nap
    nap(sec)   # 7.1: waits 3x longer while you're gaming



def _gather_items(cfg, with_email=False):
    """The lines of a brief — weather for the bike, schedule, homework, next exam, TikTok, money, (email).
    Shared by the on-screen pop-up and the scheduled phone/Telegram push."""
    items = []
    try:
        from .life import forecast
        w = forecast("")
        items.append(f"{w['temp']}° {w['sky']}" + (f" · rain from {w['rain_at']}" if w.get("rain_at") else ""))
    except Exception:
        pass
    try:
        from .schedule import upcoming
        for o in upcoming(1)[:3]:
            items.append(f"{o['at']:%H:%M} {o['title']}")
    except Exception:
        pass
    try:
        from .life import homework
        hw = [h for h in homework() if not h.get("done") and h["days"] <= 2]
        if hw:
            items.append(f"Homework soon: {', '.join(h['subject'] for h in hw[:3])}")
    except Exception:
        pass
    try:
        from .study import overview as _so
        ex = (_so().get("exams") or [])
        if ex and ex[0]["days"] <= 30:
            e = ex[0]
            items.append(f"📚 {e.get('subject', 'Exam')} exam in {e['days']} day{'s' if e['days'] != 1 else ''}")
    except Exception:
        pass
    try:
        from .streams import overview as _to
        o = _to()
        d = o.get("d7") if o.get("d7") is not None else o.get("d1")
        if o.get("last") and d:
            items.append(f"📈 TikTok {d:+d} followers this week")
    except Exception:
        pass
    try:
        from .money import centre
        c = centre()
        if c.get("last7"):
            items.append(f"💷 £{c['last7']:.0f} in the last 7 days" + (f" · {c['next_action']}" if c.get("next_action") else ""))
    except Exception:
        pass
    try:
        from .jots import inbox as _jots
        n = len(_jots())
        if n:
            items.append(f"📥 {n} jot{'s' if n != 1 else ''} waiting to be filed")
    except Exception:
        pass
    if with_email:
        try:
            from .inbox import unread_count
            n = unread_count()
            if n:
                items.append(f"✉ {n} unread email{'s' if n != 1 else ''}")
        except Exception:
            pass
    return items


def build_brief(cfg, with_email=True):
    """Returns (items, text) — a greeting + the brief lines, ready to speak, show or push."""
    items = _gather_items(cfg, with_email=with_email)
    h = dt.datetime.now().hour
    part = "Good morning" if h < 12 else "Good afternoon" if h < 18 else "Good evening"
    head = f"{'🌅' if h < 12 else '👋'} {part}, {cfg.get('user_title', 'sir')}."
    text = head + ("\n• " + "\n• ".join(items) if items else " Nothing pressing on the radar.")
    return items, text


@tool("Your personal brief right now — weather for the bike, today's schedule, homework, next exam, "
      "TikTok, money and unread email. Use for 'brief me', 'morning brief', 'catch me up', 'what's today look like'.")
def morning_brief():
    from .config import load as _load
    return build_brief(_load(), with_email=True)[1]


@tool("Set up or turn off the daily brief ORION pushes to your phone & Telegram each morning.",
      {"time": ("string", "Time of day as HH:MM (24h), e.g. 07:00", False),
       "enabled": ("boolean", "Turn the daily brief on or off", False)})
def brief_schedule(time=None, enabled=None):
    from .config import load as _load, save as _save
    cfg = _load()
    b = cfg.get("brief") or {"enabled": True, "time": "07:00"}
    if time:
        import datetime as _dt
        try:
            b["time"] = _dt.datetime.strptime(time.strip(), "%H:%M").strftime("%H:%M")
        except Exception:
            return "Give me a time like 07:00 or 18:30."
    if enabled is not None:
        b["enabled"] = bool(enabled)
    cfg["brief"] = b
    _save(cfg)
    CTX["config"] = cfg
    return (f"Daily brief set for {b['time']} — I'll push it to your phone and Telegram." if b["enabled"]
            else "Daily brief turned off.")


class Proactive:
    def __init__(self, cfg, emit, say=None, notify=None):
        self.cfg, self.emit, self.say = cfg, emit, say or (lambda t: None)
        self.notify = notify or (lambda t, important=True: None)
        self.last_greet = 0
        self.seen = set()
        self.once = set()                 # milestones: once ever (per run), not once a day
        self.day = ""
        self.away_since = None
        self.last_card = 0
        self.brief_pushed = ""            # date the scheduled brief was last pushed
        self.last_checkin = 0             # v8.14: "what are you up to?" nudge throttle
        threading.Thread(target=self._loop, daemon=True).start()

    def _checkin(self):
        """Occasionally ask what Kiyan's up to, so ORION can log it — gentle, throttled, waking hours only."""
        c = self.cfg.get("checkin") or {}
        if not c.get("enabled", True) or not self.cfg.get("proactive", True):
            return
        hr = dt.datetime.now().hour
        if hr < int(c.get("from_hour", 10)) or hr >= int(c.get("to_hour", 22)):
            return
        every = max(1, int(c.get("every_hours", 3))) * 3600
        if time.time() - self.last_checkin < every:
            return
        try:                                       # don't interrupt a booked do-not-disturb block
            from .schedule import busy_now
            if busy_now():
                return
        except Exception:
            pass
        self.last_checkin = time.time()
        t = self.cfg.get("user_title", "sir")
        line = f"What are you working on right now, {t}? Tell me and I'll log it and work round it."
        try:
            self.say(line)
        except Exception:
            pass
        try:
            self.emit("toast", text="📋 What are you up to? Tell me and I'll log it.")
        except Exception:
            pass

    def _card(self, key, kind, title, sound=True, **data):
        if key in self.seen:
            return
        self.seen.add(key)
        self.last_card = time.time()
        try:
            from .holo import emit_card
            emit_card(kind, title, proactive=True, **data)
            if sound:
                self.emit("proactive", title=title)
        except Exception:
            pass

    def _quiet(self):
        g = CTX.get("gaming")
        s = CTX.get("saver")
        return (g and g.active) or (s and s.on) or not self.cfg.get("proactive", True)

    def _loop(self):
        from .jobs import idle_seconds
        time.sleep(25)
        first = True
        while True:
            try:
                today = time.strftime("%Y-%m-%d")
                if today != self.day:
                    self.day, self.seen = today, set()
                self._daily_brief(today)         # fires even while you're away (it's a push, not a pop-up)
                idle = idle_seconds()
                if idle > 20 * 60 and self.away_since is None:
                    self.away_since = time.time() - idle
                if not self._quiet() and idle < 60:
                    if self.away_since:
                        self._welcome_back(self.away_since)
                        self.away_since = None
                    if first:
                        self._briefing()
                        first = False
                    self._checks()
                    self._checkin()
            except Exception:
                pass
            _nap(45)

    # ------------------------------------------------------------------ what's worth saying
    def _daily_brief(self, today):
        """v8.2: once a day, push a full brief to the phone + Telegram at the set time — even when away."""
        b = self.cfg.get("brief") or {}
        if not b.get("enabled", True) or not self.cfg.get("proactive", True) or self.brief_pushed == today:
            return
        try:
            bt = dt.datetime.strptime(str(b.get("time", "07:00")), "%H:%M")
        except Exception:
            return
        now = dt.datetime.now()
        set_today = now.replace(hour=bt.hour, minute=bt.minute, second=0, microsecond=0)
        delta = (now - set_today).total_seconds()
        if delta < 0 or delta > 3 * 3600:       # only within 3h after the set time (no late-night catch-up)
            return
        self.brief_pushed = today
        plan_line = ""
        if b.get("auto_plan", True):               # v8.17: ORION plans (and optionally books) the day each morning
            try:
                from . import strategist
                if b.get("auto_book", True):
                    strategist.book_my_day("today")
                else:
                    strategist.plan_day("today")
                st = strategist.latest() or {}
                if st.get("headline"):
                    plan_line = f"\n\n📋 Today's plan: {st['headline']}."
                    if st.get("focus"):
                        plan_line += f" Focus: {st['focus']}."
                    if b.get("auto_book", True):
                        plan_line += " I've booked it into your calendar and put it on your HUD."
            except Exception:
                pass
        try:
            items, text = build_brief(self.cfg, with_email=True)
            if items or plan_line:
                self.notify((text or "") + plan_line, important=True)
        except Exception:
            pass

    def _briefing(self):
        items = _gather_items(self.cfg)          # on-screen pop-up when you sit down (no email call — keep it snappy)
        if items:
            h = dt.datetime.now().hour
            self._card("brief", "points", ("Good morning" if h < 12 else "Good afternoon" if h < 18 else "Good evening") +
                       f", {self.cfg.get('user_title', 'sir')}", items=items, icon="🌅" if h < 12 else "👋",
                       actions=[{"label": "Read it to me", "say": "give me a quick briefing out loud"}, {"label": "Dashboard", "page": "dash"}])

    def _welcome_back(self, since):
        mins = int((time.time() - since) / 60)
        items = []
        try:
            from .autonomy import recent
            done = [e for e in recent(20) if e.get("ts", 0) >= since or e.get("t", "") >= time.strftime("%Y-%m-%d %H:%M", time.localtime(since))]
            items += [f"🤖 {e['text'][:90]}" for e in done[-3:]]
        except Exception:
            pass
        try:
            jobs = CTX.get("jobs")
            fin = [j for j in (jobs.jobs if jobs else []) if (j.get("finished") or 0) >= since and j["status"] in ("done", "failed")]
            items += [f"{'✅' if j['status'] == 'done' else '⚠️'} {j['title'][:80]}" for j in fin[-3:]]
        except Exception:
            pass
        try:
            from .root import recent_log
            dms = [e for e in recent_log(30) if e["kind"] == "received" and e.get("t", "") >= time.strftime("%Y-%m-%d %H:%M", time.localtime(since))]
            if dms:
                items.append(f"✉ {len(dms)} DM(s) on Root — latest from {dms[-1].get('who', '?')}")
        except Exception:
            pass
        # Jarvis-style spoken welcome when you sit back down (not too often, never late at night)
        h = dt.datetime.now().hour
        if (mins >= 45 and 7 <= h < 23 and time.time() - self.last_greet > 2 * 3600
                and self.cfg.get("voice", {}).get("greetings", True)):
            self.last_greet = time.time()
            t = self.cfg.get("user_title", "sir")
            part = "Good morning" if h < 12 else "Good afternoon" if h < 18 else "Good evening"
            line = f"{part}, {t}. Welcome back."
            try:
                from .schedule import upcoming
                up = upcoming(1)[:1]
                if up:
                    line += f" Next up: {up[0]['title']} at {up[0]['at']:%H:%M}."
            except Exception:
                pass
            jobs_done = sum(1 for i in items if i.startswith("✅"))
            if jobs_done:
                line += f" I finished {jobs_done} job{'s' if jobs_done > 1 else ''} while you were away."
            self.say(line)
        if items and mins >= 20:
            self._card(f"back-{int(since)}", "points", f"While you were away ({mins // 60}h {mins % 60}m)" if mins >= 60 else f"While you were away ({mins} min)",
                       items=items[:6], icon="🛰️", actions=[{"label": "Tell me more", "say": "what did you get done while I was away?"}])

    def _checks(self):
        now = dt.datetime.now()
        try:                                                     # starting soon
            from .schedule import upcoming
            for o in upcoming(1):
                mins = (o["at"] - now).total_seconds() / 60
                if 0 < mins <= 15:
                    self._card(f"ev-{o['title']}-{o['at']:%H%M}", "event", o["title"], icon="⏰", at=o["at"].strftime("%H:%M"),
                               ts=o["at"].timestamp(),
                               text=f"{o['at']:%H:%M} — {o['title']}" + (f"\n{o.get('notes', '')}" if o.get("notes") else ""),
                               actions=[{"label": "Snooze 10 min", "say": f"remind me about {o['title']} in 10 minutes"}, {"label": "Open plan", "page": "sched"}])
        except Exception:
            pass
        try:                                                     # homework due tomorrow (after school)
            if now.hour >= 16:
                from .life import homework
                due = [h for h in homework() if not h.get("done") and h["days"] == 1]
                if due:
                    self._card("hw-tomorrow", "checklist", "Due tomorrow", items=[f"{h['subject']} — {h['task']}" for h in due[:5]], icon="📝",
                               actions=[{"label": "Plan tonight", "say": "plan my homework for tonight around my schedule"}, {"label": "Open homework", "page": "study"}])
        except Exception:
            pass
        try:                                                     # rain coming
            if 7 <= now.hour <= 21:
                from .life import forecast
                w = forecast("")
                if w.get("rain_at"):
                    rh = int(w["rain_at"][:2])
                    if 0 <= rh - now.hour <= 2:
                        self._card(f"rain-{rh}", "weather", f"Rain around {w['rain_at']}", weather=w, actions=[{"label": "Full forecast", "say": "what's the weather for the rest of today?"}])
        except Exception:
            pass
        try:                                                     # too much YouTube/TikTok tonight
            if now.hour >= 18:
                from .life import screen_day
                for app, mins in screen_day()[:6]:
                    if app.lower() in ("youtube", "tiktok") and mins >= 90:
                        self._card(f"st-{app}", "text", f"{app}: {mins // 60}h {mins % 60}m today",
                                   text="Shall I start a 25-minute focus round?", icon="📵",
                                   actions=[{"label": "Focus 25", "say": "start a 25 minute focus session"}, {"label": "Not now", "page": ""}])
        except Exception:
            pass
        try:                                                     # money goal milestones
            from .money import goals
            for g in goals():
                top = max([m for m in (25, 50, 75, 100) if g["pct"] >= m], default=0)
                key = f"goal-{g['name']}"
                prev = next((int(k.split("@")[1]) for k in self.once if k.startswith(key + "@")), None)
                if prev is None:                                 # first look: remember, don't announce old progress
                    self.once.add(f"{key}@{top}")
                elif top > prev:
                    self.once.discard(f"{key}@{prev}")
                    self.once.add(f"{key}@{top}")
                    m = top
                    self._card(f"goal-{g['name']}-{m}", "ring", g["name"], value=g["pct"],
                                   text=f"£{g['got']:.0f} of £{g['target']:.0f} · £{g['per_week']}/week to go", sound=m == 100, icon="🎯",
                                   actions=[{"label": "CEO page", "page": "ventures"}])
        except Exception:
            pass
