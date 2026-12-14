/* ORION — living brain map. A neural graph of everything ORION holds, laid out inside an actual
   brain silhouette. Zoom + pan, synapses firing, and hover that shows only what you point at. */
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
  // region -> (side, row) inside the brain. side: -1 left hemisphere, +1 right. row: -1 top .. 1 bottom
  const PLACE = {
    memory: [-1, -1], reminders: [1, -1], skills: [-1, 0],
    money: [1, 0], shortcuts: [-1, 0.95], system: [1, 0.95]
  };
  const rgb = (a, m) => `rgba(${a[0]},${a[1]},${a[2]},${m})`;

  let C, ctx, W = 0, H = 0, DPR = 1, raf = null, running = false;
  let nodes = [], links = [], byId = {}, adj = {}, pulses = [];
  let anchors = {}, poly = [], sulci = [], fissure = [];
  let cx = 0, cy = 0, S = 1;
  const cam = { k: 1, x: 0, y: 0 };
  let hover = null, pinned = null, drag = null, panning = null;
  const mouse = { x: -1e5, y: -1e5 };
  let tPrev = 0;

  function apiGet() {
    if (window.__brainStub) return Promise.resolve(window.__brainStub());
    return (window.pywebview && pywebview.api && pywebview.api.brain_graph)
      ? pywebview.api.brain_graph() : Promise.resolve({ nodes: [], links: [] });
  }

  /* ---------- brain silhouette (world coords) ---------- */
  function buildShape() {
    cx = W / 2; cy = H / 2; S = Math.min(W, H) * 0.42;
    poly = [];
    const N = 160;
    for (let i = 0; i < N; i++) {
      const t = i / N * Math.PI * 2;                 // 0 at top, going clockwise
      const ct = Math.cos(t), st = Math.sin(t);
      const gyri = 1 + 0.05 * Math.sin(t * 8 + 0.6) + 0.025 * Math.sin(t * 15);
      const frontal = 1 + 0.10 * Math.max(0, ct);     // wider at the top (frontal lobes)
      const stem = 1 - 0.16 * Math.max(0, -ct) * (0.5 + 0.5 * Math.abs(st)); // taper toward brain-stem
      const rx = S * 0.96 * gyri * frontal * stem;
      const ry = S * 1.06 * gyri;
      poly.push([cx + st * rx, cy - ct * ry]);
    }
    // central fissure (wavy line down the middle)
    fissure = [];
    for (let i = 0; i <= 40; i++) {
      const u = i / 40, y = cy - S * 0.86 + u * S * 1.7;
      fissure.push([cx + Math.sin(u * 7) * 7, y]);
    }
    // sulci (wrinkle lines) in each hemisphere
    sulci = [];
    for (let s = -1; s <= 1; s += 2) {
      for (let r = 0; r < 5; r++) {
        const y0 = cy - S * 0.6 + r * S * 0.3, line = [];
        for (let i = 0; i <= 16; i++) {
          const u = i / 16;
          const x = cx + s * (S * 0.14 + u * S * 0.72);
          const y = y0 + Math.sin(u * 6 + r) * S * 0.07;
          line.push([x, y]);
        }
        sulci.push(line);
      }
    }
  }
  function inside(x, y) {
    let c = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const xi = poly[i][0], yi = poly[i][1], xj = poly[j][0], yj = poly[j][1];
      if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) c = !c;
    }
    return c;
  }

  function layoutAnchors() {
    anchors.core = { x: cx, y: cy };
    for (const g in PLACE) {
      const [sx, ry] = PLACE[g];
      anchors[g] = { x: cx + sx * S * 0.46, y: cy + ry * S * 0.52 - S * 0.04 };
    }
  }

  function build(g) {
    buildShape(); layoutAnchors();
    nodes = []; links = []; byId = {}; adj = {}; pulses = [];
    (g.nodes || []).forEach(n => {
      const an = anchors[n.group] || anchors.core;
      const nd = {
        id: n.id, label: n.label || "", group: n.group, meta: n.meta || "", val: n.val || 1,
        hub: /^hub_/.test(n.id) || n.id === "orion",
        r: n.id === "orion" ? 15 : (/^hub_/.test(n.id) ? 9 : 3.2 + (n.val || 1) * 1.2),
        x: an.x + (Math.random() - 0.5) * 60, y: an.y + (Math.random() - 0.5) * 60,
        vx: 0, vy: 0, ph: Math.random() * 6.28
      };
      nodes.push(nd); byId[n.id] = nd; adj[n.id] = [];
    });
    (g.links || []).forEach(l => {
      if (byId[l.a] && byId[l.b]) { links.push({ a: byId[l.a], b: byId[l.b] }); adj[l.a].push(l.b); adj[l.b].push(l.a); }
    });
    if (byId.orion) { byId.orion.x = cx; byId.orion.y = cy; }
  }

  /* ---------- physics ---------- */
  function physics(dt) {
    const n = nodes.length;
    for (let i = 0; i < n; i++) {
      const a = nodes[i];
      for (let j = i + 1; j < n; j++) {
        const b = nodes[j];
        let dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy || 1;
        if (d2 < 26000) { const f = 780 / d2, d = Math.sqrt(d2), fx = dx / d * f, fy = dy / d * f; a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy; }
      }
    }
    links.forEach(l => {
      const a = l.a, b = l.b, ideal = (a.hub || b.hub) ? 52 : 34;
      let dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, f = (d - ideal) * 0.016;
      a.vx += dx / d * f; a.vy += dy / d * f; b.vx -= dx / d * f; b.vy -= dy / d * f;
    });
    nodes.forEach(nd => {
      if (nd === drag) return;
      const an = nd.id === "orion" ? anchors.core : anchors[nd.group] || anchors.core;
      const pull = nd.id === "orion" ? 0.1 : (nd.hub ? 0.05 : 0.02);
      nd.vx += (an.x - nd.x) * pull; nd.vy += (an.y - nd.y) * pull;
      nd.vx += (Math.random() - 0.5) * 0.22; nd.vy += (Math.random() - 0.5) * 0.22;
      nd.vx *= 0.82; nd.vy *= 0.82;
      nd.x += nd.vx * dt * 60; nd.y += nd.vy * dt * 60;
      if (!inside(nd.x, nd.y)) {                       // keep nodes within the brain
        nd.x += (cx - nd.x) * 0.06; nd.y += (cy - nd.y) * 0.06; nd.vx *= 0.5; nd.vy *= 0.5;
      }
    });
    if (byId.orion && drag !== byId.orion) { byId.orion.x += (cx - byId.orion.x) * 0.12; byId.orion.y += (cy - byId.orion.y) * 0.12; }
    if (links.length && Math.random() < 0.16) { const l = links[(Math.random() * links.length) | 0]; pulses.push({ a: l.a, b: l.b, p: 0, sp: 0.9 + Math.random() }); }
    pulses.forEach(p => p.p += p.sp * dt); pulses = pulses.filter(p => p.p < 1);
  }

  /* ---------- camera ---------- */
  function applyCam() {
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    ctx.translate(cam.x, cam.y);
    ctx.translate(cx, cy); ctx.scale(cam.k, cam.k); ctx.translate(-cx, -cy);
  }
  function toScreen(x, y) { return { x: ((x - cx) * cam.k + cx) + cam.x, y: ((y - cy) * cam.k + cy) + cam.y }; }
  function toWorld(sx, sy) { return { x: (sx - cam.x - cx) / cam.k + cx, y: (sy - cam.y - cy) / cam.k + cy }; }

  function neigh(id) { const s = new Set(adj[id] || []); s.add(id); return s; }

  function draw(now) {
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    const bg = ctx.createRadialGradient(W / 2, H / 2, 20, W / 2, H / 2, Math.max(W, H) * 0.75);
    bg.addColorStop(0, "#0a1a28"); bg.addColorStop(0.55, "#071320"); bg.addColorStop(1, "#04070d");
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    const breathe = 0.5 + 0.5 * Math.sin(now / 1500);

    applyCam();

    // brain body
    ctx.beginPath(); poly.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.closePath();
    const fill = ctx.createRadialGradient(cx, cy, S * 0.1, cx, cy, S * 1.2);
    fill.addColorStop(0, "rgba(28,70,98,0.30)"); fill.addColorStop(1, "rgba(10,26,40,0.10)");
    ctx.fillStyle = fill; ctx.fill();
    ctx.shadowBlur = 40 * cam.k; ctx.shadowColor = "rgba(63,216,255,0.35)";
    ctx.lineWidth = 2.2; ctx.strokeStyle = rgb([90, 200, 240], 0.5 + 0.2 * breathe); ctx.stroke();
    ctx.shadowBlur = 0;
    // sulci + fissure
    ctx.lineWidth = 1; ctx.strokeStyle = rgb([90, 170, 210], 0.14);
    sulci.forEach(l => { ctx.beginPath(); l.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.stroke(); });
    ctx.strokeStyle = rgb([120, 200, 235], 0.22); ctx.beginPath();
    fissure.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.stroke();

    const focus = hover || pinned, near = focus ? neigh(focus.id) : null;

    // edges
    ctx.lineWidth = 1 / Math.sqrt(cam.k);
    links.forEach(l => {
      const lit = near && near.has(l.a.id) && near.has(l.b.id);
      const base = near ? (lit ? 0.6 : 0.04) : 0.12 + 0.05 * breathe;
      const col = GROUP[l.b.hub ? l.b.group : l.a.group] || GROUP.core;
      ctx.strokeStyle = rgb(col.c, base);
      ctx.beginPath(); ctx.moveTo(l.a.x, l.a.y); ctx.lineTo(l.b.x, l.b.y); ctx.stroke();
    });
    // synapse pulses
    pulses.forEach(p => {
      if (near && !(near.has(p.a.id) && near.has(p.b.id)) && focus) return;
      const x = p.a.x + (p.b.x - p.a.x) * p.p, y = p.a.y + (p.b.y - p.a.y) * p.p;
      const col = (GROUP[p.b.hub ? p.b.group : p.a.group] || GROUP.core).c;
      ctx.beginPath(); ctx.fillStyle = rgb(col, (1 - p.p) * 0.9);
      ctx.shadowBlur = 8 * cam.k; ctx.shadowColor = rgb(col, 0.9);
      ctx.arc(x, y, 2.1, 0, 6.2832); ctx.fill();
    });
    ctx.shadowBlur = 0;

    // nodes
    nodes.forEach(nd => {
      const col = (GROUP[nd.group] || GROUP.core).c;
      const dim = near && !near.has(nd.id) ? 0.2 : 1;
      const tw = nd.hub ? 1 : 1 + 0.12 * Math.sin(now / 430 + nd.ph);
      const r = nd.r * tw;
      ctx.beginPath();
      ctx.shadowBlur = (nd.hub ? 22 : 11) * (0.7 + 0.3 * breathe) * cam.k;
      ctx.shadowColor = rgb(col, 0.9 * dim);
      ctx.fillStyle = rgb(col, (nd.id === "orion" ? 1 : 0.92) * dim);
      ctx.arc(nd.x, nd.y, r, 0, 6.2832); ctx.fill();
      if (nd.hub) { ctx.shadowBlur = 0; ctx.lineWidth = 1.4 / cam.k; ctx.strokeStyle = rgb([255, 255, 255], 0.5 * dim); ctx.beginPath(); ctx.arc(nd.x, nd.y, r + 3 / cam.k, 0, 6.2832); ctx.stroke(); }
    });
    ctx.shadowBlur = 0;

    // labels — minimal: core + hubs always; leaves only when zoomed in or when focused
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    const showLeaves = cam.k >= 1.7;
    nodes.forEach(nd => {
      const isFocus = focus && nd.id === focus.id;
      if (!(nd.hub || isFocus || (showLeaves && (!near || near.has(nd.id))))) return;
      const col = (GROUP[nd.group] || GROUP.core).c;
      const fs = (nd.id === "orion" ? 15 : nd.hub ? 12 : 10.5) / cam.k;
      ctx.font = `${nd.hub ? 600 : 500} ${fs}px ui-sans-serif,system-ui,Arial`;
      const txt = nd.label.length > 24 ? nd.label.slice(0, 23) + "…" : nd.label;
      const oy = nd.y - nd.r - 7 / cam.k;
      ctx.fillStyle = "rgba(0,0,0,0.6)"; ctx.fillText(txt, nd.x + 0.5, oy + 0.5);
      ctx.fillStyle = rgb(nd.hub ? [255, 255, 255] : col, 0.96); ctx.fillText(txt, nd.x, oy);
    });
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  }

  function frame(now) {
    if (!visible()) { running = false; raf = null; return; }
    const dt = Math.min(0.05, (now - tPrev) / 1000 || 0.016); tPrev = now;
    physics(dt); draw(now);
    raf = requestAnimationFrame(frame);
  }
  function visible() { const p = document.getElementById("page-brain"); return p && p.classList.contains("on") && W > 0; }

  function hitWorld(wx, wy) {
    let best = null, bd = 1e9;
    for (const nd of nodes) { const dx = wx - nd.x, dy = wy - nd.y, d = dx * dx + dy * dy, rr = (nd.r + 7) * (nd.r + 7); if (d < rr && d < bd) { bd = d; best = nd; } }
    return best;
  }
  function tip() { return document.getElementById("brainTip"); }
  function showTip(nd) {
    const el = tip(); if (!el) return;
    if (!nd) { el.style.opacity = 0; return; }
    const g = (GROUP[nd.group] || {}).name || nd.group, s = toScreen(nd.x, nd.y);
    el.innerHTML = `<b>${esc(nd.label)}</b><span>${esc(g)}${nd.meta ? " · " + esc(nd.meta) : ""}</span>`;
    el.style.left = Math.min(W - 190, Math.max(8, s.x + 14)) + "px";
    el.style.top = Math.max(8, s.y - 12) + "px"; el.style.opacity = 1;
  }
  function esc(s) { return (s + "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

  function resize() {
    if (!C) return;
    const r = C.getBoundingClientRect(); DPR = Math.min(1.75, window.devicePixelRatio || 1);
    W = r.width; H = r.height; C.width = W * DPR; C.height = H * DPR;
    buildShape(); layoutAnchors();
  }
  function start() { if (running || !visible()) return; running = true; tPrev = performance.now(); raf = requestAnimationFrame(frame); }
  function stop() { running = false; if (raf) cancelAnimationFrame(raf); raf = null; }

  async function load() {
    C = document.getElementById("brainCanvas"); if (!C) return;
    ctx = C.getContext("2d"); resize();
    let g; try { g = await apiGet(); } catch (e) { g = { nodes: [], links: [] }; }
    build(g);
    const hud = document.getElementById("brainHud");
    if (hud) {
      const cnt = g.counts || {};
      hud.innerHTML = `<span class="bh core">${g.total || nodes.length} nodes</span>` +
        Object.keys(PLACE).map(k => cnt[k] ? `<span class="bh" style="--c:${rgb(GROUP[k].c, 1)}">${GROUP[k].name} ${cnt[k]}</span>` : "").join("");
    }
    start();
  }

  function zoomAt(sx, sy, factor) {
    const w = toWorld(sx, sy);
    cam.k = Math.max(0.5, Math.min(5, cam.k * factor));
    const s2 = toScreen(w.x, w.y);
    cam.x += sx - s2.x; cam.y += sy - s2.y;
  }
  function resetView() { cam.k = 1; cam.x = 0; cam.y = 0; }

  function bind() {
    C = document.getElementById("brainCanvas"); if (!C || C.__bound) return; C.__bound = 1;
    window.addEventListener("resize", resize);
    C.addEventListener("wheel", e => { e.preventDefault(); const r = C.getBoundingClientRect(); zoomAt(e.clientX - r.left, e.clientY - r.top, e.deltaY < 0 ? 1.12 : 0.89); }, { passive: false });
    C.addEventListener("mousemove", e => {
      const r = C.getBoundingClientRect(); mouse.x = e.clientX - r.left; mouse.y = e.clientY - r.top;
      if (drag) { const w = toWorld(mouse.x, mouse.y); drag.x = w.x; drag.y = w.y; drag.vx = drag.vy = 0; showTip(drag); return; }
      if (panning) { cam.x += mouse.x - panning.x; cam.y += mouse.y - panning.y; panning.x = mouse.x; panning.y = mouse.y; return; }
      const w = toWorld(mouse.x, mouse.y); hover = hitWorld(w.x, w.y); showTip(hover);
      C.style.cursor = hover ? "pointer" : "grab";
    });
    C.addEventListener("mouseleave", () => { hover = null; showTip(null); });
    C.addEventListener("mousedown", e => {
      const r = C.getBoundingClientRect(), sx = e.clientX - r.left, sy = e.clientY - r.top, w = toWorld(sx, sy), nd = hitWorld(w.x, w.y);
      if (nd) { drag = nd; pinned = nd; } else { panning = { x: sx, y: sy }; C.style.cursor = "grabbing"; }
    });
    window.addEventListener("mouseup", () => { drag = null; panning = null; if (C) C.style.cursor = "grab"; });
    C.addEventListener("dblclick", e => {
      const r = C.getBoundingClientRect(), w = toWorld(e.clientX - r.left, e.clientY - r.top), nd = hitWorld(w.x, w.y);
      if (nd) { cam.k = 2.1; const s = toScreen(nd.x, nd.y); cam.x += (W / 2 - s.x); cam.y += (H / 2 - s.y); pinned = nd; }
      else { resetView(); pinned = null; }
    });
    // zoom buttons if present
    const zi = document.getElementById("brainZoomIn"), zo = document.getElementById("brainZoomOut"), zr = document.getElementById("brainZoomReset");
    if (zi) zi.onclick = () => zoomAt(W / 2, H / 2, 1.25);
    if (zo) zo.onclick = () => zoomAt(W / 2, H / 2, 0.8);
    if (zr) zr.onclick = resetView;
  }

  window.OrionBrain = { load: () => { bind(); return load(); }, start, stop, refresh: load };
})();
