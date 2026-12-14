# ORION Lite (browser / iPad / extension)

A standalone, browser-only ORION for when your PC is off (e.g. at school). It talks straight to a
**free OpenAI-compatible API — Groq (default), OpenRouter or Cerebras** — with a key you paste once
(stored only on that device). Chat + tools + a 10-game arcade. No PC, no backend, just internet.

## Use it 3 ways

**A) As an app on your iPad (best)**
1. Open: `https://cdn.jsdelivr.net/gh/Kiyan12121/orion@main/web/orion.html`
2. Share → **Add to Home Screen** → it's now an app icon called ORION.
3. Open it → ⚙️ → pick a provider, paste its free key (Groq: console.groq.com/keys).

**B) Safari/Chrome bookmarklet (pops up over any page)**
Make a new bookmark, then edit its URL to exactly:
```
javascript:(function(){if(window.__orion){window.__orion.toggle();return;}var s=document.createElement('script');s.src='https://cdn.jsdelivr.net/gh/Kiyan12121/orion@main/web/orion-overlay.js';document.body.appendChild(s);})()
```
Tap it on any page to summon ORION. (Some locked-down sites block injected scripts — then use A or C.)

**C) Chrome extension (on a computer)**
`chrome://extensions` → Developer mode → **Load unpacked** → pick the `extension/` folder.
(School-managed Chromebooks usually block this — the iPad app/bookmarklet is the better school bet.)

## Providers
Groq (fast & free), OpenRouter (free models), Cerebras (very fast), or any custom OpenAI-compatible
endpoint. Your key lives only in that device's browser storage — never in the shared code.

## Arcade
2048, Snake, Memory, Simon, Tic-Tac-Toe, Whack-a-dot, Reaction, Tap Rush, Guess, Rock Paper Scissors —
with high scores saved on the device.
