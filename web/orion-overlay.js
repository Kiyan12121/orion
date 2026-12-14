/* ORION Lite — a standalone, browser-only ORION you can summon anywhere (iPad Safari bookmarklet,
   Chrome extension, or a saved web app). No PC needed: it talks to Google's free Gemini API with a
   key you paste once (stored only on this device). Chat + tools + games. */
(function () {
  "use strict";
  if (window.__orion) { window.__orion.toggle(); return; }
  var LS = window.localStorage, $ = function (h) { var d = document.createElement("div"); d.innerHTML = h; return d.firstElementChild; };
  var SYS = "You are ORION, a sharp, friendly Jarvis-style personal assistant for a UK secondary-school student. " +
    "Be concise and genuinely useful. Help with homework and revision (explain, don't just answer), ideas, money/reselling, " +
    "and day-to-day life. Light dry wit is welcome. Keep replies short unless asked for detail.";

  /* ---------- styles ---------- */
  var css = "\
#orionL,#orionL *{box-sizing:border-box;font-family:ui-sans-serif,system-ui,-apple-system,Arial;margin:0}\
#orionFab{position:fixed;right:16px;bottom:16px;width:58px;height:58px;border-radius:50%;z-index:2147483646;\
 background:radial-gradient(circle at 50% 38%,#eafff9,#3fd8ff 55%,#1f9fd6);border:none;box-shadow:0 6px 22px rgba(0,0,0,.5),0 0 22px rgba(63,216,255,.6);cursor:pointer;color:#042;font-weight:800;font-size:13px}\
#orionL{position:fixed;inset:auto 0 0 0;height:min(86vh,720px);z-index:2147483647;display:none;flex-direction:column;\
 background:#071320;color:#e6f3fb;border-top:1px solid rgba(90,170,210,.3);border-radius:18px 18px 0 0;box-shadow:0 -10px 40px rgba(0,0,0,.6);overflow:hidden;max-width:620px;margin:0 auto}\
#orionL.show{display:flex}\
#orionL .top{display:flex;align-items:center;gap:10px;padding:12px 14px;border-bottom:1px solid rgba(90,170,210,.18)}\
#orionL .orb{width:26px;height:26px;border-radius:50%;background:radial-gradient(circle at 50% 38%,#eafff9,#3fd8ff 60%,#1f9fd6);box-shadow:0 0 12px rgba(63,216,255,.7)}\
#orionL .ttl{font-weight:800;letter-spacing:.06em}#orionL .ttl small{font-weight:500;opacity:.55;letter-spacing:0;margin-left:6px}\
#orionL .x{margin-left:auto;background:none;border:none;color:#9fc5d8;font-size:22px;cursor:pointer;line-height:1}\
#orionL .tabs{display:flex;gap:4px;padding:8px 10px 0}\
#orionL .tabs button{flex:1;padding:9px;border:none;border-radius:11px 11px 0 0;background:transparent;color:#9fc5d8;font-weight:700;font-size:13px;cursor:pointer}\
#orionL .tabs button.on{background:#0d2234;color:#eafbff}\
#orionL .body{flex:1;overflow:auto;padding:14px;background:#0d2234}\
#orionL .pane{display:none}#orionL .pane.on{display:block}\
#orionL .msg{max-width:88%;padding:9px 12px;border-radius:14px;margin:7px 0;line-height:1.4;white-space:pre-wrap;font-size:14.5px}\
#orionL .me{margin-left:auto;background:#1f4a63;border-bottom-right-radius:4px}\
#orionL .ai{background:#10304a;border-bottom-left-radius:4px}\
#orionL .ai b,#orionL .ai code{color:#8fe9ff}\
#orionL .foot{display:flex;gap:8px;padding:10px;border-top:1px solid rgba(90,170,210,.18);background:#071320}\
#orionL input,#orionL textarea,#orionL select{width:100%;background:#0d2234;border:1px solid rgba(120,180,210,.28);color:#e6f3fb;border-radius:12px;padding:11px;font-size:15px}\
#orionL .foot input{flex:1}\
#orionL button.go{border:none;border-radius:12px;padding:0 16px;font-weight:800;background:linear-gradient(90deg,#2bb6e6,#3fd8ff);color:#042;cursor:pointer}\
#orionL .quick{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:12px}\
#orionL .quick button,#orionL .gcard{border:1px solid rgba(120,180,210,.26);background:#10304a;color:#dff1fa;border-radius:12px;padding:12px;text-align:left;cursor:pointer;font-size:14px;font-weight:600}\
#orionL h4{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#7fb0c8;margin:14px 0 8px}\
#orionL .gcard{display:block;width:100%;margin-bottom:8px}\
#orionL .big{font-size:40px;font-weight:800;text-align:center;margin:18px 0;color:#8fe9ff}\
#orionL .note{opacity:.6;font-size:12px;margin-top:6px}\
#orionL .link{color:#8fe9ff;text-decoration:underline}";

  var style = document.createElement("style"); style.textContent = css; document.head.appendChild(style);

  /* ---------- shell ---------- */
  var fab = $('<button id="orionFab">ORION</button>');
  var panel = $('<div id="orionL">\
    <div class="top"><div class="orb"></div><div class="ttl">ORION <small>Lite</small></div><button class="x" data-act="close">×</button></div>\
    <div class="tabs"><button data-tab="chat" class="on">Chat</button><button data-tab="tools">Tools</button><button data-tab="games">Games</button><button data-tab="set">⚙️</button></div>\
    <div class="body">\
      <div class="pane on" data-pane="chat"><div id="oChat"></div></div>\
      <div class="pane" data-pane="tools">\
        <h4>Quick asks</h4><div class="quick" id="oQuick"></div>\
        <h4>Notepad <small style="opacity:.5">(saved on this device)</small></h4>\
        <textarea id="oNotes" rows="5" placeholder="Jot anything…"></textarea>\
        <h4>Calculator</h4><input id="oCalc" placeholder="e.g. 48*1.2 + 9" inputmode="text"><div class="note" id="oCalcOut"></div>\
      </div>\
      <div class="pane" data-pane="games"><div id="oGames"></div></div>\
      <div class="pane" data-pane="set">\
        <h4>Gemini API key</h4>\
        <input id="oKey" type="password" placeholder="Paste your free Google AI key" autocomplete="off">\
        <div class="note">Free from <span class="link" data-act="aistudio">aistudio.google.com/apikey</span> — stored only on this device, never shared.</div>\
        <h4>Model</h4><input id="oModel" placeholder="gemini-2.0-flash">\
        <h4>Your name (optional)</h4><input id="oName" placeholder="What ORION calls you">\
        <div style="margin-top:14px;display:flex;gap:8px"><button class="go" data-act="save" style="padding:11px 16px">Save</button><button class="gcard" style="width:auto" data-act="wipe">Clear chat</button></div>\
      </div>\
    </div>\
    <div class="foot" data-foot="chat"><input id="oIn" placeholder="Ask ORION…" enterkeyhint="send"><button class="go" data-act="send">↑</button></div>\
  </div>');
  document.body.appendChild(fab); document.body.appendChild(panel);

  var q = function (s) { return panel.querySelector(s); }, qa = function (s) { return panel.querySelectorAll(s); };
  var chatEl = q("#oChat"), history = [];

  function toggle(on) { var show = on === undefined ? !panel.classList.contains("show") : on; panel.classList.toggle("show", show); fab.style.display = show ? "none" : "block"; if (show && !history.length) greet(); }
  fab.onclick = function () { toggle(true); };

  function esc(s) { return (s + "").replace(/[&<>]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]; }); }
  function fmt(s) { return esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`(.+?)`/g, "<code>$1</code>"); }
  function add(role, text) { var m = $('<div class="msg ' + (role === "user" ? "me" : "ai") + '">' + fmt(text) + "</div>"); chatEl.appendChild(m); q(".body").scrollTop = 1e9; return m; }
  function greet() { var n = LS.getItem("orion_name"); add("ai", "ORION online" + (n ? ", " + n : "") + ". Ask me anything — homework, ideas, reselling, whatever. " + (LS.getItem("orion_key") ? "" : "\n\n(First: pop your free Gemini key in ⚙️ settings so I can think.)")); }

  /* ---------- Gemini ---------- */
  function ask(text) {
    var key = LS.getItem("orion_key");
    if (!key) { switchTab("set"); add("ai", "I need a free Gemini key first — settings (⚙️)."); return; }
    history.push({ role: "user", text: text }); add("user", text);
    var pend = add("ai", "…");
    var model = LS.getItem("orion_model") || "gemini-2.0-flash";
    var nm = LS.getItem("orion_name"); var sys = SYS + (nm ? " The user's name is " + nm + "." : "");
    fetch("https://generativelanguage.googleapis.com/v1beta/models/" + model + ":generateContent?key=" + encodeURIComponent(key), {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ systemInstruction: { parts: [{ text: sys }] }, contents: history.slice(-12).map(function (m) { return { role: m.role === "user" ? "user" : "model", parts: [{ text: m.text }] }; }) })
    }).then(function (r) { return r.json(); }).then(function (j) {
      var t = (((j.candidates || [])[0] || {}).content || {}).parts; t = t && t[0] && t[0].text;
      if (!t) t = "⚠️ " + (((j.error || {}).message) || "No reply — check your key/model in settings.");
      pend.innerHTML = fmt(t); history.push({ role: "model", text: t }); q(".body").scrollTop = 1e9;
    }).catch(function (e) { pend.innerHTML = fmt("⚠️ Couldn't reach Gemini (" + e + "). Internet ok? Key right?"); });
  }

  /* ---------- tabs / actions ---------- */
  function switchTab(name) {
    qa(".tabs button").forEach(function (b) { b.classList.toggle("on", b.dataset.tab === name); });
    qa(".pane").forEach(function (p) { p.classList.toggle("on", p.dataset.pane === name); });
    q(".foot").style.display = name === "chat" ? "flex" : "none";
  }
  panel.addEventListener("click", function (e) {
    var t = e.target.closest("[data-tab],[data-act]"); if (!t) return;
    if (t.dataset.tab) return switchTab(t.dataset.tab);
    var a = t.dataset.act;
    if (a === "close") toggle(false);
    else if (a === "send") sendInput();
    else if (a === "save") { LS.setItem("orion_key", q("#oKey").value.trim()); LS.setItem("orion_model", q("#oModel").value.trim() || "gemini-2.0-flash"); LS.setItem("orion_name", q("#oName").value.trim()); switchTab("chat"); add("ai", "Saved. Ready when you are."); }
    else if (a === "wipe") { history = []; chatEl.innerHTML = ""; greet(); }
    else if (a === "aistudio") window.open("https://aistudio.google.com/apikey", "_blank");
  });
  function sendInput() { var v = q("#oIn").value.trim(); if (!v) return; q("#oIn").value = ""; ask(v); }
  q("#oIn").addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); sendInput(); } });

  // settings prefill
  q("#oKey").value = LS.getItem("orion_key") || ""; q("#oModel").value = LS.getItem("orion_model") || "gemini-2.0-flash"; q("#oName").value = LS.getItem("orion_name") || "";
  // notes
  q("#oNotes").value = LS.getItem("orion_notes") || ""; q("#oNotes").addEventListener("input", function () { LS.setItem("orion_notes", q("#oNotes").value); });
  // calculator
  q("#oCalc").addEventListener("input", function () { var v = q("#oCalc").value; if (!/^[-+*/%.()\d\s]*$/.test(v)) { q("#oCalcOut").textContent = "numbers & + - * / ( ) only"; return; } try { q("#oCalcOut").textContent = v.trim() ? "= " + Function('"use strict";return (' + v + ")")() : ""; } catch (e) { q("#oCalcOut").textContent = ""; } });
  // quick asks
  var QUICK = [["📘 Explain this topic", "Explain this GCSE topic simply with an example: "], ["✍️ Quiz me", "Give me 5 quick GCSE quiz questions (with answers hidden at the end) on: "], ["💷 Reselling idea", "Give me 3 realistic things to flip for profit on Vinted right now, with rough buy/sell prices."], ["💡 Make me money", "I'm a UK teen with £0 to start. Give me one concrete money idea I could start this week."], ["📝 Summarise", "Summarise this clearly in a few bullet points: "], ["🌟 Hype my caption", "Write a punchy TikTok caption + 5 hashtags for: "]];
  var qc = q("#oQuick"); QUICK.forEach(function (x) { var b = $("<button>" + x[0] + "</button>"); b.onclick = function () { switchTab("chat"); q("#oIn").value = x[1]; q("#oIn").focus(); if (x[1].slice(-1) !== " ") ask(x[1]); }; qc.appendChild(b); });

  /* ---------- games ---------- */
  var gWrap = q("#oGames");
  function game(title, fn) { var c = $('<button class="gcard">▶ ' + title + "</button>"); c.onclick = fn; gWrap.appendChild(c); }
  var gStage = $('<div id="gStage"></div>');
  game("Reaction test", function () { reaction(); });
  game("Tap rush (10s)", function () { tapRush(); });
  game("Guess the number", function () { guess(); });
  gWrap.appendChild(gStage);
  function stage(h) { gStage.innerHTML = h; }
  function reaction() {
    stage('<div class="big" id="rx">Wait for green…</div><button class="gcard" id="rxBtn">Tap when green</button>');
    var el = q("#rx"), btn = q("#rxBtn"), t0 = 0, ready = false, to;
    el.textContent = "Get ready…"; el.style.color = "#ff6a5d";
    to = setTimeout(function () { el.textContent = "TAP!"; el.style.color = "#42e3b0"; ready = true; t0 = performance.now(); }, 1200 + Math.random() * 2500);
    btn.onclick = function () { if (!ready) { clearTimeout(to); el.textContent = "Too soon 😅"; el.style.color = "#ff6a5d"; return; } el.textContent = Math.round(performance.now() - t0) + " ms"; el.style.color = "#8fe9ff"; ready = false; };
  }
  function tapRush() {
    var n = 0, left = 10, iv; stage('<div class="big" id="tr">0</div><button class="gcard" id="trBtn">TAP TAP TAP</button><div class="note" id="trT">10s</div>');
    q("#trBtn").onclick = function () { if (left <= 0) return; n++; q("#tr").textContent = n; };
    iv = setInterval(function () { left--; q("#trT").textContent = left + "s"; if (left <= 0) { clearInterval(iv); q("#tr").textContent = n + " taps!"; q("#trT").textContent = "done — tap the game again to retry"; } }, 1000);
  }
  function guess() {
    var sec = 1 + Math.floor(Math.random() * 100), tries = 0;
    stage('<div class="note">I\'m thinking of 1–100.</div><input id="gIn" inputmode="numeric" placeholder="Your guess" style="margin:8px 0"><button class="go" id="gBtn" style="padding:11px 16px">Guess</button><div class="big" id="gOut" style="font-size:22px">—</div>');
    q("#gBtn").onclick = function () { var v = +q("#gIn").value; tries++; var o = q("#gOut"); if (v === sec) { o.textContent = "🎉 Got it in " + tries + "!"; o.style.color = "#42e3b0"; } else { o.textContent = v < sec ? "Higher ⬆" : "Lower ⬇"; o.style.color = "#8fe9ff"; } q("#gIn").value = ""; q("#gIn").focus(); };
  }

  window.__orion = { toggle: toggle, open: function () { toggle(true); } };
  toggle(true);
})();
