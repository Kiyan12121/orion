"""7.7 Bookmarklets — real ones you install in Safari/Chrome.

ORION keeps a small library of handy bookmarklets (defined in the UI) and can WRITE a custom one
from a plain-English description: the model writes the JavaScript, calls make_bookmarklet, and the
user gets a proper `javascript:` string to drop into their browser's bookmarks (or drag onto the
bookmarks bar on a computer). Nothing runs inside ORION — these run on the real web page, in the
user's own browser, which is the whole point.
"""
import re

from .tools import tool


def wrap(code):
    """Turn a lump of JS into a single-line javascript: bookmarklet."""
    code = (code or "").strip()
    if code.lower().startswith("javascript:"):
        code = code[len("javascript:"):]
    # drop whole-line // comments (they'd eat the rest once it's one line) and blank lines
    lines = [ln for ln in code.splitlines() if not ln.strip().startswith("//")]
    one = " ".join(ln.strip() for ln in lines if ln.strip())
    one = re.sub(r"\s{2,}", " ", one)
    if not re.match(r"^\(?\s*function", one) and not one.startswith("(()"):
        one = "(function(){%s})();" % one
    if not one.rstrip().endswith(";"):
        one += ";"
    return "javascript:" + one + "void 0"


@tool("Make a real browser BOOKMARKLET from JavaScript you've written. Give it a short name and the JS body "
      "(plain statements, no // comments, no markdown). Returns a javascript: string the user adds to Safari/Chrome "
      "bookmarks (or drags onto the bookmarks bar on a computer) and it runs on whatever web page they're on. "
      "Use this whenever the user asks for a bookmarklet, e.g. 'make a bookmarklet that highlights every link'.",
      {"name": ("string", "Short name for the bookmark, e.g. 'Highlight links'", True),
       "js": ("string", "The JavaScript to run on the page. Plain statements; it's wrapped in a function for you.", True)})
def make_bookmarklet(name, js):
    if not (js or "").strip():
        return "ERROR: give me the JavaScript for the bookmarklet."
    bm = wrap(js)
    if len(bm) > 8000:
        return "ERROR: that's too long for a bookmarklet — keep it compact."
    nm = (name or "Bookmarklet").strip()[:40]
    return (f"Here's your '{nm}' bookmarklet — copy it into a new bookmark's address/URL in Safari or Chrome "
            f"(on a computer, drag it onto the bookmarks bar), then tap it on any page:\n\n{bm}")
