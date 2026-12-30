/* ORION — living brain map in 3D. Everything ORION holds laid out in a rotating brain volume:
   memory, reminders, money, skills, vitals. Pure-canvas 2.5D (no WebGL): perspective, depth-fog,
   orbit + zoom, synapses firing in 3D. */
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
  // 3D anchors inside the brain volume (unit space, * S). x: -left/+right, y: -up/+down, z: -back/+front
  const ANCH = {
    memory:    [-0.45, -0.34,  0.52], reminders: [0.45, -0.34,  0.52],
    skills:    [-0.58,  0.04, -0.06], money:     [0.58,  0.04, -0.06],
    shortcuts: [-0.40,  0.44, -0.52], system:    [0.40,  0.44, -0.52]
  };
  const rgb = (a, m) => `rgba(${a[0]},${a[1]},${a[2]},${m})`;

  let C, ctx, W = 0, H = 0, DPR = 1, raf = null, running = false;
  let nodes = [], links = [], byId = {}, adj = {}, pulses = [];
  let anchors = {}, shell = [], fissure = [], S = 1;
  let yaw = 0.5, pitch = -0.35, zoom = 1, autorot = true;
  let hover = null, pinned = null;
  const RX = 0.98, RY = 0.80, RZ = 1.16;                 // brain ellipsoid radii (flattened, long front-back)
  let tPrev = 0;

  function apiGet() {
    if (window.__brainStub) return Promise.resolve(window.__brainStub());
    return (window.pywebview && pywebview.api && pywebview.api.brain_graph)
      ? pywebview.api.brain_graph() : Promise.resolve({ nodes: [], links: [] });
  }

  /* ---------- geometry ---------- */
  function bump(x, y, z) { return 1 + 0.05 * Math.sin(x * 7 + y * 5) * Math.cos(z * 6) + 0.03 * Math.sin(y * 11); }
  function buildShell() {
    S = Math.min(W, H) * 0.34;
    shell = [];
    const LAT = 9, LON = 16;
    for (let i = 1; i < LAT; i++) {                        // latitude rings
      const la = -Math.PI / 2 + Math.PI * i / LAT, ring = [];
      for (let j = 0; j <= LON; j++) {
        const lo = -Math.PI + 2 * Math.PI * j / LON;
        ring.push(ellip(la, lo));
      }
      shell.push(ring);
    }
    for (let j = 0; j < LON; j += 2) {                     // longitude arcs
      const lo = -Math.PI + 2 * Math.PI * j / LON, arc = [];
      for (let i = 0; i <= LAT; i++) { const la = -Math.PI / 2 + Math.PI * i / LAT; arc.push(ellip(la, lo)); }
      shell.push(arc);
    }
    fissure = [];                                          // longitudinal fissure groove (top centre, front-back)
    for (let i = 0; i <= 24; i++) { const la = -Math.PI / 2 + Math.PI * i / 24; fissure.push(ellip(la, 0, 1.0)); }
  }
  function ellip(la, lo, groove) {
    const cl = Math.cos(la);
    let x = RX * cl * Math.sin(lo), y = RY * Math.sin(la), z = RZ * cl * Math.cos(lo);
    const b = bump(x, y, z); x *= b; y *= b; z *= b;
    if (groove) y -= RY * 0.12 * Math.max(0, cl);          // dip along the midline = fissure
    return [x * S, y * S, z * S];
  }
  function inside(p) { const x = p[0] / (RX * S), y = p[1] / (RY * S), z = p[2] / (RZ * S); return x * x + y * y + z * z < 1.05; }

  function anchorsBuild() {
    anchors.core = [0, 0, 0];
    for (const g in ANCH) anchors[g] = ANCH[g].map(v => v * S);
  }

  function build(g) {
    buildShell(); anchorsBuild();
    nodes = []; links = []; byId = {}; adj = {}; pulses = [];
    (g.nodes || []).forEach(n => {
      const a = anchors[n.group] || anchors.core;
      const nd = {
        id: n.id, label: n.label || "", group: n.group, meta: n.meta || "", val: n.val || 1,
        hub: /^hub_/.test(n.id) || n.id === "orion",
        r: n.id === "orion" ? 15 : (/^hub_/.test(n.id) ? 9 : 3.2 + (n.val || 1) * 1.2),
        x: a[0] + (Math.random() - 0.5) * 50, y: a[1] + (Math.random() - 0.5) * 50, z: a[2] + (Math.random() - 0.5) * 50,
        vx: 0, vy: 0, vz: 0, ph: Math.random() * 6.28, sx: 0, sy: 0, sr: 1, depth: 0
      };
      nodes.push(nd); byId[n.id] = nd; adj[n.id] = [];
    });
    (g.links || []).forEach(l => { if (byId[l.a] && byId[l.b]) { links.push({ a: byId[l.a], b: byId[l.b] }); adj[l.a].push(l.b); adj[l.b].push(l.a); } });
    if (byId.orion) { byId.orion.x = byId.orion.y = byId.orion.z = 0; }
  }

  /* ---------- physics (3D) ---------- */
  function physics(dt) {
    const n = nodes.length;
    for (let i = 0; i < n; i++) {
      const a = nodes[i];
      for (let j = i + 1; j < n; j++) {
        const b = nodes[j];
        let dx = a.x - b.x, dy = a.y - b.y, dz = a.z - b.z, d2 = dx * dx + dy * dy + dz * dz || 1;
        if (d2 < 30000) { const f = 700 / d2, d = Math.sqrt(d2), fx = dx / d * f, fy = dy / d * f, fz = dz / d * f; a.vx += fx; a.vy += fy; a.vz += fz; b.vx -= fx; b.vy -= fy; b.vz -= fz; }
      }
    }
    links.forEach(l => {
      const a = l.a, b = l.b, ideal = (a.hub || b.hub) ? 54 : 34;
      let dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z, d = Math.hypot(dx, dy, dz) || 1, f = (d - ideal) * 0.016;
      a.vx += dx / d * f; a.vy += dy / d * f; a.vz += dz / d * f; b.vx -= dx / d * f; b.vy -= dy / d * f; b.vz -= dz / d * f;
    });
    nodes.forEach(nd => {
      const a = nd.id === "orion" ? anchors.core : anchors[nd.group] || anchors.core;
      const pull = nd.id === "orion" ? 0.12 : (nd.hub ? 0.05 : 0.02);
      nd.vx += (a[0] - nd.x) * pull; nd.vy += (a[1] - nd.y) * pull; nd.vz += (a[2] - nd.z) * pull;
      nd.vx += (Math.random() - 0.5) * 0.2; nd.vy += (Math.random() - 0.5) * 0.2; nd.vz += (Math.random() - 0.5) * 0.2;
      nd.vx *= 0.82; nd.vy *= 0.82; nd.vz *= 0.82;
      nd.x += nd.vx * dt * 60; nd.y += nd.vy * dt * 60; nd.z += nd.vz * dt * 60;
      if (!inside([nd.x, nd.y, nd.z])) { nd.x *= 0.95; nd.y *= 0.95; nd.z *= 0.95; nd.vx *= 0.6; nd.vy *= 0.6; nd.vz *= 0.6; }
    });
    if (byId.orion) { byId.orion.x *= 0.85; byId.orion.y *= 0.85; byId.orion.z *= 0.85; }
    if (links.length && Math.random() < 0.16) { const l = links[(Math.random() * links.length) | 0]; pulses.push({ a: l.a, b: l.b, p: 0, sp: 0.9 + Math.random() }); }
    pulses.forEach(p => p.p += p.sp * dt); pulses = pulses.filter(p => p.p < 1);
  }

  /* ---------- 3D → 2D ---------- */
  const CAM = () => S * 3.1;
  function project(x, y, z) {
    const cy = Math.cos(yaw), sy = Math.sin(yaw);
    let x1 = x * cy + z * sy, z1 = -x * sy + z * cy, y1 = y;
    const cp = Math.cos(pitch), sp = Math.sin(pitch);
    let y2 = y1 * cp - z1 * sp, z2 = y1 * sp + z1 * cp;
    const d = CAM(), sc = d / (d - z2) * zoom;
    return { x: W / 2 + x1 * sc, y: H / 2 + y2 * sc, sc, z: z2 };
  }

  function draw(now) {
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0); ctx.clearRect(0, 0, W, H);
    const bg = ctx.createRadialGradient(W / 2, H / 2, 20, W / 2, H / 2, Math.max(W, H) * 0.75);
    bg.addColorStop(0, "#0a1a28"); bg.addColorStop(0.55, "#071320"); bg.addColorStop(1, "#04070d");
    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
    const breathe = 0.5 + 0.5 * Math.sin(now / 1500);
    const fog = z => Math.max(0.12, Math.min(1, (z + S * 1.3) / (S * 2.4)));   // nearer = brighter

    // brain shell (faint wireframe)
    ctx.lineWidth = 1;
    shell.forEach(line => {
      ctx.beginPath();
      for (let i = 0; i < line.length; i++) { const p = project(line[i][0], line[i][1], line[i][2]); i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y); }
      ctx.strokeStyle = rgb([90, 185, 225], 0.07); ctx.stroke();
    });
    ctx.beginPath();
    for (let i = 0; i < fissure.length; i++) { const p = project(fissure[i][0], fissure[i][1], fissure[i][2]); i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y); }
    ctx.strokeStyle = rgb([120, 205, 235], 0.2); ctx.lineWidth = 1.6; ctx.stroke();

    // project nodes
    nodes.forEach(nd => { const p = project(nd.x, nd.y, nd.z); nd.sx = p.x; nd.sy = p.y; nd.sr = nd.r * p.sc; nd.depth = p.z; nd.fog = fog(p.z); });
    const focus = hover || pinned, near = focus ? (() => { const s = new Set(adj[focus.id] || []); s.add(focus.id); return s; })() : null;

    // edges
    links.forEach(l => {
      const lit = near && near.has(l.a.id) && near.has(l.b.id);
      const base = near ? (lit ? 0.55 : 0.03) : 0.11 + 0.05 * breathe;
      const col = GROUP[l.b.hub ? l.b.group : l.a.group] || GROUP.core;
      ctx.strokeStyle = rgb(col.c, base * Math.min(l.a.fog, l.b.fog)); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(l.a.sx, l.a.sy); ctx.lineTo(l.b.sx, l.b.sy); ctx.stroke();
    });
    // synapse pulses
    pulses.forEach(p => {
      if (near && focus && !(near.has(p.a.id) && near.has(p.b.id))) return;
      const x = p.a.x + (p.b.x - p.a.x) * p.p, y = p.a.y + (p.b.y - p.a.y) * p.p, z = p.a.z + (p.b.z - p.a.z) * p.p, pr = project(x, y, z);
      const col = (GROUP[p.b.hub ? p.b.group : p.a.group] || GROUP.core).c;
      ctx.beginPath(); ctx.fillStyle = rgb(col, (1 - p.p) * 0.9); ctx.shadowBlur = 8; ctx.shadowColor = rgb(col, 0.9);
      ctx.arc(pr.x, pr.y, 2 * pr.sc, 0, 6.2832); ctx.fill();
    });
    ctx.shadowBlur = 0;

    // nodes — far to near (painter's)
    const order = nodes.slice().sort((a, b) => a.depth - b.depth);
    order.forEach(nd => {
      const col = (GROUP[nd.group] || GROUP.core).c;
      const dim = (near && !near.has(nd.id) ? 0.2 : 1) * nd.fog;
      const tw = nd.hub ? 1 : 1 + 0.12 * Math.sin(now / 430 + nd.ph);
      const r = Math.max(1.2, nd.sr * tw);
      ctx.beginPath(); ctx.shadowBlur = (nd.hub ? 20 : 10) * (0.7 + 0.3 * breathe) * nd.fog;
      ctx.shadowColor = rgb(col, 0.9 * dim); ctx.fillStyle = rgb(col, (nd.id === "orion" ? 1 : 0.9) * dim);
      ctx.arc(nd.sx, nd.sy, r, 0, 6.2832); ctx.fill();
      if (nd.hub) { ctx.shadowBlur = 0; ctx.lineWidth = 1.3; ctx.strokeStyle = rgb([255, 255, 255], 0.5 * dim); ctx.beginPath(); ctx.arc(nd.sx, nd.sy, r + 3, 0, 6.2832); ctx.stroke(); }
    });
    ctx.shadowBlur = 0;

    // labels: hubs + core always; leaves when zoomed or focused
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    const showLeaves = zoom >= 1.7;
    order.forEach(nd => {
      const isFocus = focus && nd.id === focus.id;
      if (!(nd.hub || isFocus || (showLeaves && (!near || near.has(nd.id))))) return;
      const col = (GROUP[nd.group] || GROUP.core).c, fs = (nd.id === "orion" ? 15 : nd.hub ? 12 : 10.5);
      ctx.font = `${nd.hub ? 600 : 500} ${fs}px ui-sans-serif,system-ui,Arial`;
      const txt = nd.label.length > 24 ? nd.label.slice(0, 23) + "…" : nd.label, oy = nd.sy - nd.sr - 8;
      ctx.globalAlpha = Math.max(0.35, nd.fog);
      ctx.fillStyle = "rgba(0,0,0,0.6)"; ctx.fillText(txt, nd.sx + 0.5, oy + 0.5);
      ctx.fillStyle = rgb(nd.hub ? [255, 255, 255] : col, 0.97); ctx.fillText(txt, nd.sx, oy);
      ctx.globalAlpha = 1;
    });
  }

  function frame(now) {
    if (!visible()) { running = false; raf = null; return; }
    const dt = Math.min(0.05, (now - tPrev) / 1000 || 0.016); tPrev = now;
    if (autorot && !cfg.low) yaw += dt * 0.12;
    physics(dt); draw(now);
    if (cfg.low) setTimeout(() => { if (running) raf = requestAnimationFrame(frame); }, 90); else raf = requestAnimationFrame(frame);
  }
  function visible() { const p = document.getElementById("page-brain"); return p && p.classList.contains("on") && W > 0; }

  function hit(sx, sy) {
    let best = null, bz = -1e9;
    for (const nd of nodes) { const dx = sx - nd.sx, dy = sy - nd.sy, rr = nd.sr + 7; if (dx * dx + dy * dy < rr * rr && nd.depth > bz) { bz = nd.depth; best = nd; } }
    return best;
  }
  function tip() { return document.getElementById("brainTip"); }
  function showTip(nd) {
    const el = tip(); if (!el) return;
    if (!nd) { el.style.opacity = 0; return; }
    const g = (GROUP[nd.group] || {}).name || nd.group;
    el.innerHTML = `<b>${esc(nd.label)}</b><span>${esc(g)}${nd.meta ? " · " + esc(nd.meta) : ""}</span>`;
    el.style.left = Math.min(W - 190, Math.max(8, nd.sx + 14)) + "px"; el.style.top = Math.max(8, nd.sy - 12) + "px"; el.style.opacity = 1;
  }
  function esc(s) { return (s + "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

  function resize() { if (!C) return; const r = C.getBoundingClientRect(); DPR = Math.min(1.75, window.devicePixelRatio || 1); W = r.width; H = r.height; C.width = W * DPR; C.height = H * DPR; buildShell(); anchorsBuild(); }
  function start() { if (running || !visible()) return; running = true; tPrev = performance.now(); raf = requestAnimationFrame(frame); }
  function stop() { running = false; if (raf) cancelAnimationFrame(raf); raf = null; }

  async function load() {
    C = document.getElementById("brainCanvas"); if (!C) return; ctx = C.getContext("2d"); resize();
    let g; try { g = await apiGet(); } catch (e) { g = { nodes: [], links: [] }; }
    build(g);
    const hud = document.getElementById("brainHud");
    if (hud) { const cnt = g.counts || {}; hud.innerHTML = `<span class="bh core">${g.total || nodes.length} nodes</span>` + Object.keys(ANCH).map(k => cnt[k] ? `<span class="bh" style="--c:${rgb(GROUP[k].c, 1)}">${GROUP[k].name} ${cnt[k]}</span>` : "").join(""); }
    start();
  }
  function resetView() { yaw = 0.5; pitch = -0.35; zoom = 1; autorot = true; pinned = null; }

  function bind() {
    C = document.getElementById("brainCanvas"); if (!C || C.__bound) return; C.__bound = 1;
    window.addEventListener("resize", resize);
    C.addEventListener("wheel", e => { e.preventDefault(); zoom = Math.max(0.5, Math.min(5, zoom * (e.deltaY < 0 ? 1.12 : 0.89))); }, { passive: false });
    let down = null, moved = 0;
    C.addEventListener("mousemove", e => {
      const r = C.getBoundingClientRect(), sx = e.clientX - r.left, sy = e.clientY - r.top;
      if (down) { const dx = sx - down.x, dy = sy - down.y; moved += Math.abs(dx) + Math.abs(dy); yaw += dx * 0.006; pitch = Math.max(-1.3, Math.min(1.3, pitch + dy * 0.006)); down.x = sx; down.y = sy; autorot = false; return; }
      hover = hit(sx, sy); showTip(hover); C.style.cursor = hover ? "pointer" : "grab";
    });
    C.addEventListener("mouseleave", () => { hover = null; showTip(null); });
    C.addEventListener("mousedown", e => { const r = C.getBoundingClientRect(); down = { x: e.clientX - r.left, y: e.clientY - r.top }; moved = 0; C.style.cursor = "grabbing"; });
    window.addEventListener("mouseup", e => {
      if (down && moved < 5) { const r = C.getBoundingClientRect(), nd = hit(e.clientX - r.left, e.clientY - r.top); if (nd) pinned = (pinned === nd ? null : nd); else { pinned = null; autorot = true; } }
      down = null; if (C) C.style.cursor = "grab";
    });
    C.addEventListener("dblclick", resetView);
    const zi = document.getElementById("brainZoomIn"), zo = document.getElementById("brainZoomOut"), zr = document.getElementById("brainZoomReset");
    if (zi) zi.onclick = () => zoom = Math.min(5, zoom * 1.25);
    if (zo) zo.onclick = () => zoom = Math.max(0.5, zoom * 0.8);
    if (zr) zr.onclick = resetView;
  }

  window.OrionBrain = { load: () => { bind(); return load(); }, start, stop, refresh: load };
})();
