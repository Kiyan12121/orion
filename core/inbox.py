"""Email for ORION — read and send mail over IMAP/SMTP.

Works today with any provider that allows an app password (Gmail, Yahoo, iCloud): you turn on 2-step
verification, create an app password, and paste it into ORION. ORION stores it locally in your config
and talks straight to the mail server — nothing goes through anyone else.

Outlook/Microsoft personal accounts no longer allow app passwords (they require OAuth sign-in), so they
need the OAuth path (added separately); mail_setup will tell you if you try an Outlook address here.

Reading is free-and-easy. Sending composes the message and hands it back for a yes before it goes —
ORION doesn't fire off email on its own.
"""
import email as _email
import imaplib
import smtplib
import ssl
import time
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import parseaddr, parsedate_to_datetime

from .tools import CTX, tool

PROVIDERS = {
    "gmail":  {"imap": ("imap.gmail.com", 993), "smtp": ("smtp.gmail.com", 587), "oauth": False,
               "help": "myaccount.google.com → Security → 2-Step Verification (on) → App passwords"},
    "yahoo":  {"imap": ("imap.mail.yahoo.com", 993), "smtp": ("smtp.mail.yahoo.com", 587), "oauth": False,
               "help": "Yahoo account security → Generate app password"},
    "icloud": {"imap": ("imap.mail.me.com", 993), "smtp": ("smtp.mail.me.com", 587), "oauth": False,
               "help": "appleid.apple.com → Sign-In & Security → App-Specific Passwords"},
    "outlook": {"oauth": True},
}
_DOMAINS = {"gmail.com": "gmail", "googlemail.com": "gmail", "yahoo.com": "yahoo", "ymail.com": "yahoo",
            "icloud.com": "icloud", "me.com": "icloud", "mac.com": "icloud",
            "outlook.com": "outlook", "hotmail.com": "outlook", "live.com": "outlook", "msn.com": "outlook"}


def _title():
    return CTX.get("config", {}).get("user_title", "sir")


def _cfg():
    return CTX.get("config", {}).setdefault("mail", {"accounts": []})


def _save():
    s = CTX.get("save_config")
    if s:
        s()


def _provider_for(addr):
    dom = (addr.rsplit("@", 1)[-1] if "@" in addr else "").lower()
    return _DOMAINS.get(dom)


def _account(label="", prefer=""):
    accs = _cfg()["accounts"]
    if not accs:
        return None
    if label:
        label = label.lower()
        for a in accs:
            if a["label"].lower() == label or a["email"].lower() == label or label in a["email"].lower():
                return a
    if prefer:                                   # 'own' = ORION's own address, 'me' = the user's personal
        for a in accs:
            if a.get("role") == prefer:
                return a
    return accs[0]


def _dec(s):
    try:
        return str(make_header(decode_header(s or "")))
    except Exception:
        return s or ""


def _connect(acc):
    host, port = acc["imap"]
    m = imaplib.IMAP4_SSL(host, port, ssl_context=ssl.create_default_context())
    m.login(acc["email"], acc["pw"])
    return m


def _body_and_snip(msg):
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition", "")):
                try:
                    body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
                    break
                except Exception:
                    pass
        if not body:
            for part in msg.walk():
                if part.get_content_type() == "text/html":
                    try:
                        import re
                        html = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
                        body = re.sub(r"<[^>]+>", " ", html)
                        break
                    except Exception:
                        pass
    else:
        try:
            body = msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", "replace")
        except Exception:
            body = str(msg.get_payload())
    body = " ".join(body.split())
    return body, (body[:160] + ("…" if len(body) > 160 else ""))


@tool("EMAIL: link an email account to ORION (Gmail, Yahoo or iCloud, using an app password). "
      "2-step verification must be on, then create an app password and paste it here. Use for "
      "'connect my gmail', 'link my email'.",
      {"email": ("string", "Your email address", True),
       "app_password": ("string", "The app password you generated (NOT your normal login password)", True),
       "label": ("string", "A short name for this account, e.g. 'personal' (optional)", False),
       "whose": ("string", "'mine' for your own inbox (default), or 'orion' if this is ORION's own address to send as", False)})
def mail_setup(email, app_password, label="", whose="mine"):
    addr = (email or "").strip()
    pw = (app_password or "").strip().replace(" ", "")
    if "@" not in addr or len(pw) < 6:
        return "ERROR: give me a valid email and its app password."
    prov = _provider_for(addr)
    if prov == "outlook":
        return (f"Outlook/Microsoft accounts don't accept app passwords any more, {_title()} — they need an "
                f"OAuth sign-in. Say 'set up outlook' and I'll run the browser login for it instead.")
    if not prov:
        return (f"I don't have preset servers for that address, {_title()}. Tell me your IMAP host and I'll add it, "
                f"or use a Gmail/Yahoo/iCloud address.")
    p = PROVIDERS[prov]
    role = "own" if str(whose).lower() in ("orion", "jarvis", "its", "own", "orions") else "me"
    acc = {"id": addr.split("@")[0][:12], "label": (label or ("orion" if role == "own" else prov)).strip()[:24],
           "email": addr, "pw": pw, "role": role,
           "imap": list(p["imap"]), "smtp": list(p["smtp"]), "provider": prov, "added": time.time()}
    # test the login (runs on your PC where the mail server is reachable)
    try:
        m = _connect(acc)
        m.select("INBOX")
        m.logout()
    except imaplib.IMAP4.error:
        return (f"That login was refused, {_title()}. Double-check it's an *app password* (not your normal one) "
                f"and that 2-step verification is on. Set one up: {p['help']}.")
    except Exception as e:
        return f"Couldn't reach the mail server ({str(e)[:80]}). Are you online? Try again."
    accs = _cfg()["accounts"]
    accs[:] = [a for a in accs if a["email"].lower() != addr.lower()] + [acc]
    _save()
    if role == "own":
        return (f"Linked {addr} as ORION's own address, {_title()} — I'll send from this when you say "
                f"'email X from Jarvis'. Link your personal inbox too so I can read your mail.")
    return f"Linked your inbox {addr}, {_title()}. Try 'check my email'."


def unread_count(label=""):
    """Quick int of unread in the preferred inbox — used by the daily brief. None if no account or error.
    Internal helper (not a tool): the mail_accounts @tool was mis-attached here; restored below."""
    acc = _account(label, "me")
    if not acc:
        return None
    try:
        m = _connect(acc)
        m.select("INBOX")
        typ, data = m.search(None, "UNSEEN")
        n = len(data[0].split()) if data and data[0] else 0
        m.logout()
        return n
    except Exception:
        return None


@tool("EMAIL: list the email accounts linked to ORION.")
def mail_accounts():
    accs = _cfg()["accounts"]
    if not accs:
        return (f"No email linked yet, {_title()}. Turn on 2-step verification, make an app password, then "
                f"'connect my gmail' with it.")
    return "Linked email: " + "; ".join(f"{a['label']} ({a['email']}" + (" · ORION's own" if a.get('role')=='own' else " · yours") + ")" for a in accs)


@tool("EMAIL: unlink an email account.",
      {"label": ("string", "Which account (label or address)", True)})
def mail_unlink(label):
    acc = _account(label)
    if not acc:
        return f"No matching account, {_title()}."
    _cfg()["accounts"].remove(acc)
    _save()
    return f"Unlinked {acc['email']}, {_title()}."


@tool("EMAIL: check recent/unread email — a quick summary of who emailed and about what. "
      "Use for 'check my email', 'any new emails', 'what's in my inbox'.",
      {"label": ("string", "Which account (optional, defaults to the first)", False),
       "count": ("integer", "How many to show (default 8)", False),
       "unread_only": ("boolean", "Only unread (default true)", False)})
def mail_unread(label="", count=8, unread_only=True):
    acc = _account(label, "me")
    if not acc:
        return mail_accounts()
    n = min(max(int(count or 8), 1), 25)
    try:
        m = _connect(acc)
        m.select("INBOX")
        typ, data = m.search(None, "UNSEEN" if unread_only else "ALL")
        ids = (data[0].split() if data and data[0] else [])[-n:][::-1]
        out = []
        for i in ids:
            typ, md = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            if not md or not md[0]:
                continue
            hdr = _email.message_from_bytes(md[0][1])
            frm = parseaddr(_dec(hdr.get("From", "")))
            when = ""
            try:
                when = parsedate_to_datetime(hdr.get("Date", "")).strftime("%d %b %H:%M")
            except Exception:
                pass
            out.append({"uid": i.decode(), "from": frm[0] or frm[1], "subject": _dec(hdr.get("Subject", "(no subject)")), "when": when})
        m.logout()
    except Exception as e:
        return f"Couldn't read your inbox, {_title()} ({str(e)[:80]}). Still linked right?"
    if not out:
        return f"No {'unread ' if unread_only else ''}email right now, {_title()}. Inbox zero."
    try:
        from .holo import emit_card
        emit_card("points", f"{'Unread' if unread_only else 'Inbox'} · {acc['label']}",
                  items=[f"{o['from']} — {o['subject']}" + (f"  ({o['when']})" if o['when'] else "") for o in out])
    except Exception:
        pass
    lines = [f"{i+1}. {o['from']} — {o['subject']}" + (f"  · {o['when']}" if o['when'] else "") for i, o in enumerate(out)]
    return (f"{'Unread' if unread_only else 'Recent'} email ({len(out)}) on {acc['label']}, {_title()}:\n" +
            "\n".join(lines) + "\n(Say 'read number 1' for the full message.)")


@tool("EMAIL: search your inbox.",
      {"query": ("string", "What to look for (sender, subject or word)", True),
       "label": ("string", "Which account (optional)", False)})
def mail_search(query, label=""):
    acc = _account(label, "me")
    if not acc:
        return mail_accounts()
    q = (query or "").strip()
    try:
        m = _connect(acc)
        m.select("INBOX")
        typ, data = m.search(None, "TEXT", '"%s"' % q.replace('"', ""))
        ids = (data[0].split() if data and data[0] else [])[-10:][::-1]
        out = []
        for i in ids:
            typ, md = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            if md and md[0]:
                hdr = _email.message_from_bytes(md[0][1])
                frm = parseaddr(_dec(hdr.get("From", "")))
                out.append(f"{frm[0] or frm[1]} — {_dec(hdr.get('Subject','(no subject)'))}")
        m.logout()
    except Exception as e:
        return f"Search failed, {_title()} ({str(e)[:80]})."
    if not out:
        return f"Nothing matching \"{q}\", {_title()}."
    return f"Found {len(out)} for \"{q}\":\n" + "\n".join(f"{i+1}. {s}" for i, s in enumerate(out))


@tool("EMAIL: read a specific recent message in full by its number from the last check.",
      {"uid": ("string", "The message's uid (from the check list)", True),
       "label": ("string", "Which account (optional)", False)})
def mail_read(uid, label=""):
    acc = _account(label, "me")
    if not acc:
        return mail_accounts()
    try:
        m = _connect(acc)
        m.select("INBOX")
        typ, md = m.fetch(str(uid).encode(), "(RFC822)")
        if not md or not md[0]:
            m.logout()
            return f"Couldn't find that message, {_title()}."
        msg = _email.message_from_bytes(md[0][1])
        frm = parseaddr(_dec(msg.get("From", "")))
        body, _ = _body_and_snip(msg)
        m.logout()
    except Exception as e:
        return f"Couldn't open it, {_title()} ({str(e)[:80]})."
    return (f"From: {frm[0]} <{frm[1]}>\nSubject: {_dec(msg.get('Subject','(no subject)'))}\n\n{body[:1800]}"
            + ("…" if len(body) > 1800 else ""))


@tool("EMAIL: send an email. ORION shows you the message first and only sends on your 'yes'. "
      "Pass confirm=true to actually send after you've seen it.",
      {"to": ("string", "Recipient address", True),
       "subject": ("string", "Subject line", True),
       "body": ("string", "The message", True),
       "label": ("string", "Which of your accounts to send from (optional)", False),
       "confirm": ("boolean", "Set true to actually send (default false = just preview)", False)})
def mail_send(to, subject, body, label="", confirm=False):
    acc = _account(label, "own")
    if not acc:
        return mail_accounts()
    to = (to or "").strip()
    if "@" not in to:
        return "ERROR: that recipient doesn't look like an email address."
    if not confirm:
        return (f"Ready to send from {acc['email']}, {_title()} — say 'send it' to confirm:\n\n"
                f"To: {to}\nSubject: {subject}\n\n{body}")
    msg = EmailMessage()
    msg["From"] = acc["email"]
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        host, port = acc["smtp"]
        with smtplib.SMTP(host, port, timeout=20) as s:
            s.starttls(context=ssl.create_default_context())
            s.login(acc["email"], acc["pw"])
            s.send_message(msg)
    except Exception as e:
        return f"Send failed, {_title()} ({str(e)[:90]})."
    return f"Sent to {to}, {_title()}. ✅"


@tool("EMAIL: reply to a message you've just read/listed, by its uid. Shows the reply first and sends "
      "only on your confirm.",
      {"uid": ("string", "The message's uid from the check/search list", True),
       "body": ("string", "Your reply text", True),
       "label": ("string", "Which inbox the message is in (optional)", False),
       "confirm": ("boolean", "Set true to actually send (default false = preview)", False)})
def mail_reply(uid, body, label="", confirm=False):
    acc = _account(label, "me")
    if not acc:
        return mail_accounts()
    try:
        m = _connect(acc)
        m.select("INBOX")
        typ, md = m.fetch(str(uid).encode(), "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID)])")
        m.logout()
        if not md or not md[0]:
            return f"Couldn't find that message, {_title()}."
        hdr = _email.message_from_bytes(md[0][1])
        to = parseaddr(_dec(hdr.get("From", "")))[1]
        subj = _dec(hdr.get("Subject", ""))
        mid = hdr.get("Message-ID", "")
    except Exception as e:
        return f"Couldn't open it to reply, {_title()} ({str(e)[:80]})."
    rsub = subj if subj.lower().startswith("re:") else "Re: " + subj
    sender = _account("", "own") or acc           # reply from ORION's own address if it has one, else the inbox
    if not confirm:
        return (f"Reply ready from {sender['email']}, {_title()} — say 'send it':\n\n"
                f"To: {to}\nSubject: {rsub}\n\n{body}")
    msg = EmailMessage(); msg["From"] = sender["email"]; msg["To"] = to; msg["Subject"] = rsub
    if mid:
        msg["In-Reply-To"] = mid; msg["References"] = mid
    msg.set_content(body)
    try:
        host, port = sender["smtp"]
        with smtplib.SMTP(host, port, timeout=20) as sm:
            sm.starttls(context=ssl.create_default_context()); sm.login(sender["email"], sender["pw"]); sm.send_message(msg)
    except Exception as e:
        return f"Reply failed, {_title()} ({str(e)[:90]})."
    return f"Replied to {to}, {_title()}. \u2705"


@tool("EMAIL: a short brief of your unread mail — who, about what, and anything that looks urgent. "
      "Good for a morning catch-up or to push to your phone.",
      {"label": ("string", "Which inbox (optional)", False)})
def mail_brief(label=""):
    acc = _account(label, "me")
    if not acc:
        return mail_accounts()
    _URGENT = ("urgent", "asap", "deadline", "today", "overdue", "final notice", "payment", "invoice",
               "action required", "expiring", "suspended", "verify")
    try:
        m = _connect(acc); m.select("INBOX")
        typ, data = m.search(None, "UNSEEN")
        ids = (data[0].split() if data and data[0] else [])[-20:][::-1]
        rows = []
        for i in ids:
            typ, md = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
            if md and md[0]:
                hdr = _email.message_from_bytes(md[0][1])
                frm = parseaddr(_dec(hdr.get("From", "")))
                sub = _dec(hdr.get("Subject", "(no subject)"))
                rows.append((frm[0] or frm[1], sub))
        m.logout()
    except Exception as e:
        return f"Couldn't build the brief, {_title()} ({str(e)[:80]})."
    if not rows:
        return f"Inbox zero, {_title()} — no unread mail."
    urgent = [r for r in rows if any(w in (r[0] + " " + r[1]).lower() for w in _URGENT)]
    lines = [f"\U0001f4e7 {len(rows)} unread on {acc['label']}, {_title()}:"]
    if urgent:
        lines.append("\u26a0\ufe0f Looks time-sensitive:")
        lines += [f"  \u2022 {a} — {s}" for a, s in urgent[:5]]
        lines.append("Rest:")
    lines += [f"  \u2022 {a} — {s}" for a, s in rows[:10] if (a, s) not in urgent[:5]][:10]
    return "\n".join(lines)


class MailWatcher:
    """Pings you when new mail lands in a linked inbox (opt-in, light poll)."""

    def __init__(self, cfg, notify):
        import threading
        self.cfg, self.notify = cfg, notify
        self._seen = {}
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        time.sleep(40)
        while True:
            try:
                mc = self.cfg.get("mail", {})
                if mc.get("notify", True):
                    for acc in [a for a in mc.get("accounts", []) if a.get("role") == "me"]:
                        try:
                            m = _connect(acc); m.select("INBOX")
                            typ, data = m.search(None, "UNSEEN")
                            ids = set((data[0].split() if data and data[0] else []))
                            new = ids - self._seen.get(acc["email"], ids if acc["email"] not in self._seen else set())
                            first = acc["email"] not in self._seen
                            self._seen[acc["email"]] = ids
                            if not first:
                                for i in list(new)[:4]:
                                    typ, md = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
                                    if md and md[0]:
                                        hdr = _email.message_from_bytes(md[0][1]); frm = parseaddr(_dec(hdr.get("From", "")))
                                        self.notify(f"\U0001f4e7 New email \u2014 {frm[0] or frm[1]}: {_dec(hdr.get('Subject','(no subject)'))}", True)
                            m.logout()
                        except Exception:
                            pass
            except Exception:
                pass
            time.sleep(max(120, int(self.cfg.get("mail", {}).get("interval", 300))))
