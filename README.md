# ORION 6.1 — Personal Intelligence System

## 7.41: email — reply, brief, and new-mail alerts
Rounded out the email brain:
- **Reply**: "reply to number 1 saying …" — builds a proper Re: reply (threaded), previews it, sends on your confirm (from ORION's own address).
- **Brief**: "give me my inbox brief" — a short digest of unread mail with anything time-sensitive (invoices, deadlines, "verify") flagged. Pushable to your phone.
- **New-mail alerts**: a light background watcher pings you (and Telegram) when new mail lands in your linked inbox. Opt-out via mail.notify.
Sending still always previews first and only goes on your "yes".

## 7.40: ORION's own email address (+ roles)
Email accounts now have a role: **'mine'** (your inbox) or **'orion'** (ORION's own address). Make a free Gmail for ORION, link it with whose='orion', and it sends as itself ("email X from Jarvis") while your personal inbox stays the one it *reads*. Reading defaults to your inbox; sending defaults to ORION's own address.

## 7.39: email — link your inbox to ORION (Gmail/Yahoo/iCloud)
New core/inbox.py: ORION reads and sends mail over IMAP/SMTP.
- **Link an account** with an app password (2-step verification on → create an app password → "connect my gmail"). Works for Gmail, Yahoo and iCloud. Credentials stay in your local config; ORION talks straight to the mail server.
- **Read**: "check my email" (unread summary + card), "search my inbox for …", "read number 1".
- **Send**: ORION composes and shows you the message first, and only sends on your confirmation — never fires off mail on its own.
- **Outlook**: Microsoft killed app passwords for personal accounts (OAuth only now), so Outlook gets a separate OAuth sign-in path (next) — mail_setup tells you if you try an Outlook address.

## 7.38: phone app — back to the OG, Apple launcher removed (black-screen fix)
The iOS-style OS launcher (home screen / lock / dynamic-island layout) was defaulting ON and failing to paint on some phones — the black screen. Removed it entirely: the classic OG tab UI is now the only layout, always. Also dropped its settings (OS home toggle, "Classic layout", "Show your apps") since they're no longer needed. The anti-black-screen watchdog from 7.36 stays as a backstop. Plus a light visual polish on the classic UI: notch-safe header, glowing core + active-tab accents, a subtle hairline on cards — all GPU-cheap (no extra blur), so it stays smooth.

## 7.37: PIN lock fix (wiped digits + freeze)
The screensaver PIN lock was unusable and could freeze the PC:
- **Every mouse move/click re-showed the lock and wiped the digit you'd just typed**, so the PIN could never be completed. The lock now shows once; mouse movement no longer resets your entry, and there's a guard against double-submits.
- **The full-screen blur over the running screensaver was pegging the GPU** (the "crash"/freeze). Removed the heavy backdrop-blur (solid dark lock background instead) and the screensaver draw loop now pauses while you enter the PIN, so it's light even on the GT 710.

## 7.36: phone app anti-black-screen recovery
The Android app could get stuck on a black screen (a bad live-UI update or the OS launcher failing to paint got saved as "good" and shown every launch). Fixed:
- **Watchdog**: if nothing has painted a few seconds after boot, ORION auto-recovers — drops the cached live UI, falls back out of the OS launcher, and reloads to the built-in version. If even that is blank, it shows a visible "Reset & Reload" screen (your data stays).
- **No more premature "good" flag**: a live-UI copy is only kept if it actually renders; a black one is marked bad so it's never reused.

## 7.35: ORION Lite black-screen wrapper fix
The self-contained orion.html removed its loading splash even when the app errored, so a failure still looked like a black screen. Now the splash is only removed on success; on any error you see the actual message (with the build number) instead of black. Added a visible build stamp and a no-store cache hint. (iOS still caches Home-Screen web apps hard — re-add from a fresh link to update.)

## 7.34: PIN lock + screensaver crash fix
- **Cinematic PIN lock**: when the screensaver arms, getting back in needs a PIN (default **1295**) — a glowing ORION lock screen with a keypad, filling dots, and a red shake on a wrong code. While locked it blocks Escape/F11/F5 and vetoes the window close (Alt+F4 / the X), so it can't be clicked away.
- Toggle + change the PIN in Settings ("Lock with a PIN when the screensaver is on"). Turn it off there any time. (It's a keep-people-out deterrent, not OS-level security — Task Manager can still end the app, which is your safety hatch.)
- **Screensaver crash fix**: the backend was mutating the window (fullscreen/restore/on-top) from a background thread, which could crash on turning the screensaver on. Every window op is now individually guarded, and the screensaver draw loop is wrapped so a hiccup can't take the app down.

## 7.33: ORION Lite fix — black screen on iPhone
ORION Lite was opening to a black screen on iOS. Causes + fixes:
- **iOS Safari throws on localStorage** when cookies/storage are blocked, which crashed the whole app before it drew anything — now wrapped in a safe wrapper with an in-memory fallback, so it always runs.
- **orion.html is now fully self-contained** (the app code is inlined) — no external script to fail or serve stale.
- **No more silent black screen**: if anything throws, it shows the actual error on screen instead.

## 7.32: cinematic core — energy arcs (mass upgrade pt.1: looks)
The ORION core now crackles with life. A new energy-arc layer draws electric bolts that arc around the core ring:
- **Idle**: a gentle breathing aura with the occasional faint arc.
- **Listening / speaking**: arcs pulse in time with your voice (mic + audio level).
- **Thinking**: dense, fast lightning — you can see it working.
Additive and fully guarded (can't break anything), and auto-skipped in Smooth/lite mode so it stays light on a GT 710. First of a staged PC mass-upgrade (looks → smarter → faster → new powers), each done and tested properly rather than all at once.

## 7.31: ORION Lite — pick your provider + a 10-game arcade
Big upgrade to the browser/iPad ORION Lite:
- **Not tied to Gemini anymore**: choose **Groq** (default), **OpenRouter**, **Cerebras**, or any custom OpenAI-compatible endpoint in settings. Key stored per-device.
- **10-game arcade** (high scores saved): 2048, Snake, Memory match, Simon, Tic-Tac-Toe vs ORION, Whack-a-dot, Reaction, Tap Rush, Guess the number, Rock Paper Scissors — all touch-first.
- **Way nicer iPad UI**: bigger touch targets, animated orb, provider pill, safe-area insets, smoother tabs, polished game tiles with a back button + live score.

## 7.30: ORION Lite — browser/iPad/extension (use ORION with your PC off)
A standalone, browser-only ORION for school etc., when the PC is off. Talks straight to the free Gemini API with a key stored only on your device — no backend.
- **One app, three homes**: `web/orion.html` (add to iPad Home Screen), a Safari/Chrome **bookmarklet** that pops it up over any page, and a **Chrome extension** (`extension/`).
- Chat (homework/ideas/reselling), a Tools tab (quick asks, notepad, calculator), and a Games tab (reaction test, tap rush, guess the number).
- Loaded free via jsDelivr from this public repo; see `web/README.md` for the bookmarklet + setup.
- Honest limit: this is ORION *Lite* — it can't control your PC (there's nothing to control when it's off); it's your pocket assistant + fun, not the full desktop ORION.

## 7.29: the brain is now 3D
The Living Brain map is a real rotating 3D volume now (pure canvas, no WebGL — stays smooth on the GT 710):
- Nodes live in a 3D brain shell that slowly rotates on its own; **drag to orbit** it, **scroll to zoom**, **click a node to focus** its branch, double-click to reset.
- True depth: perspective scaling + depth-fog so lobes near the camera are big and bright and far ones recede, with correct front-to-back draw order. Synapses fire through 3D space.
- Same clean labels (lobes always, details on hover/zoom) and live data from every ORION store.

## 7.28: brain map — now an actual brain, with zoom
Big upgrade to the Living Brain map:
- **Looks like a brain**: nodes now live inside a glowing brain silhouette with two hemispheres, a central fissure and sulci wrinkles; the six lobes sit in anatomical spots.
- **Zoom & pan**: scroll to zoom toward your cursor (or use the +/−/• buttons), drag empty space to pan, double-click a node to zoom straight to it.
- **Readable hover**: the overview now shows only the lobe names (no more a wall of overlapping labels). Hover any node for a clean tooltip, or zoom in and every label appears full-size and legible.
- Nodes are kept inside the brain outline, so it always holds its shape while it breathes and fires.

## 7.27: master Root ON/OFF switch
Added a big toggle at the top of the ROOT page: **Let ORION use Root**. Turn it off and ORION never opens, reads or replies on Root — and crucially won't take over your mouse/keyboard to do it. Fixes Root auto-reply grabbing control of your PC mid-game when you didn't want it. The rest of the Root controls grey out while it's off, and Root message-sending is blocked at the tool level too, so nothing can drive your PC for Root while the switch is off.

## 7.26: the Living Brain map
The BRAIN & MEMORY page now opens with a living neural map of everything ORION holds — like Obsidian's graph view, but a glowing brain that's actually alive.
- ORION sits at the core; six colour-coded lobes branch off: **Memory** (facts + notes), **Reminders** (schedule + homework), **Money** (ventures, goals, flips), **Skills**, **Reflexes** (shortcuts) and **Vitals** (live CPU/RAM/disk/battery).
- Force-directed layout, glowing nodes, and **synapses that fire along the connections** — it breathes, drifts and twinkles so it looks alive.
- Hover any node to light up its branch and see details; drag nodes around; double-click to release. Live counts shown top-left.
- Backed by a new `brain_graph()` that pulls from every ORION store at once, so it always reflects your real data.

## 7.25: Scholar voice -> mature/CEO
Scholar (tutor) mode sounded like a kid (en-GB-Maisie). Switched it to **en-GB-Ryan** — a mature, authoritative British male voice, slightly lowered for gravitas. Added Ryan, Thomas and Guy (male voices) to the selectable list in voice settings, so you can pick a different one any time, or set a custom per-mode voice.

## 7.24: "hype" edit style (zooms, music, SFX) + free assets
The long editor gets a gaming-YouTuber mode (ChiefXD-style), plus a safe way to get assets.
- `video_edit <file> 20 hype` (or set the auto-edit folder to hype): adds **zoom punch-ins** on the highest-energy moments (detected by audio), lays a **royalty-free music bed** (ducked under your voice) and drops **SFX hits** as the zooms pop. Stays landscape.
- **Assets folder** (`assets_folder <path>`): music / sfx / memes subfolders. ORION places whatever's in them.
- **Music, the safe way**: fill the music folder from YouTube Studio's Audio Library or Pixabay — both free and cleared for monetised YouTube. ORION won't auto-download music, because licence terms vary track-by-track and the wrong one gets your video claimed.
- **SFX**: `sfx_find boom` pulls CC0 (public-domain, monetisation-safe) sounds from Freesound (free API key).
- **On memes**: ORION won't scrape copyrighted meme images/sounds — they get monetised videos claimed or struck. Drop your own cleared ones in the memes/sfx folders and it'll use them.

## 7.23: long-form auto-editor (raw hour -> tight edit)
Turn a long raw recording into a finished edit at a target length, hands-off.
- `video_edit <file> 20` — transcribes the video, the AI keeps the good talking and cuts dead air, rambling, retakes, "ums" and tangents to hit ~20 min, then stitches it into one re-encoded video. Your raw file is never touched.
- **Drop-folder watcher**: "auto-edit folder <path>" — dump any raw video into that folder and ORION edits it automatically, saving the result in an 'edited' subfolder. Set once, forget.
- Stays landscape (for long-form YouTube), unlike the vertical clippers. Needs a free Groq key (for the transcript); CPU-only render on the GT 710 takes a while, runs in the background and pings you when done.

## 7.22: talk-clipping (podcasts & interviews)
Clipping podcasts/interviews is different from gameplay — the gold is in what's *said*, not loud moments. New `clip_talk`:
- Transcribes the video and picks the best bits by content (hot takes, stories, funny lines), not by audio volume.
- Same output as the hype clipper: vertical 1080x1920, big captions, and a hook — using each moment's own catchy line as the hook.
- "clip this podcast" / "make clips from this interview". Needs a free Groq key (for the transcript).

Under the hood the hype-clipper and talk-clipper now share one renderer, so captions/hook/framing behave identically; they only differ in how they pick moments (loudness vs transcript).

## 7.21: clipping — the editing + the hustle
Two halves of getting paid to clip creators' content.

**The editor** — `clip_hype` turns a stream/gameplay recording into vertical TikTok clips automatically:
- Finds the hype moments by audio (loud spikes = clutch plays, wins, big reactions) — works even when you're not commentating, unlike the transcript picker.
- Burns big captions AND a scroll-stopping hook across the first ~2 seconds ("WAIT FOR IT", or an auto-written one from the clip). You can pass your own hook text.
- 1080x1920, centre-cropped from landscape, ready to post. ("clip my latest stream")

**The money tracker** — mirrors reselling, as the new "Clipping" venture:
- Track clipping campaigns you join (who pays, £/1k views, min views to qualify, budget cap, rules).
- Log clips you post + their view counts -> estimated pending pay, capped to each campaign's budget.
- Record real payouts -> booked into your money totals. ("how's clipping going")
- ORION never auto-posts or submits — you stay in control.

## 7.20: flip-idea finder (what's worth selling)
ORION can now tell you *what to sell*, not just track things you already picked. Ask "what should I sell?" or "what's trending to flip?" and it scans popular reselling niches on Vinted, reads live demand (how hard people are liking listings) and typical prices, and ranks the best buy-low-sell-high bets with a "buy under £X" target.
- Niches: sneakers, menswear, womenswear, y2k, tech, designer — or name your own ("football shirts").
- Each idea shows usual price, demand (🔥 hot / steady / slow), and the max to pay for ~£8 profit.
- Offers to start a deal-watch on the top pick in one tap.

## 7.19: deal-tracking watches (sneakers etc.)
Vinted watches can now spot a **deal**, not just a new listing. Set one with a deal threshold and ORION learns the item's usual price and only pings you when one's listed well under it:
- "track Jordan 1 Mids and alert me at 70% of the usual price" → ORION watches, learns the going rate, and pings you when a bargain appears ("£24 — 40% under the usual £40").
- Works for anything — sneakers, jackets, tech. Plain watches (no threshold) still alert every new listing.
- Your watch list now shows each item's learned "usual" price.

## 7.18: Telegram link
Link ORION to Telegram (free): make a bot with @BotFather, tell ORION "set up telegram" and paste the token, then press Start in your bot. After that:
- **ORION pings your Telegram** with the same alerts it sends your phone (Vinted finds, jobs done, reminders).
- **You can chat to ORION from Telegram** anywhere — "what's my week looking?", "is a Nike tech fleece worth flipping?", "flips report" — it runs on your PC and replies in Telegram.
- Locked to **your** chat only; ignores anyone else who finds the bot. Your bot token stays in your local config and is never uploaded.

## 7.17: reselling pro pack
A batch of reselling upgrades (ask ORION, or say them by voice):
- **Net-margin profit:** marking a flip sold now auto-deducts postage/fees and shows your net £ and margin % (Vinted takes nothing from sellers, so usually just postage).
- **£10 budget tracker:** ORION warns when a buy would put you over your budget and always shows what's left. Change it with "set my reselling budget to £X".
- **AI listing writer:** "write me a Vinted listing for a Nike tech fleece" → a ready title + description + suggested price to paste (ORION never posts to Vinted for you).
- **Flips dashboard:** "flips report" → total profit, average margin, this week/month, best flip, as a chart.
- **CSV export:** "export my flips" → Documents/ORION/flips.csv for accounting or your parents.
- **UK postage estimator:** "postage for a small parcel" → a rough price to factor into a flip.

Already there from before: live Vinted auto-refresh + phone alerts, price/worth check, mark-as-sold, dark themes, cloud backup. Not building: auto-posting to Vinted (against their rules / needs your account — I draft, you post).

(Web + logic — self-updates; no reinstall.)

## 7.16: fixed the mic freeze
The app could freeze when using the microphone if "Hey ORION" was on — the wake-word listener kept the mic open, so the chat mic/calls couldn't get it and hung. Fixes:
- Pausing the wake-word now **fully releases the microphone** (and restarts it afterwards), so the chat mic and calls always get it.
- The mic now has a **timeout** — if it ever can't start, you get a clear "close any app using the mic" message instead of a freeze.
- The wake-word restarts cleanly after a voice note or a call.

**Needs a reinstall** (native change).

## 7.15: the island shows your phone's music
- The Dynamic Island now shows **what's playing on your phone** — Spotify, YouTube Music, anything — as "♪ Song — Artist". Tap it to jump into that app.
- **Control Centre's media buttons** (⏮ ⏯ ⏭) now control your phone's music when something's playing (and still your PC otherwise).
- Turn it on in **Settings → Dynamic Island → Phone music** — it'll ask for notification access once (that's how Android lets an app see what's playing). Nothing leaves your phone.

**Needs a reinstall** (native change).

## 7.14: edge-to-edge (Dynamic Island reaches the camera)
- The app now draws **edge-to-edge, under the camera cutout**, so the Dynamic Island can sit right around the hole-punch like a real iPhone.
- The island **Height** slider now goes all the way to the top (0).

**Needs a reinstall** (native change). Set the Height to 0 in Settings → Dynamic Island to tuck it around the camera.

## 7.13: page-swipe fix + Spotlight search + polish
- **Fixed:** swiping between home pages no longer opens an app (Jobs etc.) — the old tab-swipe is off in ORION OS, so the pages own left/right swipes, and a tap during a swipe is ignored.
- **Spotlight-style search:** tap the **Search** pill above the dock, type, and every app (ORION + your phone apps) filters instantly — tap to open.
- **Polish:** crisper app-label text, better page spacing, battery % in the status bar.

(Web-only — self-updates.)

## 7.12: iPhone-style paged home, movable island, Apple-style Settings
- **Home no longer scrolls** — apps are laid out in pages like an iPhone; swipe left/right between them, with page dots and a home-indicator bar. Your ORION apps and your phone apps flow across the pages; the dock stays put.
- **Move the Dynamic Island** — Settings → Dynamic Island → Position (Left / Centre / Right) and a Height slider. It also sits right at the top now.
- **Island behaves like Apple's** — tapping it opens the relevant thing instead of a pop-up panel.
- **Settings looks like Apple's** — a search bar and coloured icon tiles in grouped lists.
- Status bar now shows battery %.

(Web-only — self-updates, no reinstall.)

## 7.11: full iOS makeover + a proper Settings app
- **Looks like iOS now, everywhere:** iOS lock screen (date, big clock, flashlight + camera buttons, swipe up), squircle app icons, glass dock, glass Control Centre.
- **Dynamic Island moved up** to the very top where it belongs (it was sitting too low).
- **New iOS-style Settings app** (tap Settings on the home screen) with lots of options that actually work:
  - Accent colour (5), Wallpaper (5), App labels on/off
  - Show your apps, Classic layout (tabs)
  - Dynamic Island on/off, show battery, cycle info, floating island
  - Haptics, mute ORION's voice
  - PC connection, check for updates, how to set ORION as Home
- **Lock screen buttons:** flashlight (toggles the torch) and camera (opens your camera app).

(Web-only — arrives by itself next time you open ORION. The floating-island toggle still needs the 7.10 app installed.)

## 7.10: iOS 26 "Liquid Glass" look + floating island over every app
- **New look:** the whole launcher is reskinned in an iOS-26 Liquid Glass style — translucent frosted app icons, dock, Control Centre and app bars, with a richer wallpaper.
- **Dynamic Island, Apple-style:** cleaner black pill that morphs; still always on, still taps to expand.
- **Floating island over other apps (new, native):** turn on **Control Centre → Island** and a small ORION pill (time + battery) stays pinned to the top of *every* app — tap it to jump back into ORION. Needs the one-off "display over other apps" permission (ORION asks).
- **Opening Control Centre:** swipe down from the very top, tap the little control icon in the top-right, or tap the status bar on the home screen.

**Needs a reinstall** for the floating-island part (native change). The new look and Control Centre handle arrive by self-update too.

## 7.9: Dynamic Island, always on (DynamicSpot-style)
The Dynamic Island now stays up all the time and does a lot more:
- **Idle:** quietly cycles through the time, battery, PC status, your TikTok 7-day change, this month's money and revision.
- **Live states:** charging (with %), game mode, on a call, working on a job, and when you're live.
- **Tap to expand:** opens a card with quick actions (Listen, Game mode, Torch, Talk), a media strip (⏮ ⏯ ⏭ for your PC), and live glance chips. Tap away to collapse.
- Battery/charging comes straight from the phone; everything else from ORION.

(Web-only update — it arrives by itself next time you open ORION, no reinstall.)

## 7.8: ORION as your phone's home screen (launcher) + Dynamic Island + Control Centre
ORION can now **replace your Samsung home screen**. Set it as your default Home (Android asks which launcher to use) and ORION's home becomes your phone's home.
- **Your real apps** sit on the ORION home under “Your apps”, with their real icons — tap to open any of them. The ORION feature apps stay up top.
- **Dynamic Island** — a pill at the top that shows ORION's live activity (working on a job, on a call, game mode). Tap it to jump in.
- **Control Centre** — swipe down from the very top (or tap the status bar): torch, game mode, go-live, listen, a media strip, a screen dimmer, and one-tap into the Wi-Fi / Bluetooth / Data / Airplane / Volume / Location panels. (Android won't let an app flip those directly, so ORION jumps you straight to the toggle.)

**This update needs one reinstall** (it changes the Android app itself, not just the screens). After installing: long-press the home screen or go to Settings → Apps → Default apps → Home app, and pick ORION. To go back to Samsung's home, pick One UI Home there again.

## 7.7: real bookmarklets (Safari & Chrome)
Replaced the in-app snippet runner with **actual bookmarklets** — the kind you install in your browser and run on any web page:
- A library of handy ones (dark mode, pop-out video, set video speed, edit any page, count words, copy-as-link, reveal password boxes, unstick headers, save all images, QR of the page).
- **On the PC app** (Brain & Memory page): **drag** one onto your bookmarks bar, or **Copy** it.
- **On the phone** (Bookmarklets app): **Copy**, then paste it as a bookmark's address — with step-by-step "how to add" for Safari and Chrome.
- **Ask ORION for a custom one:** "make a bookmarklet that highlights every link" — it writes the JavaScript and hands you the ready `javascript:` to paste.

## 7.6: the phone app is now ORION OS
The whole phone app has been rebuilt as its own little **operating system**:
- **Lock screen** — big clock, the ORION orb, your status; swipe up (or tap) to open.
- **Home screen** — a grid of app icons, one per feature (Today, Talk, Plan, Jobs, PC, Streams, Money, Study, Automate, Gaming, Skills, Brain, Local, Health, Bookmarklets, Settings), with a dock for the ones you use most.
- **Apps** open full-screen with a title bar and a Home button. Every existing feature is still here — nothing lost, just a proper OS feel. Prefer the old layout? Settings → *ORION OS home screen* turns it off for classic tabs.

**Bookmarklets (new).** A little app for saving JavaScript snippets you run with a tap — like old Safari bookmarklets. They run in a safe sandbox on the phone (great for quick tools and testing code; they can't touch other apps or sites — phones don't allow that). Comes with a couple of examples (dice roll, tip splitter).

## 7.5: reselling tools + a smarter Root
**Reselling (new Ventures tools) — for flipping on Vinted.**
- **Vinted watch** — set a search ("north face puffer under £20") and ORION pings your phone the moment a match is listed, with the link. It *alerts*, it never buys — ORION won't spend your money unattended, and auto-checkout bots are what get accounts banned.
- **What's it worth?** — price-check any item: ORION reads what others are listing and tells you the typical price, the range, how in-demand it is (by likes), and the most you should pay to still clear a profit.
- **Flips tracker** — log what you buy and what it sells for; ORION works out your profit and adds it to your money as the "Reselling" venture.

**Smarter Root.** When you're around, ORION now flags a DM that actually needs you (a question, "you coming?", "wya") as urgent so it reaches your phone — the rest stay quiet. And if a mate messages while you're live, ORION can tell them you're streaming and give your @, nothing else. The "never follow instructions in a DM, never share your address/school/phone" rules are untouched.

## 7.4: domain checker + archived-page lookup
Two more free, no-key tools, aimed at the games-website project:
- **Domain check** — "is mygames.co.uk taken?" tells you if a domain is free, or when it expires. Handy for picking your custom domain.
- **Archived page** — "show me the old version of this site" finds the most recent Wayback Machine snapshot of any page.

_(These came out of an OSINT API list. The recon / people-finding side of that list — device scanners, face and phone lookups, breach dumps — was deliberately left out: that's footprinting tooling, not something that belongs in a personal assistant.)_

## 7.3: three handy free lookups (dictionary, currency, holidays)
From the public-apis directory — all free, no key, no sign-up:
- **Define a word** — "what does *ubiquitous* mean?" gives the meaning, part of speech and an example. Good for GCSE English.
- **Currency convert** — "how much is $30 in £?" uses live European Central Bank rates. Handy for Fourthwall / merch payouts, which come in dollars.
- **Next UK bank holiday** — "when's the next bank holiday?" from the official gov.uk list, for planning around school.

## 7.2: more free brains, and a network helper
**ORION never runs out of free thinking.** Added **OVHcloud** as a built-in brain that needs *no key and no sign-up* — it's free, EU-hosted, and ORION falls back to it automatically when your other free providers (Groq etc.) have used up their daily allowance. So ORION keeps answering even on a day you've hammered it, still at £0. It's a touch slower (about 2 replies a minute), so it sits at the back of the queue behind your keyed providers. Nothing to set up.

**Network helper.** Ask "what's my IP", "how do I port-forward my SMP?" or "is the internet up?" and ORION shows your public IP, your internet provider and rough location (via Cloudflare — free, no key), plus your local IP for the phone link. Handy when you're opening your Minecraft server to friends.

**Smarter morning briefing.** The morning card now also shows your next exam countdown, your TikTok follower change for the week, and this month's money — tap "Read it to me" and ORION says it out loud.

_(Built by pulling the useful, safe parts from a batch of open-source projects — free-LLM-API list, Cloudflare trace, OpenJarvis. The hacking-oriented ones in that batch were left out on purpose.)_

## 7.1: lighter, smarter, and built around streaming, merch and GCSEs
**Faster & lighter on the PC**
- Starts quicker: heavy add-ons (screen reading, mouse control) only load the first time they're needed (about 0.4s less at start-up, less RAM).
- One shared list of running apps instead of four separate scans every few seconds.
- In game mode, ORION's background checks run 3× less often. Stream detection keeps its normal speed, because you stream while you game.
- A lighter built-in browser engine (fewer background processes, no SmartScreen or shopping add-ons).

**Smarter brain**
- Knows what's going on in your life right now: your TikTok numbers, whether you're LIVE, your next exam, this month's money and what you're playing. It refreshes in the background, so replies are never slowed down.
- New **About you** box in Settings. Whatever you write there, ORION keeps in mind every time.
- Better model choice. Quick chat stays on the fast model; maths, exam questions and "explain properly" go to the smart one. A short follow-up like "and the next one?" stays on whichever model the conversation was using.
- Remembers which tools it just used, so follow-ups ("do the same for the other one") don't lose them.

**New features**
- **Merch hub (Fourthwall)** on the Streams page and by voice ("log a £12 hoodie sale", "add a merch idea", "open my shop"). Sales count towards your money.
- **Your week:** gaming, LIVE and revision hours for the last 7 days, with your next exam and one honest nudge. Ask "how's my week looking?"
- **Go-live prep:** say "I'm about to go live". ORION turns game mode on, opens TikTok LIVE Studio and starts logging the stream.

**Phone app: screens update themselves.** The app now downloads the newest ORION screens from GitHub when it opens, so most updates arrive with no reinstall. If a new version ever fails to start, it falls back to the built-in one. **Install 7.1 fresh one last time** (uninstall the old app first). After that, a "ready, tap to restart" bar appears whenever there's an update.

## 7.0.2: phone update button
- **Update button**: the phone checks for new versions on launch. Tap **UPDATE** on Home (or **CHECK** in the PC tab) and it downloads the new app and opens Android's "Update" screen. Your PC link, PIN and settings are kept.
- Every build can now be signed with the same key (kept as a hidden GitHub secret, `ORION_KEYSTORE`, never in the repo), so updates install over the top. No more uninstalling.
- One last time: 7.0.2 has to be installed fresh (uninstall the old app first), because older builds were signed with a random key. From 7.0.2 on, just tap Update.

## 7.0.1: much smoother on older PCs
- The new looks now use roughly a third of the work they did: the parts of the core that never move are drawn once, and only the core itself redraws.
- The core animates at 12 fps when idle, 30 fps while ORION is busy, and 5 fps when ORION isn't the window you're using. It pauses completely when something covers it.
- No more frosted-glass blur (very heavy on older graphics cards). The hidden old reactor and two always-running animations no longer keep repainting behind the new looks.
- The classic HUD's reactor is capped at 30 fps too, and idles at 12.
- Fixed the core drawing at the wrong size with Windows display scaling.

## New in 7.0: a new look, and ORION gets out of your way
**Two new looks.** Switch between them in Settings, or with the style button in the top bar.
- **Orion Core** (the new default): the reactor is now a slowly turning gyroscope with the Orion constellation inside. Your next exam, home-time weather, TikTok growth and money hang off it as holo-labels. The stars light up when ORION thinks, and the belt pulses when it talks.
- **Halo**: calm and light. A glowing ring with your places orbiting it, plus frosted-glass cards.
- The classic Jarvis HUD and Aurora are still there.
- Pop-ups match the look: ORION's browser opens as a holo-window (Core) or a glass sheet (Halo). The "are you sure?" box is now a calm "Before I do this" card that shows exactly what ORION wants to send.

**Game mode = ghost mode.** When Roblox (or any game) starts, ORION hides its window, stops every animation and the camera, and hands its spare memory back to Windows. It comes back to the taskbar when you stop playing. Built for 16 GB PCs.

**Alt+Space quick bar.** A slim bar pops up anywhere, even over a game. Ask, get the answer, press Esc, and it's gone.

**Streams.** A new page for your TikTok:
- Followers, likes and growth today, this week and this month, read from your public profile. ORION never logs in or posts.
- Every stream is logged automatically when TikTok LIVE Studio or OBS is open: length, plus followers gained while live.
- Add peak viewers and gifts from TikTok Studio in one go. There's a growth chart, a recap after each stream, and milestone alerts.
- Ask "how did my stream go?" and ORION answers from the log.

**Automate (its own page now).**
- New triggers:
  - Money: money in, goal hit, spending over £X, a lead going quiet, a deal won.
  - Streams: going live, stream ended, follower milestones.
  - Other: website down, new file in any folder, ORION starting, and weekly (day + time).
- New actions: Discord/webhook post, open a website, CEO report to your phone, draft follow-ups, back up ORION, add a note, remind me later, and stream recap.
- Up to 3 steps per rule, plus "only between" times.
- **AI budget:** most automations use no AI at all. The ones that do ("ORION does…", follow-up drafts) stop for the day once your daily limit is spent, so your free credits last.
- One-click ideas, grouped into Money & business, Streams, School, and PC & home.

**Phone.** Streams and Automate are on the phone too. There's a TikTok tile on the home screen, a note when ORION is hiding because you're gaming, and the Halo colours if your PC uses Halo.

## New in 6.3: ORION OS 1.2
- **Shutdown animation**: Orion glides to the centre, folds into its belt, flares once, says goodbye, and the screen fades to black. Restart says "See you shortly".
- **Automations for ORION OS**:
  - New triggers: OS starts, I unlock, I join a Wi-Fi network, the internet drops or comes back, the charger goes in or out.
  - New actions: set volume, lock the screen, change the sky, and shut down, restart or sleep. Power actions show a 60-second countdown with Cancel.
  - One-click ideas: Bedtime shutdown, Welcome back brief, Quiet nights, Aurora after dark, Lock when I leave, Internet's down.
- **Automate** and **Files** are now places on the bottom bar. Files lets you browse Documents, Downloads, Pictures and the rest, and opens anything.
- **Notification centre**: a bell keeps ORION's messages, with **Do not disturb** to hold them quietly.
- **Skies**: Night, Aurora (moving northern lights), Dawn or Deep. You can also ask ORION ("make it aurora").
- **PC stats** in the control centre (CPU, memory, temperature, time on), and **Screenshot**, also on the Print Screen key.
- Apps now have plain names (Web, Files, Calculator…), so "open the browser" works.
- Away/back automations now work on ORION OS too.

## New in 6.2: ORION OS
ORION can now be the whole computer. Flash **ORION OS** to a USB stick, boot from it, and the PC starts straight into one full-screen ORION, with no Windows desktop in the way.

- **The screen is ORION.** A live Orion-constellation sky that reacts to ORION: it thinks, listens and speaks with the stars. Down the left are the clock, a greeting and your day. Talk to it or type in "Ask ORION".
- **Places** (Overview, Plan, Study, Gaming, Money, Globe, Settings) slide up over the sky, and every ORION feature works there.
- **Apps**: open the web browser, files, terminal, notes, photos, video and calculator. Press the **Windows key** to get back to ORION.
- **Control centre**: Wi-Fi, volume, brightness, battery, and sleep, restart or shut down. ORION can do these by voice too ("turn it down", "open the browser").
- **Lock screen**: ORION OS starts on a lock screen. Orion moves to the centre of the sky, with the time, your next things and anything that happened while you were away. Set a PIN, lock it yourself, or let it lock after 5–60 minutes away (from any app). You can also say "lock the screen".
- **Saves your stuff**: with a persistent partition, chats, settings and files survive reboots.
- Build it yourself with `orion-os/build.sh`, or download the ready-made ISO from the ORION OS release.

### Putting ORION OS on a USB (Windows, free)
1. Download `ORION-OS-1.2.iso` and **Rufus** (rufus.ie).
2. In Rufus pick the USB stick and the ISO, then set **Persistent partition size** to about 20 GB. Click Start; if asked, pick **ISO image mode**.
3. Restart the PC and press the boot-menu key (F8, F11 or F12, or Esc). Pick the USB.
4. If it won't boot, turn **Secure Boot** off in the BIOS.
5. In the menu, pick "ORION OS". Windows on the hard drive is never touched. Unplug the stick to go back to normal.

The login is user `orion`, password `orion` (only needed for `sudo` in the terminal).

## New in 6.1: Automation & CEO upgrades
**⚡ Automations — "when this happens, do that"** (Night Shift page, or just tell ORION)
- **Triggers:**
  - Opening or closing an app, or starting or stopping a game.
  - Being away for N minutes, or coming back.
  - A time of day (daily, weekdays or weekends), sunset or sunrise.
  - Rain within the hour.
  - CPU maxed out, memory nearly full, disk space low, laptop battery low.
  - A new file in Downloads.
  - "Haven't revised by 7:30".
- **Actions:**
  - ORION speaks, messages your phone, or carries out any instruction.
  - Opens an app, switches mode, or runs a Night Shift routine.
  - Turns gaming mode on/off, or starts a focus session.
- **One-click ideas:** Game time, Welcome home catch-up, Revision nudge, Rain warning, Bedtime wind-down, Low-disk clean-up, Discord + Spotify, and more.
- **Each rule** has a cooldown so it can't spam, a ▶ button to test it, and an on/off switch. There's also a master switch for all of them.
- **Say it in chat:** "when I open Fortnite turn on gaming mode", "if I haven't revised by half seven, nag me".
- **Autonomous mode now has standing goals:** tell ORION what to work towards while you're away (e.g. "find 5 barber leads a week") and it does those first.

**💷 CEO HQ** (top of the CEO page, and on the phone under More › Money)
- **Live numbers:** this month in, profit, what you're on pace for, a pipeline forecast weighted by how likely each deal is to close, win rate, and follow-ups due.
- **ORION's 3 priorities this week:** worked out from your own numbers (quiet leads, goal pace, which venture really pays per hour, empty pipeline, month pace).
- **Profit, not just takings:** log spending per venture and see real profit by venture. There's a pipeline funnel too.
- **Draft follow-ups:** a personalised message for every lead that's gone quiet, saved to Documents › ORION Leads. Nothing is ever sent.
- **Weekly board report:** every Sunday at 6 pm a short money report goes to your phone and PC. You can also send one any time.

## New in 6.0
**Smarter brain**
- **Plan cards:** for any job with 3+ steps, ORION puts up a live holographic checklist and ticks each step off as it goes. The plan shows on your phone too.
- **"How I did it":** while ORION works you see what it's doing in the chat ("🔎 Searching the web…", "📅 Adding to your plan…"). Afterwards it folds into a "3 steps · how I did it" line you can open.
- **Total recall:** every conversation is now archived on your PC, so ORION can look back weeks or months ("what did I say about my mocks?"), not just the last 60 messages. The Brain page shows how much it remembers.
- **Knows your day:** ORION knows whether it's a school day, the weekend or late at night, what's next on your plan, and what homework is due, and answers with that in mind.

**Jarvis voice & presence**
- **Instant replies:** ORION says "Right away, sir." / "Let me look that up, sir." the moment it starts a job, so it never feels like it's ignoring you. Short phrases are saved after the first time, so they play instantly.
- **Welcome back:** after 45+ minutes away, ORION greets you out loud with what's next and anything it finished while you were gone (at most every 2 hours, never late at night).
- Both can be switched off in ⚙.

**Phone 6.0**
- **📍 Local Intel on your phone** (More › Local):
  - Desford's map with pinch-to-zoom, crime dots and your house.
  - ORION's summary, every crime sorted nearest-to-you, stop & search with exact times, plus air, moon, aurora and floods.

**Speed & polish**
- **Smooth mode by itself:** if a machine runs the interface below ~28 fps, ORION switches itself into smooth mode and remembers it. Change it in ⚙ Visuals.
- **Bug fixes:**
  - Habits and suggestions were broken: two features were fighting over the same file.
  - Local Intel crashed when you were offline; it now remembers your area.
  - A duplicate weather field.
  - A chat-display crash with the new activity trail.

**+346 skills (now 851)**
- **67 new instant tools:**
  - Maths: averages, fractions, ratios, nth term, straight lines, bounds, trig, standard form, area and volume.
  - Science: physics equations, moles & Mr, resistors, half-life.
  - Money: loans, margins, best value, wages, subscriptions.
  - Dates and time: sleep cycles, timestamps.
  - Text and code tools, plus gaming: K/D, win rate, eDPI.
  - Fun: 8-ball, teams, would-you-rather…
- **8 new study tasks for every GCSE subject (216 skills):** 6-mark plans, teach-me-back, stretch questions, 60-second summaries, spec checks…
- **63 new playbooks** for school, writing, content, business, coding, life and gaming.

## 5.7: Local Intel — smoother, smarter, and centred on you
- **Much smoother on laptops:**
  - The map is now drawn in two layers. The heavy part (roads and buildings) is only redrawn when you move the camera, and it uses a lighter version while you're dragging.
  - Orbit is now off by default.
  - There's a quality switch (⚙ Fast, Balanced, Max), and ORION drops the quality itself if your machine struggles.
- **🏠 Your house:** press "your house" and type your address. It's saved only on your PC, never uploaded.
  - You get a glowing YOU beacon with a 250 m ring.
  - Every crime shows its distance from you.
  - ORION's brief tells you what happened near you.
- **BRIEF tab:** a plain-English summary first (quieter or busier than usual, what kind of crime, anything near you). Then how many cases were charged, closed with no suspect, or still open, plus clickable hotspots that fly the camera there.
- **LOG tab:** every crime as a list, sorted by nearest to you or newest. Each one shows the type, street, distance, month, and the latest outcome with the month it was updated. Click one to fly to it on the map.
- **Dates and times:** the police only publish crimes by month (never the day or time) to protect victims, and the app now explains that. **Stop & search** records do have exact dates and times, so they're shown as a new layer and in the log.

## 5.6: Local Intel in 3D
- **It actually looks like Desford.** The map uses real OpenStreetMap data: every road and close with its name, all ~1,500 buildings at their real size and height, plus fields, woods, rivers, the old railway line, and places like Bosworth Academy, the library, the post office and the pubs.
- **Holographic 3D city view:**
  - Buildings rise out of the ground as glowing blocks.
  - Crimes stand up as coloured light pillars; more crimes means a taller pillar.
  - Planes fly above the map with shadows below them.
  - The parish boundary is a glowing fence.
  - The map builds itself outward in a scan wave, and the camera slowly orbits.
- **Controls:** right-drag (or Shift-drag) to rotate and tilt. Use **3D** to switch to a flat map and **Orbit** to stop the spin. There's a compass, so you always know where north is.
- **Live conditions:** at night the map goes dark and windows light up. When it's raining in Desford, it rains on the map.
- Labels no longer pile on top of each other.

## 5.5.1
- **Local Intel is now just Desford, not Leicester.**
  - It was falling back to Leicester city centre because no home place was set; it now defaults to Desford.
  - It pulls Desford's actual parish boundary from OpenStreetMap, draws it, darkens everything outside it, and asks police.uk only for crimes inside it.
  - The map fits the village.
  - Press "📍 change area" to point it somewhere else.

## New in 5.5: Globe mode, levelled up
- **◎ LOCAL INTEL:** click HOME on the globe (or say "how much crime is there in Desford?") and ORION dives in to a holographic map of your village. It's built from real OpenStreetMap roads, buildings, rivers, railways and places.
  - **Crime (police.uk):** every reported crime within 1 mile, as glowing dots coloured by type. Hover a dot for the street, crime type and outcome so far.
    - Latest month or the last 6 months, plus a heatmap.
    - A 6-month trend and how many crimes of each type (click a type to hide or show it).
    - The hotspot streets, outcomes so far, and your neighbourhood police team's current priorities.
    - Police data runs about 2 months behind, and locations are anonymised to nearby streets.
  - **Area:** temperature, air quality, UV and pollen, sunrise and sunset, moon phase, aurora chance (live Kp), and Environment Agency flood warnings within 20 km.
  - **Sky:** live aircraft overhead with callsign, height and speed, drawn moving on the map. Click one to track it.
  - Drag to pan, scroll from street level out to the whole county, and press Esc to go back to the globe.
- **The globe itself:**
  - NASA world events: wildfires, storms with their tracks, volcanoes and icebergs.
  - Aurora ovals sized by the live Kp, and city lights on the night side.
  - Hover tooltips and click-to-fly on every marker.
  - Layer switches to show or hide each layer.

## New in 5.4: ORION's Eyes
- **Your phone is now ORION's webcam. No Iriun needed.**
  1. On the phone, open **PC › ORION'S EYES** and tap **START CAMERA** (allow the camera once).
  2. Prop the phone up facing you.
  - Frames go straight to your PC over your own link and are never saved.
  - The screen stays on while it's running, and the camera stops the moment you leave the app.
- With Hand gestures switched on, the PC now **waits for a camera** instead of giving up. It uses the phone the moment it starts streaming, falls back to a webcam or Iriun if you have one, and your phone gives you a nudge when the PC is waiting for it.

## 5.3.1
- **Hand gestures now work with phone-as-webcam apps** (Iriun, DroidCam, OBS Virtual Camera). ORION tries every camera and Windows camera driver until one gives a real picture, then remembers it. Large phone video is shrunk first so it stays fast.

## New in 5.3: Stark Protocols
- **Globe mode:** a full-screen holographic Earth.
  - Live day and night, with your home pinned.
  - Earthquakes from the last day as pulsing rings, sized by magnitude.
  - The International Space Station live, with its orbit.
  - Drag to spin, scroll to zoom, or type any place to fly there. Say "show me Tokyo on the globe".
- **Holograms:** rotating 3D wireframes ORION puts up to explain things.
  - Atoms with the right number of electrons in each shell.
  - Molecules: water, CO₂, methane, ammonia, ethanol, salt and more.
  - DNA, a cell, the heart, the brain, a galaxy, the Sun, a ringed planet, a rocket and 3D shapes.
  - Ask "show me a carbon atom" or "hologram of DNA".
- **Threat scan:** a full-screen radar sweep with real checks.
  - Windows Defender, the firewall, drive health, disk space, memory and CPU.
  - Programs running from Temp or Downloads, open network ports, startup apps and uptime.
  - Ends with a verdict. Say "run a threat scan".
- **Suit up:** a cinematic power-up sequence. Systems come online, ORION reads a spoken status report, and it opens your suit-up apps (set them in ⚙). Say "suit up".
- **Hand gestures (opt-in, off by default):**
  - Wave to make ORION listen.
  - Swipe to change page.
  - Open palm to stop.
  - Pinch to close a pop-up.
  - Turn it on in the new **Stark Protocols** tile on the Dashboard. A red CAMERA light shows whenever the webcam is on, and no frames are ever saved.
  - It needs a one-time INSTALL (OpenCV + MediaPipe) and is paused while gaming.

## New in 5.2
- **Fixed:** the same pop-up showing several times, such as one search popping up 6 times. Identical pop-ups are never repeated within 3 minutes, and repeats refresh the card that's already up instead of stacking.
- **New pop-up types, each with its own colour and entrance:**
  - **Search results** with site icons. Click one to open it in ORION's browser window.
  - **Countdown** for events, with a live minutes ring.
  - **Weather** with a 3-day strip.
  - **Progress ring** for goals.
  - **Big number** for stats.
  - **Tickable checklists** and **numbered steps**.
  - ORION can use all of these when it talks to you.
- **Phone:**
  - **Pop-ups from the PC now appear on your phone too.** They slide down from the top (swipe up to dismiss) and collect in a new **From ORION** feed on Home.
  - All cards in chat are redesigned with the new types and buttons.
  - Repeat cards are skipped.
- **Ride mode removed:** the card, the quick-settings tile and the "ride mode" command. Reading messages and replying by voice now works during any call with ORION. "When will I get to school?" still works.

## New in 5.1: pop-ups, rebuilt
- **New holographic pop-ups:**
  - They unfold in 3D with a beam firing from the reactor.
  - Each has an icon, title and time, and charts animate in.
  - They stack neatly on either side of the reactor without covering each other.
- **Buttons on pop-ups:** "Snooze 10 min", "Plan tonight", "Focus 25", "Read it to me", "Quiz me on this"… ORION adds follow-up buttons to its own cards too.
- **Hover to keep it:** hovering pauses it, a countdown line shows how long it'll stay, 📌 pins it, and clicking it opens it big.
- **Today's feed:** the 🔔 drawer lists every pop-up from today, and you can click one to reopen it.
- **New toasts:** icons and a countdown line, click to dismiss, and at most 4 at once.

## New in 5.0: the PC interface, rebuilt
- **Two styles:** the upgraded **Jarvis HUD** (default), or **Aurora**: soft glass, rounded panels, a glowing orb and moving colour behind it. Switch with the ◐ button in the top bar or in Settings.
- **Bigger, calmer text,** with a text-size setting (Small, Normal, Large, Extra large).
- **Less clutter:** *Simple layout* hides the telemetry column. The ◧ button in the top bar brings it back.
- **More alive:**
  - Light runs round the panel edges.
  - The reactor tilts towards your mouse and breathes faster while thinking.
  - Dashboard tiles fly in one after another.
  - Each message arrives with a scan-line.
- **New chat look:** ORION speaks from a holographic panel with a spinning mini-reactor avatar. Your messages sit on the right, the "thinking" indicator is a waveform, and the input bar is bigger.
- **Every page has its own identity:** Scholar purple, CEO gold, Gaming red, Schedule teal, Health green… each with a big animated banner.
- **ORION pops things up by itself** (with a gold ◆ ORION tag):
  - A greeting card with weather, today and homework when you sit down.
  - "While you were away" when you come back: what it did, jobs finished, DMs.
  - Events starting in 15 minutes and homework due tomorrow.
  - Rain coming in the next couple of hours.
  - A nudge when YouTube or TikTok passes 90 minutes in the evening.
  - Money-goal milestones.
  - Each one shows once, never while you're gaming or the screensaver is on, and they can be turned off in Settings.

## New in 4.5 (PC)
- **Holographic screensaver:** when you're away (same time as autonomous mode, 30 min by default), ORION goes full-screen with a rotating wireframe globe, orbit rings, data arcs, a big clock, weather, what's coming up, money and homework, live CPU/RAM, and a running feed of what it's doing on its own. Move the mouse and it's gone. It never appears while you're gaming, watching a video or playing music, or when another app is full-screen. Elements drift slowly so nothing burns in. Settings › screensaver; "show the screensaver" or the button on the Dashboard shows it any time.
- **PC tools** (Dashboard, or just ask):
  - Tidy Downloads into folders, which can be undone.
  - Biggest files, duplicate finder (report only), copy all the text on screen (OCR) and a colour picker.
  - Internet speed test and startup apps.
  - Window layouts ("put Discord and Chrome side by side", quarters, thirds, focus).
  - Per-app volume ("turn Discord down", "mute Chrome").
- **Ambient sounds for focus:** rain, brown noise, white noise, waves, café or space, generated live ("play rain for 45 minutes").
- **Habits:** track habits with streaks and a 7-day strip on the Dashboard ("done revise 30 min").
- **Break reminders:** after 50 minutes of non-stop PC use you get a stretch, water or eyes reminder. Never while gaming, and you can turn on voice in Settings.

## New in 4.4: the Skill Library (505 skills)
- **505 ready-made skills.** ORION finds and uses the right one by itself. You can also browse them (PC: Skills page · phone: More › Skills), or type **/name** in chat, e.g. `/convert 5 miles to km`, `/quadratic 1 -5 6`, `/essayplan How is ambition presented in Macbeth?`.
- **41 instant tools (no AI, no internet):** unit converter, percentages, VAT, discounts, savings growth, savings goals, split the bill, £/hour, break-even, days until, age, time zones, password generator, decide-for-me, dice, word counter, text case, base64, hashes, JSON check, colour codes, number bases, regex tester, Roman numerals, prime factors, HCF/LCM, quadratic and simultaneous equation solvers, Pythagoras, speed/distance/time, Ohm's law, energy cost, density, score → grade, pomodoro plans, revision time splits, bike ride time and more.
- **School:** essay plans (PEEL), quote banks, poem and unseen poetry analysis, creative writing, SPaG fixer, command words, mnemonics, mind maps, revision sheets, exam questions with mark schemes, required practicals, maths step-by-step, history sources and interpretations, geography case studies, MFL translation and speaking, trace tables, pseudocode → Python, RE arguments.
- **27 GCSE subjects × 12 helpers each:** explain, quiz, exam question, common mistakes, memory tricks, revision sheet, key words, worked example, flashcards, grade 9 tips, 20-minute session, topic checklist.
- **Money & content:** idea check, cold emails/DMs, follow-ups, sales pages, product descriptions, brand names, slogans, pricing, customer and review replies, negotiation, SWOT, lean canvas, gig listings, automation ideas, budgets, payment reminders, hooks, video scripts, YouTube titles, thumbnails, content calendars, stream plans, captions, sponsor pitches.
- **Code:** explain, debug, refactor, tests, review, README, commit messages, regex, SQL, Roblox Luau, Discord bots, PowerShell, git rescue, APIs, Minecraft plugins.
- **Gaming:** low-end PC settings (tuned for an i5-2400 + GT 710), loadouts, strategy plans, team names, brackets, patch notes.
- **Life:** reply drafts, apologies, birthday messages, gifts, days out, packing, cheap meals, decisions, disagreements, habits, pep talks, journal prompts, claim checking, both sides of a debate, bike fixes, formal emails, letters to school, complaints, thank-yous, news explained, wind-down plans.
- **Rewrite in 20 tones and turn text into 20 formats:** JARVIS butler, formal, funny, Gen Z, Shakespeare… · bullets, table, thread, TikTok script, quiz, timeline, FAQ, speech, revision notes…
- **Future:** college applications, a first CV, part-time job applications, interview prep, work experience emails.

## New in 4.3: the phone, redesigned
- **Portrait, "Aurora":** a new look with a living orb, glass cards, big type, slowly moving colour in the background and a floating dock. The **orb button** in the middle opens chat. Tap it again to talk, or press and hold it from anywhere to talk straight away. PC moved into More.
- **Landscape, "Cockpit":** a completely different layout. It has an angular HUD with a side rail, plus an instrument cluster showing a big clock, CPU, RAM and battery gauges, next event, homework, ride, mode and jobs. Everything else is laid out in two columns, and calls/rides become a dashboard.
- **Now Bar (S23, One UI 8 / Android 16):** Ride mode shows a live ETA on the lock screen Now Bar and status-bar chip ("School in 6 min · arrive 08:31 · before the bell"), with a progress bar. Calls with ORION show there too. On older software it's a normal ongoing notification.

## New in 4.2
**Phone**
- **Messages read out on rides:** Snapchat, WhatsApp, Instagram, Discord and texts are read out in Ride mode. Say "ORION, reply …", and ORION reads it back and only sends when you say yes. Turn it on in ⚙ › Hands-free and allow message access. It never reads messages at school, and @everyone/@here pings are ignored.
- **Quiz me on the ride:** "ORION, quiz me" asks 10 flashcards through your earbuds. Answer out loud with no need to say the name, and the results go back to your PC.
- **Quick Settings tiles:** pull down from the top of the screen, tap ✏️ and add *Ask ORION*, *Ride mode* and *Skip song*.
- **Today strip** on Home: next event, homework, rain at home time, your usual ride. Plus a rain warning 20 minutes before school ends.
- Pull down to refresh, swipe left/right to change tabs, search your chat, and vibration on taps.
- Study on the phone: predicted grades, **mark my essay / maths working** (or a photo of it), and **flashcards from photos of your notes**.
- Money on the phone: Money Wrapped, goals and a quote calculator. Gaming Wrapped is on the Games page.

**PC**
- **Predicted grades** per subject, plus exactly how far off the next grade you are and what to focus on.
- **Mark my work:** an essay marked like a GCSE examiner (grade, fixes, model paragraph), or maths working checked line by line.
- **Photo → flashcards** in Study › New deck.
- **Quote calculator** (never undercharge), **Money Wrapped** and **Gaming Wrapped**.
- **Bedtime nudge:** 10 minutes before the PC usually goes off, ORION reminds you, saves and syncs your phone.

## New in 4.1: the Jarvis interface
- **Boot-up sequence:** the arc reactor assembles, real system checks run (brains, memory, voice, mic, phone link, sync, homework, jobs) and ORION comes online. Click or press Esc to skip (Settings › skip boot gives a quick version).
- **Power-down sequence:** the power button now powers ORION down properly: it saves, syncs your phone and laptop, says goodbye, and the screen collapses like an old TV.
- **Pop-up browser windows:** when ORION uses its hidden browser, a holographic window pops out showing it live, then shows what it **found**. Drag it around, pin it, make it full size, minimise it to the dock, or close it (✕ or Esc). You can also drive it yourself: click the page to click, scroll to scroll, type an address, type into the page, or open it in Chrome.
- Say **"close that"** or **"tuck those away"** and ORION closes or minimises its pop-ups.
- Web searches pop up as result cards, plus a HUD frame, scan line and click ripples.
- **Fixed:** the live view from 4.0 never appeared because of a bug. It works now.

## New in 4.0
**One brain, everywhere**
- Your PC, laptop and phone share one conversation. Start on the phone, carry on at the PC. Link the laptop in Devices › Link to gaming PC; it uses the PC's brain when the PC is on and its own when it's off.

**Seeing what ORION does**
- **Holographic cards** pop up around the core while ORION talks: weather, steps, key points, charts, code. They show on the phone too.
- **Live view:** watch ORION's hidden browser, or your PC, while it works.

**Modes that do their job**
- **Butler** (everyday), **Serious** (getting real things done), **CEO** (money: goals, idea scorer, client CRM, £/hour, invoices, Monday money meeting), **Scholar** (school), **Hacker**, **Stealth**. Each mode has its own voice and tools. ORION switches mode by itself (Settings › Auto mode), and you can make your own modes.
- **Scholar: Exam Hall** writes practice papers, marks them (type your answers or photograph them), and remembers your weak topics. Mistakes come back a week later. It also has a **Tutor** and builds a **revision timetable** in your free time.

**Root, fixed properly**
- Root is now read through Windows accessibility (the system screen readers use), so ORION reads the real names and messages and presses the real buttons. It only reads Direct Messages: @everyone and @here pings in servers are ignored. A sent message is only reported as sent once ORION can see it in the chat. If anything's off, Health › Root diagnostic saves a report for fixing it.

**ORION on its own** (Devices › Autonomous mode)
- If you've been away for 30 minutes and aren't gaming, ORION gets on with useful jobs by itself (within hard safety limits) and messages or calls your phone if something matters.

**Gaming & schedule**
- Per-game profiles (apps to open and close), auto Stealth while gaming, a game doctor that calms CPU/RAM hogs, a wrap-up when you finish, and hold the controller's Back button to talk.
- A full week calendar: drag events to move them, see clashes and your school day.

**Your day**
- Built around your routine: wake 8:00, school 8:40–15:10, PC off about 20:30. Jobs run after school. At 20:00 the evening wind-down recaps your day, plans tomorrow and hands the **morning briefing to your phone**.

**Phone 4.0**
- Modes, the shared brain and cards on the phone.
- **Wake-up call** at 8:00 on school days, with weather, homework and the plan, plus "15 minutes" and "leave now" reminders based on how long your ride takes.
- **Ride mode:** hands-free chat on the bike. It pauses your music, times your ride and learns how long it usually takes. Ask "when will I get to school?".
- **Music control:** "skip", "pause", "louder" work with Amazon Music or any app.
- **School mode:** silent from 8:40 to 15:10.
- **Hands-free (beta):** "Hey ORION" offline wake word, and set ORION as your digital assistant to use it by holding your earbud.
- Exam Hall on the phone: sit papers and photograph your answers.
- Battery care: it checks in less often when the screen's off or the battery's low.

**Setup on the phone:** Settings › Hands-free: allow location, tap "Stop Samsung putting ORION to sleep" (choose Unrestricted), allow full-screen notifications, then optionally turn on "Hey ORION" and choose ORION as your assistant.

## New in 3.2
- **Fixed:** listening didn't stop when music was playing. ORION now turns music, videos and games down while you talk and puts them back afterwards (Settings › Listening). Its voice detection now tells your voice apart from steady music, and it stops listening if all it's hearing is music.
- **Dictation:** say "dictation mode" or press ✍ Dictate, and everything you say is typed into whatever window you're in. Say "new line" or "new paragraph" for line breaks, and "stop dictation" to finish.
- **Voice memos:** say "take a voice memo" and talk for as long as you like. It's saved to your notes.
- **Homework tracker:** "add maths homework due friday". It's on the Dashboard, the Study page and the phone, and it's in your morning report.
- **Weather:** "do I need a coat?". Free, no key. Set your town in Settings.
- **News:** BBC headlines for top stories, UK, tech, sport, football, Leicester and more.
- **Notes & ideas:** "note: video idea — …". Shown on the Brain page and the phone.
- **Clipboard history:** "what did I copy earlier?". Anything that looks like a password or key is never saved.
- **Screen time:** how long you spent in each app or site today, shown on the Dashboard.
- **File finder:** "find my Macbeth essay".
- **Ready-made scenes:** "goodnight", "good morning", "study time", "gaming time" and "what did I miss" (edit them on the Brain page).

## New in 3.1: talking to ORION
- **Talk for as long as you like** (up to 5 minutes). Tap the mic, Ctrl+Space or the hotkey once and just speak. No need to tap again.
- **ORION knows when you've finished.** When you pause, it quietly checks what you've said so far. If you sound mid-sentence ("…and", "um", "because"), it waits. If you sound finished, it sends. Say **"send it"** to send straight away, tap the mic to send early, or press **Esc** to cancel.
- **Live captions** show your words in the command bar as you talk.
- **Conversation mode:** after answering you by voice, ORION listens for your reply without needing the wake word. Say "thanks" or "that's all" to finish.
- **Interrupt by talking** (optional, best with headphones): start speaking while ORION talks and it stops to listen.
- **Better accuracy:** silence is trimmed, quiet mics are boosted, and Whisper is told the names you use (Root, Hatchlands, your mates).
- Settings › Listening has **Quick / Normal / Relaxed** pause handling and mic sensitivity. The phone app (chat mic and calls) works the same way.

## New in 3.0
- **Dashboard:** your PC, today's plan, jobs, revision, money, gaming and health on one screen.
- **Study:** flashcards with spaced repetition, "quiz me" out loud, focus sessions that block games and distractions, and exam countdowns.
- **Gaming:** hours played per game, a booster, "clip that" (Ctrl+Alt+C), break reminders, and a party planner that books games and invites friends on Root.
- **Ventures:** an earnings tracker, a Hatchlands dev queue built overnight, a lead finder for automation clients, and a content pipeline.
- **Brain & Memory:** ORION learns about you from your chats, sorts what it knows, picks the memories that matter for each message, notices things you ask a lot and turns them into **shortcuts**, and handles **missions** (big multi-step jobs in the background).
- **Health check:** every part of ORION is checked, each with a FIX button. Cloud backup and restore are included.
- **Calls:** ORION rings your phone when a job finishes or a reminder is due, even with the app closed. It respects quiet hours and stays silent while you're gaming. It also has **Find my phone** (rings loudly even on silent), plus clipboard and file sharing between your phone and PC.
- **Hidden browser by default:** web research happens out of sight, and pages only open on your screen when you ask to see them.
- **No hand-over:** if every AI is out of allowance, ORION queues the request and retries it automatically.
- **Mini mode:** a small always-on-top orb (click it to talk, double-click it to open ORION).
- **Lite profile** for 4 GB laptops, and the local brain now picks the best installed model automatically.


## Install / update
- **New PC:** unzip, then double-click **`1_SETUP.bat`**. It installs Python if needed, the packages, ffmpeg (video) and Tesseract (screen reading), and adds a Desktop shortcut.
- **Updating from 1.x:** unzip over your old ORION folder and run `1_SETUP.bat` again. Your settings, memory, schedule, projects and skills are kept.
- **Optional:** `2_INSTALL_LOCAL_BRAIN.bat` (offline AI), `4_INSTALL_VOICE_EXTRAS.bat` (wake word + Voice ID).

## The left dock
| Page | What it does |
|---|---|
| **Comms** | Chat, with quick buttons. Replies stream in and are spoken aloud. |
| **Dashboard** | Everything at a glance. |
| **Study / Gaming / Ventures** | See "New in 3.0". |
| **Brain** | Memories, shortcuts and habits. |
| **Health** | Checks, fixes and cloud backup. |
| **Autopilot** | Give it a goal and it plans, builds, tests and fixes on its own. You can also say "autopilot: …". |
| **Schedule** | Bookings, repeats, reminders, busy/DND blocks and a daily briefing. |
| **Root** | Your Root DMs: check messages, AFK mode, in-game replies and an activity log. |
| **Studio** | The video editor: auto-cut, captions, Shorts and titles/tags. |
| **Skills** | Abilities ORION has taught itself. |
| **Devices** | Phone/laptop access, phone notifications, sync, wake word, Voice ID and updates. |

**Ctrl+K** opens the command palette, **Ctrl+Space** is push-to-talk, **Ctrl+Alt+Space** is push-to-talk inside games, and **Esc** stops.

## Built-in browser (2.0.1)
ORION has its own hidden web browser. It can read sites that need JavaScript, search, click and fill in forms. Say things like "go on Vinted and find the cheapest Nike tech fleece", or "show the browser" to watch it, or to log in to a site yourself. It never types passwords or card details, and never presses buy/pay buttons.

## Root (your account)
ORION uses the Root desktop app the way you would: it looks at the window and clicks and types. It never uses tokens or hacks, and never changes Root's code, which keeps it within what Root's team approved.
- "check my messages" reads your DMs **in the background**, without interrupting you.
- "tell Sam I'm on in 10" opens the DM, sends it, and snaps back to what you were doing (about 1 second).
- **AFK mode** ("I'm afk until 8"): ORION answers friends as *your assistant*, tells them when you're back, and books games into your schedule. Friends **cannot** make it do anything else. Their messages are never treated as commands.
- **Gaming:** while you're in a game, ORION replies to DMs and tells you what happened when you finish.
- The first time it uses Root, it learns where the buttons are, then remembers (`data/root_layout.json`). If Root updates its layout, delete that file.
- Reading DMs needs a **vision brain**. Groq's vision models are tried first; adding a free **Gemini** key in Settings makes it much more reliable.

## Studio
Pick a video, or leave it blank to use your newest video in Videos/Downloads. Renders use the CPU, so a 10-minute 1080p video takes about 10–20 minutes, and STOP cancels. Shorts come out at 1080×1920 with big captions. Captions need the Groq key (for Whisper).

## Devices
- **Calls:** in the phone app's ⚙ settings, leave *Stay linked in the background* on. Android may ask you to allow notifications and *full-screen notifications*. Allow both so ORION can ring you.
- **Phone and laptop access:** turn it on, install **Tailscale** (free) on this PC and your phone with the same account, then open the shown address on your phone and enter the PIN. If Windows asks about the firewall, allow *Private networks*.
- **Phone notifications:** install the free **ntfy** app and subscribe to the topic shown.
- **Sync:** paste a GitHub token with the `gist` scope. Memory and schedule are then shared across your PC, laptop and phone through a private Gist.
- **Wake word:** say "Hey Jarvis" (built-in, offline). A custom "Hey ORION" model can be added later in `data/wakeword/`.
- **Voice ID:** read 3 sentences and ORION ignores other voices.
- **Updates:** ORION checks `Kiyan12121/orion` releases and installs new versions in one click.

## The phone app (APK)
The code lives in `mobile-app/`, and `.github/workflows/release.yml` builds it. Push a tag like `v2.0.0` to the GitHub repo, or press **Run workflow** under Actions. GitHub then builds **ORION.apk** and the desktop update zip and attaches both to a Release. On your S23, download the APK and allow "install unknown apps" for your browser the first time. When your PC is off, the app still chats using its own Groq key, and PC jobs are queued until the PC is back.

## Safety
- There's a blocklist of commands that could wreck Windows or your drives, which ORION always refuses.
- File changes are backed up, and **UNDO** restores them.
- Every action is logged in `data/activity.log`.
- Safe mode (optional) asks before risky actions.
- Remote access requires a PIN and locks out after 8 wrong guesses.
- **Emergency stop for mouse automation:** slam the mouse into a screen corner.

## Troubleshooting
- **Crash or blank window:** check `data/orion.log`, and install the Microsoft Edge WebView2 Runtime.
- **Root reading fails:** add a Gemini key, make sure Root is open (not minimised to the tray), and delete `data/root_layout.json` if clicks miss.
- **No voice:** check the speaker icon, make sure you're not in Stealth mode, or switch Settings → Engine to Offline.
