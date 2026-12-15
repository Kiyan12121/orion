/* ORION Lite — a standalone, browser-only ORION you can summon anywhere (iPad Home-Screen app,
   Safari/Chrome bookmarklet, or Chrome extension). No PC needed: talks to a free OpenAI-compatible
   API (Groq / OpenRouter / Cerebras / custom) with a key stored only on this device.
   Chat + tools + a proper arcade of games. */
(function () {
  "use strict";
  if (window.__orion) { window.__orion.toggle(); return; }
  try {
  var mem = {};
  var LS = {   // iOS Safari throws on localStorage when cookies/storage are blocked — fall back to memory
    getItem: function (k) { try { return window.localStorage.getItem(k); } catch (e) { return (k in mem) ? mem[k] : null; } },
    setItem: function (k, v) { try { window.localStorage.setItem(k, v); } catch (e) { mem[k] = String(v); } }
  };
  var el = function (h) { var d = document.createElement("div"); d.innerHTML = h.trim(); return d.firstElementChild; };
  var SYS = "You are ORION, a sharp, friendly Jarvis-style assistant for a UK secondary-school student. " +
    "Be concise and genuinely useful. Help with homework/revision (explain, don't just hand answers), ideas, " +
    "money/reselling, content, and daily life. Light dry wit welcome. Short replies unless detail is asked for.";

  var PROV = {
    groq: { base: "https://api.groq.com/openai/v1", model: "llama-3.3-70b-versatile", label: "Groq · fast & free", key: "console.groq.com/keys" },
    openrouter: { base: "https://openrouter.ai/api/v1", model: "meta-llama/llama-3.3-70b-instruct:free", label: "OpenRouter · free models", key: "openrouter.ai/keys" },
    cerebras: { base: "https://api.cerebras.ai/v1", model: "llama-3.3-70b", label: "Cerebras · very fast", key: "cloud.cerebras.ai" },
    custom: { base: "", model: "", label: "Custom (any OpenAI-compatible)", key: "" }
  };
  var get = function (k, d) { return LS.getItem(k) || d; };
  var provCfg = function () { var p = get("orion_prov", "groq"); return PROV[p] || PROV.groq; };
  var hs = function (g, v) { if (v === undefined) return +get("orion_hs_" + g, 0); if (v > hs(g)) LS.setItem("orion_hs_" + g, v); return hs(g); };

  /* ---------------- styles ---------------- */
  var css = "\
#orionL,#orionL *{box-sizing:border-box;font-family:ui-sans-serif,system-ui,-apple-system,Arial;margin:0;-webkit-tap-highlight-color:transparent}\
@keyframes oPulse{0%,100%{box-shadow:0 0 14px rgba(63,216,255,.55)}50%{box-shadow:0 0 26px rgba(63,216,255,.95)}}\
@keyframes oIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}\
#orionFab{position:fixed;right:16px;bottom:16px;width:60px;height:60px;border-radius:50%;z-index:2147483646;\
 background:radial-gradient(circle at 50% 38%,#eafff9,#3fd8ff 55%,#1f9fd6);border:none;animation:oPulse 2.6s infinite;cursor:pointer;color:#042;font-weight:800;font-size:13px}\
#orionL{position:fixed;inset:auto 0 0 0;height:min(90vh,780px);z-index:2147483647;display:none;flex-direction:column;\
 background:#071320;color:#e6f3fb;border-top:1px solid rgba(90,170,210,.3);border-radius:20px 20px 0 0;box-shadow:0 -12px 50px rgba(0,0,0,.65);overflow:hidden;max-width:640px;margin:0 auto;padding-bottom:env(safe-area-inset-bottom)}\
#orionL.show{display:flex}\
#orionL .top{display:flex;align-items:center;gap:11px;padding:13px 16px;border-bottom:1px solid rgba(90,170,210,.16)}\
#orionL .orb{width:28px;height:28px;border-radius:50%;background:radial-gradient(circle at 50% 36%,#eafff9,#3fd8ff 60%,#1f9fd6);animation:oPulse 2.6s infinite}\
#orionL .ttl{font-weight:800;letter-spacing:.07em}#orionL .ttl small{font-weight:500;opacity:.5;letter-spacing:0;margin-left:7px}\
#orionL .prov{margin-left:auto;font-size:11px;color:#7fb0c8;background:#0d2234;border:1px solid rgba(120,180,210,.22);padding:4px 9px;border-radius:20px}\
#orionL .x{background:none;border:none;color:#9fc5d8;font-size:24px;cursor:pointer;line-height:1;padding:0 4px}\
#orionL .tabs{display:flex;gap:4px;padding:8px 10px 0}\
#orionL .tabs button{flex:1;padding:10px;border:none;border-radius:12px 12px 0 0;background:transparent;color:#9fc5d8;font-weight:700;font-size:13px;cursor:pointer}\
#orionL .tabs button.on{background:#0d2234;color:#eafbff}\
#orionL .body{flex:1;overflow:auto;padding:15px;background:#0d2234;-webkit-overflow-scrolling:touch}\
#orionL .pane{display:none}#orionL .pane.on{display:block;animation:oIn .18s}\
#orionL .msg{max-width:90%;padding:10px 13px;border-radius:15px;margin:8px 0;line-height:1.45;white-space:pre-wrap;font-size:15px;animation:oIn .18s}\
#orionL .me{margin-left:auto;background:#1f4a63;border-bottom-right-radius:5px}\
#orionL .ai{background:#10304a;border-bottom-left-radius:5px}#orionL .ai b,#orionL .ai code{color:#8fe9ff}\
#orionL .foot{display:flex;gap:9px;padding:11px;border-top:1px solid rgba(90,170,210,.16);background:#071320}\
#orionL input,#orionL textarea,#orionL select{width:100%;background:#0d2234;border:1px solid rgba(120,180,210,.28);color:#e6f3fb;border-radius:13px;padding:12px;font-size:16px}\
#orionL .foot input{flex:1}\
#orionL button.go{border:none;border-radius:13px;padding:0 18px;font-weight:800;background:linear-gradient(90deg,#2bb6e6,#3fd8ff);color:#042;cursor:pointer;font-size:17px}\
#orionL .quick{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin-bottom:14px}\
#orionL .quick button,#orionL .card{border:1px solid rgba(120,180,210,.24);background:#10304a;color:#dff1fa;border-radius:14px;padding:13px;text-align:left;cursor:pointer;font-size:14px;font-weight:600}\
#orionL h4{font-size:12px;letter-spacing:.09em;text-transform:uppercase;color:#7fb0c8;margin:16px 0 9px}\
#orionL .note{opacity:.6;font-size:12px;margin-top:6px}#orionL .link{color:#8fe9ff;text-decoration:underline;cursor:pointer}\
#orionL .ggrid{display:grid;grid-template-columns:1fr 1fr;gap:10px}\
#orionL .gtile{border:1px solid rgba(120,180,210,.24);background:linear-gradient(160deg,#123049,#0e2033);border-radius:16px;padding:16px 12px;text-align:center;cursor:pointer;transition:transform .1s}\
#orionL .gtile:active{transform:scale(.96)}#orionL .gtile .em{font-size:30px;display:block;margin-bottom:6px}\
#orionL .gtile .nm{font-weight:700;font-size:14px}#orionL .gtile .hi{font-size:11px;color:#7fb0c8;margin-top:3px}\
#orionL .gback{display:flex;align-items:center;gap:10px;margin-bottom:12px}\
#orionL .gback button{background:#10304a;border:1px solid rgba(120,180,210,.26);color:#dff1fa;border-radius:10px;padding:7px 12px;font-weight:700;cursor:pointer}\
#orionL .gtitle{font-weight:800;font-size:16px}#orionL .gscore{margin-left:auto;color:#8fe9ff;font-weight:700}\
#orionL .big{font-size:42px;font-weight:800;text-align:center;margin:18px 0;color:#8fe9ff}\
#orionL .grid4{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}#orionL .grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:9px}\
#orionL .cell{aspect-ratio:1;border-radius:12px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:22px;background:#0b1f30;border:1px solid rgba(120,180,210,.14);user-select:none}\
#orionL canvas{width:100%;border-radius:14px;background:#081626;display:block;touch-action:none}\
#orionL .pad{aspect-ratio:1;border-radius:16px;cursor:pointer;opacity:.5;transition:opacity .1s}\
#orionL .wtile{aspect-ratio:1;border-radius:14px;background:#0b1f30;border:1px solid rgba(120,180,210,.14);cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:30px}";
  var style = document.createElement("style"); style.textContent = css; document.head.appendChild(style);

  /* ---------------- shell ---------------- */
  var fab = el('<button id="orionFab">ORION</button>');
  var panel = el('<div id="orionL">\
   <div class="top"><div class="orb"></div><div class="ttl">ORION <small>Lite</small></div><span class="prov" id="oProv"></span><button class="x" data-act="close">×</button></div>\
   <div class="tabs"><button data-tab="chat" class="on">Chat</button><button data-tab="tools">Tools</button><button data-tab="games">Arcade</button><button data-tab="set">⚙️</button></div>\
   <div class="body">\
     <div class="pane on" data-pane="chat"><div id="oChat"></div></div>\
     <div class="pane" data-pane="tools"><h4>Quick asks</h4><div class="quick" id="oQuick"></div>\
       <h4>Notepad <small style="opacity:.5;text-transform:none;letter-spacing:0">(saved on this device)</small></h4>\
       <textarea id="oNotes" rows="5" placeholder="Jot anything…"></textarea>\
       <h4>Calculator</h4><input id="oCalc" placeholder="e.g. 48*1.2 + 9"><div class="note" id="oCalcOut"></div></div>\
     <div class="pane" data-pane="games"><div id="oArcade"></div></div>\
     <div class="pane" data-pane="set">\
       <h4>AI provider</h4><select id="oSel"></select>\
       <h4>API key</h4><input id="oKey" type="password" placeholder="Paste your free key" autocomplete="off"><div class="note" id="oKeyHint"></div>\
       <h4>Model</h4><input id="oModel"><h4 id="oBaseH" style="display:none">Base URL</h4><input id="oBase" style="display:none" placeholder="https://…/v1">\
       <h4>Your name (optional)</h4><input id="oName" placeholder="What ORION calls you">\
       <div style="margin-top:16px;display:flex;gap:9px"><button class="go" data-act="save" style="padding:12px 18px">Save</button><button class="card" style="width:auto" data-act="wipe">Clear chat</button></div></div>\
   </div>\
   <div class="foot" data-foot="chat"><input id="oIn" placeholder="Ask ORION…" enterkeyhint="send"><button class="go" data-act="send">↑</button></div></div>');
  document.body.appendChild(fab); document.body.appendChild(panel);
  var q = function (s) { return panel.querySelector(s); }, qa = function (s) { return panel.querySelectorAll(s); };
  var chatEl = q("#oChat"), history = [];

  function toggle(on) { var show = on === undefined ? !panel.classList.contains("show") : on; panel.classList.toggle("show", show); fab.style.display = show ? "none" : "block"; if (show) { q("#oProv").textContent = provCfg().label.split(" ")[0]; if (!history.length) greet(); } }
  fab.onclick = function () { toggle(true); };
  function esc(s) { return (s + "").replace(/[&<>]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]; }); }
  function fmt(s) { return esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`(.+?)`/g, "<code>$1</code>"); }
  function add(role, text) { var m = el('<div class="msg ' + (role === "user" ? "me" : "ai") + '">' + fmt(text) + "</div>"); chatEl.appendChild(m); q(".body").scrollTop = 1e9; return m; }
  function greet() { var n = get("orion_name", ""); add("ai", "ORION online" + (n ? ", " + n : "") + ". Ask me anything — homework, ideas, reselling, whatever." + (get("orion_key", "") ? "" : "\n\nFirst, add a free key in ⚙️ (Groq is quickest).")); }

  /* ---------------- chat (OpenAI-compatible) ---------------- */
  function ask(text) {
    var key = get("orion_key", ""); if (!key) { switchTab("set"); add("ai", "Add a free API key first — settings (⚙️)."); return; }
    history.push({ role: "user", text: text }); add("user", text);
    var pend = add("ai", "…"); var c = provCfg();
    var base = get("orion_base", "") || c.base, model = get("orion_model", "") || c.model, nm = get("orion_name", "");
    fetch(base.replace(/\/$/, "") + "/chat/completions", {
      method: "POST", headers: { "Content-Type": "application/json", "Authorization": "Bearer " + key },
      body: JSON.stringify({ model: model, temperature: 0.6, messages: [{ role: "system", content: SYS + (nm ? " The user's name is " + nm + "." : "") }].concat(history.slice(-12).map(function (m) { return { role: m.role === "user" ? "user" : "assistant", content: m.text }; })) })
    }).then(function (r) { return r.json(); }).then(function (j) {
      var t = ((((j.choices || [])[0] || {}).message) || {}).content;
      if (!t) t = "⚠️ " + (((j.error || {}).message) || "No reply — check your key/model in ⚙️.");
      pend.innerHTML = fmt(t); history.push({ role: "model", text: t }); q(".body").scrollTop = 1e9;
    }).catch(function (e) { pend.innerHTML = fmt("⚠️ Couldn't reach the API (" + e + "). Internet ok? Right key/provider?"); });
  }

  function switchTab(name) { qa(".tabs button").forEach(function (b) { b.classList.toggle("on", b.dataset.tab === name); }); qa(".pane").forEach(function (p) { p.classList.toggle("on", p.dataset.pane === name); }); q(".foot").style.display = name === "chat" ? "flex" : "none"; if (name === "games") arcadeMenu(); }
  panel.addEventListener("click", function (e) {
    var t = e.target.closest("[data-tab],[data-act]"); if (!t) return;
    if (t.dataset.tab) return switchTab(t.dataset.tab);
    var a = t.dataset.act;
    if (a === "close") toggle(false);
    else if (a === "send") sendInput();
    else if (a === "save") { LS.setItem("orion_prov", q("#oSel").value); LS.setItem("orion_key", q("#oKey").value.trim()); LS.setItem("orion_model", q("#oModel").value.trim()); LS.setItem("orion_base", q("#oBase").value.trim()); LS.setItem("orion_name", q("#oName").value.trim()); q("#oProv").textContent = provCfg().label.split(" ")[0]; switchTab("chat"); add("ai", "Saved. Ready when you are."); }
    else if (a === "wipe") { history = []; chatEl.innerHTML = ""; greet(); }
    else if (a === "getkey") window.open("https://" + provCfg().key, "_blank");
  });
  function sendInput() { var v = q("#oIn").value.trim(); if (!v) return; q("#oIn").value = ""; ask(v); }
  q("#oIn").addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); sendInput(); } });

  /* ---- settings wiring ---- */
  var sel = q("#oSel"); Object.keys(PROV).forEach(function (k) { var o = document.createElement("option"); o.value = k; o.textContent = PROV[k].label; sel.appendChild(o); });
  function syncSet() { var p = sel.value, c = PROV[p]; q("#oModel").placeholder = c.model || "model name"; q("#oBaseH").style.display = q("#oBase").style.display = p === "custom" ? "block" : "none"; q("#oKeyHint").innerHTML = c.key ? 'Free key: <span class="link" data-act="getkey">' + c.key + "</span> · stored only on this device" : "Your endpoint's key · stored only on this device"; }
  sel.value = get("orion_prov", "groq"); sel.addEventListener("change", syncSet); syncSet();
  q("#oKey").value = get("orion_key", ""); q("#oModel").value = LS.getItem("orion_model") || ""; q("#oBase").value = LS.getItem("orion_base") || ""; q("#oName").value = get("orion_name", "");
  q("#oNotes").value = get("orion_notes", ""); q("#oNotes").addEventListener("input", function () { LS.setItem("orion_notes", q("#oNotes").value); });
  q("#oCalc").addEventListener("input", function () { var v = q("#oCalc").value; if (!/^[-+*/%.()\d\s]*$/.test(v)) { q("#oCalcOut").textContent = "numbers & + - * / ( ) only"; return; } try { q("#oCalcOut").textContent = v.trim() ? "= " + Function('"use strict";return (' + v + ")")() : ""; } catch (e) { q("#oCalcOut").textContent = ""; } });
  var QUICK = [["📘 Explain a topic", "Explain this GCSE topic simply with an example: "], ["✍️ Quiz me", "Give me 5 quick GCSE quiz questions (answers at the very end) on: "], ["💷 Flip ideas", "3 realistic things to flip for profit on Vinted right now, with rough buy/sell prices."], ["💡 Make money", "I'm a UK teen with £0 to start. One concrete money idea I could start this week."], ["📝 Summarise", "Summarise this clearly in a few bullets: "], ["🌟 Caption", "Punchy TikTok caption + 5 hashtags for: "]];
  var qc = q("#oQuick"); QUICK.forEach(function (x) { var b = el("<button>" + x[0] + "</button>"); b.onclick = function () { switchTab("chat"); if (x[1].slice(-1) === " ") { q("#oIn").value = x[1]; q("#oIn").focus(); } else ask(x[1]); }; qc.appendChild(b); });

  /* ================= ARCADE ================= */
  var arc = q("#oArcade");
  var GAMES = [
    ["2048", "🧩", g2048], ["Snake", "🐍", gSnake], ["Memory", "🃏", gMemory],
    ["Simon", "🔴", gSimon], ["Tic-Tac-Toe", "❌", gTTT], ["Whack-a-dot", "🔨", gWhack],
    ["Reaction", "⚡", gReact], ["Tap Rush", "👆", gTap], ["Guess", "🎯", gGuess],
    ["Rock Paper Sc.", "✊", gRPS]
  ];
  function arcadeMenu() {
    arc.innerHTML = '<h4>Arcade — ' + GAMES.length + " games</h4>";
    var g = el('<div class="ggrid"></div>');
    GAMES.forEach(function (x) { var h = hs(x[0]); var t = el('<div class="gtile"><span class="em">' + x[1] + '</span><div class="nm">' + x[0] + '</div>' + (h ? '<div class="hi">best ' + h + "</div>" : "") + "</div>"); t.onclick = function () { openGame(x); }; g.appendChild(t); });
    arc.appendChild(g);
  }
  function openGame(x) {
    arc.innerHTML = ""; var bar = el('<div class="gback"><button>‹ Back</button><span class="gtitle">' + x[1] + " " + x[0] + '</span><span class="gscore" id="gS"></span></div>');
    bar.querySelector("button").onclick = arcadeMenu; arc.appendChild(bar);
    var stage = el('<div id="gStage"></div>'); arc.appendChild(stage); x[2](stage, x[0]);
  }
  function setScore(v) { var s = q("#gS"); if (s) s.textContent = v; }
  function swipe(node, cb) {
    var sx, sy; node.addEventListener("touchstart", function (e) { sx = e.touches[0].clientX; sy = e.touches[0].clientY; }, { passive: true });
    node.addEventListener("touchend", function (e) { var dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy; if (Math.max(Math.abs(dx), Math.abs(dy)) < 22) return; cb(Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "R" : "L") : (dy > 0 ? "D" : "U")); }, { passive: true });
    var kh = function (e) { var m = { ArrowLeft: "L", ArrowRight: "R", ArrowUp: "U", ArrowDown: "D" }[e.key]; if (m) { e.preventDefault(); cb(m); } }; document.addEventListener("keydown", kh); node.__kh = kh;
  }

  /* ---- 2048 ---- */
  function g2048(st) {
    var g = [], score = 0, cells = [];
    var wrap = el('<div class="grid4" style="max-width:320px;margin:0 auto"></div>'); for (var i = 0; i < 16; i++) { var c = el('<div class="cell"></div>'); cells.push(c); wrap.appendChild(c); g.push(0); } st.appendChild(wrap);
    st.appendChild(el('<div class="note" style="text-align:center;margin-top:10px">Swipe (or arrow keys) to combine tiles</div>'));
    var COL = { 2: "#15405c", 4: "#176a86", 8: "#1f9fd6", 16: "#3fd8ff", 32: "#43e3b0", 64: "#9be36a", 128: "#ffcf5a", 256: "#ff9f45", 512: "#ff6a5d", 1024: "#ff5ea8", 2048: "#b98cff" };
    function paint() { for (var i = 0; i < 16; i++) { var v = g[i], c = cells[i]; c.textContent = v || ""; c.style.background = v ? (COL[v] || "#b98cff") : "#0b1f30"; c.style.color = v > 4 ? "#042" : "#dff1fa"; c.style.fontSize = v >= 1024 ? "17px" : "22px"; } setScore(score + " · best " + hs("2048")); }
    function spawn() { var e = []; for (var i = 0; i < 16; i++) if (!g[i]) e.push(i); if (!e.length) return; g[e[Math.random() * e.length | 0]] = Math.random() < 0.9 ? 2 : 4; }
    function slide(row) { var a = row.filter(function (x) { return x; }); for (var i = 0; i < a.length - 1; i++) if (a[i] === a[i + 1]) { a[i] *= 2; score += a[i]; a.splice(i + 1, 1); } while (a.length < 4) a.push(0); return a; }
    function move(d) {
      var before = g.join(","), rows = [];
      for (var r = 0; r < 4; r++) { var row = []; for (var cN = 0; cN < 4; cN++) { var idx = d === "L" || d === "R" ? r * 4 + cN : cN * 4 + r; row.push(g[idx]); } if (d === "R" || d === "D") row.reverse(); row = slide(row); if (d === "R" || d === "D") row.reverse(); for (cN = 0; cN < 4; cN++) { var idx2 = d === "L" || d === "R" ? r * 4 + cN : cN * 4 + r; g[idx2] = row[cN]; } }
      if (g.join(",") !== before) { spawn(); paint(); hs("2048", score); if (!moves()) { setScore("Game over · " + score); } }
    }
    function moves() { for (var i = 0; i < 16; i++) { if (!g[i]) return true; if (i % 4 < 3 && g[i] === g[i + 1]) return true; if (i < 12 && g[i] === g[i + 4]) return true; } return false; }
    swipe(st, move); spawn(); spawn(); paint();
  }

  /* ---- Snake ---- */
  function gSnake(st) {
    var N = 15, px = 20, cv = el("<canvas width=" + N * px + " height=" + N * px + "></canvas>"); cv.style.maxWidth = "340px"; cv.style.margin = "0 auto"; st.appendChild(cv);
    st.appendChild(el('<div class="note" style="text-align:center;margin-top:10px">Swipe (or arrows) to steer</div>'));
    var cx = cv.getContext("2d"), snake = [{ x: 7, y: 7 }], dir = { x: 1, y: 0 }, food = rnd(), score = 0, dead = false, iv;
    function rnd() { return { x: Math.random() * N | 0, y: Math.random() * N | 0 }; }
    function draw() {
      cx.fillStyle = "#081626"; cx.fillRect(0, 0, N * px, N * px);
      cx.fillStyle = "#ff6a5d"; cx.beginPath(); cx.arc(food.x * px + px / 2, food.y * px + px / 2, px / 2 - 2, 0, 6.3); cx.fill();
      snake.forEach(function (s, i) { cx.fillStyle = i === 0 ? "#eafff9" : "#3fd8ff"; cx.fillRect(s.x * px + 1, s.y * px + 1, px - 2, px - 2); });
    }
    function step() {
      if (dead) return; var h = { x: snake[0].x + dir.x, y: snake[0].y + dir.y };
      if (h.x < 0 || h.y < 0 || h.x >= N || h.y >= N || snake.some(function (s) { return s.x === h.x && s.y === h.y; })) { dead = true; clearInterval(iv); hs("Snake", score); setScore("Game over · " + score + " · tap to retry"); cv.onclick = function () { gSnake(st.innerHTML = "", st); }; return; }
      snake.unshift(h); if (h.x === food.x && h.y === food.y) { score++; setScore(score + " · best " + hs("Snake")); do { food = rnd(); } while (snake.some(function (s) { return s.x === food.x && s.y === food.y; })); } else snake.pop();
      draw();
    }
    swipe(st, function (d) { var m = { L: { x: -1, y: 0 }, R: { x: 1, y: 0 }, U: { x: 0, y: -1 }, D: { x: 0, y: 1 } }[d]; if (m && (m.x !== -dir.x || m.y !== -dir.y) && !(m.x === dir.x && m.y === dir.y)) dir = m; });
    setScore("0 · best " + hs("Snake")); draw(); iv = setInterval(step, 160);
  }

  /* ---- Memory match ---- */
  function gMemory(st) {
    var ems = ["🍎", "⚡", "👾", "🎮", "🚀", "🔥", "🌟", "🎵"]; var deck = ems.concat(ems).sort(function () { return Math.random() - 0.5; });
    var first = null, lock = false, moves = 0, done = 0;
    var g = el('<div class="grid4" style="max-width:320px;margin:0 auto"></div>');
    deck.forEach(function (em, i) {
      var c = el('<div class="cell" style="cursor:pointer;font-size:26px">❓</div>');
      c.onclick = function () {
        if (lock || c.dataset.f || c.dataset.m) return; c.textContent = em; c.dataset.f = 1;
        if (!first) { first = c; return; } moves++;
        if (first.textContent === em) { first.dataset.m = c.dataset.m = 1; first = null; done++; if (done === ems.length) { var sc = Math.max(1, 100 - moves * 3); hs("Memory", sc); setScore("Done in " + moves + " moves · best " + hs("Memory")); } }
        else { lock = true; var f = first; first = null; setTimeout(function () { f.textContent = c.textContent = "❓"; delete f.dataset.f; delete c.dataset.f; lock = false; }, 650); }
        setScore(moves + " moves");
      }; g.appendChild(c);
    });
    st.appendChild(g); st.appendChild(el('<div class="note" style="text-align:center;margin-top:10px">Find all the pairs</div>')); setScore("0 moves");
  }

  /* ---- Simon ---- */
  function gSimon(st) {
    var cols = ["#ff6a5d", "#ffcf5a", "#42e3b0", "#3fd8ff"], seq = [], sub = 0, pads = [];
    var g = el('<div class="grid4" style="max-width:300px;margin:0 auto;grid-template-columns:1fr 1fr"></div>');
    for (var i = 0; i < 4; i++) { (function (i) { var p = el('<div class="pad" style="background:' + cols[i] + '"></div>'); pads.push(p); p.onclick = function () { tap(i); }; g.appendChild(p); })(i); }
    st.appendChild(g); st.appendChild(el('<div class="note" id="simNote" style="text-align:center;margin-top:12px">Watch, then repeat</div>'));
    function flash(i, ms) { pads[i].style.opacity = 1; setTimeout(function () { pads[i].style.opacity = .5; }, ms || 320); }
    function play() { sub = 0; seq.push(Math.random() * 4 | 0); var k = 0; var iv = setInterval(function () { flash(seq[k]); k++; if (k >= seq.length) clearInterval(iv); }, 560); setScore("Round " + seq.length + " · best " + hs("Simon")); }
    function tap(i) { flash(i, 180); if (i !== seq[sub]) { hs("Simon", seq.length - 1); q("#simNote").textContent = "❌ Wrong! Reached round " + seq.length + ". Tap to restart."; st.onclick = null; var g2 = g; g2.onclick = function () { gSimon(st.innerHTML = "", st); }; return; } sub++; if (sub === seq.length) { q("#simNote").textContent = "✅ Nice — next round…"; setTimeout(play, 700); } }
    setTimeout(play, 500);
  }

  /* ---- Tic-Tac-Toe vs ORION ---- */
  function gTTT(st) {
    var b = Array(9).fill(""), over = false;
    var g = el('<div class="grid3" style="max-width:260px;margin:0 auto"></div>'), cells = [];
    for (var i = 0; i < 9; i++) { (function (i) { var c = el('<div class="cell" style="cursor:pointer;font-size:34px"></div>'); cells.push(c); c.onclick = function () { play(i); }; g.appendChild(c); })(i); }
    st.appendChild(g); st.appendChild(el('<div class="note" id="tNote" style="text-align:center;margin-top:12px">You are X — your move</div>'));
    var WINS = [[0,1,2],[3,4,5],[6,7,8],[0,3,6],[1,4,7],[2,5,8],[0,4,8],[2,4,6]];
    function win(p) { return WINS.some(function (w) { return w.every(function (i) { return b[i] === p; }); }); }
    function draw() { cells.forEach(function (c, i) { c.textContent = b[i]; c.style.color = b[i] === "X" ? "#3fd8ff" : "#ff6a5d"; }); }
    function free() { var f = []; b.forEach(function (v, i) { if (!v) f.push(i); }); return f; }
    function findWin(p) { var f = free(); for (var k = 0; k < f.length; k++) { b[f[k]] = p; if (win(p)) { b[f[k]] = ""; return f[k]; } b[f[k]] = ""; } return -1; }
    function orion() { var m = findWin("O"); if (m < 0) m = findWin("X"); if (m < 0 && !b[4]) m = 4; if (m < 0) { var f = free(); m = f[Math.random() * f.length | 0]; } if (m >= 0) b[m] = "O"; }
    function play(i) { if (over || b[i]) return; b[i] = "X"; draw(); if (win("X")) return end("🎉 You win!"); if (!free().length) return end("Draw."); orion(); draw(); if (win("O")) return end("ORION wins 🤖"); if (!free().length) return end("Draw."); }
    function end(m) { over = true; q("#tNote").textContent = m + " Tap to play again."; g.onclick = function () { gTTT(st.innerHTML = "", st); }; }
    setScore("vs ORION"); draw();
  }

  /* ---- Whack-a-dot ---- */
  function gWhack(st) {
    var g = el('<div class="grid3" style="max-width:300px;margin:0 auto"></div>'), tiles = [], score = 0, left = 20, active = -1, iv, hop;
    for (var i = 0; i < 9; i++) { (function (i) { var t = el('<div class="wtile"></div>'); tiles.push(t); t.onclick = function () { if (i === active) { score++; setScore(score + " · best " + hs("Whack-a-dot")); t.textContent = ""; active = -1; } }; g.appendChild(t); })(i); }
    st.appendChild(g); st.appendChild(el('<div class="note" id="wN" style="text-align:center;margin-top:12px">20s — tap the 🔴</div>'));
    hop = setInterval(function () { if (active >= 0) tiles[active].textContent = ""; active = Math.random() * 9 | 0; tiles[active].textContent = "🔴"; }, 780);
    iv = setInterval(function () { left--; q("#wN").textContent = left + "s left"; if (left <= 0) { clearInterval(iv); clearInterval(hop); if (active >= 0) tiles[active].textContent = ""; hs("Whack-a-dot", score); q("#wN").textContent = "Time! " + score + " hits · best " + hs("Whack-a-dot"); } }, 1000);
    setScore("0");
  }

  /* ---- Reaction ---- */
  function gReact(st) {
    st.innerHTML = '<div class="big" id="rx">Get ready…</div><button class="card" id="rxBtn" style="text-align:center">Tap when it turns green</button>';
    var r = st.querySelector("#rx"), btn = st.querySelector("#rxBtn"), t0 = 0, ready = false, to; r.style.color = "#ff6a5d";
    to = setTimeout(function () { r.textContent = "TAP!"; r.style.color = "#42e3b0"; ready = true; t0 = performance.now(); }, 1200 + Math.random() * 2600);
    btn.onclick = function () { if (!ready) { clearTimeout(to); r.textContent = "Too soon 😅"; r.style.color = "#ff6a5d"; return; } var ms = Math.round(performance.now() - t0); r.textContent = ms + " ms"; r.style.color = "#8fe9ff"; ready = false; var best = hs("Reaction") || 9999; if (ms < best || !hs("Reaction")) { LS.setItem("orion_hs_Reaction", ms); } setScore("best " + (LS.getItem("orion_hs_Reaction") || ms) + "ms"); btn.textContent = "Tap to go again"; btn.onclick = function () { gReact(st); }; };
  }
  /* ---- Tap Rush ---- */
  function gTap(st) {
    var n = 0, left = 10, started = false, iv;
    st.innerHTML = '<div class="big" id="tr">0</div><button class="card" id="trB" style="text-align:center;font-size:18px">TAP!</button><div class="note" id="trT" style="text-align:center">10s — first tap starts it</div>';
    st.querySelector("#trB").onclick = function () {
      if (left <= 0) return; n++; st.querySelector("#tr").textContent = n;
      if (!started) { started = true; iv = setInterval(function () { left--; st.querySelector("#trT").textContent = left + "s"; if (left <= 0) { clearInterval(iv); hs("Tap Rush", n); st.querySelector("#tr").textContent = n + " taps!"; st.querySelector("#trT").textContent = "best " + hs("Tap Rush") + " · Back then in again to retry"; setScore(n + " · best " + hs("Tap Rush")); } }, 1000); }
    };
    setScore("best " + hs("Tap Rush"));
  }
  /* ---- Guess ---- */
  function gGuess(st) {
    var sec = 1 + (Math.random() * 100 | 0), tries = 0;
    st.innerHTML = '<div class="note" style="text-align:center">I\'m thinking of 1–100.</div><input id="gIn" inputmode="numeric" placeholder="Your guess" style="margin:10px 0"><button class="go" id="gB" style="padding:12px 18px;width:100%">Guess</button><div class="big" id="gO" style="font-size:24px">—</div>';
    st.querySelector("#gB").onclick = function () { var v = +st.querySelector("#gIn").value; if (!v) return; tries++; var o = st.querySelector("#gO"); if (v === sec) { o.textContent = "🎉 Got it in " + tries + "!"; o.style.color = "#42e3b0"; var b = hs("Guess") || 99; if (tries < b || !hs("Guess")) LS.setItem("orion_hs_Guess", tries); } else { o.textContent = v < sec ? "Higher ⬆" : "Lower ⬇"; o.style.color = "#8fe9ff"; } st.querySelector("#gIn").value = ""; st.querySelector("#gIn").focus(); setScore(tries + " tries"); };
    setScore("best " + (hs("Guess") || "—"));
  }
  /* ---- Rock Paper Scissors ---- */
  function gRPS(st) {
    var w = 0, l = 0, d = 0, E = ["✊", "✋", "✌️"], NM = ["Rock", "Paper", "Scissors"];
    st.innerHTML = '<div class="big" id="rpsO" style="font-size:40px">🤖</div><div class="grid3" id="rpsB" style="max-width:260px;margin:0 auto"></div><div class="note" id="rpsR" style="text-align:center;margin-top:12px">Pick one</div>';
    var b = st.querySelector("#rpsB"); E.forEach(function (em, i) { var c = el('<div class="wtile">' + em + "</div>"); c.onclick = function () { go(i); }; b.appendChild(c); });
    function go(me) { var orn = Math.random() * 3 | 0; st.querySelector("#rpsO").textContent = E[orn]; var res = me === orn ? "Draw" : (me + 1) % 3 === orn ? "Lose" : "Win"; if (res === "Win") w++; else if (res === "Lose") l++; else d++; st.querySelector("#rpsR").textContent = NM[me] + " vs " + NM[orn] + " — " + (res === "Win" ? "🎉 You win!" : res === "Lose" ? "ORION wins" : "Draw"); setScore("W " + w + " · L " + l + " · D " + d); hs("Rock Paper Sc.", w); }
    setScore("W 0 · L 0 · D 0");
  }

  window.__orion = { toggle: toggle, open: function () { toggle(true); } };
  toggle(true);
  } catch (err) {   // never die to a black screen — show what went wrong
    var d = document.createElement("div");
    d.style.cssText = "position:fixed;inset:0;z-index:2147483647;background:#071320;color:#8fe9ff;font:13px/1.55 ui-monospace,monospace;padding:28px 22px;white-space:pre-wrap;overflow:auto";
    d.textContent = "ORION Lite couldn't start:\n\n" + (err && err.stack || err) + "\n\nScreenshot this and send it to me.";
    (document.body || document.documentElement).appendChild(d);
  }
})();
