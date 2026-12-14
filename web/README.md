# ORION Lite (browser / iPad / extension)

A standalone, browser-only ORION for when your PC is off (e.g. at school). It talks straight to
Google's **free Gemini API** with a key you paste once (stored only on that device). Chat + tools + games.
No PC, no backend — just internet.

## Use it 3 ways

**A) As an app on your iPad (best)**
1. Open: `https://cdn.jsdelivr.net/gh/Kiyan12121/orion@main/web/orion.html`
2. Share → **Add to Home Screen** → now it's an app icon called ORION.
3. Open it, tap ⚙️, paste a free Gemini key (`aistudio.google.com/apikey`).

**B) Safari/Chrome bookmarklet (pops up over any page)**
Make a new bookmark, then edit its URL to exactly:
```
javascript:(function(){if(window.__orion){window.__orion.toggle();return;}var s=document.createElement('script');s.src='https://cdn.jsdelivr.net/gh/Kiyan12121/orion@main/web/orion-overlay.js';document.body.appendChild(s);})()
```
Tap it on any page to summon ORION. (Some locked-down sites block injected scripts — if it won't open, use method A or C.)

**C) Chrome extension (on a computer)**
Load the `extension/` folder via `chrome://extensions` → Developer mode → **Load unpacked**.
(Note: school-managed Chromebooks usually block this — the iPad app/bookmarklet is the better school bet.)

Your Gemini key lives only in that device's browser storage. Nothing is sent anywhere except Google's API.
