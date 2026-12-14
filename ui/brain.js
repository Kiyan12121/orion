/* ORION — living brain map. A force-directed neural graph of everything ORION holds:
   memory, reminders, money, skills, vitals. Renders on canvas, pulses like it's alive. */
(function () {
  "use strict";
  const GROUP = {
    core:      { c: [238, 255, 249], name: "ORION" },
    memory:    { c: [ 57, 216, 255], name: "Memory" },
    reminders: { c: [255, 106,  93], name: "Reminders" },
    money:     { c: [255, 207,  90], name: "Money" },
    skills:    { c: [185, 140, 255], name: "Skills" },
    shortcuts: { c: [ 66, 227, 176], name: "Reflexes" },
    system:    { c: [143, 183, 255], name: "Vitals" }
  };
  const REGIONS = ["memory", "reminders", "money", "skills", "shortcuts", "system"];
  const rgb = (a, m) => `rgba(${a[0]},${a[1]},${a[2]},${m})`;

  let C, ctx, W = 0, H = 0, DPR = 1, raf = null, running = false;
  let nodes = [], links = [], byId = {}, adj = {}, pulses = [];
  let anchors = {}, hover = null, pinned = null, drag = null;
  const mouse = { x: -1e5, y: -1e5, in: false };
  let tPrev = 0, breathe = 0;

  function apiGet() {
    if (window.__brainStub) return Promise.resolve(window.__brainStub());
    return (window.pywebview && pywebview.api && pywebview.api.brain_graph)
      ? pywebview.api.brain_graph() : Promise.resolve({ nodes: [], links: [] });
  }

  function layoutAnchors() {
    anchors.core = { x: W / 2, y: H / 2 };
    const R = Math.min(W, H) * 0.33;
    REGIONS.forEach((g, i) => {
      const a = (i / REGIONS.length) * Math.PI * 2 - Math.PI / 2;
      anchors[g] = { x: W / 2 + Math.cos(a) * R, y: H / 2 + Math.sin(a) * R };
    });
  }

  function build(g) {
    nodes = []; links = []; byId = {}; adj = {}; pulses = [];
    layoutAnchors();
    (g.nodes || []).forEach(n => {
      const an = anchors[n.group] || anchors.core;
      const nd = {
        id: n.id, label: n.label || "", group: n.group, meta: n.meta || "",
        val: n.val || 1, hub: /^hub_/.test(n.id) || n.id === "orion",
        r: n.id === "orion" ? 15 : (/^hub_/.test(n.id) ? 9 : 3.4 + (n.val || 1) * 1.3),
        x: an.x + (Math.random() - 0.5) * 120, y: an.y + (Math.random() - 0.5) * 120,
        vx: 0, vy: 0, ph: Math.random() * 6.28
      };
      nodes.push(nd); byId[n.id] = nd; adj[n.id] = [];
    });
    (g.links || []).forEach(l => {
      if (byId[l.a] && byId[l.b]) { links.push({ a: byId[l.a], b: byId[l.b] }); adj[l.a].push(l.b); adj[l.b].push(l.a); }
    });
    if (byId.orion) { byId.orion.x = W / 2; byId.orion.y = H / 2; }
  }

  function physics(dt) {
    const n = nodes.length;
    for (let i = 0; i < n; i++) {
      const a = nodes[i];
      for (let j = i + 1; j < n; j++) {
        const b = nodes[j];
        let dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy || 1;
        if (d2 < 36000) {
          const f = 900 / d2, d = Math.sqrt(d2), fx = (dx / d) * f, fy = (dy / d) * f;
          a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
        }
      }
    }
    links.forEach(l => {
      const a = l.a, b = l.b, ideal = (a.hub || b.hub) ? 70 : 46;
      let dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1;
      const f = (d - ideal) * 0.015, fx = (dx / d) * f, fy = (dy / d) * f;
      a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
    });
    nodes.forEach(nd => {
      if (nd === drag) return;
      const an = nd.id === "orion" ? anchors.core : (nd.hub ? anchors[nd.group] : anchors[nd.group] || anchors.core);
      const pull = nd.id === "orion" ? 0.08 : (nd.hub ? 0.045 : 0.012);
      nd.vx += (an.x - nd.x) * pull; nd.vy += (an.y - nd.y) * pull;
      nd.vx += (Math.random() - 0.5) * 0.25; nd.vy += (Math.random() - 0.5) * 0.25;  // alive jitter
      nd.vx *= 0.82; nd.vy *= 0.82;
      nd.x += nd.vx * dt * 60; nd.y += nd.vy * dt * 60;
      nd.x = Math.max(nd.r + 4, Math.min(W - nd.r - 4, nd.x));
      nd.y = Math.max(nd.r + 4, Math.min(H - nd.r - 4, nd.y));
    });
    if (byId.orion && drag !== byId.orion) { byId.orion.x += (W / 2 - byId.orion.x) * 0.1; byId.orion.y += (H / 2 - byId.orion.y) * 0.1; }
    // fire synapses
    if (links.length && Math.random() < 0.14) {
      const l = links[(Math.random() * links.length) | 0];
      pulses.push({ a: l.a, b: l.b, p: 0, sp: 0.9 + Math.random() * 1.1 });
    }
    pulses.forEach(p => p.p += p.sp * dt);
    pulses = pulses.filter(p => p.p < 1);
  }

  function neighbours(id) { const s = new Set(adj[id] || []); s.add(id); return s; }

  function draw(now) {
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const g = ctx.createRadialGradient(W / 2, H / 2, 20, W / 2, H / 2, Math.max(W, H) * 0.7);
    g.addColorStop(0, "#0a1a28"); g.addColorStop(0.55, "#071320"); g.addColorStop(1, "#04070d");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    breathe = 0.5 + 0.5 * Math.sin(now / 1400);

    const focus = hover || pinned, near = focus ? neighbours(focus.id) : null;

    // edges
    ctx.lineWidth = 1;
    links.forEach(l => {
      const lit = near && (near.has(l.a.id) && near.has(l.b.id));
      const base = near ? (lit ? 0.5 : 0.05) : 0.13 + 0.05 * breathe;
      const col = GROUP[l.b.hub ? l.b.group : l.a.group] || GROUP.core;
      ctx.strokeStyle = rgb(col.c, base);
      ctx.beginPath(); ctx.moveTo(l.a.x, l.a.y); ctx.lineTo(l.b.x, l.b.y); ctx.stroke();
    });

    // travelling synapse pulses
    pulses.forEach(p => {
      const x = p.a.x + (p.b.x - p.a.x) * p.p, y = p.a.y + (p.b.y - p.a.y) * p.p;
      const col = (GROUP[p.b.hub ? p.b.group : p.a.group] || GROUP.core).c;
      ctx.beginPath(); ctx.fillStyle = rgb(col, (1 - p.p) * 0.9);
      ctx.shadowBlur = 8; ctx.shadowColor = rgb(col, 0.9);
      ctx.arc(x, y, 2.1, 0, 6.2832); ctx.fill();
    });
    ctx.shadowBlur = 0;

    // nodes
    nodes.forEach(nd => {
      const col = (GROUP[nd.group] || GROUP.core).c;
      const dim = near && !near.has(nd.id) ? 0.22 : 1;
      const tw = nd.hub ? 1 : 1 + 0.12 * Math.sin(now / 420 + nd.ph);
      const r = nd.r * tw;
      ctx.beginPath();
      ctx.shadowBlur = (nd.hub ? 22 : 12) * (0.7 + 0.3 * breathe);
      ctx.shadowColor = rgb(col, 0.9 * dim);
      ctx.fillStyle = rgb(col, (nd.id === "orion" ? 1 : 0.92) * dim);
      ctx.arc(nd.x, nd.y, r, 0, 6.2832); ctx.fill();
      if (nd.id === "orion" || nd.hub) {
        ctx.shadowBlur = 0; ctx.lineWidth = 1.4;
        ctx.strokeStyle = rgb([255, 255, 255], 0.5 * dim);
        ctx.beginPath(); ctx.arc(nd.x, nd.y, r + 3, 0, 6.2832); ctx.stroke();
      }
    });
    ctx.shadowBlur = 0;

    // labels: core + hubs always, plus focused node & neighbours
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    nodes.forEach(nd => {
      const show = nd.hub || nd.id === "orion" || (near && near.has(nd.id));
      if (!show) return;
      const col = (GROUP[nd.group] || GROUP.core).c;
      ctx.font = (nd.id === "orion" ? "700 15px" : nd.hub ? "600 12px" : "500 11px") + " ui-sans-serif,system-ui,Arial";
      const txt = nd.label.length > 26 ? nd.label.slice(0, 25) + "…" : nd.label;
      ctx.fillStyle = "rgba(0,0,0,0.55)"; ctx.fillText(txt, nd.x + 0.6, nd.y - nd.r - 8 + 0.6);
      ctx.fillStyle = rgb(nd.hub ? [255, 255, 255] : col, 0.96); ctx.fillText(txt, nd.x, nd.y - nd.r - 8);
    });
  }

  function frame(now) {
    if (!visible()) { running = false; raf = null; return; }
    const dt = Math.min(0.05, (now - tPrev) / 1000 || 0.016); tPrev = now;
    physics(dt); draw(now);
    raf = requestAnimationFrame(frame);
  }
  function visible() { const p = document.getElementById("page-brain"); return p && p.classList.contains("on") && W > 0; }

  function hit(x, y) {
    let best = null, bd = 16 * 16;
    for (const nd of nodes) { const dx = x - nd.x, dy = y - nd.y, d = dx * dx + dy * dy; if (d < bd && d < (nd.r + 8) * (nd.r + 8)) { bd = d; best = nd; } }
    return best;
  }
  function tip() { return document.getElementById("brainTip"); }
  function showTip(nd) {
    const el = tip(); if (!el) return;
    if (!nd) { el.style.opacity = 0; return; }
    const gname = (GROUP[nd.group] || {}).name || nd.group;
    el.innerHTML = `<b>${esc(nd.label)}</b><span>${esc(gname)}${nd.meta ? " · " + esc(nd.meta) : ""}</span>`;
    el.style.left = Math.min(W - 180, nd.x + 14) + "px"; el.style.top = Math.max(6, nd.y - 10) + "px"; el.style.opacity = 1;
  }
  function esc(s) { return (s + "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

  function resize() {
    if (!C) return;
    const r = C.getBoundingClientRect(); DPR = Math.min(1.75, window.devicePixelRatio || 1);
    W = r.width; H = r.height; C.width = W * DPR; C.height = H * DPR;
    layoutAnchors();
  }

  function start() { if (running || !visible()) return; running = true; tPrev = performance.now(); raf = requestAnimationFrame(frame); }
  function stop() { running = false; if (raf) cancelAnimationFrame(raf); raf = null; }

  async function load() {
    C = document.getElementById("brainCanvas"); if (!C) return;
    ctx = C.getContext("2d");
    resize();
    let g; try { g = await apiGet(); } catch (e) { g = { nodes: [], links: [] }; }
    build(g);
    const hud = document.getElementById("brainHud");
    if (hud) {
      const cnt = g.counts || {};
      hud.innerHTML = `<span class="bh core">${g.total || nodes.length} nodes</span>` +
        REGIONS.map(k => cnt[k] ? `<span class="bh" style="--c:${rgb(GROUP[k].c, 1)}">${GROUP[k].name} ${cnt[k]}</span>` : "").join("");
    }
    start();
  }

  function bind() {
    C = document.getElementById("brainCanvas"); if (!C || C.__bound) return; C.__bound = 1;
    window.addEventListener("resize", () => { resize(); });
    C.addEventListener("mousemove", e => {
      const r = C.getBoundingClientRect(); mouse.x = e.clientX - r.left; mouse.y = e.clientY - r.top; mouse.in = true;
      if (drag) { drag.x = mouse.x; drag.y = mouse.y; drag.vx = drag.vy = 0; return; }
      hover = hit(mouse.x, mouse.y); showTip(hover); C.style.cursor = hover ? "pointer" : "default";
    });
    C.addEventListener("mouseleave", () => { mouse.in = false; hover = null; showTip(null); });
    C.addEventListener("mousedown", e => { const r = C.getBoundingClientRect(); const nd = hit(e.clientX - r.left, e.clientY - r.top); if (nd) { drag = nd; pinned = nd; } });
    window.addEventListener("mouseup", () => { drag = null; });
    C.addEventListener("dblclick", () => { pinned = null; });
  }

  window.OrionBrain = { load: () => { bind(); return load(); }, start, stop, refresh: load };
})();
