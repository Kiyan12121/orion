"""Playbooks (v8.3): your recurring money/content/study workflows as one-command missions.

Each playbook is a ready-written goal fired through the existing mission engine, so ORION
works the whole thing end to end on its own, saves everything to a mission folder with a
report, and rings you when it's done. Dangerous steps (sending/posting) stay preview-only —
the underlying autopilot never sends on its own. They're ordinary tools, so a schedule or
routine can fire one too (e.g. 'run the flip finder every Saturday')."""
import difflib

from .tools import CTX, tool

PLAYBOOKS = {
    "flips": {
        "emoji": "👟", "title": "Flip finder",
        "goal": ("Research what's trending and in demand on Vinted right now, find 3–5 realistic flips I could "
                 "buy low and resell for profit — each with a target buy price, expected resale and the margin — "
                 "and draft a listing for the single best one. Save a FLIPS.md summary I can act on."),
    },
    "clipnight": {
        "emoji": "🎬", "title": "Clip night", "heavy": True,
        "goal": ("Find my most recent stream or long recording in my videos folder, cut it into 2–3 vertical short "
                 "clips with strong hooks and captions, and save them ready to post. Write a short note on which "
                 "clip to post first and why."),
    },
    "moneycheck": {
        "emoji": "💷", "title": "Money check",
        "goal": ("Give me the money command-centre snapshot across every venture, draft (do NOT send) follow-up "
                 "messages for any cold leads, and tell me the single best money move for this week."),
    },
    "revise": {
        "emoji": "📚", "title": "Revision set",
        "goal": ("For my nearest exam, build a focused revision plan for this week, plus a set of flashcards and a "
                 "short quiz on the next topic I need to cover. Save it all so I can revise straight away."),
    },
    "contentplan": {
        "emoji": "📈", "title": "Content plan",
        "goal": ("Look at my TikTok growth and recent posts and plan 5 content/clip ideas for this week — each with "
                 "a hook, the best time to post, and which trend or sound it rides. Save a CONTENT.md plan."),
    },
}

_ALIASES = {
    "flip finder": "flips", "flip": "flips", "flips": "flips", "reselling": "flips",
    "clip night": "clipnight", "clips": "clipnight", "clipping": "clipnight", "shorts": "clipnight",
    "money check": "moneycheck", "money": "moneycheck", "ceo": "moneycheck",
    "revision": "revise", "revision set": "revise", "revise": "revise", "study": "revise",
    "content plan": "contentplan", "content": "contentplan", "tiktok": "contentplan",
}


def _resolve(name):
    k = (name or "").strip().lower()
    if k in PLAYBOOKS:
        return k
    if k in _ALIASES:
        return _ALIASES[k]
    # fuzzy: match against names, titles and aliases
    pool = list(PLAYBOOKS) + list(_ALIASES)
    hit = difflib.get_close_matches(k, pool, n=1, cutoff=0.6)
    if hit:
        return _ALIASES.get(hit[0], hit[0])
    for key, p in PLAYBOOKS.items():          # substring on the title
        if k and (k in p["title"].lower() or key in k):
            return key
    return None


@tool("Run a PLAYBOOK — a whole recurring workflow in one go (ORION does every step on its own and reports back): "
      "'flips' (find flips + draft a listing), 'clipnight' (cut shorts from your last stream), "
      "'moneycheck' (money snapshot + draft follow-ups + best move), 'revise' (revision plan + flashcards + quiz), "
      "'contentplan' (5 TikTok ideas for the week). Nothing is sent or posted automatically.",
      {"name": ("string", "Which playbook: flips, clipnight, moneycheck, revise or contentplan", True)})
def playbook(name):
    key = _resolve(name)
    if not key:
        opts = ", ".join(f"{p['emoji']} {k}" for k, p in PLAYBOOKS.items())
        return f"Don't know that playbook. Try one of: {opts}."
    p = PLAYBOOKS[key]
    try:
        from .learning import mission_start
    except Exception:
        return "Mission engine isn't available right now."
    res = mission_start(p["goal"], heavy=bool(p.get("heavy")))
    return f"{p['emoji']} {p['title']} playbook launched — {res}"


@tool("List the playbooks (one-command workflows) ORION can run for you.")
def playbooks_list():
    t = CTX.get("user_title", "sir")
    lines = [f"Your playbooks, {t} — say \u201crun the <name> playbook\u201d:"]
    lines += [f"{p['emoji']} {k} — {p['title']}" for k, p in PLAYBOOKS.items()]
    return "\n".join(lines)
