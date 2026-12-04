"""7.18 Telegram bridge.

Chat with ORION from Telegram, and get ORION's alerts there too. Free: make a bot with @BotFather,
paste its token into ORION. The token lives only in your local config (never uploaded). ORION talks
ONLY to your chat — it ignores anyone else who messages the bot.
"""
import json
import threading
import time
import urllib.parse
import urllib.request

from .tools import CTX, tool

_API = "https://api.telegram.org/bot{token}/{method}"


class TgBot:
    def __init__(self, cfg, ask, on_link=None):
        self.cfg = cfg
        self.ask = ask                 # callback(text, source) -> {"reply": ...}
        self.on_link = on_link         # called when the chat is first learned, to persist config
        self.offset = 0
        self.alive = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _token(self):
        return (self.cfg.get("telegram_token") or "").strip()

    def _chat(self):
        return str(self.cfg.get("telegram_chat") or "").strip()

    def _call(self, method, params=None, timeout=35):
        t = self._token()
        if not t:
            return None
        try:
            data = urllib.parse.urlencode(params or {}).encode()
            with urllib.request.urlopen(_API.format(token=t, method=method), data=data, timeout=timeout) as r:
                return json.loads(r.read().decode())
        except Exception:
            return None

    def send(self, text):
        if self._token() and self._chat() and text:
            self._call("sendMessage", {"chat_id": self._chat(), "text": str(text)[:4000]}, timeout=15)

    def _loop(self):
        time.sleep(5)
        while self.alive:
            if not self._token():
                time.sleep(10)
                continue
            r = self._call("getUpdates", {"offset": self.offset, "timeout": 25})
            if not r or not r.get("ok"):
                time.sleep(5)
                continue
            for u in r.get("result", []):
                self.offset = u["update_id"] + 1
                msg = u.get("message") or u.get("edited_message")
                if not msg:
                    continue
                cid = str(msg.get("chat", {}).get("id", ""))
                text = (msg.get("text") or "").strip()
                if not text:
                    continue
                if not self._chat():                       # first message after setup links this chat to ORION
                    self.cfg["telegram_chat"] = cid
                    self.on_link and self.on_link()
                    self.send("✅ Linked. I'll send your ORION alerts here, and you can talk to me from Telegram anytime. "
                              "Try: what's my week looking? · flips report · is a Nike tech fleece worth flipping?")
                    continue
                if cid != self._chat():
                    continue                               # ignore anyone who isn't you
                if text.lower() in ("/start", "/help"):
                    self.send("I'm ORION. Message me anything — questions, jobs, 'what's X worth', 'flips report', "
                              "'start a focus round'. I'll also ping you here with alerts.")
                    continue
                try:
                    out = self.ask(text, "telegram") or {}
                    reply = out.get("reply") or "…"
                except Exception as e:
                    reply = "Hit an error: " + str(e)[:200]
                self.send(reply)


@tool("Link ORION to Telegram. Paste the bot token from @BotFather (message BotFather, send /newbot). "
      "After saving, open Telegram, find your bot and press Start so ORION knows it's you. Then ORION can ping "
      "you on Telegram and you can chat to it from anywhere.",
      {"token": ("string", "Bot token from BotFather, like 123456789:ABCdef...", True)})
def telegram_setup(token):
    t = (token or "").strip()
    if ":" not in t or len(t) < 20:
        return ("That doesn't look like a bot token. In Telegram, message @BotFather, send /newbot, follow the steps, "
                "and paste the token it gives you.")
    cfg = CTX.get("config", {})
    cfg["telegram_token"] = t
    cfg["telegram_chat"] = ""
    try:
        from . import config as config_mod
        config_mod.save(cfg)
    except Exception:
        pass
    bot = CTX.get("telegram")
    if bot:
        bot.offset = 0
    return ("Saved your Telegram bot token. Now open Telegram, find your bot and press Start (or send it any message) — "
            "I'll confirm here once we're linked.")


@tool("Check the Telegram link, or send a test message to your Telegram.")
def telegram_status():
    cfg = CTX.get("config", {})
    if not cfg.get("telegram_token"):
        return "Telegram isn't set up yet. Make a bot with @BotFather and give me the token with 'set up telegram'."
    if not cfg.get("telegram_chat"):
        return "Your token's saved, but you haven't messaged the bot yet — open Telegram, find your bot and press Start."
    bot = CTX.get("telegram")
    if bot:
        threading.Thread(target=lambda: bot.send("✅ Test from ORION — Telegram's working."), daemon=True).start()
    return "Telegram's linked. I just sent a test message there, sir."
