"""What ORION can do — a plain-English, categorised guide with example phrases, so everything that's
been built is discoverable. One source of truth (CATS) powers the 'what can you do' command and the
ORION-COMMANDS cheat-sheet."""
from .tools import CTX, tool

CATS = [
    ("Your day", [
        "\"Show me my day\" — the Today page: a 24-hour dial of your day, your next move, homework, exams, money, channel and habits",
        "\"Plan my day\" — ORION builds a prioritised timeline and puts it on your HUD",
        "\"Book my day\" — same, but it also books every block into your calendar",
        "\"What should I do now?\" — the single best next move, with a first step",
        "\"What's on today?\" — your schedule",
        "ORION also plans your day automatically each morning (toggle in Settings → Automation)",
    ]),
    ("Low-RAM mode (small laptops)", [
        "The chip button at the top, or \"turn on low RAM mode\" — about half the memory: no animations, wake word or clip buffer",
    ]),
    ("Pocket (lists, countdowns, money between friends)", [
        "\"Add milk and eggs to my shopping list\" — any list you like; \"what's on my shopping list?\"",
        "\"Sam's birthday is 4 March\" / \"countdown to Christmas\"",
        "\"Sam owes me £5 for pizza\"  ·  \"who owes me money?\"  ·  \"Sam paid me back\"",
        "\"Save this as my price reply: ...\"  ·  \"copy my price reply\"",
    ]),
    ("Progress, quests and journal", [
        "\"What level am I?\" — XP from focus, homework, habits and money, with three quests a day",
        "\"Journal: today was good, I ...\" — one line a day, kept on this PC",
        "The focus room (Study page or Ctrl+K) — a full-screen timer with calm sounds",
    ]),
    ("Quick answers and stream fun", [
        "\"15% of 80\"  ·  \"70 kg in stone\" — instant, and Ctrl+K works them out as you type",
        "\"Spin the wheel: Sam, Joe, Mia\" — a prize wheel for giveaways and dares  ·  \"flip a coin\"  ·  \"roll 2d6\"",
    ]),
    ("Catching up", [
        "\"What did I miss?\" — reminders and alerts you haven't seen; the bell keeps two weeks of them, even after a restart",
        "Ctrl+K — find any page or command by typing roughly what you want; start with \"jot\" to capture a thought",
    ]),
    ("Jots (quick capture)", [
        "Ctrl+J, or \"jot ...\" — throw a thought at ORION and it files it: homework, calendar, exams, habits, ideas or notes",
        "\"Jot maths homework page 42 due Friday\"  ·  \"jot dentist Tuesday at 4\"  ·  \"jot video idea: ...\"",
        "Anything unclear waits in your jot inbox (\"show my jots\"). Wrong place? \"Move that jot to notes\"",
    ]),
    ("Calendar & meetings", [
        "\"Book a meeting with Joe tomorrow at 4\" — with people, a place/link and a prep reminder",
        "\"Book me an hour of revision this evening\" — ORION finds a free gap and books it",
        "\"Move my revision to 6pm\" / \"reschedule the meeting to Friday\"",
        "\"Remind me to ... at ...\"  ·  \"what meetings do I have?\"  ·  repeats: daily/weekly/biweekly/monthly",
    ]),
    ("Money & ventures", [
        "\"Money centre\" — 7/30-day and all-time totals, trend and next move across every venture",
        "\"Log £20 from a flip\"  ·  \"what did I earn this week?\"",
        "Reselling: \"price check ...\", \"log a flip\", \"what sold\", \"make me a listing\"",
    ]),
    ("Content & growth (Creator Coach)", [
        "\"Content ideas\" / \"what should I stream?\" — fresh ideas for your niche, each with a hook",
        "\"Title ideas for this clip\" / \"hashtags for a clutch win\"",
        "\"Best time to post\" / \"when should I go live?\"",
        "\"Plan my content this week\"",
    ]),
    ("TikTok numbers", [
        "Streams page → Connect TikTok — the official sign-in, so there's no robot check",
        "Not connected? Just say \"I've got 980 followers\". ORION asks when a stream starts and ends",
    ]),
    ("Clipping", [
        "\"Edit this video to these requirements ...\" — ORION cuts a clip to a paid-campaign brief",
        "\"Start the clip factory\" — drop stream/podcast recordings in a folder and it auto-cuts clips while you're away",
        "\"Set clip factory brief ...\" — every drop gets cut to that campaign",
    ]),
    ("Study & GCSEs", [
        "\"Quiz me on ...\"  ·  \"make flashcards for ...\"  ·  spaced-repetition built in",
        "\"Build my revision timetable\" — aimed at your weakest topics and soonest exams",
        "\"How long until my exams?\"  ·  \"tutor me on ...\"  ·  \"mark this essay\"",
        "When an exam is near, ORION automatically makes your day revision-first",
    ]),
    ("Second screen (HUD)", [
        "\"Put yourself on my second monitor\" — the ambient command-deck HUD",
        "It changes to suit what you're doing: home, plan, focus, live, game or systems. \"Show my plan on the second screen\"",
        "Settings → Second screen: choose the monitor, or preview it in a window",
        "It also lights up automatically when the screensaver kicks in",
    ]),
    ("Email & comms", [
        "\"Connect my Gmail\"  ·  \"list my email accounts\"  ·  \"check my mail\" / \"any unread?\"",
        "\"Reply to that\" / \"send an email to ...\" — ORION shows it first, only sends on your yes",
    ]),
    ("Ideas & strategy", [
        "\"Give me a new money idea\" — realistic, low-cost ideas tailored to you",
        "\"Decide for me\" — ORION makes the call when you're stuck",
    ]),
    ("Automation & safety", [
        "\"Back up my data\" / \"restore the latest backup\" — daily local backups (kept on your PC only)",
        "\"Health check\" — tells you what's working and what needs fixing",
        "Auto-restart if it ever crashes; morning auto-planning; free-time check-ins — all in Settings → Automation",
        "Add API keys or set the connect PIN in Settings (or just paste keys in chat)",
    ]),
]


def _text(topic=""):
    t = (topic or "").strip().lower()
    cats = [c for c in CATS if (not t or t in c[0].lower() or any(t in line.lower() for line in c[1]))] or CATS
    name = CTX.get("config", {}).get("assistant_name", "ORION") if isinstance(CTX.get("config"), dict) else "ORION"
    out = [f"Here's what I can do, sir:" if not t else f"On that, sir:", ""]
    for title, lines in cats:
        out.append(f"**{title}**")
        out += [f"• {ln}" for ln in lines]
        out.append("")
    out.append("Say any of these in your own words — I'll work it out. Ask \"what can you do with X\" to narrow it down.")
    return "\n".join(out).rstrip()


@tool("Explain what ORION can do — a categorised guide of its abilities with example phrases. Use for "
      "'what can you do', 'help', 'what are your commands', 'how do I use you', 'what can you do with money/study/etc'.",
      {"topic": ("string", "optional area to focus on, e.g. money, study, calendar, clipping", False)})
def abilities(topic=""):
    return _text(topic)


def cheat_sheet_md():
    """Markdown cheat-sheet built from the same source — for the ORION-COMMANDS file."""
    out = ["# ORION — what it can do", "",
           "Everything below works in plain English, by voice or chat. You don't need the exact words.", ""]
    for title, lines in CATS:
        out.append(f"## {title}")
        out += [f"- {ln}" for ln in lines]
        out.append("")
    return "\n".join(out)
