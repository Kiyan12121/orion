"""Official TikTok sign-in (8.35). TikTok hands over your own numbers because you said it could, so there's no robot check.

You make a free app at developers.tiktok.com (its Sandbox needs no review for your own account), paste its two keys in,
press Connect and approve it on TikTok's own page. ORION never sees your password and only asks to read your profile
numbers: it can't post, follow or message. Keys and sign-in are saved in data/tiktok_auth.json, on this PC only.

Rules from TikTok's docs worth remembering: PKCE is required and its challenge is HEX sha256 (not the usual base64url);
the access token lasts about 2 hours; every renewal returns a NEW refresh token and the old one stops working."""
import hashlib
import hmac
import html
import json
import os
import secrets
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

from .paths import DATA_DIR

PATH = os.path.join(DATA_DIR, "tiktok_auth.json")
AUTHORIZE = "https://www.tiktok.com/v2/auth/authorize/"
API = "https://open.tiktokapis.com/v2"
PORTAL = "https://developers.tiktok.com/apps/"
PORT = 3455
REDIRECT = f"http://127.0.0.1:{PORT}/callback/"     # must match TikTok's Login Kit > Desktop tab exactly (its "*" port didn't work for us)
SCOPES = "user.info.basic,user.info.stats"
WAIT = 300
_lock = threading.RLock()
_flow = {"server": None, "thread": None}


class _Server(HTTPServer):
    # Linux holds a used port for a minute unless told to reuse it; on Windows "reuse" would let another program share it
    allow_reuse_address = os.name != "nt"


class NotConnected(RuntimeError):
    """There's no working sign-in, so the numbers have to be typed."""


def _load():
    try:
        with open(PATH, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save(d):
    from .safeio import write_json
    write_json(PATH, d)


def set_keys(key, secret):
    key, secret = str(key or "").strip(), str(secret or "").strip()
    with _lock:
        d = _load()
        if key and key != d.get("client_key"):
            d = {"client_secret": d.get("client_secret", "")}          # a different app: the old sign-in belongs to the old one
        if key:
            d["client_key"] = key
        if secret:
            d["client_secret"] = secret
        _save(d)
    return bool(d.get("client_key") and d.get("client_secret"))


def connected():
    d = _load()
    return bool(d.get("refresh_token")) and not d.get("broken") and d.get("refresh_until", 0) > time.time()


def status():
    """Safe to show anywhere: never includes a key or a token."""
    d = _load()
    return {"keys": bool(d.get("client_key") and d.get("client_secret")), "connected": connected(), "name": d.get("name", ""),
            "broken": bool(d.get("refresh_token")) and not connected(), "error": d.get("error", ""), "waiting": _flow["server"] is not None,
            "days": max(0, int((d.get("refresh_until", 0) - time.time()) // 86400)) if d.get("refresh_token") else 0, "redirect": REDIRECT}


def _say(r, j):
    """TikTok's error in plain words."""
    e = j.get("error")
    code = (e.get("code") if isinstance(e, dict) else e) or f"http {r.status_code}"
    msg = (e.get("message") if isinstance(e, dict) else j.get("error_description")) or ""
    return str(code), str(msg)[:200]


def _post(path, data):
    import requests
    r = requests.post(API + path, data=data, timeout=20, headers={"Content-Type": "application/x-www-form-urlencoded", "Cache-Control": "no-cache"})
    try:
        j = r.json()
    except ValueError:
        j = {}
    return r, j if isinstance(j, dict) else {}


def _keep(d, j):
    now = time.time()
    d.update(access_token=j["access_token"], access_until=now + int(j.get("expires_in", 7200)) - 120, refresh_token=j.get("refresh_token") or d.get("refresh_token"),
             refresh_until=now + int(j.get("refresh_expires_in", 180 * 86400)), scope=j.get("scope", d.get("scope", "")), broken=False, error="")
    _save(d)


def _token(force=False):
    """A working access token, renewed if it's old. One renewal at a time: a second one would use a dead refresh token."""
    with _lock:
        d = _load()
        if not d.get("refresh_token") or d.get("broken"):
            raise NotConnected("TikTok isn't connected.")
        if d.get("access_token") and d.get("access_until", 0) > time.time() and not force:
            return d["access_token"]
        r, j = _post("/oauth/token/", {"client_key": d["client_key"], "client_secret": d["client_secret"], "grant_type": "refresh_token", "refresh_token": d["refresh_token"]})
        if j.get("access_token"):
            _keep(d, j)
            return d["access_token"]
        code, msg = _say(r, j)
        if r.status_code >= 500 or r.status_code == 429 or not j:
            raise RuntimeError("TikTok is busy. I'll try again later.")        # its problem, not the sign-in's: keep the sign-in
        d.update(broken=True, error="Your TikTok sign-in has run out. Press Connect to renew it.")
        _save(d)
        raise NotConnected(d["error"] + (f" ({code})" if code else ""))


def stats():
    """{'followers','following','likes','videos','name'} straight from TikTok."""
    import requests
    for again in (False, True):
        r = requests.get(API + "/user/info/", params={"fields": "display_name,follower_count,following_count,likes_count,video_count"},
                         headers={"Authorization": f"Bearer {_token(force=again)}"}, timeout=20)
        try:
            j = r.json()
        except ValueError:
            raise RuntimeError("TikTok is busy. I'll try again later.")
        code, msg = _say(r, j)
        if code == "ok" or (r.ok and not j.get("error")):
            u = (j.get("data") or {}).get("user") or {}
            if u.get("follower_count") is None:
                raise RuntimeError("TikTok signed in, but didn't share your numbers. Reconnect and leave every switch on.")
            if u.get("display_name"):
                with _lock:
                    d = _load()
                    if d.get("name") != u["display_name"]:
                        d["name"] = str(u["display_name"])[:60]
                        _save(d)
            return {"followers": int(u["follower_count"]), "following": u.get("following_count"), "likes": u.get("likes_count"), "videos": u.get("video_count"), "name": u.get("display_name", "")}
        if code == "access_token_invalid" and not again:
            continue
        if code == "scope_not_authorized":
            raise RuntimeError("Your TikTok app isn't allowed to read numbers yet. Add the user.info.stats scope to it, then reconnect.")
        raise RuntimeError("TikTok is busy. I'll try again later." if r.status_code in (429, 500, 502, 503) else f"TikTok said no: {msg or code}")


def disconnect():
    """Tell TikTok to forget ORION, then forget the sign-in here (the app keys stay, for next time)."""
    with _lock:
        d = _load()
        if d.get("access_token"):
            try:
                _post("/oauth/revoke/", {"client_key": d["client_key"], "client_secret": d["client_secret"], "token": d["access_token"]})
            except Exception:
                pass
        _save({k: d[k] for k in ("client_key", "client_secret") if d.get(k)})


def forget():
    disconnect()
    with _lock:
        _save({})


# ------------------------------------------------------------------ the sign-in itself
def _page(title, text):
    return (f"<!doctype html><meta charset=utf-8><title>ORION</title><body style='background:#03070e;color:#e8f4fb;font:18px/1.5 Segoe UI,sans-serif;display:grid;place-items:center;height:100vh;margin:0'>"
            f"<div style='text-align:center;max-width:30em;padding:1em'><h1 style='font-weight:500'>{html.escape(title)}</h1><p>{html.escape(text)}</p></div>").encode()


def cancel():
    """Stop waiting (the listener notices within a second)."""
    _flow["server"] = None


def connect(done, opener=webbrowser.open):
    """Open TikTok's approval page and wait (in the background) for it to come back. done(ok, message) is called once."""
    d = _load()
    if not (d.get("client_key") and d.get("client_secret")):
        raise ValueError("Add your TikTok app's two keys first.")
    cancel()
    old = _flow["thread"]
    if old and old.is_alive():
        old.join(3)                     # let the last attempt free its port
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(64)[:96]
    finished = threading.Event()

    def finish(ok, msg):
        if not finished.is_set():
            finished.set()
            done(ok, msg)

    class Back(BaseHTTPRequestHandler):
        def log_message(self, *a):          # the address holds a one-time code: never log it
            pass

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if u.path.rstrip("/") != "/callback":
                self.send_error(404)
                return
            q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            if finished.is_set() or not hmac.compare_digest(q.get("state", "").encode(), state.encode()):
                return self._show(400, "That link isn't for this sign-in", "Go back to ORION and press Connect again.")
            if q.get("error") or not q.get("code"):
                finish(False, "TikTok sign-in was cancelled." if "denied" in q.get("error", "") else f"TikTok said no: {(q.get('error_description') or q.get('error') or 'no code came back')[:160]}")
                return self._show(200, "Not connected", "Nothing was shared. You can close this tab.")
            try:
                r, j = _post("/oauth/token/", {"client_key": d["client_key"], "client_secret": d["client_secret"], "code": q["code"],
                                               "grant_type": "authorization_code", "redirect_uri": redirect, "code_verifier": verifier})
                if not j.get("access_token"):
                    code, msg = _say(r, j)
                    raise RuntimeError(msg or code)
                with _lock:
                    now = _load()
                    now.pop("name", None)
                    _keep(now, j)
                s = stats()
                finish(True, f"TikTok connected{': ' + s['name'] if s.get('name') else ''}. {s['followers']:,} followers.")
                self._show(200, "TikTok is connected", "ORION has your numbers. You can close this tab.")
            except Exception as e:
                finish(False, f"That didn't work: {str(e)[:200]}")
                self._show(200, "Nearly there", "ORION is showing what went wrong. You can close this tab.")

        def _show(self, code, title, text):
            b = _page(title, text)
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(b)

    try:
        srv = _Server(("127.0.0.1", PORT), Back)
    except OSError:
        raise RuntimeError("Another program is using the address TikTok sends you back to. Close any second ORION, then try again.")
    redirect = REDIRECT
    _flow["server"] = srv
    end = time.time() + WAIT

    def serve():
        srv.timeout = 1
        try:
            while not finished.is_set() and _flow["server"] is srv and time.time() < end:
                srv.handle_request()
        finally:
            srv.server_close()
            if _flow["server"] is srv:
                _flow["server"] = None
                finish(False, "I waited five minutes for TikTok, sir. Press Connect to try again.")

    _flow["thread"] = threading.Thread(target=serve, daemon=True)
    _flow["thread"].start()
    url = AUTHORIZE + "?" + urllib.parse.urlencode({"client_key": d["client_key"], "response_type": "code", "scope": SCOPES, "redirect_uri": redirect,
                                                    "state": state, "code_challenge": hashlib.sha256(verifier.encode()).hexdigest(), "code_challenge_method": "S256"})
    opener(url)
    return url
