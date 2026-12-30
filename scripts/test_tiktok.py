"""Checks for the TikTok sign-in and quick typing, against a stand-in TikTok that enforces the real rules. No internet needed.

Run:  PYTHONPATH=. python scripts/test_tiktok.py
"""
import hashlib
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import reflexes, streams, tiktok_auth as tt  # noqa: E402
from core.tools import CTX  # noqa: E402

TMP = tempfile.mkdtemp(prefix="orion-tiktok-")
tt.PORT = __import__("socket").create_server(("127.0.0.1", 0)).getsockname()[1]
tt.REDIRECT = f"http://127.0.0.1:{tt.PORT}/callback/"
tt.PATH, streams.STATS, streams.SESS = (os.path.join(TMP, n) for n in ("auth.json", "stats.json", "sess.json"))
CTX["config"] = {}
SENT, BAD = [], []
CTX["emit"] = lambda k, **d: SENT.append((k, d))


def check(name, ok, detail=""):
    if not ok:
        BAD.append(name)
        print(f" FAIL {name}: {detail}")


class Fake:
    """TikTok, as its docs describe it."""
    challenge = redirect = None
    n, refreshes, followers, mode, revoked = 0, 0, 958, "", []
    access, refresh = "", ""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def out(self, code, j):
        b = j if isinstance(j, bytes) else json.dumps(j).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        q = dict(urllib.parse.parse_qsl(self.rfile.read(int(self.headers["Content-Length"])).decode()))
        if Fake.mode == "down":
            return self.out(503, b"<html>oops</html>")
        if q.get("client_key") != "ck" or q.get("client_secret") != "cs":
            return self.out(401, {"error": "invalid_client", "error_description": "Client key or secret is incorrect."})
        if self.path.endswith("/revoke/"):
            Fake.revoked.append(q["token"])
            return self.out(200, {})
        if q["grant_type"] == "authorization_code":
            if hashlib.sha256(q["code_verifier"].encode()).hexdigest() != Fake.challenge or q["redirect_uri"] != Fake.redirect or q["code"] != "good*code":
                return self.out(400, {"error": "invalid_grant", "error_description": "Bad code, verifier or redirect."})
        elif q["refresh_token"] != Fake.refresh:
            return self.out(400, {"error": "invalid_grant", "error_description": "Refresh token is invalid or expired."})
        else:
            Fake.refreshes += 1
        Fake.n += 1
        Fake.access, Fake.refresh = f"act{Fake.n}", f"rft{Fake.n}"
        self.out(200, {"access_token": Fake.access, "expires_in": 7200, "refresh_token": Fake.refresh, "refresh_expires_in": 15552000, "scope": "user.info.basic,user.info.stats", "open_id": "o"})

    def do_GET(self):
        if self.headers.get("Authorization") != f"Bearer {Fake.access}":
            return self.out(401, {"data": {}, "error": {"code": "access_token_invalid", "message": "no"}})
        if Fake.mode == "scope":
            return self.out(401, {"data": {}, "error": {"code": "scope_not_authorized", "message": "no"}})
        self.out(200, {"data": {"user": {"display_name": "Kiyan <b>", "follower_count": Fake.followers, "following_count": 5, "likes_count": 24310, "video_count": 64}}, "error": {"code": "ok", "message": ""}})


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
tt.API = f"http://127.0.0.1:{srv.server_address[1]}/v2"


def sign_in(edit=None, wait=6):
    got, ev, seen = [], threading.Event(), {}

    def browser(url):
        seen.update(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
        Fake.challenge, Fake.redirect = seen["code_challenge"], seen["redirect_uri"]
        back = {"code": "good*code", "state": seen["state"], "scopes": seen["scope"]}
        back = edit(back) if edit else back

        def go():
            try:
                seen["page"] = urllib.request.urlopen(seen["redirect_uri"] + "?" + urllib.parse.urlencode(back), timeout=10).read().decode()
            except urllib.error.HTTPError as e:
                seen["page"] = str(e.code)
        threading.Thread(target=go, daemon=True).start()
    tt.connect(lambda ok, m: (got.append((ok, m)), ev.set()), browser)
    ev.wait(wait)
    time.sleep(.1)
    return got, seen


# --- signing in
try:
    tt.connect(lambda *a: None, lambda u: None)
    check("needs keys first", False)
except ValueError:
    pass
tt.set_keys(" ck ", "wrong")
got, seen = sign_in()
check("a wrong secret is explained", got and not got[0][0] and "incorrect" in got[0][1], got)
tt.set_keys("ck", "cs")
got, seen = sign_in(lambda b: {**b, "state": "someone-else"}, wait=1.5)
check("a forged link is refused", not got and seen.get("page") == "400" and not tt.connected(), (got, seen))
got, seen = sign_in(lambda b: {"error": "access_denied", "state": b["state"]})
check("saying no is fine", got == [(False, "TikTok sign-in was cancelled.")], got)
got, seen = sign_in()
check("signing in works", got and got[0][0] and "958 followers" in got[0][1] and tt.connected(), got)
check("only asks to read", seen["scope"] == "user.info.basic,user.info.stats")
st = json.dumps(tt.status())
check("status never leaks a key", not any(x in st for x in ('"ck"', '"cs"', Fake.access, Fake.refresh)), st)
busy = tt._Server(("127.0.0.1", tt.PORT), H)
try:
    tt.connect(lambda *a: None, lambda u: None)
    check("a busy address is explained", False)
except RuntimeError as e:
    check("a busy address is explained", "second ORION" in str(e), e)
busy.server_close()
# --- staying signed in
check("reads the numbers", tt.stats() == {"followers": 958, "following": 5, "likes": 24310, "videos": 64, "name": "Kiyan <b>"}, tt.stats())
d = tt._load()
d["access_until"] = 0
tt._save(d)
Fake.refreshes = 0
ts = [threading.Thread(target=tt.stats) for _ in range(6)]
[t.start() for t in ts]
[t.join() for t in ts]
check("six at once renew only once, and keep the new key", Fake.refreshes == 1 and tt._load()["refresh_token"] == Fake.refresh and tt.connected(), Fake.refreshes)
Fake.access = "changed-early"
check("an early expiry is recovered", tt.stats()["followers"] == 958)
Fake.mode = "scope"
try:
    tt.stats()
    check("missing permission is explained", False)
except RuntimeError as e:
    check("missing permission is explained", "user.info.stats" in str(e), e)
Fake.mode = "down"
d = tt._load()
d["access_until"] = 0
tt._save(d)
try:
    tt.stats()
except tt.NotConnected:
    check("TikTok being down doesn't sign you out", False)
except RuntimeError:
    check("TikTok being down doesn't sign you out", tt.connected())
Fake.mode = ""
# --- history and streams
Fake.followers = 1000
check("a reading is saved", streams.snapshot(force=True)["followers"] == 1000 and streams.history()[-1]["followers"] == 1000)
check("no typing needed while connected", streams.pending_ask() is None)
w = object.__new__(streams.Watcher)
w.cfg, w.emit, w.notify, w.seen_since, w.manual = {}, CTX["emit"], lambda *a, **k: None, None, False
w.start()
Fake.followers = 1042
s = streams.sessions()
s[-1]["start"] -= 3600
streams._save_sessions(s)
check("a stream's gain comes from TikTok", w.stop()["gained"] == 42)
# --- the sign-in runs out: quick typing takes over
Fake.refresh = "used-elsewhere"
d = tt._load()
d["access_until"] = 0
tt._save(d)
try:
    tt.stats()
    check("a dead sign-in is noticed", False)
except tt.NotConnected:
    check("a dead sign-in is noticed", tt.status()["broken"] and "Connect" in tt.status()["error"], tt.status())
h = streams.history()
h[-1]["t"] -= 7200
streams.write_json(streams.STATS, h)
SENT.clear()
w.start()
ask = streams.pending_ask()
check("asks as the stream starts", ask and ask["when"] == "before" and SENT[-1][0] == "tiktok_ask", (ask, SENT))
check("doesn't invent a starting count", streams.sessions()[-1]["followers_before"] is None)
streams.add_manual("1,050")
check("typing fills it in", streams.sessions()[-1]["followers_before"] == 1050 and streams.pending_ask() is None)
s = streams.sessions()
s[-1]["start"] -= 3600
streams._save_sessions(s)
h = streams.history()
h[-1]["t"] -= 3600
streams.write_json(streams.STATS, h)
x = w.stop()
check("an unknown end isn't logged as +0", x.get("gained") is None and streams.pending_ask()["when"] == "after", x)
check("saying the number works", "1,100 followers" in streams.tiktok_log("1.1k"), streams.history()[-1])
check("and completes the stream", streams.sessions()[-1]["gained"] == 50, streams.sessions()[-1])
h = streams.history()
h[-1]["t"] -= 30 * 3600
streams.write_json(streams.STATS, h)
check("asks once a day at most", streams.pending_ask()["when"] == "daily" and (streams.skip_ask() or streams.pending_ask() is None))
for bad in ("lots", "-5", "", "12 34"):
    try:
        streams.count(bad)
        check(f"'{bad}' refused", False)
    except ValueError:
        pass
for said, n in [("I've got 980 followers", "980"), ("1.2k followers now", "1.2k"), ("I'm on 1,204 followers", "1,204")]:
    m = reflexes.match(said)
    check(f"'{said}'", bool(m) and m[0] == "tiktok_log" and m[1]["followers"] == n, m and m[:2])
m = reflexes.match("how many followers do I have")
check("the question isn't taken as an answer", not m or m[0] != "tiktok_log", m and m[:2])
# --- leaving
got, _ = sign_in()
tok = Fake.access
tt.disconnect()
check("disconnecting tells TikTok and forgets", tok in Fake.revoked and not tt.connected() and set(tt._load()) == {"client_key", "client_secret"}, tt._load())

print(f"{len(BAD)} FAILED" if BAD else "TIKTOK: ALL CHECKS PASSED")
sys.exit(1 if BAD else 0)
