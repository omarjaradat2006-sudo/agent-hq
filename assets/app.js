/* Agent HQ — game-style floor. Static site: reads data/<team>/state.json + metrics.json, refreshes every 60s. */
(function () {
  const CFG = window.HQ_CONFIG;
  const ROOT = document.documentElement.dataset.root || "./";
  const START = document.documentElement.dataset.team || (location.hash || "").slice(1) || null;
  const NS = "http://www.w3.org/2000/svg";
  const $ = s => document.querySelector(s);
  const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const sv = (t, a = {}, p) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  const safeUrl = u => { try { const p = new URL(u); return /^https?:$/.test(p.protocol) ? p.href : null; } catch { return null; } };
  const SC = { working: "#6fd3ff", ok: "#5fe0a0", idle: "#a37bff", waiting: "#ffc864", error: "#ff7a8e", off: "#4b4566", recharging: "#3fb6c9" };
  const ST = { working: "Working", ok: "Done", idle: "Idle", waiting: "Waiting", error: "Error", off: "Not hired", recharging: "Recharging" };
  const fmt = n => typeof n === "number" ? (Math.abs(n) >= 1e6 ? (n / 1e6).toFixed(1) + "M" : Math.abs(n) >= 1e4 ? (n / 1e3).toFixed(1) + "K" : n.toLocaleString()) : (n ?? "—");
  function ago(iso) { if (!iso) return "never"; const t = Date.parse(iso); if (isNaN(t)) return "—"; const s = Math.round((Date.now() - t) / 1000);
    if (s < 0) return until(iso); if (s < 60) return "just now"; if (s < 3600) return Math.floor(s / 60) + "m ago"; if (s < 86400) return Math.floor(s / 3600) + "h ago"; return Math.floor(s / 86400) + "d ago"; }
  function until(iso) { if (!iso) return ""; const s = Math.round((Date.parse(iso) - Date.now()) / 1000); if (isNaN(s)) return ""; if (s <= 0) return "any minute";
    if (s < 3600) return "in " + Math.ceil(s / 60) + "m"; if (s < 86400) return "in " + Math.floor(s / 3600) + "h " + Math.floor((s % 3600) / 60) + "m"; return "in " + Math.floor(s / 86400) + "d"; }
  const clock = iso => { const d = new Date(iso); return isNaN(d) ? "" : d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }); };
  let USAGE = null;
  // A failed read (network blip, GitHub mid-update) retries once, then keeps the last good copy instead of showing the team as "not hired".
  const LAST = {};
  async function getJSON(p) {
    for (let i = 0; i < 2; i++) {
      try { const r = await fetch(ROOT + p + "?t=" + Date.now(), { cache: "no-store" }); if (r.status === 404) return LAST[p] || null;
        if (r.ok) { const j = await r.json(); LAST[p] = j; return j; } } catch {}
      await new Promise(ok => setTimeout(ok, 1500));
    }
    return LAST[p] || null;
  }
  function toast(t) { let x = $(".toast"); if (!x) { x = el("div", "toast"); document.body.append(x); } x.textContent = t; x.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => x.hidden = true, 2200); }

  /* ---------------- model ---------------- */
  let M = null, raw = "";
  async function load() {
    const res = await Promise.all(CFG.teams.map(async t => [t.id, await getJSON(`data/${t.id}/state.json`), t.virtual ? null : await getJSON(`data/${t.id}/metrics.json`)]));
    const hasT = CFG.teams.some(t => t.id === "trading");
    const bt = hasT ? await getJSON("data/trading/backtest.json") : null;
    const wk = hasT ? await getJSON("data/trading/report_7d.json") : null;
    USAGE = await getJSON("data/hq/usage.json");
    const hasY = CFG.teams.some(t => t.id === "youtube");
    const camp = hasY ? await getJSON("data/youtube/wanted_campaigns.json") : null;
    const dec = hasY ? await getJSON("data/youtube/wanted_decisions.json") : null;
    const inspo = hasY ? await getJSON("data/youtube/inspo.json") : null;
    const hasR = CFG.teams.some(t => t.id === "research-dept");
    const rdin = hasR ? await getJSON("data/research-dept/inbox.json") : null;
    const lab = hasR ? await getJSON("data/trading/lab/lab.json") : null;
    const adst = hasR ? await getJSON("data/research-dept/ad-study/status.json") : null;
    const sig = JSON.stringify([res, bt && bt.ranAt, wk && wk.updatedAt, USAGE && USAGE.at, camp && camp.updatedAt, dec, inspo, rdin, lab && lab.updatedAt, adst]); if (sig === raw) return false; raw = sig;
    const teams = {};
    res.forEach(([id, st, mt]) => {
      const cfg = CFG.teams.find(t => t.id === id); const s = st || {}; const hired = !!s.hired;
      const byId = {}; (s.agents || []).forEach(a => byId[a.id] = a);
      const agents = cfg.agents.map(a => {
        let live = byId[a.id] || {};
        if (a.id === "collector") live = mt ? { status: mt.status === "needs_setup" ? "waiting" : mt.status === "error" ? "error" : "ok", doing: mt.message, lastRun: mt.updatedAt, nextRun: nextHour() } : { status: "off" };
        const status = cfg.paused ? "recharging" : (!hired && a.id !== "collector") ? "off" : (live.status || "idle");
        return { ...a, status, doing: cfg.paused ? "Offline, recharging until the rebuild is done" : (live.doing || ""), lastRun: live.lastRun, nextRun: live.nextRun };
      });
      const log = [...(s.log || []), ...((mt && mt.log) || []).map(l => ({ ...l, agent: l.agent || "Data Collector" }))].sort((a, b) => (b.t || "").localeCompare(a.t || ""));
      teams[id] = { cfg, hired, state: s, metrics: mt, agents, log };
    });
    if (teams.trading) { teams.trading.backtest = bt; teams.trading.week = wk; }
    if (teams["research-dept"]) { teams["research-dept"].inbox = rdin || { desks: {} }; teams["research-dept"].lab = lab; teams["research-dept"].adStudy = adst; }
    if (teams.youtube) { teams.youtube.camp = camp; teams.youtube.dec = dec || {}; teams.youtube.inspo = inspo || { items: [] }; }
    M = { teams };
    return true;
  }
  function nextHour() { const d = new Date(); d.setUTCMinutes(7, 0, 0); if (d < new Date()) d.setUTCHours(d.getUTCHours() + 1); return d.toISOString(); }

  /* ---------------- world ---------------- */
  const TW = 104, TH = 52, S = 4, G = 1.4, WALL = 120;
  const P = (x, y, z = 0) => [(x - y) * TW / 2, (x + y) * TH / 2 - z];
  const pts = a => a.map(p => p[0].toFixed(1) + "," + p[1].toFixed(1)).join(" ");
  const roomOrigin = t => [t.cfg.grid[0] * (S + G), t.cfg.grid[1] * (S + G)];
  const SLOTSET = { 3: [[0.4, 0.4], [2.75, 0.35], [0.35, 2.75]], 4: [[0.2, 0.2], [2.8, 0.3], [0.3, 2.8], [2.3, 2.3]], 5: [[0.2, 0.2], [2.8, 0.3], [0.3, 2.8], [2.8, 2.0], [1.9, 2.8]], 6: [[0.15, 0.15], [1.55, 0.15], [2.9, 0.4], [0.2, 2.85], [1.6, 2.9], [2.9, 1.9]], 8: [[0.1, 0.1], [1.45, 0.1], [2.85, 0.15], [0.1, 1.45], [2.9, 1.45], [0.15, 2.85], [1.5, 2.9], [2.9, 2.85]] };
  const COLS = Math.max(...CFG.teams.map(t => t.grid[0])) + 1, ROWS = Math.max(...CFG.teams.map(t => t.grid[1])) + 1;
  const W0 = { x0: -1.2, y0: -1.2, x1: COLS * S + (COLS - 1) * G + 1.2, y1: ROWS * S + (ROWS - 1) * G + 1.2 };
  let svg, worldBox, roomBoxes = {};

  function buildWorld() {
    svg = $("#world"); svg.replaceChildren();
    const defs = sv("defs", {}, svg);
    const bl = sv("filter", { id: "glow", x: "-50%", y: "-50%", width: "200%", height: "200%" }, defs); sv("feGaussianBlur", { stdDeviation: "5" }, bl);
    const fg = sv("radialGradient", { id: "fl", cx: "50%", cy: "50%", r: "60%" }, defs);
    sv("stop", { offset: "0", "stop-color": "#2a1d5c", "stop-opacity": ".9" }, fg); sv("stop", { offset: "1", "stop-color": "#0c0a16", "stop-opacity": "1" }, fg);
    const L = sv("g", {}, svg), F = sv("g", {}, svg), O = sv("g", {}, svg), T = sv("g", {}, svg);
    const { x0, y0, x1, y1 } = W0;
    // walls with research screens
    sv("polygon", { points: pts([P(x0, y0), P(x0, y1), P(x0, y1, WALL), P(x0, y0, WALL)]), fill: "#110e1f", stroke: "#2a2442" }, L);
    sv("polygon", { points: pts([P(x0, y0), P(x1, y0), P(x1, y0, WALL), P(x0, y0, WALL)]), fill: "#151227", stroke: "#2a2442" }, L);
    sv("polyline", { points: pts([P(x0, y1, WALL), P(x0, y0, WALL), P(x1, y0, WALL)]), fill: "none", stroke: "#a37bff", "stroke-width": 2, "stroke-opacity": .7 }, L);
    const shots = []; Object.values(M.teams).forEach(t => (t.state.research || []).slice(0, 2).forEach(r => (r.items || []).forEach(it => shots.push({ it, t }))));
    (((M.teams.tiktok || {}).metrics || {}).trending || []).slice(0, 4).forEach(it => shots.push({ it, t: M.teams.tiktok, trend: true }));
    (((M.teams.youtube || {}).metrics || {}).trending || []).slice(0, 4).forEach(it => shots.push({ it, t: M.teams.youtube, trend: true }));
    const nL = 7, nR = 11, spanL = (y1 - y0) / nL, spanR = (x1 - x0) / nR;
    for (let i = 0; i < nL + nR; i++) {
      const left = i < nL, k = left ? i : i - nL, span = left ? spanL : spanR, a0 = (left ? y0 : x0) + k * span + span * .14, a1 = a0 + span * .72;
      const z0 = 26, z1 = 96, s = shots[i];
      const poly = left ? [P(x0, a0, z0), P(x0, a1, z0), P(x0, a1, z1), P(x0, a0, z1)] : [P(a0, y0, z0), P(a1, y0, z0), P(a1, y0, z1), P(a0, y0, z1)];
      const col = s ? s.t.cfg.color : "#2a2442";
      const g = sv("g", s ? { class: "room", tabindex: 0 } : {}, L);
      sv("polygon", { points: pts(poly), fill: s ? col : "#1b1730", "fill-opacity": s ? .16 : 1, stroke: col, "stroke-opacity": s ? .9 : 1 }, g);
      if (s) {
        for (let l = 0; l < 4; l++) { const zz = z1 - 14 - l * 13, w = [.85, .7, .78, .5][l]; const ln = left ? [P(x0, a0 + .1, zz), P(x0, a0 + .1 + (a1 - a0 - .2) * w, zz)] : [P(a0 + .1, y0, zz), P(a0 + .1 + (a1 - a0 - .2) * w, y0, zz)];
          sv("polyline", { points: pts(ln), stroke: col, "stroke-opacity": .6, "stroke-width": 2.2, "stroke-linecap": "round" }, g); }
        sv("title", {}, g).textContent = (s.trend ? "Trending: " : "Research: ") + (s.it.title || "") + (s.it.metric ? " — " + s.it.metric : s.it.age ? " — " + s.it.age : "");
        g.addEventListener("click", e => { e.stopPropagation(); focusTeam(s.t.cfg.id, s.trend ? "trending" : "research"); });
      }
    }
    // floor
    const floor = sv("polygon", { points: pts([P(x0, y0), P(x1, y0), P(x1, y1), P(x0, y1)]), fill: "url(#fl)", stroke: "#a37bff", "stroke-width": 2 }, L);
    sv("polygon", { points: pts([P(x0, y0), P(x1, y0), P(x1, y1), P(x0, y1)]), fill: "none", stroke: "#a37bff", "stroke-width": 10, "stroke-opacity": .25, filter: "url(#glow)" }, L);
    for (let x = Math.ceil(x0); x <= x1; x++) sv("line", { x1: P(x, y0)[0], y1: P(x, y0)[1], x2: P(x, y1)[0], y2: P(x, y1)[1], stroke: "#231d3b" }, L);
    for (let y = Math.ceil(y0); y <= y1; y++) sv("line", { x1: P(x0, y)[0], y1: P(x0, y)[1], x2: P(x1, y)[0], y2: P(x1, y)[1], stroke: "#231d3b" }, L);
    floor.addEventListener("click", () => { if (!dragMoved) zoomOut(); });

    // rooms
    const hq = M.teams.hq; const [hx, hy] = roomOrigin(hq);
    const objs = [];
    const order = Object.values(M.teams).sort((a, b) => (a.cfg.grid[0] + a.cfg.grid[1]) - (b.cfg.grid[0] + b.cfg.grid[1]));
    order.forEach(t => {
      const [ox, oy] = roomOrigin(t), c = t.cfg.color, on = t.hired || t.cfg.virtual;
      const g = sv("g", { class: "room", tabindex: 0, role: "button", "aria-label": t.cfg.name }, F);
      const slab = 7;
      sv("polygon", { points: pts([P(ox, oy + S, slab), P(ox + S, oy + S, slab), P(ox + S, oy + S), P(ox, oy + S)]), fill: "#1a1530" }, g);
      sv("polygon", { points: pts([P(ox + S, oy, slab), P(ox + S, oy + S, slab), P(ox + S, oy + S), P(ox + S, oy)]), fill: "#211a3c" }, g);
      sv("polygon", { class: "floor", points: pts([P(ox, oy, slab), P(ox + S, oy, slab), P(ox + S, oy + S, slab), P(ox, oy + S, slab)]), fill: c, "fill-opacity": on ? .12 : .04, stroke: c, "stroke-width": 2, "stroke-opacity": on ? .95 : .35 }, g);
      if (on) sv("polygon", { points: pts([P(ox, oy, slab), P(ox + S, oy, slab), P(ox + S, oy + S, slab), P(ox, oy + S, slab)]), fill: "none", stroke: c, "stroke-width": 8, "stroke-opacity": .22, filter: "url(#glow)" }, g);
      for (let i = 1; i < S; i++) { sv("line", { x1: P(ox + i, oy, slab)[0], y1: P(ox + i, oy, slab)[1], x2: P(ox + i, oy + S, slab)[0], y2: P(ox + i, oy + S, slab)[1], stroke: c, "stroke-opacity": .08 }, g);
        sv("line", { x1: P(ox, oy + i, slab)[0], y1: P(ox, oy + i, slab)[1], x2: P(ox + S, oy + i, slab)[0], y2: P(ox + S, oy + i, slab)[1], stroke: c, "stroke-opacity": .08 }, g); }
      g.addEventListener("click", e => { e.stopPropagation(); if (!dragMoved) focusTeam(t.cfg.id); });
      g.addEventListener("keydown", e => { if (e.key === "Enter") focusTeam(t.cfg.id); });
      // data path to HQ
      if (!t.cfg.virtual) {
        const [cx, cy] = [ox + S / 2, oy + S / 2], [tx, ty] = [hx + S / 2, hy + S / 2];
        const d = "M" + [P(cx, cy, slab), P(tx, cy, slab), P(tx, ty, slab)].map(p => p.join(",")).join(" L");
        sv("path", { d, fill: "none", stroke: c, "stroke-opacity": on ? .28 : .08, "stroke-width": 2, "stroke-dasharray": "6 6" }, O);
        if (t.agents.some(a => a.status === "working") || (on && t.agents.some(a => a.id === "collector" && a.status === "ok"))) {
          for (let k = 0; k < 2; k++) { const p = sv("circle", { r: 3.5, fill: c }, O); const am = sv("animateMotion", { dur: (3 + k) + "s", repeatCount: "indefinite", begin: k * 1.4 + "s", path: d }, p); }
        }
      }
      // desks + bots
      t.agents.forEach((a, i) => {
        const big = t.cfg.virtual;
        const set = SLOTSET[t.agents.length] || SLOTSET[5]; const [sx, sy] = big ? [1.4, 1.1] : set[i % set.length];
        objs.push({ depth: ox + sx + oy + sy + .3, draw: () => drawDesk(O, ox + sx, oy + sy, slab, c, a, big) });
        objs.push({ depth: ox + sx + oy + sy + 1.3, draw: () => drawBot(O, t, a, P(ox + sx + .45, oy + sy + .95, slab), big) });
      });
      if (t.cfg.virtual) objs.push({ depth: ox + oy + 5, draw: () => drawHolo(O, P(ox + 2.6, oy + 2.8, slab), c) });
      // label (top layer)
      const [lx, ly] = P(ox + S, oy + S, 0); const lab = sv("g", { class: "room-label", transform: `translate(${lx - 6},${ly + 14})` }, T);
      const name = t.cfg.name.toUpperCase(); const w = name.length * 8.4 + 30;
      sv("rect", { x: -w / 2, y: -13, width: w, height: 26, rx: 13, fill: "#0e0c17", stroke: c, "stroke-opacity": on ? .9 : .4 }, lab);
      sv("circle", { cx: -w / 2 + 13, cy: 0, r: 4, fill: on ? (t.agents.some(a => a.status === "working") ? SC.working : t.agents.some(a => a.status === "error") ? SC.error : c) : SC.off }, lab);
      const tx2 = sv("text", { x: -w / 2 + 23, y: 4.5, fill: on ? "#f1eefb" : "#6b6489", "font-size": 12.5, "font-weight": 600, "font-family": "IBM Plex Mono, monospace", "letter-spacing": ".06em" }, lab); tx2.textContent = name;
      // bbox for camera
      const corners = [P(ox, oy, slab + 90), P(ox + S, oy), P(ox + S, oy + S), P(ox, oy + S), P(ox + S, oy + S, -40)];
      roomBoxes[t.cfg.id] = bbox(corners);
    });
    objs.sort((a, b) => a.depth - b.depth).forEach(o => o.draw());
    // sparks
    for (let i = 0; i < 18; i++) { const x = x0 + Math.random() * (x1 - x0), y = y0 + Math.random() * (y1 - y0); const [px, py] = P(x, y, 10);
      sv("circle", { class: "spark", cx: px, cy: py, r: 1.6, fill: i % 2 ? "#6fd3ff" : "#a37bff", style: `animation-delay:${(Math.random() * 6).toFixed(2)}s` }, O); }
    worldBox = bbox([P(x0, y0, WALL + 10), P(x1, y0), P(x1, y1), P(x0, y1), P(x0, y1, WALL)]);
    worldBox.y1 += 30;
  }
  function bbox(ps) { const xs = ps.map(p => p[0]), ys = ps.map(p => p[1]); return { x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) }; }

  let clipN = 0;
  function drawDesk(O, x, y, z, c, a, big) {
    const w = big ? 1.2 : .9, d = .45, h = 15;
    const top = [P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)];
    sv("polygon", { points: pts([P(x, y + d, z + h), P(x + w, y + d, z + h), P(x + w, y + d, z), P(x, y + d, z)]), fill: "#1d1735" }, O);
    sv("polygon", { points: pts([P(x + w, y, z + h), P(x + w, y + d, z + h), P(x + w, y + d, z), P(x + w, y, z)]), fill: "#251e44" }, O);
    sv("polygon", { points: pts(top), fill: "#322a5c", stroke: c, "stroke-opacity": .35 }, O);
    const n = big ? 3 : 1;
    for (let i = 0; i < n; i++) {
      const [mx, my] = P(x + w * (i + .5) / n, y + .12, z + h); const mw = big ? 26 : 30, mh = 20, id = "clip" + (++clipN);
      const cp = sv("clipPath", { id }, O); sv("rect", { x: mx - mw / 2, y: my - mh - 4, width: mw, height: mh, rx: 3 }, cp);
      sv("rect", { x: mx - mw / 2 - 1.5, y: my - mh - 5.5, width: mw + 3, height: mh + 3, rx: 4, fill: "#0b0918", stroke: c, "stroke-opacity": .7 }, O);
      sv("rect", { x: mx - 1.5, y: my - 4, width: 3, height: 5, fill: "#3a3160" }, O);
      const g = sv("g", { "clip-path": `url(#${id})` }, O);
      sv("rect", { x: mx - mw / 2, y: my - mh - 4, width: mw, height: mh, fill: c, "fill-opacity": a.status === "off" ? .05 : .18 }, g);
      if (a.status !== "off") { const lines = sv("g", { class: a.status === "working" ? "screen-line" : "" }, g);
        for (let l = 0; l < 6; l++) sv("rect", { x: mx - mw / 2 + 4, y: my - mh + l * 6, width: (mw - 8) * [.9, .6, .75, .5, .85, .4][l], height: 2, rx: 1, fill: c, "fill-opacity": .8 }, lines); }
    }
  }
  function drawBot(O, t, a, [x, y], big) {
    const c = t.cfg.color, st = a.status, k = big ? 1.35 : 1;
    const g = sv("g", { class: `bot ${st}`, transform: `translate(${x.toFixed(1)},${y.toFixed(1)}) scale(${k})`, tabindex: 0, role: "button", "aria-label": `${a.name}: ${ST[st] || st}` }, O);
    sv("ellipse", { cx: 0, cy: 0, rx: 14, ry: 5.5, fill: "#000", opacity: .45 }, g);
    if (st === "working") sv("ellipse", { class: "ring", cx: 0, cy: 0, rx: 15, ry: 6, fill: "none", stroke: SC.working, "stroke-width": 2 }, g);
    const wan = sv("g", { class: st === "idle" || st === "ok" ? "wander" : "", style: `animation-delay:-${(Math.random() * 14).toFixed(1)}s` }, g);
    const b = sv("g", { class: "bot-anim", style: `animation-delay:-${(Math.random() * 3).toFixed(2)}s` }, wan);
    sv("rect", { x: -8, y: -9, width: 5, height: 9, rx: 2, fill: "#2a2350" }, b); sv("rect", { x: 3, y: -9, width: 5, height: 9, rx: 2, fill: "#2a2350" }, b);
    sv("rect", { class: "arm-l", x: -17.5, y: -31, width: 5, height: 15, rx: 2.5, fill: c, "fill-opacity": .85 }, b);
    sv("rect", { class: "arm-r", x: 12.5, y: -31, width: 5, height: 15, rx: 2.5, fill: c, "fill-opacity": .85 }, b);
    sv("rect", { class: "bot-body", x: -12.5, y: -35, width: 25, height: 27, rx: 9, fill: "#2a2350", stroke: c, "stroke-width": 1.6 }, b);
    sv("circle", { cx: 0, cy: -21, r: 3.2, fill: SC[st] || c }, b);
    const h = sv("g", { class: "bot-head" }, b);
    sv("line", { x1: 0, y1: -54, x2: 0, y2: -62, stroke: c, "stroke-width": 1.6 }, h);
    sv("circle", { class: "antenna-ball", cx: 0, cy: -64, r: 3, fill: SC[st] || c }, h);
    sv("rect", { x: -12, y: -55, width: 24, height: 18, rx: 7, fill: "#372d6b", stroke: c, "stroke-width": 1.6 }, h);
    sv("rect", { x: -8.5, y: -51, width: 17, height: 9, rx: 4.5, fill: "#0b0918" }, h);
    sv("circle", { class: "eye", cx: -4, cy: -46.5, r: 2, fill: st === "off" ? "#4b4566" : c }, h);
    sv("circle", { class: "eye", cx: 4, cy: -46.5, r: 2, fill: st === "off" ? "#4b4566" : c }, h);
    sv("title", {}, g).textContent = `${a.name} — ${a.doing || ST[st] || ""}`;
    g.addEventListener("click", e => { e.stopPropagation(); if (!dragMoved) focusTeam(t.cfg.id, tabForKind(t, a.kind), a.id); });
    g.addEventListener("keydown", e => { if (e.key === "Enter") focusTeam(t.cfg.id, tabForKind(t, a.kind), a.id); });
  }
  function drawHolo(O, [x, y], c) {
    const g = sv("g", { transform: `translate(${x},${y})` }, O);
    sv("ellipse", { cx: 0, cy: 0, rx: 30, ry: 12, fill: c, "fill-opacity": .25, stroke: c }, g);
    sv("ellipse", { class: "ring", cx: 0, cy: 0, rx: 30, ry: 12, fill: "none", stroke: c, "stroke-width": 2 }, g);
    sv("polygon", { points: "-16,0 16,0 6,-60 -6,-60", fill: c, "fill-opacity": .12 }, g);
    sv("circle", { cx: 0, cy: -70, r: 22, fill: c, opacity: .35, filter: "url(#glow)" }, g);
    sv("circle", { class: "antenna-ball", cx: 0, cy: -70, r: 12, fill: c }, g);
    sv("circle", { cx: 0, cy: -70, r: 19, fill: "none", stroke: c, "stroke-width": 1.5, "stroke-dasharray": "4 5" }, g);
  }

  /* ---------------- camera ---------------- */
  let vb = null, anim = null, focused = null, dragMoved = false;
  function panelInsets() {
    const open = $("#panel").classList.contains("open"); const mobile = innerWidth <= 760;
    return { top: mobile ? 120 : 86, bottom: 100 + (open && mobile ? innerHeight * .6 - 90 : 0), right: open && !mobile ? Math.min(470, innerWidth) : 0, left: 0 };
  }
  function fitBox(b, pad = .9) {
    const W = svg.clientWidth, H = svg.clientHeight, ins = panelInsets();
    const aw = Math.max(80, W - ins.left - ins.right), ah = Math.max(80, H - ins.top - ins.bottom);
    const bw = b.x1 - b.x0, bh = b.y1 - b.y0, s = Math.min(aw / bw, ah / bh) * pad;
    const cx = (b.x0 + b.x1) / 2, cy = (b.y0 + b.y1) / 2;
    const ax = ins.left + aw / 2, ay = ins.top + ah / 2;
    return { x: cx - ax / s, y: cy - ay / s, w: W / s, h: H / s };
  }
  function setVB(v) { vb = v; svg.setAttribute("viewBox", `${v.x} ${v.y} ${v.w} ${v.h}`); }
  function animateTo(t, ms = 750) {
    if (!vb || matchMedia("(prefers-reduced-motion: reduce)").matches) return setVB(t);
    cancelAnimationFrame(anim); const f = { ...vb }, t0 = performance.now();
    const step = now => { const p = Math.min(1, (now - t0) / ms), e = 1 - Math.pow(1 - p, 3);
      setVB({ x: f.x + (t.x - f.x) * e, y: f.y + (t.y - f.y) * e, w: f.w + (t.w - f.w) * e, h: f.h + (t.h - f.h) * e }); if (p < 1) anim = requestAnimationFrame(step); };
    anim = requestAnimationFrame(step);
  }
  function zoomOut() { focused = null; closePanel(); setTimeout(() => animateTo(fitBox(worldBox, .96)), 10); syncTeambar(); if (location.hash) history.replaceState(null, "", location.pathname); }
  function enablePanZoom() {
    let start = null;
    svg.addEventListener("pointerdown", e => { start = { x: e.clientX, y: e.clientY, vb: { ...vb } }; dragMoved = false; });
    addEventListener("pointermove", e => { if (!start) return; const dx = e.clientX - start.x, dy = e.clientY - start.y; if (Math.abs(dx) + Math.abs(dy) > 6) { dragMoved = true; svg.classList.add("dragging"); }
      if (!dragMoved) return; const s = vb.w / svg.clientWidth; setVB({ ...start.vb, x: start.vb.x - dx * s, y: start.vb.y - dy * s }); });
    addEventListener("pointerup", () => { start = null; svg.classList.remove("dragging"); setTimeout(() => dragMoved = false, 0); });
    svg.addEventListener("wheel", e => { e.preventDefault(); const r = svg.getBoundingClientRect(); const k = Math.exp(e.deltaY * .0012);
      const mx = vb.x + (e.clientX - r.left) / r.width * vb.w, my = vb.y + (e.clientY - r.top) / r.height * vb.h;
      const w = Math.min(Math.max(vb.w * k, 300), 6000), h = w * vb.h / vb.w; setVB({ x: mx - (mx - vb.x) * w / vb.w, y: my - (my - vb.y) * h / vb.h, w, h }); }, { passive: false });
    addEventListener("resize", () => { if (focused) animateTo(fitBox(roomBoxes[focused]), 200); else animateTo(fitBox(worldBox, .96), 200); });
    addEventListener("keydown", e => { if (e.key === "Escape") { const m = $("#hqSettings"); if (m) m.remove(); else zoomOut(); } });
  }

  /* ---------------- panel ---------------- */
  let tab = "overview", agentSel = null, ideaFilter = "pending", statSel = null;
  function tabForKind(t, kind) { if (/^rd-/.test(kind || "")) return kind.slice(3); return ["viral", "stats", "research", "ideas", "review", "competitors", "swarm", "positions", "trades", "news", "coins", "picks", "underdogs", "record", "books", "cheapgrowth", "promo", "approve", "posted", "campaigns"].includes(kind) ? kind : "overview"; }
  function focusTeam(id, tb, agentId) {
    if (!M.teams[id]) return; focused = id; tab = tb || "overview"; agentSel = agentId || null; statSel = null; ideaFilter = id === "youtube" ? "approved" : "pending";
    $("#panel").classList.add("open"); renderPanel(); syncTeambar();
    requestAnimationFrame(() => animateTo(fitBox(roomBoxes[id], .74)));
    history.replaceState(null, "", "#" + id);
  }
  function closePanel() { $("#panel").classList.remove("open"); }
  function syncTeambar() { document.querySelectorAll(".teambar button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.id === focused))); $("#back").hidden = !focused; }

  function tabsFor(t) {
    if (t.cfg.virtual) return [["schedule", "Schedule"], ["overview", "Brief"], ["activity", "Activity"]];
    if (t.cfg.paused) return [["overview", "Paused"]];
    if (t.cfg.id === "research-dept") return [["overview", "Desks"], ...RD_DESKS.map(d => [d, RD_NAME[d]]), ["activity", "Activity"]];
    if (t.cfg.id === "fight") return [["overview", "NBA"], ["ufc", "UFC"], ["record", "Record"], ["books", "Odds & cost"], ["activity", "Activity"]];
    if (t.cfg.id === "tooldrop") return [["approve", "Approve"], ["posted", "Posted"], ["campaigns", "Campaigns"], ["activity", "Activity"]];
    if (t.cfg.id === "trading") return [["overview", "Overview"], ["positions", "Positions"], ["trades", "Trades"], ["pnl", "P&L vs SPY"], ["week", "7-day test"], ["news", "News desk"], ["coins", "Coin watch"], ["backtest", "Backtest"], ["activity", "Activity"]];
    const out = [["overview", "Overview"], ["ideas", t.cfg.ideaWord || "Ideas"]];
    if (t.metrics) out.push(["stats", "Stats"]);
    if (t.metrics && (t.metrics.trending || []).length) out.push(["trending", "Trending"]);
    if (t.cfg.id === "youtube") out.splice(1, 0, ["lineup", "Today's lineup"]), out.splice(3, 0, ["shots", "Footage"]), out.splice(4, 0, ["clips", "Clip permissions"]), out.splice(2, 0, ["inspo", "Inspo"]);
    if (t.cfg.id === "tiktok" || t.cfg.id === "youtube") out.splice(out.findIndex(x => x[0] === "ideas") + 1, 0, ["review", "Review"]);
    if (t.cfg.id === "tiktok") out.splice(1, 0, ["viral", "Viral references"]);
    if (t.cfg.id === "linkedai" || t.cfg.id === "growth") out.splice(2, 0, ["competitors", "Competitors"]);
    if (t.cfg.id === "linkedai") out.splice(1, 0, ["cheapgrowth", "Cheap Growth"]);
    if (t.cfg.id === "linkedai") out.splice(3, 0, ["promo", "Promo lab"]);
    if (t.cfg.id === "opps" || t.cfg.id === "growth") out.splice(out.findIndex(x => x[0] === "ideas") + 1, 0, ["swarm", "100-person test"]);
    if (t.cfg.id === "lab") { out[1] = ["ideas", "System upgrades"]; out.splice(2, 0, ["leads", "Leads for each team"]); }
    if (UPG[t.cfg.id] && M.teams.lab) out.splice(out.findIndex(x => x[0] === "ideas") + 1, 0, ["upgrades", "Upgrades"]);
    out.push(["research", "Research"], ["activity", "Activity"]);
    return out;
  }
  function renderPanel() {
    const t = M.teams[focused]; if (!t) return; const p = $("#panel"); p.style.setProperty("--tc", t.cfg.color); p.replaceChildren();
    const ph = el("div", "ph"); const top = el("div", "ph-top"); const tt = el("div");
    tt.append(el("div", "label", t.cfg.virtual ? "Agent HQ" : (t.hired ? "Company floor" : "Not hired yet")));
    const h = el("h2", null, t.cfg.name); h.style.color = t.cfg.color; tt.append(h); tt.append(el("div", "tag", t.cfg.tagline));
    const x = el("button", "xbtn", "×"); x.setAttribute("aria-label", "Close and zoom out"); x.onclick = zoomOut; top.append(tt, x); ph.append(top);
    const tabs = el("div", "tabs"); tabs.setAttribute("role", "tablist");
    tabsFor(t).forEach(([k, l]) => { const b = el("button", null, l); b.setAttribute("role", "tab"); b.setAttribute("aria-selected", String(tab === k));
      if (k === "picks") b.append(el("span", "n", String(Object.values(t.state.cards || {}).reduce((n, c) => n + (c.picks || []).length + (c.parlays || []).length, 0))));
      if (k === "positions") b.append(el("span", "n", String((t.state.positions || []).length)));
      if (k === "upgrades") b.append(el("span", "n", String(labView(x => UPG[t.cfg.id].includes(x)).state.ideas.filter(i => effectiveStatus(i).status === "pending").length)));
      if (k === "ideas") b.append(el("span", "n", String((t.cfg.id === "lab" ? labView(isSystem).state.ideas : (t.state.ideas || [])).filter(i => t.cfg.id === "youtube" ? ["pending", "approved"].includes(effectiveStatus(i).status) : effectiveStatus(i).status === "pending").length)));
      if (k === "approve") b.append(el("span", "n", String((t.state.queue || []).filter(q => q.status === "ready").length)));
      if (k === "viral") b.append(el("span", "n", String(((t.state.viralRefs || {}).items || []).length)));
      if (k === "shots") b.append(el("span", "n", String((t.state.footage || []).filter(f => f.status === "ready").length)));
      b.onclick = () => { tab = k; renderPanel(); }; tabs.append(b); });
    ph.append(tabs); p.append(ph);
    const body = el("div", "pb"); p.append(body);
    if (t.cfg.paused) { vPaused(t, body); return; }
    if (t.cfg.id === "research-dept" && tab !== "activity") { (tab === "overview" ? vRDOverview : tab === "trading" ? vRDTrading : vRDDesk)(t, body); return; }
    ({ approve: vTDApprove, posted: vTDPosted, campaigns: vTDCampaigns, viral: vViral, schedule: vSchedule, promo: vPromo, overview: vOverview, ideas: vIdeas, upgrades: vUpgrades, review: vReview, competitors: vCompetitors, cheapgrowth: vCheapGrowth, swarm: vSwarm, leads: vLeads, lineup: vLineup, inspo: vInspo, picks: vFToday, ufc: vFUfc, record: vFRecord, books: vFBooks, positions: vTPositions, trades: vTTrades, pnl: vTPnl, news: vTNews, coins: vTCoins, backtest: vTBacktest, week: vTWeek, shots: vShots, clips: vClips, stats: vStats, trending: vTrending, research: vResearch, activity: vActivity, ...(t.cfg.id === "fight" && !agentSel ? { overview: vFToday } : {}) }[tab] || vOverview)(t, body);
  }
  function pill(s) { return el("span", "pill s-" + (s || "idle"), ST[s] || s || "Idle"); }
  function empty(title, text) { const e = el("div", "empty"); e.append(el("strong", null, title)); e.append(el("span", null, text)); return e; }
  function agentCard(t, a) {
    const c = el("div", "card agentcard"); const r = el("div", "row between"); const nm = el("div"); nm.append(el("h3", null, a.name)); nm.append(el("div", "muted", a.role));
    r.append(nm, pill(a.status)); c.append(r);
    if (a.doing) c.append(el("div", null, a.doing));
    c.append(el("div", "small", (a.lastRun ? "Last run " + ago(a.lastRun) : "Hasn't run yet") + (a.nextRun ? " · next " + until(a.nextRun) : "")));
    const k = tabForKind(t, a.kind); if (k !== "overview") { const b = el("button", "btn primary", { viral: "See the viral references", stats: "See the stats", promo: "See the promo lab", approve: "See videos to approve", posted: "See posted links", campaigns: "See the campaigns", research: "See what they found", review: "See the review", competitors: "See the competitors", cheapgrowth: "See this week's plan", swarm: "See the debate", positions: "See open positions", trades: "See every trade", news: "See the news desk", coins: "See coin watch", picks: "See today's slips", record: "See the record", books: "See odds and cost" }[k] || "See what they wrote"); b.onclick = () => { tab = k; renderPanel(); }; c.append(b); }
    return c;
  }
  function ideaLine(t, body) {   // YouTube tab: how the board is being worked through
    if (t.cfg.id !== "youtube") return;
    const ideas = t.state.ideas || []; const L = t.state.lineup || {};
    const today = new Date().toLocaleDateString("en-CA", { timeZone: "America/Toronto" });
    const inLineup = new Set(L.date === today ? Object.values(L.channels || {}).flat().map(s => s && s.ideaId).filter(Boolean) : []);
    const waiting = ideas.filter(i => effectiveStatus(i).status === "approved").length;
    const week = Date.now() - 7 * 864e5;
    const doneWk = ideas.filter(i => effectiveStatus(i).status === "done" && Date.parse(i.doneAt || "") >= week).length;
    body.append(el("p", "small", `Ideas: ${waiting} waiting, ${inLineup.size} in today's lineup, ${doneWk} done this week`));
  }
  function vOverview(t, body) {
    ideaLine(t, body);
    if (t.cfg.id === "repos") requestCard(t, body);
    if (t.cfg.id === "trading") tradingTop(t, body);
    if (t.cfg.virtual && M.teams.trading && (M.teams.trading.state.brief || {}).headline) {
      const c = el("div", "card"); c.append(el("div", "label", "Trading Desk · paper money · " + ago(M.teams.trading.state.updatedAt)));
      c.append(el("div", null, M.teams.trading.state.brief.headline));
      const b = el("button", "btn", "Open the Trading Desk"); b.onclick = () => focusTeam("trading"); c.append(b); body.append(c); }
    if (agentSel) { const a = t.agents.find(x => x.id === agentSel); if (a) body.append(agentCard(t, a)); }
    const b = t.state.brief;
    if (b) { const c = el("div", "card brief"); c.append(el("div", "label", (t.cfg.virtual ? "Chief of Staff · " : "Brief · ") + (b.date || ago(b.createdAt))));
      c.append(el("h3", null, b.headline || "Today's brief")); if (b.summary) c.append(el("div", "why", b.summary));
      [[t.cfg.id === "fight" ? "On today's card" : "Film today", b.filmToday], ["Needs you", b.approvals], ["Heads up", b.notes]].forEach(([l, arr]) => { if (!Array.isArray(arr) || !arr.length) return; c.append(el("div", "label", l)); const ul = el("ul"); arr.forEach(i => ul.append(el("li", null, String(i)))); c.append(ul); });
      body.append(c); }
    else if (t.cfg.virtual) body.append(empty("No brief yet", "The Chief of Staff writes one every day before noon."));
    if (!t.hired && !t.cfg.virtual) body.append(empty("This team hasn't started yet", "Its first run fills this floor with research and ideas."));
    if (t.metrics && (t.metrics.kpis || []).length) { const k = el("div", "kpis"); t.metrics.kpis.slice(0, 4).forEach(m => k.append(kpi(m))); body.append(k); }
    body.append(el("div", "label", t.cfg.virtual ? "On duty" : "The team"));
    const ro = el("div", "roster");
    t.agents.forEach(a => { const b2 = el("button", "mini-agent"); const av = el("span", "av"); av.innerHTML = '<svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true"><rect x="4" y="5" width="12" height="9" rx="3.5" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="8" cy="9.5" r="1.2" fill="currentColor"/><circle cx="12" cy="9.5" r="1.2" fill="currentColor"/><line x1="10" y1="5" x2="10" y2="2.5" stroke="currentColor" stroke-width="1.6"/></svg>'; av.style.color = t.cfg.color;
      const mid = el("span"); mid.append(el("div", "nm", a.name)); mid.append(el("div", "dg", a.doing || a.role)); b2.append(av, mid, pill(a.status));
      b2.onclick = () => { agentSel = a.id; tab = "overview"; renderPanel(); }; ro.append(b2); });
    body.append(ro);
    if (t.cfg.virtual) { body.append(el("div", "label", "Teams")); const ro2 = el("div", "roster");
      Object.values(M.teams).filter(x => !x.cfg.virtual).forEach(x => { const b3 = el("button", "mini-agent"); const av = el("span", "av"); av.style.background = x.cfg.color + "33"; av.append(el("span", null, ""));
        const w = x.agents.filter(a => a.status === "working").length; const mid = el("span"); mid.append(el("div", "nm", x.cfg.name)); mid.append(el("div", "dg", x.hired ? ((x.cfg.id === "lab" ? labView(isSystem).state.ideas : (x.state.ideas || [])).filter(i => (i.status || "pending") === "pending").length + " to review · updated " + ago(x.state.updatedAt)) : "Not hired yet"));
        b3.append(av, mid, pill(!x.hired ? "off" : w ? "working" : "idle")); b3.onclick = () => focusTeam(x.cfg.id); ro2.append(b3); });
      body.append(ro2); }
  }
  function kpi(m) { const d = el("div", "kpi"); d.append(el("div", "v", fmt(m.value))); d.append(el("div", "k", m.label.replace(/^.* · /, ""))); if (m.delta != null && m.delta !== 0) { const n = Number(m.delta); d.append(el("div", "d " + (n >= 0 ? "up" : "down"), (n >= 0 ? "+" : "") + fmt(n) + " " + (m.deltaLabel || ""))); } return d; }
  /* Decisions: saved straight into data/<team>/state.json with a GitHub token kept only in this browser. */
  const LS = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch {} } };
  // pending → approved / skipped → done. Old names: rejected = skipped, filmed = done.
  const normStatus = s => ({ rejected: "skipped", filmed: "done" }[s] || s || "pending");
  const ACTION_STATUS = { approve: "approved", skip: "skipped", done: "done", undone: "approved", review: "pending" };
  const ACTION_TOAST = { approve: "Saved · approved", skip: "Saved · skipped", done: "Saved · marked done", undone: "Saved · back to waiting on you", review: "Saved · back to review" };
  function localDecisions() { try { return JSON.parse(LS.get("hq.decisions") || "{}"); } catch { return {}; } }
  function saveDecision(id, status) { const d = localDecisions(); d[id] = { status, at: Date.now() }; LS.set("hq.decisions", JSON.stringify(d)); }
  // Pages takes a minute to publish a commit, so show the saved status until the site catches up.
  function effectiveStatus(i) { const d = localDecisions()[i.id]; const real = normStatus(i.status);
    if (d && d.status !== real && Date.now() - d.at < 20 * 60e3) return { status: d.status, queued: true }; return { status: real, queued: false }; }
  const b64ToText = b => new TextDecoder().decode(Uint8Array.from(atob(b.replace(/\s/g, "")), c => c.charCodeAt(0)));
  const textToB64 = t => { const u = new TextEncoder().encode(t); let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); };
  async function gh(path, opt = {}) {
    const r = await fetch(`https://api.github.com/repos/${CFG.repo}/${path}`, { ...opt, headers: { Authorization: "Bearer " + LS.get("hq.ghToken"), Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", ...(opt.body ? { "Content-Type": "application/json" } : {}) } });
    if (r.status === 401) throw new Error("token"); if (r.status === 403 || r.status === 404) throw new Error("access"); return r;
  }
  async function commitStatus(teamId, ideaId, status, label) {
    const path = `contents/data/${teamId}/state.json`;
    for (let attempt = 0; attempt < 3; attempt++) {
      const r = await gh(path + "?ref=main&t=" + Date.now(), { cache: "no-store" }); if (!r.ok) throw new Error("http " + r.status);
      const f = await r.json(); const st = JSON.parse(b64ToText(f.content));
      const idea = (st.ideas || []).find(x => x.id === ideaId); if (!idea) throw new Error("missing");
      const now = new Date().toISOString().replace(/\.\d+Z$/, "Z");
      idea.status = status; idea.decidedAt = now; if (status === "done") idea.doneAt = now; else delete idea.doneAt;
      st.log = [{ t: now, agent: "Omar", msg: `${label} ‘${idea.title || ideaId}’` }, ...(st.log || [])].slice(0, 100);
      const put = await gh(path, { method: "PUT", body: JSON.stringify({ message: `Omar: ${status} ${ideaId}`, content: textToB64(JSON.stringify(st, null, 2) + "\n"), sha: f.sha, branch: "main" }) });
      if (put.ok) return idea; if (put.status !== 409 && put.status !== 422) throw new Error("http " + put.status); // 409/422 = an agent pushed in between: re-read and retry
    }
    throw new Error("busy");
  }
  async function commitState(teamId, mutate, message) {
    const path = `contents/data/${teamId}/state.json`;
    for (let attempt = 0; attempt < 3; attempt++) {
      const r = await gh(path + "?ref=main&t=" + Date.now(), { cache: "no-store" }); if (!r.ok) throw new Error("http " + r.status);
      const f = await r.json(); const st = JSON.parse(b64ToText(f.content)); mutate(st);
      const put = await gh(path, { method: "PUT", body: JSON.stringify({ message, content: textToB64(JSON.stringify(st, null, 2) + "\n"), sha: f.sha, branch: "main" }) });
      if (put.ok) return st; if (put.status !== 409 && put.status !== 422) throw new Error("http " + put.status);
    }
    throw new Error("busy");
  }
  /* GitHub Scout: Omar asks for up to 3 specific repo hunts; the weekly run answers them first */
  function requestCard(t, body) {
    const c = el("div", "card brief"); c.append(el("div", "label", "Ask the scouts"));
    c.append(el("div", "why", "Type up to 3 things you want a repo for (e.g. \"free Higgsfield-style video generator\", \"better auto-clipper for long videos\"). On the next run they compare several repos for each, check the code and test the best one before recommending anything."));
    const reqs = t.state.requests || [];
    reqs.slice(0, 6).forEach(q => { const r = el("div", "row between"); r.append(el("span", null, q.text)); r.append(el("span", "pill s-" + (q.status === "answered" ? "ok" : "waiting"), q.status === "answered" ? "Answered" : "Next run")); c.append(r);
      if (q.answer) c.append(el("div", "small", q.answer)); });
    const open = reqs.filter(q => q.status !== "answered").length;
    if (open < 3) {
      const inp = el("input"); inp.className = "tokin"; inp.placeholder = "What should they hunt for?"; inp.maxLength = 160;
      const b = el("button", "btn primary", "Add request");
      b.onclick = async () => { const v = inp.value.trim(); if (!v) return;
        if (!LS.get("hq.ghToken")) { openSettings("Connect GitHub once so requests save by themselves."); return; }
        b.disabled = true; toast("Saving…");
        try { const now = new Date().toISOString().replace(/\.\d+Z$/, "Z");
          const st = await commitState(t.cfg.id, s2 => { s2.requests = [{ text: v, at: now, status: "open" }, ...(s2.requests || [])].slice(0, 20);
            s2.log = [{ t: now, agent: "Omar", msg: "Asked for: " + v }, ...(s2.log || [])].slice(0, 100); }, "Omar: repo request");
          t.state.requests = st.requests; toast("Saved · the scouts take it on their next run"); renderPanel();
        } catch (e) { b.disabled = false; toast(e.message === "access" ? "Token can't write to agent-hq." : "Couldn't save. Try again."); } };
      c.append(inp, b);
    } else c.append(el("div", "small", "3 requests are waiting. Add more after the next run."));
    body.append(c);
  }
  const LOG_LABEL = { approve: "Omar approved", skip: "Omar skipped", done: "Omar did", undone: "Omar says not done yet:", review: "Omar moved back to review" };
  async function decide(action, t, idea, btns) {
    if (!LS.get("hq.ghToken")) { openSettings("Connect GitHub once so your buttons save by themselves."); return; }
    btns.forEach(b => b.disabled = true); toast("Saving…");
    try {
      const status = ACTION_STATUS[action]; await commitStatus(t.cfg.id, idea.id, status, LOG_LABEL[action]);
      saveDecision(idea.id, status); idea.status = status; toast(ACTION_TOAST[action]); renderPanel(); renderHUD();
    } catch (e) { btns.forEach(b => b.disabled = false);
      const m = e.message; if (m === "token") { LS.set("hq.ghToken", null); openSettings("GitHub didn't accept that token. Paste a new one."); return; }
      toast(m === "access" ? "Token can't write to agent-hq. Check its repo access and Contents: Read and write." : m === "missing" ? "That idea isn't in the saved file yet. Try again in a minute." : m === "busy" ? "An agent was saving at the same moment. Try again." : "Couldn't save. Check your connection and try again."); }
  }
  function openSettings(msg) {
    let ov = $("#hqSettings"); if (ov) ov.remove();
    ov = el("div", "modal"); ov.id = "hqSettings"; ov.onclick = e => { if (e.target === ov) ov.remove(); };
    const c = el("div", "card modal-card"); c.setAttribute("role", "dialog"); c.setAttribute("aria-label", "Settings");
    const top = el("div", "row between"); top.append(el("h3", null, "Settings")); const x = el("button", "xbtn", "×"); x.setAttribute("aria-label", "Close"); x.onclick = () => ov.remove(); top.append(x); c.append(top);
    if (msg) c.append(el("div", "hook", msg));
    const tok = LS.get("hq.ghToken");
    if (tok) {
      c.append(el("div", "why", "Connected. Approve, Skip, I did it and Not done yet save straight to the site from this device."));
      const row = el("div", "row");
      const test = el("button", "btn", "Test connection"); test.onclick = async () => { try { const r = await gh("contents/data/hq/state.json?ref=main"); toast(r.ok ? "Connected and working." : "GitHub said " + r.status); } catch (e) { toast(e.message === "token" ? "Token expired or revoked. Disconnect and connect again." : "Token can't read agent-hq."); } };
      const dc = el("button", "btn", "Disconnect this device"); dc.onclick = () => { LS.set("hq.ghToken", null); toast("Disconnected."); openSettings(); };
      row.append(test, dc); c.append(row);
    } else {
      c.append(el("div", "label", "Connect GitHub (one time per device)"));
      c.append(el("div", "why", "Your decision buttons save by committing to your repo. Paste a GitHub token once; it stays only in this browser."));
      const steps = el("ol"); steps.style.margin = "0"; steps.style.paddingLeft = "18px"; steps.style.fontSize = "13px";
      ["Open github.com/settings/personal-access-tokens/new (fine-grained token)", "Name it Agent HQ, Expiration 1 year", "Repository access: Only select repositories → agent-hq", "Permissions → Repository → Contents → Read and write", "Generate token, copy it, paste it below"].forEach(s => steps.append(el("li", null, s)));
      const a = el("a", "btn", "Open GitHub token page"); a.href = "https://github.com/settings/personal-access-tokens/new"; a.target = "_blank"; a.rel = "noopener";
      const inp = el("input"); inp.type = "password"; inp.placeholder = "github_pat_…"; inp.autocomplete = "off"; inp.className = "tokin";
      const go = el("button", "btn primary", "Connect"); go.onclick = async () => { const v = inp.value.trim(); if (!/^(github_pat_|ghp_)/.test(v)) { toast("That doesn't look like a GitHub token."); return; }
        LS.set("hq.ghToken", v); go.disabled = true;
        try { const r = await gh("contents/data/hq/state.json?ref=main"); if (!r.ok) throw new Error("access"); toast("Connected. Buttons save by themselves now."); ov.remove(); if (focused) renderPanel(); }
        catch (e) { LS.set("hq.ghToken", null); go.disabled = false; toast(e.message === "token" ? "GitHub didn't accept that token." : "That token can't read agent-hq. Check its repo access."); } };
      c.append(steps, a, inp, go);
    }
    ov.append(c); document.body.append(ov); const f = c.querySelector("input"); if (f) f.focus();
  }
  function makeItPrompt(t, i) {
    const f = (i.format || "").toLowerCase(); const skill = f.includes("ambient") ? "ambient-escape-videos" : "bounce-theory-videos";
    return `Use the ${skill} skill. Include this Agent HQ idea in today's batch (id ${i.id}):\n\nTitle: ${i.title}\nHook: ${i.hook || ""}\nFormat: ${i.format || ""}\n\nProduction notes:\n${i.script || ""}`;
  }
  // Upgrades: the R&D Lab writes every upgrade into data/lab/state.json. System ones show on the Lab floor;
  // business ones show in that business's own "Upgrades" tab (buttons still save to the Lab's file).
  const UPG = { tiktok: ["TikTok"], youtube: ["Bounce Theory", "Ambient Escape", "WANTED LEVEL", "YouTube"], linkedai: ["LinkedAI"] };
  const BIZ_ALL = Object.values(UPG).flat();
  const isSystem = b => ["System", "Agent HQ", "Site", "Server", "Automation", ""].includes(b);
  function labView(match) { const lab = M.teams.lab; return { ...lab, state: { ...lab.state, ideas: (lab.state.ideas || []).filter(i => match(String(i.business || ""))) } }; }
  function vUpgrades(t, body) {
    body.append(el("div", "why", "Upgrades the R&D Lab found for " + t.cfg.name + ". Approve the ones you want, then press I did it once it's built."));
    vIdeas(labView(b => UPG[t.cfg.id].includes(b)), body, true);
  }
  /* Schedule: read straight from the server's crontab in the repo (server clock = Toronto time). */
  let CRON = null;
  const JOBNAME = { "run_team.sh tiktok": "TikTok team: scripts + review", "run_refs.sh": "TikTok: viral reference research (one small chunk)", "run_team.sh youtube": "YouTube team: today's lineup (both channels)",
    "run_team.sh linkedai": "LinkedAI team: competitor study + growth ideas", "run_team.sh promo": "LinkedAI Promo Studio: 2 promo videos in your style",
    "run_promo.sh chunk": "LinkedAI Promo Studio: one small research chunk", "run_team.sh opps": "AI Opportunities", "run_team.sh lab": "R&D Lab: system upgrades",
    "run_team.sh repos": "GitHub Scout: repo requests", "run_team.sh chief": "Chief of Staff: weekly brief", "run_team.sh growth": "Growth Architect team",
    "run_team.sh upgrades": "Growth Architect upgrades", "run_bounce.sh": "Bounce Theory: make + upload the day's videos", "run_ambient.sh": "Ambient Escape: make + upload the day's videos",
    "run_wanted.sh": "WANTED LEVEL: post a GTA 6 clip", "run_autotemplate.sh": "Bounce: turn board ideas into new templates", "run_inspo.sh": "Inspo builder: your inspo videos into templates",
    "run_fight.sh picks nba": "Fight & Court: NBA parlays", "run_fight.sh picks ufc": "Fight & Court: UFC card picks", "run_fight.sh picks ufc --dwcs": "Fight & Court: Contender Series picks",
    "run_fight.sh splits nba": "Fight & Court: NBA betting splits", "run_fight.sh grade": "Fight & Court: grade yesterday's picks",
    "run_cheap_growth.sh chunk": "LinkedAI Cheap Growth: one research chunk", "run_cheap_growth.sh assemble": "LinkedAI Cheap Growth: this week's plan",
    "run_research.sh lab": "R&D Lab: research chunk", "run_research.sh opps": "AI Opportunities: research chunk", "run_research.sh linkedai": "LinkedAI: research chunk",
    "run_research.sh tiktok": "TikTok: research chunk", "run_research.sh youtube": "YouTube: research chunk", "run_research.sh repos": "GitHub Scout: research chunk",
    "run_team.sh tiktok-ideas": "TikTok: weekly ideas from the research (delivery)", "run_team.sh youtube-ideas": "YouTube: weekly ideas from the research (delivery)",
    "run_rd.sh chunk tiktok": "Research Dept: TikTok desk chunk", "run_rd.sh chunk bounce": "Research Dept: Bounce Theory desk chunk",
    "run_rd.sh chunk ambient": "Research Dept: Ambient Escape desk chunk", "run_rd.sh chunk linkedai": "Research Dept: LinkedAI desk chunk",
    "run_rd.sh publish": "Research Dept: progress to the site", "run_rd.sh publish trading": "Research Dept: Trading lab's Sunday report (lab ends 8:30)",
    "run_rd.sh report tiktok": "Research Dept: TikTok desk Sunday report", "run_rd.sh report bounce": "Research Dept: Bounce Theory desk Sunday report",
    "run_rd.sh report ambient": "Research Dept: Ambient Escape desk Sunday report", "run_rd.sh report linkedai": "Research Dept: LinkedAI desk Sunday report",
    "run_rd.sh report missing": "Research Dept: retry any Sunday report that failed",
    "run_ad_study.sh daily": "Meta Ad Study (Growth Architect): daily ads pull", "run_ad_study.sh formulas": "Meta Ad Study: weekly winning formulas" };
  // Weekly delivery runs: 2-3 ideas with evidence, built from the week's research notes (drawn with a bold outline)
  const DELIVERY = new Set(["run_ad_study.sh formulas", "run_rd.sh report", "run_rd.sh publish trading", "run_team.sh lab", "run_team.sh opps", "run_team.sh linkedai", "run_team.sh repos", "run_team.sh tiktok-ideas", "run_team.sh youtube-ideas"]);
  const DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  function cronField(f, lo, hi) { if (f === "*") return null; const out = new Set();
    f.split(",").forEach(part => { const [r, st] = part.split("/"); const step = +(st || 1); let a = lo, b = hi;
      if (r !== "*") { const [x, y] = r.split("-"); a = +x; b = y !== undefined ? +y : (st ? hi : +x); }
      for (let v = a; v <= b; v += step) out.add(v); }); return [...out].sort((a, b) => a - b); }
  function parseCron(txt) { return txt.split("\n").map(l => l.trim()).filter(Boolean).map(l => { const paused = /^#\s*PAUSED/i.test(l);
      if (l.startsWith("#") && !paused) return null; const raw = l.replace(/^#[^:]*:\s*/, ""); const p = raw.split(/\s+/); if (p.length < 6) return null;
      const cmd = p.slice(5).join(" ").replace(/^.*scripts\/server\//, "").replace(/\s*>.*$/, "");
      const key = Object.keys(JOBNAME).sort((a, b) => b.length - a.length).find(k => cmd.startsWith(k));
      const reqOnly = /REQUESTS_ONLY=1/.test(raw);
      const dname = reqOnly ? "GitHub Scout: answer your repo request" : key === "run_team.sh repos" ? "GitHub Scout: weekly repo ideas + your request (delivery)"
        : key === "run_team.sh lab" ? "R&D Lab: weekly upgrades from the research (delivery)" : key === "run_team.sh opps" ? "AI Opportunities: weekly ideas from the research (delivery)"
        : key === "run_team.sh linkedai" ? "LinkedAI team: competitor study + ideas from the research (delivery)" : null;
      return { paused, cmd, strip: /run_rd\.sh (chunk|publish$)/.test(cmd), delivery: !reqOnly && (DELIVERY.has(cmd.split(/\s+/).slice(0, 2).join(" ")) || DELIVERY.has(cmd.split(/\s+/).slice(0, 3).join(" "))), f: p.slice(0, 5), name: dname || (key ? JOBNAME[key] : cmd), m: cronField(p[0], 0, 59), h: cronField(p[1], 0, 23), dom: cronField(p[2], 1, 31), mon: cronField(p[3], 1, 12), dow: cronField(p[4], 0, 6) }; }).filter(Boolean); }
  function nextRun(j, from) { const now = from || new Date();
    for (let d = 0; d < 45; d++) { const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() + d);
      if (j.dom && !j.dom.includes(day.getDate())) continue; if (j.mon && !j.mon.includes(day.getMonth() + 1)) continue; if (j.dow && !j.dow.includes(day.getDay())) continue;
      for (const h of (j.h || [...Array(24).keys()])) for (const m of (j.m || [0])) { const t = new Date(day.getFullYear(), day.getMonth(), day.getDate(), h, m); if (t > now) return t; } }
    return null; }
  const hm = (h, m) => new Date(2000, 0, 1, h, m).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  function howOften(j) { const t = j.h && j.h.length === 1 && j.m ? hm(j.h[0], j.m[0]) : null;
    if (!j.h) return "Every hour at :" + String((j.m || [0])[0]).padStart(2, "0");
    if (j.h.length > 1) return (j.dow ? j.dow.map(x => DOW[x]).join(", ") : "Every day") + " at " + j.h.map(h => hm(h, (j.m || [0])[0])).join(", ");
    if (j.f[2].startsWith("*/")) return "Every " + j.f[2].slice(2) + " days at " + t;
    if (j.dow) return j.dow.map(x => DOW[x]).join(", ") + " at " + t;
    return "Every day at " + t; }
  function whenLabel(d) { if (!d) return "-"; const now = new Date(); const day = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - new Date(now.getFullYear(), now.getMonth(), now.getDate())) / 864e5);
    return (day === 0 ? "Today" : day === 1 ? "Tomorrow" : DOW[d.getDay()] + " " + d.toLocaleDateString([], { month: "short", day: "numeric" })) + " · " + d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }); }
  function jobTeam(j) { const c = j.cmd || ""; const m = c.match(/run_team\.sh ([\w-]+)/);
    if (m) return { chief: "hq", promo: "linkedai", "tiktok-ideas": "tiktok", "youtube-ideas": "youtube" }[m[1]] || m[1];
    if (/run_rd\.sh|run_ad_study\.sh/.test(c)) return "research-dept";
    const rs = c.match(/run_research\.sh (\w+)/); if (rs) return rs[1]; if (/promo/.test(c)) return "linkedai"; if (/fight/.test(c)) return "fight"; if (/run_refs/.test(c)) return "tiktok"; if (/cheap_growth/.test(c)) return "linkedai"; if (/trading/.test(c)) return "trading"; return "youtube"; }
  async function loadCron() { if (!CRON) { try { const r = await fetch(ROOT + "scripts/server/crontab.txt?t=" + Date.now(), { cache: "no-store" }); CRON = r.ok ? parseCron(await r.text()) : []; } catch { CRON = []; } } return CRON; }
  let calWeek = 0;
  async function openCalendar() {
    let ov = document.getElementById("calov"); if (!ov) { ov = el("div", "calov"); ov.id = "calov"; document.body.append(ov); }
    ov.hidden = false; ov.replaceChildren(el("div", "muted", "Loading schedule…")); await loadCron(); drawCalendar(ov);
  }
  function drawCalendar(ov) {
    ov.replaceChildren();
    const now = new Date(), mon = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7) + 7 * calWeek);
    const days = [...Array(7)].map((_, i) => new Date(mon.getFullYear(), mon.getMonth(), mon.getDate() + i));
    const head = el("div", "cal-head"); const ttl = el("div"); ttl.append(el("h2", null, "Agent schedule"));
    ttl.append(el("div", "muted", days[0].toLocaleDateString([], { month: "short", day: "numeric" }) + " – " + days[6].toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" }) + " · Toronto time"));
    const nav = el("div", "row"); const b = (txt, fn) => { const x = el("button", "btn", txt); x.onclick = fn; nav.append(x); };
    b("‹ Prev week", () => { calWeek--; drawCalendar(ov); }); b("This week", () => { calWeek = 0; drawCalendar(ov); }); b("Next week ›", () => { calWeek++; drawCalendar(ov); });
    b("Close ×", () => { ov.hidden = true; }); head.append(ttl, nav); ov.append(head);
    const jobs = CRON.filter(j => !j.paused), hourly = jobs.filter(j => !j.h || j.strip), timed = jobs.filter(j => j.h && !j.strip);
    const strip = el("div", "cal-strip");
    hourly.forEach(j => { const c = el("span", "cal-chip"); c.style.setProperty("--c", (CFG.teams.find(x => x.id === jobTeam(j)) || {}).color || "#888"); c.textContent = j.name + " · " + howOften(j).toLowerCase(); strip.append(c); });
    const tr = el("span", "cal-chip"); tr.style.setProperty("--c", (CFG.teams.find(x => x.id === "trading") || {}).color || "#888"); tr.textContent = "Trading Desk · always on"; strip.append(tr);
    CRON.filter(j => j.paused).forEach(j => strip.append(el("span", "cal-chip paused", j.name + " · paused")));
    ov.append(strip);
    const START = 3, END = 23, PX = 56;   // 3 AM (Sunday reports) to 11 PM, 56px an hour
    const grid = el("div", "cal-grid"); grid.style.setProperty("--rows", END - START);
    const times = el("div", "cal-times"); times.append(el("div", "cal-dayhead"));
    const tbody = el("div", "cal-col-body"); for (let h = START; h < END; h++) tbody.append(el("div", "cal-hour", hm(h, 0).replace(":00", ""))); times.append(tbody); grid.append(times);
    days.forEach(d => { const isToday = d.toDateString() === now.toDateString();
      const col = el("div", "cal-col" + (isToday ? " today" : "")); const dh = el("div", "cal-dayhead"); dh.append(el("b", null, DOW[d.getDay()]), el("span", null, String(d.getDate()))); col.append(dh);
      const body = el("div", "cal-col-body"); body.style.height = (END - START) * PX + "px";
      for (let h = START; h < END; h++) body.append(el("div", "cal-line"));
      const ev = [];
      timed.forEach(j => { if (j.dom && !j.dom.includes(d.getDate())) return; if (j.mon && !j.mon.includes(d.getMonth() + 1)) return; if (j.dow && !j.dow.includes(d.getDay())) return;
        j.h.forEach(h => (j.m || [0]).forEach(m => ev.push({ j, mins: h * 60 + m }))); });
      ev.sort((a, b) => a.mins - b.mins);
      const lanesEnd = []; ev.forEach(e => { let l = lanesEnd.findIndex(end => end <= e.mins); if (l < 0) { l = lanesEnd.length; lanesEnd.push(0); } lanesEnd[l] = e.mins + 45; e.lane = l; });
      ev.forEach(e => { const top = (e.mins / 60 - START) * PX; if (top < 0 || top > (END - START) * PX) return;
        const n = Math.max(...ev.filter(o => Math.abs(o.mins - e.mins) < 45).map(o => o.lane)) + 1;
        const x = el("div", "cal-ev"); const cfg = CFG.teams.find(t => t.id === jobTeam(e.j)) || {}; x.style.setProperty("--c", cfg.color || "#888");
        x.style.top = top + "px"; x.style.left = `calc(${(e.lane / n) * 100}% + 2px)`; x.style.width = `calc(${100 / n}% - 4px)`;
        const t0 = new Date(d.getFullYear(), d.getMonth(), d.getDate(), Math.floor(e.mins / 60), e.mins % 60);
        if (t0 < now) x.classList.add("past");
        if (e.j.delivery) { x.classList.add("delivery"); x.style.outline = "2px solid var(--c)"; x.style.fontWeight = "700"; }
        x.append(el("b", null, hm(Math.floor(e.mins / 60), e.mins % 60)), el("span", null, e.j.name)); x.title = e.j.name + " · " + howOften(e.j);
        if (cfg.id && M.teams[cfg.id]) x.onclick = () => { ov.hidden = true; focusTeam(cfg.id); };
        body.append(x); });
      if (isToday) { const nl = el("div", "cal-now"); nl.style.top = ((now.getHours() * 60 + now.getMinutes()) / 60 - START) * PX + "px"; body.append(nl); }
      col.append(body); grid.append(col); });
    const wrap = el("div", "cal-wrap"); wrap.append(grid); ov.append(wrap);
    const nowTop = ((now.getHours() + now.getMinutes() / 60) - START - 1.5) * PX; requestAnimationFrame(() => { wrap.scrollTop = Math.max(0, nowTop); });
  }
  async function vSchedule(t, body) {
    const ob = el("button", "btn", "Open weekly calendar"); ob.onclick = openCalendar; body.append(ob);
    body.append(el("div", "why", "When every agent and video job runs on your server (Toronto time). Read live from the server's schedule file."));
    await loadCron();
    if (!CRON.length) { body.append(empty("Couldn't load the schedule", "scripts/server/crontab.txt wasn't found.")); return; }
    const jobs = CRON.filter(j => !j.paused).map(j => ({ ...j, next: nextRun(j) })).sort((a, b) => (a.next || 9e15) - (b.next || 9e15));
    const card = (title, list, paused) => { const c = el("div", "card"); c.append(el("div", "label", title));
      list.forEach(j => { const r = el("div", "row between"); r.style.cssText = "padding:8px 0;border-top:1px solid rgba(255,255,255,.06);gap:12px";
        const l = el("div"); l.append(el("strong", null, j.name)); l.append(el("div", "small muted", howOften(j))); r.append(l, el("span", paused ? "pill s-recharging" : "pill s-idle", paused ? "Paused" : whenLabel(j.next))); c.append(r); });
      body.append(c); };
    card("Next up", jobs.slice(0, 6));
    const dl = jobs.filter(j => j.delivery); if (dl.length) card("Weekly deliveries (idea runs + Research Department Sunday reports)", dl);
    if (USAGE && (USAGE.keys || []).length) { const c = el("div", "card"); c.append(el("div", "label", `Gemini calls today per key (resets 3 AM Toronto) · updated ${ago(USAGE.at)}`));
      USAGE.keys.forEach(k => { const r = el("div", "row between"); r.style.cssText = "padding:6px 0;border-top:1px solid rgba(255,255,255,.06);gap:12px";
        const l = el("div"); l.append(el("strong", null, k.key)); const jobsTxt = Object.entries(k.jobs || {}).sort((a, b) => b[1] - a[1]).map(([j, n]) => j + " " + n).join(" · ");
        l.append(el("div", "small muted", (jobsTxt || "no calls yet") + ((k.out || []).length ? " · out today: " + k.out.join(", ") : "")));
        r.append(l, el("span", (k.out || []).length ? "pill s-error" : "pill s-idle", `${k.ok}${k.budget ? " / " + k.budget : ""} calls${k.refused ? " · " + k.refused + " refused" : ""}`)); c.append(r); });
      const nt = USAGE.notesThisWeek || {}; if (Object.keys(nt).length) c.append(el("div", "small", "Research notes this week: " + Object.entries(nt).map(([k2, v]) => `${k2} ${v}`).join(" · ")));
      body.append(c); }
    card("Everything, in order of next run", jobs.slice(6));
    const extra = el("div", "card"); extra.append(el("div", "label", "Always on")); extra.append(el("div", null, "Trading Desk: runs all day as a service on the server (checks news and the market every few minutes while it's open).")); body.append(extra);
    const ps = CRON.filter(j => j.paused); if (ps.length) card("Paused", ps, true);
  }
  function vPaused(t, body) {
    const c = el("div", "card"); c.append(el("div", "label", "Paused")); c.append(el("h3", null, "Under construction"));
    c.append(el("div", "why", t.cfg.paused)); c.append(el("div", "small", "No runs, no ideas and no upgrades for this floor until you switch it back on.")); body.append(c);
  }
  function vIdeas(t, body, proxied) {
    if (t.cfg.id === "lab" && !proxied) t = labView(isSystem);
    ideaLine(t, body);
    const ideas = t.state.ideas || []; const S2 = [["pending", "To review"], ["approved", t.cfg.id === "youtube" ? "Up next" : "Waiting on you"], ["done", t.cfg.id === "lab" || t.cfg.id === "repos" ? "Installed" : "Done"], ["skipped", "Skipped"]];
    const sub = el("div", "subtabs"); S2.forEach(([k, l]) => { const b = el("button", null, `${l} ${ideas.filter(i => effectiveStatus(i).status === k).length}`); b.setAttribute("aria-pressed", String(ideaFilter === k)); b.onclick = () => { ideaFilter = k; renderPanel(); }; sub.append(b); });
    body.append(sub);
    const list = ideas.filter(i => effectiveStatus(i).status === ideaFilter).sort((a, b) => (b.createdAt || "").localeCompare(a.createdAt || ""));
    if (!list.length) { body.append(empty(ideas.length ? "Nothing in this list" : "Nothing yet", ideas.length ? "Ideas move here when you press a button." : "The team adds new ideas after each run.")); return; }
    list.forEach(i => { const c = el("article", "card"); const r = el("div", "row between"); r.append(el("h3", null, i.title || "Untitled"));
      const tg = el("div", "row"); if (i.format) tg.append(el("span", "pill s-idle", i.format)); if (i.score != null) tg.append(el("span", "small", "Fit " + i.score + "/10")); r.append(tg); c.append(r);
      if (i.hook) c.append(el("div", "hook", i.hook)); if (i.why) c.append(el("div", "why", i.why));
      if (i.onScreen) c.append(el("div", "small", "On screen: " + i.onScreen));
      const evid = Array.isArray(i.evidence) ? i.evidence : (i.evidence ? [i.evidence] : []);
      if (evid.length) { const d = el("details"); d.open = true; d.append(el("summary", null, "Evidence from this week's research")); const ul = el("ul"); ul.style.margin = "4px 0"; ul.style.paddingLeft = "18px"; evid.forEach(x => ul.append(el("li", "small", String(x)))); d.append(ul); c.append(d); }
      if (i.formatted) { const d = el("details"); d.open = true; d.append(el("summary", null, "Script")); d.append(mdBlock(i.formatted)); c.append(d); }
      else if (Array.isArray(i.scenes) && i.scenes.length) { const d = el("details"); d.open = false; d.append(el("summary", null, `Scenes (${i.scenes.length}${i.length ? " · ~" + i.length + "s" : ""}${i.hookFamily ? " · " + i.hookFamily : ""})`));
        const w = el("div"); w.style.display = "grid"; w.style.gap = "10px"; w.style.marginTop = "8px";
        i.scenes.forEach((sc, n) => { const b = el("div"); b.style.borderLeft = "2px solid var(--line2)"; b.style.paddingLeft = "10px";
          b.append(el("div", "label", `Scene ${n + 1} · ${sc.label || ""}${sc.time ? " · " + sc.time : ""}`)); b.append(el("div", null, sc.line || "")); if (sc.delivery) b.append(el("div", "small", sc.delivery)); w.append(b); });
        if (Array.isArray(i.hooksToTest) && i.hooksToTest.length) { w.append(el("div", "label", "Hooks to test")); const ul = el("ul"); ul.style.margin = "0"; ul.style.paddingLeft = "18px"; i.hooksToTest.forEach(h => ul.append(el("li", null, h))); w.append(ul); }
        if (i.caption) { w.append(el("div", "label", "Caption")); w.append(el("div", "small", i.caption)); }
        d.append(w); c.append(d); }
      else if (i.script) { const d = el("details"); d.append(el("summary", null, t.cfg.id === "opps" ? "How to do it" : t.cfg.id === "lab" ? "How to build it" : t.cfg.id === "repos" ? "How to set it up" : t.cfg.id === "youtube" ? "Production notes" : "Full script")); d.append(el("div", "script", i.script)); c.append(d); }
      if (Array.isArray(i.scenes) && i.scenes.length && i.script) { const d = el("details"); d.append(el("summary", null, "Copy full script")); d.append(el("div", "script", i.script)); c.append(d); }
      if (i.swarm) c.append(swarmBlock(i.swarm, true));
      if (Array.isArray(i.sources) && i.sources.length) { const s = el("div", "sources"); i.sources.forEach(x => { const u = safeUrl(x.url); if (u) { const a = el("a", null, "↗ " + (x.title || "source")); a.href = u; a.target = "_blank"; a.rel = "noopener"; s.append(a); } }); c.append(s); }
      const act = el("div", "row"); const { status: st, queued } = effectiveStatus(i); const btns = [];
      const add = (l, a, cls) => { const b = el("button", "btn " + (cls || ""), l); b.onclick = () => decide(a, t, i, btns); btns.push(b); act.append(b); };
      if (queued) act.append(el("span", "pill s-ok", "Saved"));
      if (st === "pending") { add("Approve", "approve", "primary"); add("Skip", "skip"); }
      else if (st === "approved") { add("I did it", "done", "primary"); add("Skip", "skip"); }
      else if (st === "done") add("Not done yet", "undone");
      else add("Back to review", "review");
      if (i.buildPrompt) { const m = el("button", "btn", "Copy build prompt"); m.onclick = async () => { try { await navigator.clipboard.writeText(i.buildPrompt); toast("Copied. Paste it where its first line says."); } catch { const ta = el("textarea"); ta.value = i.buildPrompt; ta.style.width = "100%"; ta.rows = 6; c.append(ta); ta.select(); toast("Select and copy the text below."); } }; act.append(m); }
      if (t.cfg.id === "youtube" && (st === "pending" || st === "approved")) { const m = el("button", "btn", "Copy 'make it' prompt"); m.onclick = async () => { const txt = makeItPrompt(t, i); try { await navigator.clipboard.writeText(txt); toast("Copied. Paste it into Claude to make this video."); } catch { const ta = el("textarea"); ta.value = txt; ta.style.width = "100%"; ta.rows = 5; c.append(ta); ta.select(); toast("Select and copy the text below."); } }; act.append(m); }
      act.append(el("span", "small", ago(i.createdAt))); c.append(act); body.append(c); });
    if (!LS.get("hq.ghToken")) { const b = el("button", "btn", "Connect GitHub so buttons save by themselves"); b.onclick = () => openSettings(); body.append(b); }
  }
  function mdBlock(src) {
    const box = el("div", "script"); box.style.whiteSpace = "normal"; box.style.lineHeight = "1.55";
    const inline = (txt) => { const span = el("span"); const parts = String(txt).split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
      parts.forEach(p => { if (/^\*\*[^*]+\*\*$/.test(p)) span.append(el("strong", null, p.slice(2, -2))); else if (/^\*[^*]+\*$/.test(p)) span.append(el("em", null, p.slice(1, -1))); else if (p) span.append(document.createTextNode(p)); }); return span; };
    let ul = null;
    String(src).split(/\r?\n/).forEach(line => { const l = line.trimEnd();
      if (/^\s*[-*] /.test(l)) { if (!ul) { ul = el("ul"); ul.style.margin = "4px 0"; ul.style.paddingLeft = "18px"; box.append(ul); } const li = el("li"); li.append(inline(l.replace(/^\s*[-*] /, ""))); ul.append(li); return; }
      ul = null;
      if (!l.trim()) { const sp = el("div"); sp.style.height = "8px"; box.append(sp); return; }
      if (/^>\s?/.test(l)) { const q = el("div"); q.style.borderLeft = "3px solid var(--accent, #888)"; q.style.padding = "2px 0 2px 10px"; q.style.margin = "2px 0"; q.style.fontSize = "15px"; q.append(inline(l.replace(/^>\s?/, ""))); box.append(q); return; }
      if (/^#{1,4} /.test(l)) { const h = el("div"); h.style.fontWeight = "700"; h.style.marginTop = "6px"; h.append(inline(l.replace(/^#{1,4} /, ""))); box.append(h); return; }
      const d = el("div"); d.append(inline(l)); box.append(d); });
    return box;
  }
  function swarmBlock(w, compact) {
    const d = el("details"); d.open = !compact; d.append(el("summary", null, `100-person test${w.score != null ? " · " + w.score + "/10" : ""}${w.support ? " · " + w.support.for + "% for" : ""}`));
    const b = el("div"); b.style.display = "grid"; b.style.gap = "8px"; b.style.marginTop = "8px";
    if (w.verdict) b.append(el("div", "why", w.verdict));
    if (w.support) { const bar = el("div"); bar.style.display = "flex"; bar.style.height = "8px"; bar.style.borderRadius = "4px"; bar.style.overflow = "hidden";
      [["for", "var(--good)"], ["undecided", "var(--line2)"], ["against", "var(--bad)"]].forEach(([k, col]) => { const x = el("div"); x.style.width = (w.support[k] || 0) + "%"; x.style.background = col; bar.append(x); });
      b.append(bar); b.append(el("div", "small", `${w.support.for || 0}% for · ${w.support.undecided || 0}% undecided · ${w.support.against || 0}% against`)); }
    (w.groups || []).forEach(g => { const r = el("div"); r.style.borderLeft = "2px solid var(--line2)"; r.style.paddingLeft = "10px";
      r.append(el("div", "label", `${g.name}${g.for != null ? " · " + g.for + "% for" : ""}`)); if (g.quote) r.append(el("div", null, `"${g.quote}"${g.username ? " — " + g.username : ""}`)); b.append(r); });
    const list = (title, arr) => { if (!Array.isArray(arr) || !arr.length) return; b.append(el("div", "label", title)); const ul = el("ul"); ul.style.margin = "0"; ul.style.paddingLeft = "18px"; arr.forEach(x => ul.append(el("li", null, x))); b.append(ul); };
    list("What they liked", w.topPraise); list("Objections", w.topObjections); list("Fixes to win them over", w.fixes);
    if (w.changedMinds) { b.append(el("div", "label", "What changed minds")); b.append(el("div", "small", w.changedMinds)); }
    if (w.limits) b.append(el("div", "small", w.limits));
    d.append(b); return d;
  }
  function vSwarm(t, body) {
    const ws = t.state.swarms || [];
    if (!ws.length) { body.append(empty("No swarm tests yet", "Each run, 100 simulated people (investors, customers, skeptics, marketers, everyday users) debate the team's top idea. Results show up here.")); return; }
    ws.forEach(w => { const c = el("div", "card"); c.append(el("div", "label", (w.date || ago(w.createdAt)))); c.append(el("h3", null, w.idea || "Idea")); c.append(swarmBlock(w, false)); body.append(c); });
  }
  function vLeads(t, body) {
    const st = t.state, fl = st.formatLeads || [], tl = Object.fromEntries(Object.entries(st.teamLeads || {}).filter(([k]) => !(M.teams[k] && M.teams[k].cfg.paused)));
    if (!fl.length && !Object.keys(tl).length) { body.append(empty("No leads yet", "Every morning the Lab hunts for what's winning right now and sends leads to each team. Each team's R&D Liaison uses them and reports back.")); return; }
    const yst = (M.teams.youtube && M.teams.youtube.state) || {};
    const bases = Object.values((yst.lineup && yst.lineup.channels) || {}).flatMap(a => Array.isArray(a) ? a : []).map(v => String((v && v.basis) || "")).filter(Boolean);
    const skips = ((yst.labFeedback && yst.labFeedback.skipped) || []).map(String);
    const useBadge = (x) => { const ev = x.example || {}, name = x.name || "";
      const hit = s => s && bases.some(b => b.includes(s));
      if (hit(ev.title) || hit(ev.creator)) return el("span", "pill s-ok lead-use", "Used in lineup");
      const sk = name && skips.find(s => s.startsWith(name));
      if (sk) { const why = sk.slice(name.length).replace(/^\s*[:\-–—]\s*/, "").trim(); return el("span", "pill s-waiting lead-use", why ? "Skipped: " + why : "Skipped"); }
      return el("span", "pill s-off lead-use", "Not used yet"); };
    const leadCard = (x, badge) => { const c = el("div", "shot"); const ev = x.example || x.evidence || {}; const u = safeUrl(ev.url);
      c.append(el("div", "t", x.name || x.title || "Lead")); if (badge) c.append(useBadge(x)); const m = [x.channel, x.kind, ev.creator, ev.views || ev.metric, ev.vsAvg].filter(Boolean).join(" · "); if (m) c.append(el("div", "m", m));
      if (x.what || x.why) c.append(el("p", null, x.what || x.why)); if (x.howToMake || x.howToUse) c.append(el("div", "small", "How: " + (x.howToMake || x.howToUse)));
      if (u) { const a = el("a", null, "↗ " + (ev.title || "Example")); a.href = u; a.target = "_blank"; a.rel = "noopener"; c.append(a); } return c; };
    if (fl.length) { const c = el("div", "card"); c.append(el("div", "label", "New YouTube formats · to the YouTube team")); fl.forEach(x => c.append(leadCard(x, true))); body.append(c); }
    const label = { tiktok: "TikTok", youtube: "YouTube", linkedai: "LinkedAI", growth: "Growth Architect", opps: "AI Opportunities" };
    Object.entries(tl).forEach(([team, arr]) => { if (!Array.isArray(arr) || !arr.length) return; const c = el("div", "card"); c.append(el("div", "label", "To " + (label[team] || team)));
      arr.forEach(x => c.append(leadCard(x)));
      const fb = (M.teams[team] && M.teams[team].state && M.teams[team].state.labFeedback) || null;
      if (fb) c.append(el("div", "small", "Team feedback: used " + ((fb.used || []).length) + ", skipped " + ((fb.skipped || []).length) + (fb.request ? " · wants: " + fb.request : "")));
      body.append(c); });
  }
  function vReview(t, body) {
    const r = t.state.review;
    if (!r) { body.append(empty("No review yet", "The Performance Reviewer compares your best and worst recent videos on its next run and says why.")); return; }
    const top = el("div", "card brief"); top.append(el("div", "label", "Performance review · " + (r.date || ago(r.createdAt))));
    if (r.headline) top.append(el("h3", null, r.headline)); if (r.summary) top.append(el("div", "why", r.summary)); body.append(top);
    const list = (title, arr, cls) => { if (!Array.isArray(arr) || !arr.length) return; const c = el("div", "card"); c.append(el("div", "label", title));
      arr.forEach(v => { const s = el("div", "shot"); const u = safeUrl(v.url); const a = el(u ? "a" : "div", "t", v.title || ""); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; } s.append(a);
        const m = [v.channel, v.views != null ? fmt(v.views) + " views" : null, v.avgViewPct != null ? v.avgViewPct + "% watched" : null, v.vsAvg].filter(Boolean).join(" · "); if (m) { const mm = el("div", "m", m); if (cls) mm.style.color = cls; s.append(mm); }
        if (v.why) s.append(el("p", null, v.why)); c.append(s); }); body.append(c); };
    list("What worked", r.winners, "var(--good)"); list("What didn't", r.losers, "var(--bad)");
    const bullets = (title, arr) => { if (!Array.isArray(arr) || !arr.length) return; const c = el("div", "card brief"); c.append(el("div", "label", title)); const ul = el("ul"); arr.forEach(x => ul.append(el("li", null, typeof x === "string" ? x : (x.text || JSON.stringify(x))))); c.append(ul); body.append(c); };
    bullets("Patterns", r.patterns); bullets("Do more of", r.doMore); bullets("Stop doing", r.stopDoing); bullets("Suggested skill updates", r.skillSuggestions);
  }
  function vCompetitors(t, body) {
    const cs = t.state.competitors || [];
    if (!cs.length) { body.append(empty("No competitor intel yet", "Competitor Watch fills this with what your competitors post, how many views they get, how they advertise and how they grew.")); return; }
    if (t.state.competitorsUpdated) body.append(el("div", "small", "Updated " + ago(t.state.competitorsUpdated)));
    cs.forEach(x => { const c = el("div", "card"); const r = el("div", "row between"); const u = safeUrl(x.url); const h = el(u ? "a" : "h3", u ? "t" : null, x.name || "Competitor");
      if (u) { h.href = u; h.target = "_blank"; h.rel = "noopener"; h.style.fontWeight = "600"; h.style.fontSize = "16px"; h.style.color = "var(--fg)"; } r.append(h); if (x.price) r.append(el("span", "pill s-idle", x.price)); c.append(r);
      if (x.oneLiner) c.append(el("div", "why", x.oneLiner));
      const sec = (label, txt) => { if (!txt) return; c.append(el("div", "label", label)); c.append(el("div", null, txt)); };
      sec("How they grew", x.howTheyGrew); sec("Ad strategy", x.adStrategy); sec("Content strategy", x.contentStrategy);
      if (Array.isArray(x.topContent) && x.topContent.length) { c.append(el("div", "label", "Their top content")); x.topContent.forEach(v => { const s = el("div", "shot"); const uu = safeUrl(v.url); const a = el(uu ? "a" : "div", "t", v.title || v.platform || "Post"); if (uu) { a.href = uu; a.target = "_blank"; a.rel = "noopener"; } s.append(a);
        const m = [v.platform, v.views != null ? (typeof v.views === "number" ? fmt(v.views) : v.views) + " views" : null, v.date].filter(Boolean).join(" · "); if (m) s.append(el("div", "m", m)); if (v.whyItWorked) s.append(el("p", null, v.whyItWorked)); c.append(s); }); }
      if (Array.isArray(x.ads) && x.ads.length) { c.append(el("div", "label", "Ads running")); x.ads.forEach(v => { const s = el("div", "shot"); const uu = safeUrl(v.url); const a = el(uu ? "a" : "div", "t", v.hook || v.title || "Ad"); if (uu) { a.href = uu; a.target = "_blank"; a.rel = "noopener"; } s.append(a); const m = [v.platform, v.running].filter(Boolean).join(" · "); if (m) s.append(el("div", "m", m)); if (v.notes) s.append(el("p", null, v.notes)); c.append(s); }); }
      if (x.lessonForUs) { const l = el("div", "hook", x.lessonForUs); c.append(l); }
      body.append(c); });
  }
  /* LinkedAI Cheap Growth: weekly plan from small hourly research chunks. Omar's record lives in cheapGrowthTried (only he writes it). */
  function vCheapGrowth(t, body) {
    const P = t.state.cheapGrowth, tried = t.state.cheapGrowthTried || [], store = t.state.cheapGrowthStore || [];
    body.append(el("div", "why", "Cheap and free ways to get LinkedAI known beyond your TikTok. Research runs one small chunk an hour on Saturday and Sunday mornings, and the plan is put together Sunday at 12:41 PM. Nothing posts or spends by itself: you copy the post, do it, then tell it how it went."));
    if (!P) { body.append(empty("No plan yet", "The first research chunks run Saturday from 3 AM and the first plan shows up Sunday afternoon.")); return; }
    const head = el("div", "card brief"); head.append(el("div", "label", "Week of " + P.date)); if (P.headline) head.append(el("h3", null, P.headline)); if (P.summary) head.append(el("div", "why", P.summary));
    const spent = tried.reduce((n, x) => n + (Number(x.spent) || 0), 0), total = (P.budget && P.budget.total) || 50;
    const kp = el("div", "row"); kp.style.gap = "8px"; kp.style.flexWrap = "wrap";
    kp.append(el("span", "pill s-" + (spent > total ? "error" : "ok"), `$${spent.toFixed(2)} of $${total} spent`));
    const s0 = store[0], s1 = store[1];
    if (s0 && s0.users != null) kp.append(el("span", "pill s-idle", `${s0.users} store users` + (s1 && s1.users != null ? ` (${s0.users - s1.users >= 0 ? "+" : ""}${s0.users - s1.users} this week)` : "")));
    if (s0 && s0.rating) kp.append(el("span", "pill s-idle", `${s0.rating} stars · ${s0.ratings || 0} ratings`));
    if (P.research) kp.append(el("span", "pill s-idle", `research ${P.research.chunks}/${P.research.of} chunks`));
    head.append(kp); body.append(head);
    const byId = {}; (P.methods || []).forEach(m => byId[m.id] = m);
    const last = id => tried.find(x => x.id === id);
    const copyBtn = (txt, holder) => { const b = el("button", "btn", "Copy post"); b.onclick = async () => { try { await navigator.clipboard.writeText(txt); toast("Copied. Paste it where it says."); } catch { const ta = el("textarea"); ta.value = txt; ta.rows = 6; ta.style.width = "100%"; holder.append(ta); ta.select(); toast("Select and copy the text below."); } }; return b; };
    const record = async (m, status, spentV, result, btns) => {
      if (!LS.get("hq.ghToken")) { openSettings("Connect GitHub once so your buttons save by themselves."); return; }
      btns.forEach(b => b.disabled = true); toast("Saving…");
      try { const now = new Date().toISOString().replace(/\.\d+Z$/, "Z");
        const st = await commitState("linkedai", s2 => { s2.cheapGrowthTried = [{ id: m.id, name: m.name, status, spent: Number(spentV) || 0, result: String(result || "").slice(0, 300), at: now }, ...(s2.cheapGrowthTried || [])].slice(0, 60);
          s2.log = [{ t: now, agent: "Omar", msg: (status === "skipped" ? "Skipped " : "Tried ") + m.name + (result ? ": " + result : "") }, ...(s2.log || [])].slice(0, 100); }, "Omar: cheap growth " + status + " " + m.id);
        t.state.cheapGrowthTried = st.cheapGrowthTried; toast(status === "skipped" ? "Saved · it won't be picked again" : "Saved · next week's plan builds on it"); renderPanel();
      } catch (e) { btns.forEach(b => b.disabled = false); toast(e.message === "access" ? "Token can't write to agent-hq." : e.message === "busy" ? "An agent was saving at the same moment. Try again." : "Couldn't save. Try again."); }
    };
    const card = (m, full) => {
      const c = el("div", "card"); const r = el("div", "row between"); r.append(el("h3", null, m.name)); r.append(el("span", "pill s-" + (m.needsYes ? "waiting" : "ok"), (m.cost || ("$" + (m.costUSD || 0))) + (m.needsYes ? " · needs your yes" : ""))); c.append(r);
      const meta = [m.channel, m.timeMinutes ? m.timeMinutes + " min" : null, m.score ? "score " + m.score + "/10" : null].filter(Boolean).join(" · "); if (meta) c.append(el("div", "small", meta));
      if (m.expected) { c.append(el("div", "label", "Expected")); c.append(el("div", null, m.expected)); }
      if (m.why) c.append(el("div", "why", m.why));
      const L = last(m.id); if (L) c.append(el("div", "hook", (L.status === "skipped" ? "You skipped this" : "You tried this") + " " + ago(L.at) + (L.result ? ": " + L.result : "")));
      const fu = (P.followUps || []).find(f => f.id === m.id); if (fu && fu.advice) c.append(el("div", "hook", "Next: " + fu.advice));
      const inner = full ? c : el("details"); if (!full) { inner.append(el("summary", null, "Steps and ready post")); c.append(inner); }
      if (Array.isArray(m.steps) && m.steps.length) { inner.append(el("div", "label", "Steps")); const ol = el("ol"); m.steps.forEach(x => ol.append(el("li", null, String(x)))); inner.append(ol); }
      if (m.rules) { inner.append(el("div", "label", "Rules to respect")); inner.append(el("div", "small", m.rules)); }
      const p = m.post || {}; if (p.text) { inner.append(el("div", "label", "Ready to paste" + (p.where ? " · " + p.where : ""))); if (p.title) inner.append(el("div", "hook", p.title));
        const pre = el("div", "card"); pre.style.whiteSpace = "pre-wrap"; pre.style.fontSize = "13.5px"; pre.textContent = p.text; inner.append(pre); inner.append(copyBtn((p.title ? p.title + "\n\n" : "") + p.text, inner)); }
      if ((m.links || []).length) { const s = el("div", "sources"); m.links.forEach(x => { const u = safeUrl(x.url); if (u) { const a = el("a", null, "↗ " + (x.title || "link")); a.href = u; a.target = "_blank"; a.rel = "noopener"; s.append(a); } }); inner.append(s); }
      const act = el("div", "row"); act.style.gap = "8px"; act.style.flexWrap = "wrap"; act.style.marginTop = "8px";
      const sp = el("input"); sp.className = "tokin"; sp.placeholder = "$ spent"; sp.type = "number"; sp.min = "0"; sp.step = "0.01"; sp.style.width = "90px"; if (!m.costUSD) sp.value = "0";
      const res = el("input"); res.className = "tokin"; res.placeholder = "How did it go? (e.g. 4 installs, post removed)"; res.maxLength = 300; res.style.flex = "1"; res.style.minWidth = "180px";
      const b1 = el("button", "btn primary", "I did it"), b2 = el("button", "btn", "Skip");
      b1.onclick = () => { if (m.needsYes && !(Number(sp.value) >= 0 && sp.value !== "")) { toast("Type what you spent (0 if nothing)."); return; } record(m, "tried", sp.value, res.value.trim(), [b1, b2]); };
      b2.onclick = () => record(m, "skipped", 0, res.value.trim(), [b1, b2]);
      act.append(sp, res, b1, b2); c.append(act);
      return c;
    };
    body.append(el("div", "label", "Do these 3 this week"));
    (P.thisWeek || []).forEach(id => byId[id] && body.append(card(byId[id], true)));
    const rest = (P.methods || []).filter(m => !(P.thisWeek || []).includes(m.id));
    if (rest.length) { body.append(el("div", "label", "Everything else, ranked")); rest.forEach(m => body.append(card(m, false))); }
    if (tried.length) { const c = el("div", "card"); c.append(el("div", "label", "What you tried")); const ul = el("ul", "log");
      tried.slice(0, 30).forEach(x => { const li = el("li"); li.append(el("time", null, (x.at || "").slice(0, 10))); li.append(el("span", null, `${x.status === "skipped" ? "Skipped" : "Tried"} ${x.name}${x.spent ? " · $" + Number(x.spent).toFixed(2) : ""}${x.result ? " · " + x.result : ""}`)); ul.append(li); });
      c.append(ul); body.append(c); }
    if (P.research && (P.research.missing || []).length) body.append(el("div", "small", "Still researching: " + P.research.missing.join(", ")));
  }
  function vLineup(t, body) {
    ideaLine(t, body);
    const L = t.state.lineup; const sub0 = L && L.channels ? Object.keys(L.channels) : [];
    if (!sub0.length) { body.append(empty("No lineup yet", "Every morning the team plans the day: Bounce Theory 24 Shorts + longs, Ambient Escape 15 Shorts + 2 longs.")); return; }
    statSel = sub0.includes(statSel) ? statSel : sub0[0];
    const sub = el("div", "subtabs"); sub0.forEach(ch => { const b = el("button", null, `${ch} ${(L.channels[ch] || []).length}`); b.setAttribute("aria-pressed", String(statSel === ch)); b.onclick = () => { statSel = ch; renderPanel(); }; sub.append(b); }); body.append(sub);
    { const SLUG = { "Bounce Theory": "bounce-theory", "Ambient Escape": "ambient-escape" }, SKILL = { "Bounce Theory": "bounce-theory-videos", "Ambient Escape": "ambient-escape-videos" };
      const chans = sub0.filter(ch => SLUG[ch]);
      const urlOf = ch => `https://raw.githubusercontent.com/${CFG.repo}/main/data/youtube/batch/${SLUG[ch]}.md`;
      const part = (ch, n) => { const longs = (L.channels[ch] || []).filter(v => v.kind === "Long" && v.footage).map(v => `${v.slot} = ${v.footage}`);
        return `${n}. ${ch} (${(L.channels[ch] || []).length} videos) with my ${SKILL[ch]} skill. Plan: ${urlOf(ch)}\n(If you can't open it, run: curl -sL "${urlOf(ch)}")\n` +
          (longs.length ? `   The long videos MUST loop the real downloaded clips from that file (${longs.join(", ")}). Never generate or draw scenes for them. Download the clips first and list them to me before rendering.\n` : "") +
          (ch === "Bounce Theory" ? `   Every video MUST visibly use its "Today's twist" (frame, colours, counts, rules, melody). Never re-render a format with its default settings or reuse an old render. Compare each contact sheet with that format's last upload and redo any that look the same.\n` : ""); };
      const txt = `Run today's YouTube batch for both channels. Follow CLAUDE.md exactly, from step 1 to the final report.\n\n` +
        chans.map((ch, i) => part(ch, i + 1)).join("\n") +
        `\nYou are on my laptop: render, check, upload, mark Agent HQ and clean up yourself. Don't hand me commands.`;
      const row = el("div", "row"); row.style.gap = "8px"; row.style.flexWrap = "wrap"; row.style.margin = "6px 0 10px";
      const todayStr = new Date().toLocaleDateString("en-CA");
      if (L.date && L.date !== todayStr) body.append(empty("This lineup is old (" + L.date + ")", "The YouTube team hasn't planned today yet, so these videos were probably already made. Don't paste the prompt until today's plan shows up."));
      body.append(el("div", "small", "Planned " + (L.date || ago(L.createdAt)) + " · one prompt sets up both channels · your laptop renders them"));
      const b = el("button", "btn primary", "Copy Claude Code batch prompt (both channels)");
      b.onclick = async () => { try { await navigator.clipboard.writeText(txt); toast("Copied. Double-click RUN DAILY BATCH.bat in YOUTUBE HQ, or paste this into Claude Code there."); } catch { const ta = el("textarea"); ta.value = txt; ta.rows = 7; ta.style.width = "100%"; row.after(ta); ta.select(); toast("Select and copy the text below."); } };
      row.append(b);
      if (SLUG[statSel]) { const a = el("a", "btn", "Open " + statSel + " batch file"); a.href = urlOf(statSel).replace("raw.githubusercontent.com", "github.com").replace("/main/", "/blob/main/"); a.target = "_blank"; a.rel = "noopener"; row.append(a); }
      body.append(row); }
    const c = el("div", "card"); (L.channels[statSel] || []).forEach(v => { const r = el("div", "vid");
      const tt = el("span", "t", (v.slot || "") + "  " + (v.title || "")); tt.title = v.title || ""; r.append(tt, el("span", "n", v.kind || ""));
      r.append(el("span", "m", [v.format, v.note].filter(Boolean).join(" · ")), el("span", "m", v.basis ? "↳ " + v.basis : ""), el("span", "m", [v.newIdea ? "★ new" : "", v.footage ? "🎞 " + v.footage : ""].filter(Boolean).join("  "))); c.append(r); });
    body.append(c);
  }
  /* Inspo inbox: Omar drops a link or video; every 3 days the server builds a template + sample; he approves or rejects. */
  async function commitInspo(mutate, msg) {
    const path = "contents/data/youtube/inspo.json";
    for (let attempt = 0; attempt < 3; attempt++) {
      const r = await fetch(`https://api.github.com/repos/${CFG.repo}/${path}?ref=main&t=${Date.now()}`, { cache: "no-store", headers: { Authorization: "Bearer " + LS.get("hq.ghToken"), Accept: "application/vnd.github+json" } });
      if (r.status === 401) throw new Error("token");
      let box = { items: [] }, sha;
      if (r.ok) { const f = await r.json(); sha = f.sha; try { box = JSON.parse(b64ToText(f.content)) || box; } catch {} } else if (r.status !== 404) throw new Error("http " + r.status);
      box.items = box.items || []; mutate(box);
      const put = await gh(path, { method: "PUT", body: JSON.stringify({ message: "Omar: " + msg, content: textToB64(JSON.stringify(box, null, 1) + "\n"), ...(sha ? { sha } : {}), branch: "main" }) });
      if (put.ok) return box; if (put.status !== 409 && put.status !== 422) throw new Error("http " + put.status);
    }
    throw new Error("busy");
  }
  async function uploadInspoFile(file, id) {
    if (file.size > 60e6) throw new Error("big");
    const data = await new Promise((ok, no) => { const fr = new FileReader(); fr.onload = () => ok(String(fr.result).split(",")[1]); fr.onerror = no; fr.readAsDataURL(file); });
    const ext = (file.name.split(".").pop() || "mp4").toLowerCase().replace(/[^a-z0-9]/g, "") || "mp4";
    const path = `data/youtube/inspo_files/${id}.${ext}`;
    const put = await gh("contents/" + path, { method: "PUT", body: JSON.stringify({ message: "Omar: inspo video " + id, content: data, branch: "main" }) });
    if (!put.ok) throw new Error("http " + put.status); return path;
  }
  function inspoSave(t, mutate, msg, done) {
    return async () => {
      if (!LS.get("hq.ghToken")) { openSettings("Connect GitHub once so the Inspo inbox can save."); return; }
      toast("Saving…");
      try { t.inspo = await commitInspo(mutate, msg); toast(done); renderPanel(); }
      catch (e) { toast(e.message === "token" ? "GitHub token expired: open settings" : e.message === "big" ? "Video is over 60 MB: trim it first" : "Couldn't save, try again"); }
    };
  }
  function inspoPrompt(items) {
    const RAW = "https://raw.githubusercontent.com/omarjaradat2006-sudo/agent-hq/main/";
    const head = `Inspo build for Bounce Theory / Ambient Escape (from Agent HQ, ${new Date().toLocaleDateString("en-CA")}).
Use the inspo-builder skill. If it isn't installed, first read it from the repo: https://github.com/omarjaradat2006-sudo/agent-hq/blob/main/skills/inspo-builder/SKILL.md and follow it exactly.

Build EVERY video below into a real template on the server's Engine 2 (Python: Skia drawing + pymunk physics + numpy + synth audio, Kokoro voice for narration) that looks and sounds like its inspiration: same idea, energy, pacing, colours and sound, not a copy. Study each video frame by frame (contact sheets), write the module in agent-hq/data/youtube/inspo_builds/ (staging), render and compare side by side until it matches, add a sample + set the card to "built" in data/youtube/inspo.json, then push to main. Nothing posts until I approve the sample on Agent HQ. Don't stop to ask me; finish with a short table of what you built.
`;
    const body = items.map((it, k) => { const a = it.analysis || {};
      return `
=== VIDEO ${k + 1}  (id ${it.id}, channel: ${it.channel || "Bounce Theory"}) ===
Inspiration video (download THIS file, it's in the repo): ${it.file ? RAW + it.file : "(not saved yet: try the link)"}
Original link: ${it.link || "-"}
What I like about it: ${it.note || "-"}${it.rejectNote ? `\nLast build was wrong, fix this: ${it.rejectNote}` : ""}
Make sure it looks like: ${a.summary || "(study the video)"}
Server breakdown (Gemini watched it with sound):
- Idea / physics: ${a.physics || "-"}
- Hook (first 2 s): ${a.hook || "-"}
- Pacing / ending: ${a.pacing || "-"}
- Colours: ${a.colours || "-"}
- Sound: ${a.sound || "-"}
- Length: ${a.length_s || "?"} s
- Graphics it needs: ${(a.graphics || []).join(", ") || "-"}
- Build notes: ${a.spec || "-"}`; }).join("\n");
    return head + body + "\n";
  }
  function copyText(txt, c, msg) {
    return async () => { try { await navigator.clipboard.writeText(txt); toast(msg); } catch { const ta = el("textarea"); ta.value = txt; ta.rows = 8; ta.style.width = "100%"; c.append(ta); ta.select(); toast("Select and copy the text below."); } };
  }
  function vInspo(t, body) {
    const box = t.inspo || { items: [] }; const all = [...(box.items || [])].sort((a, b) => (b.addedAt || "").localeCompare(a.addedAt || ""));
    const WAIT = ["new", "analyzed", "needs_upload", "failed", "rejected", "ready", "building"];
    const waiting = all.filter(i => WAIT.includes(i.status) && (i.link || i.file));
    const add = el("div", "card brief"); add.append(el("div", "label", "Inspo inbox"));
    add.append(el("div", "why", "Drop a TikTok/Instagram link or the video. The server watches it and writes a breakdown (every 3 days, 2:47 PM). Then copy the build prompt into Claude Code on your laptop: it builds each video and puts a sample here. Nothing posts until you approve it: Approve = it joins the next morning's batch; Needs fixes = it goes back into the build prompt with your note."));
    const link = el("input"); link.placeholder = "Paste a TikTok / Instagram / YouTube link"; link.style.width = "100%";
    const file = el("input"); file.type = "file"; file.accept = "video/*";
    const ch = el("select"); ["Bounce Theory", "Ambient Escape"].forEach(c => { const o = el("option", null, c); o.value = c; ch.append(o); });
    const note = el("input"); note.placeholder = "What you like about it (optional)"; note.style.width = "100%";
    const go = el("button", "btn primary", "Add to inbox");
    go.onclick = async () => {
      if (!link.value.trim() && !file.files[0]) { toast("Paste a link or pick a video."); return; }
      if (!LS.get("hq.ghToken")) { openSettings("Connect GitHub once so the Inspo inbox can save."); return; }
      const id = "in-" + new Date().toISOString().slice(0, 10).replace(/-/g, "") + "-" + Math.random().toString(36).slice(2, 6);
      go.disabled = true; toast(file.files[0] ? "Uploading the video…" : "Saving…");
      try {
        const path = file.files[0] ? await uploadInspoFile(file.files[0], id) : null;
        t.inspo = await commitInspo(b => b.items.push({ id, channel: ch.value, link: link.value.trim() || null, file: path, note: note.value.trim() || null, addedAt: new Date().toISOString().replace(/\.\d+Z$/, "Z"), status: "new" }), "inspo " + id);
        toast("Added to the inbox."); renderPanel();
      } catch (e) { go.disabled = false; toast(e.message === "token" ? "GitHub token expired: open settings" : e.message === "big" ? "Video is over 60 MB: trim it first" : "Couldn't save, try again"); }
    };
    [link, file, ch, note, go].forEach(x => add.append(x));
    if (waiting.length) {
      const row = el("div", "row"); const all1 = el("button", "btn primary", `Copy build prompt for all ${waiting.length} waiting`);
      all1.onclick = copyText(inspoPrompt(waiting), add, "Copied. Paste it into Claude Code (opened in Downloads\\YOUTUBE HQ)."); row.append(all1); add.append(row);
      const un = waiting.filter(i => !i.analysis).length;
      if (un) add.append(el("div", "small", `${un} of them have no server breakdown yet: Claude studies those from scratch (fine), or wait for the server's next run.`));
    }
    body.append(add);
    const LBL = { new: "Waiting: copy the build prompt", analyzed: "Breakdown ready: copy the build prompt", building: "Server is reading it…", needs_upload: "Link blocked on the server: Claude can still download it, or upload the file", ready: "Waiting: copy the build prompt", failed: "Waiting: copy the build prompt", rejected: "Needs fixes: copy the build prompt", built: "Built: watch the sample (sound on), then approve or send back", done: "Live", live: "Live", approved: "Approved: goes live in the next morning's batch" };
    const shown = all.filter(i => !["done", "live"].includes(i.status));
    if (!shown.length) { body.append(empty("Inbox clear", all.length ? "Everything you added is built and approved." : "Add your first inspo video above.")); return; }
    shown.forEach(it => {
      const c = el("article", "card"); const a = it.analysis || {};
      c.append(el("h3", null, a.summary || it.note || it.link || it.id));
      c.append(el("div", "small", [it.channel, LBL[it.status] || it.status, it.template ? "template " + it.template : null, it.addedAt ? "added " + ago(it.addedAt) : null].filter(Boolean).join(" · ")));
      if (it.link) { const l = el("a", null, "Original link"); l.href = it.link; l.target = "_blank"; l.rel = "noopener"; c.append(l); }
      if (it.sample && it.status === "built") { const v = el("video"); v.src = ROOT + it.sample; v.controls = true; v.playsInline = true; v.preload = "metadata"; v.style.width = "100%"; v.style.maxWidth = "320px"; v.style.display = "block"; c.append(v); }
      if (it.status === "built" && it.explain) c.append(el("div", "why", it.explain));
      if ((it.graphics || []).length) c.append(el("div", "small", "Graphics: " + it.graphics.join(", ")));
      if (a.physics || a.hook) { const d = el("details"); d.append(el("summary", null, "Server breakdown")); d.append(el("div", "script", ["Idea: " + (a.physics || ""), "Hook: " + (a.hook || ""), "Pacing: " + (a.pacing || ""), "Colours: " + (a.colours || ""), "Sound: " + (a.sound || ""), "Length: " + (a.length_s || "") + " s"].join("\n"))); c.append(d); }
      if (it.status === "failed" && it.error && it.builtBy) c.append(el("div", "small", "Claude: " + it.error));
      const act = el("div", "row");
      if (it.status === "built") {
        const why = el("input"); why.placeholder = "If it needs fixes: what's wrong"; why.style.width = "100%"; c.append(why);
        const ok = el("button", "btn primary", "Approve"); ok.onclick = inspoSave(t, b => { const x = b.items.find(i => i.id === it.id); if (x) { x.status = "approved"; x.decidedAt = new Date().toISOString(); } }, "approve inspo " + it.id, "Approved: it goes live in the next morning's batch.");
        const no = el("button", "btn", "Needs fixes"); no.onclick = inspoSave(t, b => { const x = b.items.find(i => i.id === it.id); if (x) { x.status = "rejected"; x.rejectNote = why.value.trim() || "doesn't look enough like the inspiration"; x.decidedAt = new Date().toISOString(); } }, "fix inspo " + it.id, "Saved: it's back in the build prompt with your note.");
        act.append(ok, no);
      } else if (WAIT.includes(it.status) && (it.link || it.file)) {
        const one = el("button", "btn", "Copy prompt for this one"); one.onclick = copyText(inspoPrompt([it]), c, "Copied. Paste it into Claude Code."); act.append(one);
      }
      if (act.childNodes.length) c.append(act);
      body.append(c);
    });
  }
  /* WANTED LEVEL · Clip permissions: Omar joins each campaign himself, then clicks Done; the server only reads his clicks. */
  async function commitDecision(key, status, extra) {
    const path = "contents/data/youtube/wanted_decisions.json";
    for (let attempt = 0; attempt < 3; attempt++) {
      const r = await fetch(`https://api.github.com/repos/${CFG.repo}/${path}?ref=main&t=${Date.now()}`, { cache: "no-store", headers: { Authorization: "Bearer " + LS.get("hq.ghToken"), Accept: "application/vnd.github+json" } });
      if (r.status === 401) throw new Error("token");
      let st = {}, sha;
      if (r.ok) { const f = await r.json(); sha = f.sha; try { st = JSON.parse(b64ToText(f.content)) || {}; } catch { st = {}; } }
      else if (r.status !== 404) throw new Error("http " + r.status);
      st[key] = { status, at: new Date().toISOString().replace(/\.\d+Z$/, "Z"), ...(extra || {}) };
      const put = await gh(path, { method: "PUT", body: JSON.stringify({ message: `Omar: ${status} ${key}`, content: textToB64(JSON.stringify(st, null, 1) + "\n"), ...(sha ? { sha } : {}), branch: "main" }) });
      if (put.ok) return st; if (put.status !== 409 && put.status !== 422) throw new Error("http " + put.status);
    }
    throw new Error("busy");
  }
  function decideItem(t, key, status, msg, extra) {
    return async () => {
      if (!LS.get("hq.ghToken")) { openSettings("Connect GitHub once so your clicks save by themselves."); return; }
      toast("Saving…");
      try { t.dec = await commitDecision(key, status, extra); saveDecision(key, status); toast(msg); renderPanel(); }
      catch (e) { toast(e.message === "token" ? "GitHub token expired: open settings" : "Couldn't save, try again"); }
    };
  }
  function vClips(t, body) {
    const C2 = t.camp || {}; const dec = { ...(t.dec || {}) };   // clicks show at once, even before GitHub Pages republishes
    Object.entries(localDecisions()).forEach(([k, v]) => { if (Date.now() - v.at < 20 * 60e3 && (!dec[k] || Date.parse(dec[k].at) < v.at)) dec[k] = { status: v.status, at: new Date(v.at).toISOString() }; });
    const stOf = c => (dec[c.id] || {}).status || c.status || "new";
    const intro = el("div", "card brief"); intro.append(el("div", "label", "WANTED LEVEL · Clip permissions"));
    intro.append(el("div", "why", "Clipping campaigns and streamers who allow clipping. Open the link, join it yourself, then click “Done: I joined”. On its next hourly run the server adds that streamer, saves the campaign link as proof and follows the campaign's rules. Nothing is ever joined for you."));
    intro.append(el("div", "small", `Search runs ${C2.searchEvery || "once a day"} · last ${ago(C2.lastSearch)}${C2.searchNote ? " · " + C2.searchNote : ""}`));
    // campaigns Omar joined that the search didn't find: Twitch name + campaign link -> allowed on the next run
    const add = el("div", "card"); add.append(el("div", "label", "Add a campaign I joined"));
    add.append(el("div", "small", "Joined a clipping campaign that isn't listed below? Add it here. The server adds that streamer within the hour."));
    const row = el("div", "row"); const nIn = el("input"); nIn.placeholder = "Twitch name (e.g. lacy)"; const uIn = el("input"); uIn.placeholder = "Campaign link (https://…)";
    [nIn, uIn].forEach(i => { i.style.flex = "1"; i.style.minWidth = "160px"; i.style.padding = "8px"; });
    const go = el("button", "btn primary", "Add (I joined)");
    go.onclick = async () => {
      const login = (nIn.value || "").trim().toLowerCase().replace(/^.*twitch\.tv\//, "").replace(/[^a-z0-9_]/g, "");
      const url = (uIn.value || "").trim();
      if (!login || !/^https:\/\//.test(url)) { toast("Enter the Twitch name and a link starting with https://"); return; }
      await decideItem(t, "add:" + login, "joined", `Saved · ${login} gets added within the hour`, { url })();
      nIn.value = ""; uIn.value = "";
    };
    row.append(nIn, uIn, go); add.append(row); body.append(add);
    const subs = (C2.submissions || []).filter(x => (dec["sub:" + x.video] || {}).status !== "submitted");
    if (subs.length) {
      body.append(el("div", "label", "Clip links to submit for payment"));
      const c = el("div", "card"); c.append(el("div", "why", "These need submitting on the campaign page to count for payouts. This has to be done by you: Whop has no public way to submit links automatically."));
      subs.forEach(x => { const r = el("div", "row between"); const a = el("a", "t", x.title || x.url); const u = safeUrl(x.url); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; }
        const left = el("div"); left.append(a); left.append(el("div", "small", [x.streamer, x.program, x.mode === "test" ? "TEST video, don't submit" : null, x.deadline ? "submit " + (Date.parse(x.deadline) > Date.now() ? until(x.deadline) : "deadline passed") : null, x.where].filter(Boolean).join(" · ")));
        const right = el("div", "row"); const ju = safeUrl(x.join_url); if (ju) { const j = el("a", "btn", "Open campaign"); j.href = ju; j.target = "_blank"; j.rel = "noopener"; right.append(j); }
        const b = el("button", "btn primary", "Submitted"); b.onclick = decideItem(t, "sub:" + x.video, "submitted", "Saved · submitted"); right.append(b);
        r.append(left, right); c.append(r); });
      body.append(c);
    }
    const cs = C2.campaigns || [];
    if (!cs.length) { body.append(empty("No campaigns yet", "The first search runs within the hour.")); return; }
    [["new", "To look at"], ["joined", "Joined"], ["skipped", "Skipped"]].forEach(([k, lbl]) => {
      const list = cs.filter(c => stOf(c) === k); if (!list.length) return;
      body.append(el("div", "label", `${lbl} ${list.length}`));
      list.forEach(c => { const k2 = el("div", "card"); const r = el("div", "row between"); r.append(el("h3", null, `${c.streamer} · ${c.program || "clipping"}`));
        r.append(el("span", "pill s-" + (c.blocked ? "error" : k === "joined" ? (c.live ? "ok" : "waiting") : k === "skipped" ? "off" : "idle"),
          c.blocked ? "Can't use" : k === "joined" ? (c.live ? "Clipping live" : "Next run") : k === "skipped" ? "Skipped" : "New")); k2.append(r);
        k2.append(el("div", "small", [c.platform, "YouTube Shorts: " + (c.youtube_shorts || "unclear"), c.ends ? "ends " + c.ends : null, "found " + ago(c.found)].filter(Boolean).join(" · ")));
        if (c.payout) k2.append(el("div", null, "Payout: " + c.payout));
        if (c.rules) k2.append(el("div", "why", "Rules: " + c.rules));
        const extra = [c.hashtag ? "hashtag " + c.hashtag : null, c.credit ? "credit " + c.credit : null, (c.clip_min || c.clip_max) ? `clips ${c.clip_min || "?"}-${c.clip_max || "?"} s` : null].filter(Boolean);
        if (extra.length) k2.append(el("div", "small", "Server follows: " + extra.join(" · ")));
        const sub = c.submit || {}; k2.append(el("div", "small", sub.needed ? `Submit clips: ${sub.where || "on the campaign page"}${sub.within_minutes ? " within " + sub.within_minutes + " min" : ""} · ${c.submitAuto ? "automatic" : "by you"}` : "No link submitting needed"));
        if (c.blocked) k2.append(el("div", "why", c.blocked));
        const row = el("div", "row"); const u = safeUrl(c.join_url);
        if (u) { const a = el("a", "btn" + (k === "new" ? " primary" : ""), "Open link to join"); a.href = u; a.target = "_blank"; a.rel = "noopener"; row.append(a); }
        if (k !== "joined") { const b = el("button", "btn primary", "Done: I joined"); b.onclick = decideItem(t, c.id, "joined", "Saved · server adds them on its next run"); row.append(b); }
        if (k !== "skipped") { const b = el("button", "btn", "Skip"); b.onclick = decideItem(t, c.id, "skipped", "Saved · skipped"); row.append(b); }
        k2.append(row); body.append(k2); });
    });
  }
  function vShots(t, body) {
    const ft = t.state.footage || [];
    const intro = el("div", "card"); intro.append(el("h3", null, "Free stock footage"));
    intro.append(el("div", "why", "The team picks the clips each lineup needs. GitHub then finds and downloads them from Pexels (or Pixabay) automatically, so your batch has them ready. You don't film anything."));
    body.append(intro);
    if (!ft.length) { body.append(empty("No footage requested yet", "The YouTube team lists the clips it needs with each morning's lineup.")); return; }
    const label = { ready: ["ok", "Downloaded"], wanted: ["waiting", "Finding"], needs_key: ["waiting", "Needs Pixabay key"], not_found: ["error", "No match"], error: ["error", "Failed"] };
    if (ft.some(f => f.status === "needs_key")) body.append(empty("One-time setup", "Get a free API key at pixabay.com/api/docs (it shows next to “key” when you are logged in) and add it in GitHub Secrets as PIXABAY_API_KEY. Then the clips download by themselves."));
    ft.forEach(f => { const k = el("div", "card"); const r = el("div", "row between"); r.append(el("h3", null, f.query || f.file)); const [cls, txt] = label[f.status || "wanted"] || ["idle", f.status]; r.append(el("span", "pill s-" + cls, txt)); k.append(r);
      const meta = [f.file, f.for ? "for " + f.for : null, f.seconds ? f.seconds + "s" : null, f.size, f.mb ? f.mb + " MB" : null].filter(Boolean).join(" · "); k.append(el("div", "small", meta));
      if (f.credit) { const row = el("div", "sources"); const u = safeUrl(f.page); const a = el(u ? "a" : "span", null, (u ? "↗ " : "") + f.credit); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; } row.append(a); k.append(row); }
      if (f.note && f.status !== "ready") k.append(el("div", "why", f.note));
      body.append(k); });
  }
  function barChart(vals, labels, color) {
    const W = 420, H = 150, pl = 34, pb = 22, pt = 14, n = vals.length, max = Math.max(1, ...vals);
    const nice = Math.pow(10, Math.floor(Math.log10(max))); const top = Math.ceil(max / nice) * nice;
    const s = document.createElementNS(NS, "svg"); s.setAttribute("viewBox", `0 0 ${W} ${H}`); s.setAttribute("class", "chart"); s.setAttribute("role", "img");
    s.setAttribute("aria-label", "Views per video: " + vals.join(", "));
    [0, .5, 1].forEach(f => { const y = pt + (H - pt - pb) * (1 - f); sv("line", { x1: pl, x2: W, y1: y, y2: y, stroke: "#2a2442" }, s); const tx = sv("text", { x: pl - 6, y: y + 4, "text-anchor": "end", fill: "#6b6489", "font-size": 10 }, s); tx.textContent = fmt(Math.round(top * f)); });
    const bw = (W - pl - 6) / n;
    vals.forEach((v, i) => { const h = (H - pt - pb) * v / top, x = pl + 4 + i * bw, y = H - pb - h; const last = i === n - 1;
      sv("rect", { x, y, width: Math.max(3, bw - 6), height: Math.max(1, h), rx: 3, fill: color, "fill-opacity": last ? 1 : .55 }, s);
      const lt = sv("text", { x: x + (bw - 6) / 2, y: H - 7, "text-anchor": "middle", fill: "#6b6489", "font-size": 9.5 }, s); lt.textContent = labels[i] || ""; });
    return s;
  }
  function vStats(t, body) {
    const m = t.metrics || {}; if (m.status === "needs_setup" || !(m.kpis || []).length) { body.append(empty("Waiting for access", m.message || "Connect the account to see stats.")); return; }
    let kpis = m.kpis, vids = m.topVideos || [];
    const groups = [...new Set(kpis.map(k => k.label.includes(" · ") ? k.label.split(" · ")[0] : ""))].filter(Boolean);
    if (groups.length > 1) { statSel = statSel || groups[0]; const sub = el("div", "subtabs"); groups.forEach(gn => { const b = el("button", null, gn); b.setAttribute("aria-pressed", String(statSel === gn)); b.onclick = () => { statSel = gn; renderPanel(); }; sub.append(b); }); body.append(sub);
      kpis = kpis.filter(k => k.label.startsWith(statSel + " · ")); vids = vids.filter(v => (v.title || "").startsWith("[" + statSel + "]")).map(v => ({ ...v, title: v.title.replace(/^\[[^\]]+\]\s*/, "") })); }
    const k = el("div", "kpis"); kpis.forEach(x => k.append(kpi(x))); body.append(k);
    const recent = vids.slice(0, 10).reverse();
    if (recent.length > 1) { const c = el("div", "card"); c.append(el("div", "label", `Views on your last ${recent.length} videos (oldest → newest)`));
      c.append(barChart(recent.map(v => v.views || 0), recent.map(v => v.published ? new Date(v.published).toLocaleDateString([], { month: "numeric", day: "numeric" }) : ""), t.cfg.color));
      const avg = Math.round(recent.reduce((a, v) => a + (v.views || 0), 0) / recent.length); c.append(el("div", "small", `Average ${fmt(avg)} views · best ${fmt(Math.max(...recent.map(v => v.views || 0)))}`)); body.append(c); }
    if (vids.length) { const c = el("div", "card"); c.append(el("div", "label", "Recent videos"));
      vids.slice(0, 15).forEach(v => { const r = el("div", "vid"); const u = safeUrl(v.url); const a = el(u ? "a" : "span", "t", v.title || "Untitled"); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; } r.append(a, el("span", "n", fmt(v.views) + " views"));
        r.append(el("span", "m", v.published ? new Date(v.published).toLocaleDateString() : ""), el("span", "m", (v.likes != null ? fmt(v.likes) + " likes" : ""))); c.append(r); }); body.append(c); }
    body.append(el("div", "small", "Collected " + ago(m.updatedAt) + " · refreshes hourly"));
  }
  /* Viral references: real viral videos (link + views checked by the server), why each worked, and Omar's version. */
  let viralDay = 0;
  const REF_PARTS = [["hook", "Hook (first 2 seconds)"], ["pacing", "Pacing"], ["onScreenText", "On-screen text"], ["structure", "Story structure"],
    ["framing", "Camera framing"], ["emotion", "Emotion"], ["payoff", "Payoff"], ["watchedToEnd", "Why people watched to the end"], ["shared", "Why people shared it"]];
  function vViral(t, body) {
    const add = el("div", "card brief"); add.append(el("div", "label", "Send the scout a video"));
    add.append(el("div", "why", "Saw one blow up on your For You page? Paste the TikTok or YouTube Shorts link. The next morning's research opens it, reads its real views and breaks it down first."));
    (t.state.refInbox || []).filter(r => r.status !== "done").slice(0, 6).forEach(r => { const row = el("div", "row between"); row.append(el("span", "small", r.url)); row.append(el("span", "pill s-waiting", "Next run")); add.append(row); });
    const inp = el("input"); inp.className = "tokin"; inp.placeholder = "https://www.tiktok.com/@creator/video/…"; inp.maxLength = 300;
    const ab = el("button", "btn primary", "Add link");
    ab.onclick = async () => { const v = inp.value.trim();
      if (!/^https:\/\/(www\.|vm\.|m\.)?(tiktok\.com|youtube\.com\/shorts|youtu\.be)\//.test(v)) { toast("Paste a TikTok or YouTube Shorts link"); return; }
      if (!LS.get("hq.ghToken")) { openSettings("Connect GitHub once so links save by themselves."); return; }
      ab.disabled = true; toast("Saving…");
      try { const now = new Date().toISOString().replace(/\.\d+Z$/, "Z");
        const st = await commitState("tiktok", s2 => { s2.refInbox = [{ url: v, at: now, status: "open" }, ...(s2.refInbox || [])].slice(0, 30);
          s2.log = [{ t: now, agent: "Omar", msg: "Sent the Reference Scout: " + v }, ...(s2.log || [])].slice(0, 100); }, "Omar: viral reference link");
        t.state.refInbox = st.refInbox; toast("Saved · it gets checked and broken down tomorrow morning"); renderPanel();
      } catch (e) { ab.disabled = false; toast(e.message === "access" ? "Token can't write to agent-hq." : "Couldn't save. Try again."); } };
    add.append(inp, ab); body.append(add);
    const days = [t.state.viralRefs, ...(t.state.pastViralRefs || [])].filter(Boolean);
    if (!days.length) { body.append(empty("No references yet", "The Reference Scout researches in small chunks from 3:52 AM and puts them here at 9:41 AM.")); return; }
    if (viralDay >= days.length) viralDay = 0;
    if (days.length > 1) { const sub = el("div", "subtabs"); days.forEach((d, n) => { const b = el("button", null, (n ? d.date : "Today") + " " + (d.items || []).length); b.setAttribute("aria-pressed", String(viralDay === n)); b.onclick = () => { viralDay = n; renderPanel(); }; sub.append(b); }); body.append(sub); }
    const cur = days[viralDay];
    body.append(el("div", "small", `${cur.date} · ${cur.note || ""} · every link opened by the server and its numbers read from the platform · breakdowns written by Gemini after watching each video`));
    if (!(cur.items || []).length) { body.append(empty("Nothing verified that day", "No video could be checked and watched. Fallback scripts are in the Scripts tab.")); return; }
    cur.items.forEach((r, n) => {
      const c = el("article", "card"); const u = safeUrl(r.url);
      const top = el("div", "row between");
      const a = el(u ? "a" : "span", "btn primary", "▶ Open the video ↗"); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; }
      top.append(a, el("span", "pill s-idle", (r.platform === "tiktok" ? "TikTok" : "YouTube Shorts") + (r.source === "your inbox" ? " · your link" : "")));
      c.append(top);
      const lk = el(u ? "a" : "div", "small", r.url); if (u) { lk.href = u; lk.target = "_blank"; lk.rel = "noopener"; } lk.style.overflowWrap = "anywhere"; c.append(lk);
      c.append(el("h3", null, `${String.fromCharCode(65 + n)}. ${r.title || r.yourVersion.title || "Reference"}`));
      const cr = el("div", "row"); const cu = safeUrl(r.creatorUrl); const ca = el(cu ? "a" : "strong", null, r.creator || ""); if (cu) { ca.href = cu; ca.target = "_blank"; ca.rel = "noopener"; } cr.append(ca);
      cr.append(el("span", "small", [r.views != null ? fmt(r.views) + " views" : null, r.likes != null ? fmt(r.likes) + " likes" : null, r.comments != null ? fmt(r.comments) + " comments" : null,
        r.shares != null ? fmt(r.shares) + " shares" : null, r.outlier ? r.outlier + "x their normal" : null, r.posted ? "posted " + r.posted : null, r.seconds ? r.seconds + "s" : null].filter(Boolean).join(" · ")));
      c.append(cr);
      if (r.formatWhy) c.append(el("div", "small", "What it is: " + r.formatWhy));
      c.append(el("div", "small muted", "Views checked " + ago(r.viewsCheckedAt) + (r.linkCheckedAt ? " · link re-checked " + ago(r.linkCheckedAt) : "")));
      const bd = r.breakdown || {}; const d1 = el("details"); d1.open = n === 0; d1.append(el("summary", null, "Why it worked"));
      const w = el("div"); w.style.display = "grid"; w.style.gap = "10px"; w.style.marginTop = "8px";
      REF_PARTS.forEach(([k, l]) => { if (!bd[k]) return; const b = el("div"); b.style.borderLeft = "2px solid var(--line2)"; b.style.paddingLeft = "10px"; b.append(el("div", "label", l)); b.append(el("div", null, bd[k])); w.append(b); });
      if ((bd.stealThis || []).length) { w.append(el("div", "label", "Steal this")); const ul = el("ul"); ul.style.margin = "0"; ul.style.paddingLeft = "18px"; bd.stealThis.forEach(x => ul.append(el("li", null, x))); w.append(ul); }
      d1.append(w); c.append(d1);
      const v = r.yourVersion || {}; const d2 = el("details"); d2.open = n === 0; d2.append(el("summary", null, "Your version (same structure, your words)"));
      if (v.formatted) d2.append(mdBlock(v.formatted)); c.append(d2);
      const act = el("div", "row"); if (v.script) { const cp = el("button", "btn", "Copy script"); cp.onclick = copyText(v.script, c, "Copied the script."); act.append(cp); }
      if (v.caption) { const cc = el("button", "btn", "Copy caption"); cc.onclick = copyText(v.caption, c, "Copied the caption."); act.append(cc); }
      act.append(el("span", "small", "Approve or skip it in the Scripts tab")); c.append(act);
      const fb = el("div", "row");
      const mine = (t.state.refCreators || {}); const ck = r.channelId || (r.creator || "").toLowerCase();
      const isGood = (mine.good || []).some(x => (x.channelId || (x.creator || "").toLowerCase()) === ck);
      const isBad = (mine.bad || []).some(x => (x.channelId || (x.creator || "").toLowerCase()) === ck);
      [["good", isGood ? "Following this creator" : "More like this (follow creator)"], ["bad", isBad ? "Creator blocked" : "Not my style (never show this creator)"]].forEach(([kind, label]) => {
        const b = el("button", "btn", label); b.disabled = (kind === "good" && isGood) || (kind === "bad" && isBad);
        b.onclick = async () => {
          if (!LS.get("hq.ghToken")) { openSettings("Connect GitHub once so this saves by itself."); return; }
          b.disabled = true; toast("Saving…");
          try { const now = new Date().toISOString().replace(/\.\d+Z$/, "Z");
            const entry = { creator: r.creator, channelId: r.channelId || null, platform: r.platform, url: r.creatorUrl || r.url, at: now };
            const st = await commitState("tiktok", s2 => { const rc = s2.refCreators || { good: [], bad: [] }; rc.good = rc.good || []; rc.bad = rc.bad || [];
              const same = x => (x.channelId || (x.creator || "").toLowerCase()) === ck;
              rc.good = rc.good.filter(x => !same(x)); rc.bad = rc.bad.filter(x => !same(x)); rc[kind] = [entry, ...rc[kind]].slice(0, 200); s2.refCreators = rc;
              s2.log = [{ t: now, agent: "Omar", msg: (kind === "good" ? "Follow creator: " : "Not my style: ") + r.creator }, ...(s2.log || [])].slice(0, 100); }, "Omar: reference creator " + kind);
            t.state.refCreators = st.refCreators; toast(kind === "good" ? "Following · their breakout videos get checked daily" : "Blocked · this creator won't come back"); renderPanel();
          } catch (e) { b.disabled = false; toast("Couldn't save. Try again."); } };
        fb.append(b); });
      c.append(fb);
      body.append(c); });
    const follow = [...((t.state.refCreators || {}).good || []), ...((t.state.refCreatorsLearned || {}).good || [])];
    if (follow.length) { const f = el("div", "card"); f.append(el("div", "label", "Creators who film like you (followed daily for breakout videos)"));
      const seen = new Set(); follow.forEach(x => { const k = x.channelId || x.creator; if (!k || seen.has(k)) return; seen.add(k);
        const u = safeUrl(x.url); const a = el(u ? "a" : "span", "pill s-idle", x.creator || k); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; } f.append(a, document.createTextNode(" ")); });
      body.append(f); }
  }
  function vTrending(t, body) {
    const tr = (t.metrics || {}).trending || []; if (t.metrics && t.metrics.trendingAt) body.append(el("div", "small", "Scanned " + ago(t.metrics.trendingAt) + " · ranked by how far each video beats its channel's normal views"));
    const c = el("div", "card"); tr.slice(0, 15).forEach(x => { const s = el("div", "shot"); const u = safeUrl(x.url); const a = el(u ? "a" : "div", "t", x.title); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; } s.append(a);
      s.append(el("div", "m", [x.channel, x.views != null ? fmt(x.views) + " views" : null, x.age].filter(Boolean).join(" · "))); c.append(s); }); body.append(c);
  }
  /* LinkedAI Promo lab: the Promo Studio's style profile + the real videos it studied (links come only from research files). */

  /* ToolDrop: server makes videos, Omar approves, server posts them spaced out and sends the links back. */
  function tdSave(t, mutate, msg, done) {
    return async () => {
      if (!LS.get("hq.ghToken")) { openSettings("Connect GitHub once so your ToolDrop buttons save by themselves."); return; }
      toast("Saving…");
      try { const now = new Date().toISOString().replace(/\.\d+Z$/, "Z");
        const st = await commitState("tooldrop", s => { mutate(s, now); }, "Omar: " + msg);
        t.state = st; toast(done); renderPanel(); renderHUD(); }
      catch (e) { toast(e.message === "token" ? "GitHub token expired: open settings" : e.message === "access" ? "Token can't write to agent-hq." : e.message === "busy" ? "The server was saving at the same moment. Try again." : "Couldn't save, try again"); }
    };
  }
  function tdItem(s, id) { return (s.queue || []).find(q => q.id === id); }
  const TD_PLAT = { youtube: "YouTube", instagram: "Instagram", tiktok: "TikTok" };
  function tdCard(t, q) {
    const c = el("div", "card"); const top = el("div", "row between");
    const nm = el("div"); nm.append(el("h3", null, q.title || q.hook || q.id));
    nm.append(el("div", "muted", (q.paid ? "Paid · " + (q.campaign || "campaign") : "Free · " + (q.format || "")) + " · made " + ago(q.madeAt)));
    top.append(nm, el("span", "pill s-" + ({ ready: "waiting", approved: "working", posted: "ok", skipped: "off", failed: "error" }[q.status] || "idle"),
      { ready: "Waiting on you", approved: q.slot ? "Posts " + whenLabel(new Date(q.slot)) + " " + new Date(q.slot).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "Approved", posted: "Posted", skipped: "Skipped", failed: "Failed" }[q.status] || q.status));
    c.append(top);
    if (q.preview && q.status !== "posted") { const v = el("video"); v.src = ROOT + q.preview; v.controls = true; v.preload = "metadata"; v.playsInline = true;
      v.style.width = "100%"; v.style.maxWidth = "320px"; v.style.borderRadius = "14px"; v.style.margin = "10px 0"; v.style.background = "#000"; c.append(v); }
    if (q.hook) c.append(el("div", null, "Hook: " + q.hook));
    if (q.note) c.append(el("div", "small", q.note));
    return c;
  }
  function vTDApprove(t, body) {
    const s = t.state || {}; const set = s.settings || {};
    const tog = el("div", "card brief"); tog.append(el("div", "label", "How it works"));
    tog.append(el("div", "why", "The server makes the videos while you're away. Tap Approve and it posts them at least 3 hours apart (9 AM to 10 PM), then sends the links to your phone. TikTok arrives as a draft: open TikTok and post it."));
    const tb = el("button", "btn", set.autoFree ? "Free videos: post without asking (tap to ask me first)" : "Free videos: ask me first (tap to auto-post)");
    tb.onclick = tdSave(t, s2 => { s2.settings = { ...(s2.settings || {}), autoFree: !set.autoFree }; }, "ToolDrop auto-post " + (!set.autoFree ? "on" : "off"), "Saved");
    tog.append(tb); body.append(tog);
    const ready = (s.queue || []).filter(q => q.status === "ready"), appr = (s.queue || []).filter(q => q.status === "approved");
    if (!ready.length && !appr.length) body.append(empty("Nothing to approve", "New videos show up here as soon as the server finishes them."));
    if (ready.length > 1) { const all = el("button", "btn primary", `Approve all ${ready.length}`);
      all.onclick = tdSave(t, (s2, now) => { (s2.queue || []).forEach(q => { if (q.status === "ready") { q.status = "approved"; q.decidedAt = now; } }); s2.log = [{ t: now, agent: "Omar", msg: `Approved ${ready.length} videos` }, ...(s2.log || [])].slice(0, 100); }, "approve all", "Saved · the server posts them spaced out"); body.append(all); }
    [...ready, ...appr].forEach(q => { const c = tdCard(t, q);
      if (q.status === "ready") { const r = el("div", "row"); r.style.gap = "8px";
        const a = el("button", "btn primary", "Approve"); a.onclick = tdSave(t, (s2, now) => { const x = tdItem(s2, q.id); if (x) { x.status = "approved"; x.decidedAt = now; } s2.log = [{ t: now, agent: "Omar", msg: "Approved " + (q.title || q.id) }, ...(s2.log || [])].slice(0, 100); }, "approve " + q.id, "Saved · it gets a posting time in a few minutes");
        const k = el("button", "btn", "Skip"); k.onclick = tdSave(t, (s2, now) => { const x = tdItem(s2, q.id); if (x) { x.status = "skipped"; x.decidedAt = now; } s2.log = [{ t: now, agent: "Omar", msg: "Skipped " + (q.title || q.id) }, ...(s2.log || [])].slice(0, 100); }, "skip " + q.id, "Saved · skipped");
        r.append(a, k); c.append(r); }
      body.append(c); });
  }
  function vTDPosted(t, body) {
    const s = t.state || {}; const done = (s.queue || []).filter(q => q.status === "posted" || q.status === "failed").sort((a, b) => (b.postedAt || "").localeCompare(a.postedAt || ""));
    if (!done.length) { body.append(empty("Nothing posted yet", "After you approve, posted videos land here with every link.")); return; }
    done.slice(0, 30).forEach(q => { const c = tdCard(t, q); c.append(el("div", "small", "Posted " + ago(q.postedAt)));
      Object.entries(q.links || {}).forEach(([p, u]) => { const r = el("div", "row between"); r.append(el("span", null, TD_PLAT[p] || p));
        const url = safeUrl(u); if (url) { const a = el("a", "btn", "Open"); a.href = url; a.target = "_blank"; a.rel = "noopener"; const cp = el("button", "btn", "Copy link"); cp.onclick = copyText(url, c, "Link copied"); r.append(a, cp); }
        else r.append(el("span", "muted", u)); c.append(r); });
      if (q.captions && q.captions.tiktok) { const cp = el("button", "btn", "Copy TikTok caption"); cp.onclick = copyText(q.captions.tiktok, c, "TikTok caption copied"); c.append(cp); }
      if (q.paid) { const r = el("div", "row"); r.style.gap = "8px";
        if (safeUrl(q.submitUrl)) { const a = el("a", "btn primary", "Submit on Content Rewards"); a.href = q.submitUrl; a.target = "_blank"; a.rel = "noopener"; r.append(a); }
        const b = el("button", "btn", q.submitted ? "Submitted ✓ (tap to undo)" : "Mark submitted"); b.onclick = tdSave(t, (s2, now) => { const x = tdItem(s2, q.id); if (x) x.submitted = !q.submitted; }, "submitted " + q.id, "Saved"); r.append(b); c.append(r); }
      body.append(c); });
  }
  function vTDCampaigns(t, body) {
    const cs = (t.state || {}).campaigns || [];
    if (!cs.length) { body.append(empty("No campaigns set up yet", "Campaign rules land here once the server's recipes are in.")); return; }
    cs.forEach(cp => { const c = el("div", "card"); const r = el("div", "row between"); r.append(el("h3", null, cp.name), el("span", "pill s-" + (cp.active ? "ok" : "off"), cp.active ? "Active" : "Off")); c.append(r);
      c.append(el("div", "muted", [cp.rate, (cp.platforms || []).join(", ")].filter(Boolean).join(" · ")));
      const ul = el("ul"); (cp.rules || []).forEach(x => ul.append(el("li", null, x))); c.append(ul);
      if (safeUrl(cp.url)) { const a = el("a", "btn", "Open campaign"); a.href = cp.url; a.target = "_blank"; a.rel = "noopener"; c.append(a); }
      body.append(c); });
  }
  function vPromo(t, body) {
    const st = t.state.styleProfile, lib = t.state.adLibrary || [], pr = t.state.promoResearch || {};
    const intro = el("div", "why", "Promo Studio: studies your TikToks and how AI tools market on TikTok, Reels and Shorts in small chunks every night (3:37-8:37 AM), then writes 2 promo videos in your style Mon/Wed/Fri. The scripts are in the Content tab.");
    body.append(intro);
    const promos = (t.state.ideas || []).filter(i => String(i.format || "").startsWith("Promo video"));
    const k = el("div", "card"); k.append(el("div", "label", "This week"));
    const wk = promos.filter(i => Date.now() - Date.parse(i.createdAt || 0) < 7 * 864e5).length;
    k.append(el("div", null, `${wk} promo videos written in the last 7 days · ${promos.filter(i => effectiveStatus(i).status === "pending").length} waiting for your review · ${pr.watched || 0} competitor Shorts watched · ${pr.social || 0} TikTok/Instagram examples · ${pr.chunksLast7Days || 0} research chunks this week`));
    if (pr.builtAt) k.append(el("div", "small", "Last build " + ago(pr.builtAt)));
    const go = el("button", "btn primary", "See the promo scripts"); go.onclick = () => { tab = "ideas"; ideaFilter = "pending"; renderPanel(); }; k.append(go); body.append(k);
    if (st && st.summary) { const c = el("div", "card"); c.append(el("div", "label", "Your style (from your real TikTok numbers)")); c.append(el("div", null, st.summary));
      const list = (title, arr) => { if (!Array.isArray(arr) || !arr.length) return; c.append(el("div", "label", title)); const ul = el("ul"); ul.style.margin = "0 0 8px"; ul.style.paddingLeft = "18px"; arr.forEach(x => ul.append(el("li", null, String(x)))); c.append(ul); };
      list("What works for you", st.whatWorks); list("Hooks that worked", st.hookPatterns); if (st.bestLength) c.append(el("div", "small", "Best length: " + st.bestLength));
      list("How to blend a promo into your style", st.howToBlendPromos); list("From your past promos", st.promoLessons); list("Avoid", st.avoid); body.append(c); }
    else body.append(empty("No style profile yet", "The Style Coach studies your TikTok history in the first research chunk (3:37 AM)."));
    if (!lib.length) { body.append(empty("No videos studied yet", "The Ad Scout adds real videos here (with links and view counts) after the first nights of research.")); return; }
    const c = el("div", "card"); c.append(el("div", "label", `Videos studied (${lib.length})`));
    lib.forEach(x => { const s = el("div", "shot"); const u = safeUrl(x.url); const a = el(u ? "a" : "div", "t", `${x.whose === "yours" ? "Yours · " : ""}${x.platform || ""} · ${x.account || ""}${x.title ? " · " + x.title : ""}`); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; } s.append(a);
      const v = x.views ? Number(String(x.views).replace(/[^\d.]/g, "")) : null;
      const m = [x.format, x.views ? (isNaN(v) || !v ? x.views : v.toLocaleString()) + " views" + (x.viewsChecked ? "" : " (from search, not checked)") : "views not seen", x.linkCheck].filter(Boolean).join(" · "); s.append(el("div", "m", m));
      if (x.hook) s.append(el("div", "small", "Hook: " + x.hook)); if (x.whatHappens) s.append(el("p", null, x.whatHappens)); if (x.whyItWorks) s.append(el("p", null, "Why it works: " + x.whyItWorks)); if (x.copyForLinkedAI) s.append(el("div", "small", "For LinkedAI: " + x.copyForLinkedAI)); c.append(s); });
    body.append(c);
  }
  function vResearch(t, body) {
    const rs = t.state.research || []; if (!rs.length) { body.append(empty("No research yet", "The team's research shows up here after its first run.")); return; }
    rs.slice(0, 7).forEach(r => { const c = el("div", "card"); c.append(el("div", "label", r.date || ago(r.createdAt)));
      (r.items || []).forEach(x => { const s = el("div", "shot"); const u = safeUrl(x.url); const a = el(u ? "a" : "div", "t", x.title || x.creator || "Finding"); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; } s.append(a);
        const m = [x.creator, x.metric].filter(Boolean).join(" · "); if (m) s.append(el("div", "m", m)); if (x.whyItWorks) s.append(el("p", null, x.whyItWorks)); c.append(s); }); body.append(c); });
  }
  function vActivity(t, body) {
    let log = t.log; if (t.cfg.virtual) log = Object.values(M.teams).flatMap(x => x.log.map(l => ({ ...l, agent: (x.cfg.virtual ? "" : x.cfg.name + " · ") + (l.agent || ""), color: x.cfg.color }))).sort((a, b) => (b.t || "").localeCompare(a.t || ""));
    if (!log.length) { body.append(empty("No activity yet", "Every step the agents take shows up here.")); return; }
    const c = el("div", "card"); const ul = el("ul", "log");
    log.slice(0, 80).forEach(e => { const li = el("li"); const tm = el("time", null, clock(e.t)); tm.title = new Date(e.t).toLocaleString(); li.append(tm);
      const sp = el("span"); if (e.agent) { const b = el("b", null, e.agent + " "); b.style.color = e.color || t.cfg.color; sp.append(b); } sp.append(document.createTextNode(e.msg || "")); li.append(sp); ul.append(li); });
    c.append(ul); body.append(c);
  }


  /* ---------------- trading desk ---------------- */
  const money = n => n == null ? "—" : (n < 0 ? "-$" : "$") + Math.abs(n).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const pct = n => n == null ? "—" : (n >= 0 ? "+" : "") + Number(n).toFixed(2) + "%";
  const sgn = n => n == null ? "" : n >= 0 ? "up" : "down";
  function tk(v, k, d, dc) { const x = el("div", "kpi"); x.append(el("div", "v", v)); x.append(el("div", "k", k)); if (d) x.append(el("div", "d " + (dc || ""), d)); return x; }
  function srcLinks(list) { const w = el("div", "small"); (list || []).forEach((x, i) => { if (i) w.append(document.createTextNode(" · ")); const u = safeUrl(x.url); const a = el(u ? "a" : "span", null, x.publisher || "source"); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; a.title = x.title || ""; } w.append(a); }); return w; }
  function tradingTop(t, body) {
    const st = t.state, a = st.account || {}, s = st.status || {};
    const banner = el("div", "card"); banner.style.borderColor = "#d9dde6";
    banner.append(el("div", "label", "Paper trading · fake money · Alpaca paper account"));
    if (s.killed) { const k = el("div", "card"); k.style.borderColor = "var(--bad)"; k.append(el("h3", "down", "Kill switch is ON")); k.append(el("div", null, "The account fell 10% from the start, so the bot sold everything and locked itself. Review the trades, then run tb unlock on the server.")); body.append(k); }
    if (s.haltedToday) body.append(el("div", "card down", "Down 3% today: no new trades until tomorrow."));
    if (!st.account) { body.append(empty("Waiting for the bot", "It runs on the Oracle server (tb start). Results show up here a few times a day.")); return; }
    body.append(accountChart(st));
    const pw = st.plain;
    if (pw) {
      const c = el("div", "card plain");
      const h = el("h2", pw.up ? "up" : "down", pw.line || pw.top); h.style.margin = "0 0 4px"; c.append(h);
      if (pw.line) c.append(el("div", "small", pw.top + (pw.rulesMode ? " · entry rules: " + pw.rulesMode : "")));
      const sec = (title, lines) => { c.append(el("div", "label", title)); const ul = el("ul"); ul.style.margin = "4px 0 10px"; lines.forEach(x => ul.append(el("li", null, x))); c.append(ul); };
      sec("What it's holding", pw.holding || []);
      sec("What it did today", pw.today || []);
      c.append(el("div", "small", (pw.watchlist || "") + (pw.lastScan ? " Last scan " + ago(pw.lastScan) + "." : "")));
      body.append(c);
    }
    const co = st.coach;
    if (co) {
      const k = co.knobs || {}, c2 = el("div", "card");
      c2.append(el("div", "label", "What the bot learned" + (co.updatedAt ? " · reviewed " + ago(co.updatedAt) : "")));
      const ul = el("ul"); ul.style.margin = "4px 0 8px"; (co.lessons || []).forEach(x => ul.append(el("li", null, x))); c2.append(ul);
      if ((co.missed || []).length) c2.append(el("div", "small", "Missed: " + co.missed.map(m => `${m.symbol} ${m.nextDayPct >= 0 ? "+" : ""}${m.nextDayPct}% (${m.why})`).join(" · ")));
      const av = Object.keys(co.avoid || {}); if (av.length) c2.append(el("div", "small", "Avoiding for now: " + av.join(", ")));
      c2.append(el("div", "small", `Its own settings: trade size x${(k.aggression || 1).toFixed(2)} · needs ${Math.round((k.min_confidence || 0.6) * 100)}% confidence · buys up to +${((k.max_move_pct || 0.03) * 100).toFixed(1)}% after the news. Your limits (budget, -3% day halt, -10% kill switch, halal) never change.`));
      body.append(c2);
    }
    const sd = st.study;
    if (sd) {
      const c3 = el("div", "card");
      c3.append(el("div", "label", "Market Study" + (sd.date ? " · " + sd.date : "") + (sd.trendPct ? ` · trend sleeve ON (${sd.trendPct}% of budget)` : " · trend sleeve off (watching only)")));
      if (sd.plain) {
        c3.append(el("div", null, sd.plain.regime));
        if ((sd.plain.picks || []).length) { const ul = el("ul"); ul.style.margin = "4px 0 8px"; sd.plain.picks.forEach(x => ul.append(el("li", null, x))); c3.append(ul); }
        else c3.append(el("div", "small", "No names pass the trend rules today, so the trend sleeve stays in cash."));
        c3.append(el("div", "small", `${sd.uptrends || 0} of ${sd.counted || 0} halal names are in uptrends. ${sd.rules || ""}`));
      }
      const b = sd.backtest;
      if (b && b.returnPct != null) {
        c3.append(el("div", "small", `Test on past prices (${b.from} to ${b.to}): trend rules ${pct(b.returnPct)} (worst drop ${b.maxDrawdownPct}%), SPY ${pct(b.spyReturnPct)} (worst drop ${b.spyMaxDrawdownPct}%), ${b.trades} trades, ${b.winRatePct ?? 0}% winners. ${b.note || ""}`));
        if ((b.curve || []).length > 2) c3.append(stockChart(b.curve.map(p => [p.date, p.value * 100])));
      }
      body.append(c3);
    }
    const lb = st.lab;
    if (lb) {
      const c4 = el("div", "card"), n = lb.counts || {};
      const left = lb.done ? "finished" : "ends " + new Date(lb.endsAt).toLocaleDateString([], { month: "short", day: "numeric" });
      c4.append(el("div", "label", `Research Lab · week ${lb.week || 1}${lb.focus && lb.focus !== "general" ? " (" + lb.focus + ")" : ""} · ${left} · updated ${ago(lb.updatedAt)}`));
      c4.append(el("div", null, `Studied ${n.videos || 0} videos, ${n.written || 0} trader methods and ${n.papers || 0} research papers: ${n.lessons || 0} lessons. Tested ${n.rulesTested || 0} of ${n.rules || 0} rules on 3 years of prices: ${n.passed || 0} passed, ${n.promising || 0} promising.`));
      if ((lb.consensus || []).length) {
        c4.append(el("div", "small", "What the most people agree on:"));
        const ul = el("ul"); ul.style.margin = "4px 0 8px";
        lb.consensus.slice(0, 6).forEach(t => ul.append(el("li", null, `${t.theme.replace(/_/g, " ")} (${t.people} people)`))); c4.append(ul);
      }
      const pm = lb.postMortem;
      if (pm && pm.alternatives) {
        const A = pm.alternatives;
        c4.append(el("div", "small", `The bot's ${pm.trades} closed trades replayed: actual ${money(A.actual)} · with an 8% stop ${money(A.stop_8pct)} · with a 2x ATR stop ${money(A.atr_2x)} · held 10 days ${money(A.hold_10_days)} · only buying in uptrends ${money(A.trend_filter_only)}. ${pm.note || ""}`));
      }
      const top = (lb.leaderboard || []).slice(0, 6);
      if (top.length) {
        c4.append(el("div", "small", "Rules tested so far (best first):"));
        const ul = el("ul"); ul.style.margin = "4px 0 8px";
        top.forEach(r => { const f = r.full || {}; ul.append(el("li", null, `[${r.status}] ${r.name} (from ${r.from || "?"}): ${pct(f.returnPct)}, worst drop ${f.maxDrawdownPct}% vs ${f.bench || "SPY"} ${pct(f.spyReturnPct)} / ${f.spyMaxDrawdownPct}%${r.robustness != null ? `, holds up under changes ${Math.round(r.robustness * 100)}%` : ""}`)); });
        c4.append(ul);
      }
      if (lb.reportUrl) { const a = el("a", null, "Read the full report"); a.href = "https://github.com/" + CFG.repo + "/blob/main/" + lb.reportUrl; a.target = "_blank"; c4.append(a); }
      if ((lb.log || []).length) c4.append(el("div", "small", "Latest: " + lb.log[0]));
      body.append(c4);
    }

    const k = el("div", "kpis");
    k.append(tk(money(a.equity), "Account value", "started at " + money(a.startEquity)));
    k.append(tk(money(a.dayPnl), "Today", pct(a.dayPct), sgn(a.dayPnl)));
    k.append(tk(pct(a.totalPct), "Total since start", money(a.totalPnl), sgn(a.totalPnl)));
    k.append(tk(a.vsSpyPct == null ? "—" : pct(a.vsSpyPct), "vs just holding SPY", "SPY " + pct(a.spyPct), sgn(a.vsSpyPct)));
    body.append(k);
    body.append(el("div", "small", `${(st.positions || []).length} open · TradingAgents checks today ${s.deepUsed || 0}/${s.deepMax || 5} · halal list: ${(s.universe || {}).stocks || 0} stocks + ${(s.universe || {}).crypto || 0} coins · X/Reddit: ${s.social && s.social.at ? "read " + ago(s.social.at) : "off"} · saved ${ago(st.updatedAt)}`));
  }
  // ---------- stock-app style charts (hover/tap to read any point)
  let acctRange = "1D";
  const tLabel = (d, span) => span < 36 * 3600e3 ? d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : d.toLocaleDateString([], { month: "short", day: "numeric" });
  function stockChart(pts, o = {}) {
    const W = 440, H = 220, pl = 4, pr = 66, pt = 12, pb = 22;
    const s0 = document.createElementNS(NS, "svg"); s0.setAttribute("viewBox", `0 0 ${W} ${H}`); s0.setAttribute("class", "chart"); s0.setAttribute("role", "img");
    pts = (pts || []).filter(p => p[1] != null).map(p => [new Date(p[0]).getTime(), +p[1]]);
    if (pts.length < 2) { const tx = sv("text", { x: W / 2, y: H / 2, "text-anchor": "middle", fill: "#6b6489", "font-size": 13 }, s0); tx.textContent = "Not enough data yet"; return s0; }
    const lines = (o.lines || []).filter(l => l.v != null);
    const vals = pts.map(p => p[1]).concat(lines.map(l => l.v)); let lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = Math.max((hi - lo) * 0.08, hi * 0.0005, 0.01); lo -= pad; hi += pad;
    const t0 = pts[0][0], t1 = pts[pts.length - 1][0], span = Math.max(1, t1 - t0);
    const X = t => pl + (W - pl - pr) * (t - t0) / span, Y = v => pt + (H - pt - pb) * (1 - (v - lo) / (hi - lo));
    const up = o.up != null ? o.up : pts[pts.length - 1][1] >= (o.base != null ? o.base : pts[0][1]), col = up ? "#3ddc97" : "#ff6b6b";
    const dec = hi < 10 ? 4 : hi < 1000 ? 2 : 0, fy = v => "$" + v.toLocaleString(undefined, { minimumFractionDigits: dec, maximumFractionDigits: dec });
    for (let i = 0; i <= 4; i++) { const v = lo + (hi - lo) * i / 4, y = Y(v); sv("line", { x1: pl, x2: W - pr, y1: y, y2: y, stroke: "#2a2442" }, s0); const tx = sv("text", { x: W - pr + 6, y: y + 4, fill: "#8a83a8", "font-size": 11 }, s0); tx.textContent = fy(v); }
    for (let i = 0; i <= 3; i++) { const tt = t0 + span * i / 3, tx = sv("text", { x: X(tt), y: H - 6, "text-anchor": i === 0 ? "start" : i === 3 ? "end" : "middle", fill: "#8a83a8", "font-size": 11 }, s0); tx.textContent = tLabel(new Date(tt), span); }
    const d = pts.map(p => `${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(" ");
    sv("polygon", { points: `${X(t0)},${H - pb} ${d} ${X(t1)},${H - pb}`, fill: col, "fill-opacity": .1 }, s0);
    sv("polyline", { points: d, fill: "none", stroke: col, "stroke-width": 2.2, "stroke-linejoin": "round" }, s0);
    lines.forEach(l => { const y = Y(l.v); sv("line", { x1: pl, x2: W - pr, y1: y, y2: y, stroke: l.color, "stroke-dasharray": "5 4", "stroke-width": 1.3 }, s0);
      const tx = sv("text", { x: pl + 4, y: y - 4, fill: l.color, "font-size": 11 }, s0); tx.textContent = `${l.label} ${fy(l.v)}`; });
    (o.marks || []).forEach(m => { const tm = new Date(m.t).getTime(); if (tm < t0 || tm > t1) return; let best = pts[0]; pts.forEach(p => { if (Math.abs(p[0] - tm) < Math.abs(best[0] - tm)) best = p; });
      sv("circle", { cx: X(best[0]), cy: Y(best[1]), r: 4.5, fill: m.color, stroke: "#14111f", "stroke-width": 1.5 }, s0); });
    const vl = sv("line", { y1: pt, y2: H - pb, stroke: "#bdb7d6", "stroke-width": 1, visibility: "hidden" }, s0);
    const dot = sv("circle", { r: 4.5, fill: col, stroke: "#fff", "stroke-width": 1.5, visibility: "hidden" }, s0);
    const hit = sv("rect", { x: pl, y: 0, width: W - pl - pr, height: H, fill: "transparent" }, s0); hit.style.cursor = "crosshair";
    const move = ev => { const r = s0.getBoundingClientRect(), x = (ev.clientX - r.left) * W / r.width, tm = t0 + (x - pl) / (W - pl - pr) * span;
      let best = pts[0]; pts.forEach(p => { if (Math.abs(p[0] - tm) < Math.abs(best[0] - tm)) best = p; });
      [vl, dot].forEach(e => e.setAttribute("visibility", "visible")); vl.setAttribute("x1", X(best[0])); vl.setAttribute("x2", X(best[0])); dot.setAttribute("cx", X(best[0])); dot.setAttribute("cy", Y(best[1]));
      if (o.onHover) o.onHover(best[1], new Date(best[0])); };
    const leave = () => { [vl, dot].forEach(e => e.setAttribute("visibility", "hidden")); if (o.onHover) o.onHover(null); };
    hit.addEventListener("pointermove", move); hit.addEventListener("pointerdown", move); hit.addEventListener("pointerleave", leave);
    return s0;
  }
  function accountChart(st) {
    const c = el("div", "card"), ch = st.charts || {}, a = st.account || {}, acc = ch.account || {};
    const ranges = [["1D", "Today"], ["1W", "1 week"], ["1M", "1 month"], ["ALL", "Since start"]];
    const data = r => r === "ALL" ? (st.equity || []).map(p => [p.t, p.equity]).concat(a.equity ? [[st.updatedAt, a.equity]] : []) : (acc[r] || []);
    if (!data(acctRange).length) acctRange = "ALL";
    const pts = data(acctRange), first = pts.length ? +pts[0][1] : a.startEquity, base = acctRange === "ALL" ? (a.startEquity || first) : first;
    const head = el("div"); const big = el("div"); big.style.cssText = "font-size:30px;font-weight:700;line-height:1.1";
    const sub = el("div", "small"); head.append(el("div", "label", "Account value (paper)"), big, sub); c.append(head);
    const show = (v, when) => { const val = v == null ? (a.equity != null ? a.equity : (pts.length ? +pts[pts.length - 1][1] : null)) : v;
      big.textContent = money(val); const ch2 = val - base, p2 = base ? ch2 / base * 100 : 0;
      sub.className = "small " + (ch2 >= 0 ? "up" : "down");
      sub.textContent = `${ch2 >= 0 ? "+" : "-"}${money(Math.abs(ch2)).replace("-", "")} (${p2 >= 0 ? "+" : ""}${p2.toFixed(2)}%) ` + (when ? "at " + when.toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : ranges.find(r => r[0] === acctRange)[1].toLowerCase()); };
    show(null);
    const tabs = el("div", "subtabs"); ranges.forEach(([k, lab]) => { const b = el("button", null, lab); b.setAttribute("aria-pressed", String(acctRange === k)); b.onclick = () => { acctRange = k; renderPanel(); }; tabs.append(b); });
    c.append(tabs);
    const marks = (st.trades || []).flatMap(t => [t.openedAt && { t: t.openedAt, color: "#6fd3ff" }, t.closedAt && t.status === "closed" && { t: t.closedAt, color: (t.pnl || 0) >= 0 ? "#3ddc97" : "#ff6b6b" }]).filter(Boolean);
    const nowV = a.equity != null ? a.equity : (pts.length ? +pts[pts.length - 1][1] : base);
    c.append(stockChart(pts, { base, marks, onHover: show, up: nowV >= base }));
    c.append(el("div", "small", "Drag or tap the chart to read any moment. Blue dots = buys, green/red dots = sells."));
    return c;
  }
  function holdingChart(t, st) {
    const h = ((st.charts || {}).holdings || {})[t.symbol]; if (!h || !(h.bars || []).length) return null;
    const last = +h.bars[h.bars.length - 1][1], qty = h.qty || t.qty || 0, pl = (last - h.entry) * qty;
    const c = el("div"); const info = el("div", "small " + (pl >= 0 ? "up" : "down"));
    const show = (v, when) => { const px = v == null ? last : v; info.textContent = `${when ? when.toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" }) + ": " : "Now "}$${px.toLocaleString(undefined, { maximumFractionDigits: px < 10 ? 4 : 2 })} · you paid $${(+h.entry).toLocaleString(undefined, { maximumFractionDigits: 4 })} · ${(px - h.entry) * qty >= 0 ? "up" : "down"} ${money(Math.abs((px - h.entry) * qty))}`; };
    show(null); c.append(info);
    const upH = last >= h.entry;
    c.append(stockChart(h.bars, { base: h.entry, onHover: show, up: upH, marks: [{ t: h.openedAt, color: "#6fd3ff" }],
      lines: [{ v: h.target, label: "sell target", color: "#3ddc97" }, { v: h.entry, label: "bought", color: "#6fd3ff" }, { v: h.stop, label: "stop-loss", color: "#ff6b6b" }] }));
    return c;
  }
  function tradeCard(t, open) {
    const c = el("div", "card"); const r = el("div", "row between"); const nm = el("div");
    nm.append(el("h3", null, t.symbol + (t.asset === "crypto" ? " (crypto)" : ""))); nm.append(el("div", "muted", (t.news || {}).summary || ""));
    const right = el("div", "kpi"); right.style.padding = "6px 10px";
    if (open) { right.append(el("div", "v " + sgn(t.unrealizedPct), pct(t.unrealizedPct))); right.append(el("div", "k", t.status === "pending" ? "order sent" : "unrealized")); }
    else if (t.status === "closed") { right.append(el("div", "v " + sgn(t.pnl), money(t.pnl))); right.append(el("div", "k", pct(t.pnlPct))); }
    else { right.append(el("div", "v", t.status)); }
    r.append(nm, right); c.append(r);
    const qty = t.qty == null ? "" : (t.asset === "crypto" ? Number(t.qty).toPrecision(4) : t.qty) + " @ ";
    c.append(el("div", "small", `${qty}${money(t.entryPrice)} · stop ${money(t.stop)} · target ${money(t.target)} · opened ${ago(t.openedAt)}` + (t.closedAt ? ` · closed ${ago(t.closedAt)}: ${t.exitReason}` : "")));
    const d = el("details"); d.append(el("summary", null, "Why it bought"));
    const rs = t.reason || {}; const ul = el("ul");
    [["News", (t.news || {}).summary], ["Gemini", `${rs.triage || ""} (confidence ${Math.round((rs.confidence || 0) * 100)}%)`], ["Sources", (rs.publishers || []).join(", ")],
     ["Market check", rs.confirmation], ["TradingAgents", rs.tradingAgents + (rs.taSummary ? ": " + rs.taSummary.slice(0, 400) : "")]].forEach(([k2, v]) => { if (v) { const li = el("li"); li.append(el("b", null, k2 + ": ")); li.append(document.createTextNode(v)); ul.append(li); } });
    d.append(ul); d.append(srcLinks((t.news || {}).sources)); c.append(d);
    return c;
  }
  function vTPositions(t, body) {
    const ps = t.state.positions || []; if (!ps.length) { body.append(empty("No open positions", "When news passes every check, the trade shows up here with its stop-loss and target.")); return; }
    ps.forEach(p => { const k = tradeCard(p, true); const ch = holdingChart(p, t.state); if (ch) k.append(ch); body.append(k); });
    body.append(el("div", "small", "Stop-losses sit on Alpaca's servers, so they work even with the laptop off."));
  }
  function vTTrades(t, body) {
    const tr = (t.state.trades || []).filter(x => x.status === "closed" || x.status === "cancelled");
    if (!tr.length) { body.append(empty("No finished trades yet", "Every trade lands here with the news that triggered it and the reason.")); return; }
    const w = tr.filter(x => x.pnl > 0).length; body.append(el("div", "small", `${tr.length} trades · ${w} winners · total ${money(tr.reduce((n, x) => n + (x.pnl || 0), 0))}`));
    tr.forEach(x => body.append(tradeCard(x, false)));
  }
  function lineChart(series, labels) {
    const W = 420, H = 170, pl = 44, pb = 22, pt = 12; const all = series.flatMap(s => s.vals).filter(v => v != null);
    const s0 = document.createElementNS(NS, "svg"); s0.setAttribute("viewBox", `0 0 ${W} ${H}`); s0.setAttribute("class", "chart"); s0.setAttribute("role", "img");
    if (all.length < 2) return s0; let lo = Math.min(...all), hi = Math.max(...all); if (hi - lo < 1) { hi += 1; lo -= 1; }
    const n = labels.length, X = i => pl + (W - pl - 6) * i / Math.max(1, n - 1), Y = v => pt + (H - pt - pb) * (1 - (v - lo) / (hi - lo));
    [lo, (lo + hi) / 2, hi].forEach(v => { sv("line", { x1: pl, x2: W, y1: Y(v), y2: Y(v), stroke: "#2a2442" }, s0); const tx = sv("text", { x: pl - 6, y: Y(v) + 4, "text-anchor": "end", fill: "#6b6489", "font-size": 10 }, s0); tx.textContent = "$" + fmt(Math.round(v)); });
    series.forEach(sr => { const d = sr.vals.map((v, i) => v == null ? null : `${X(i)},${Y(v)}`).filter(Boolean).join(" "); sv("polyline", { points: d, fill: "none", stroke: sr.color, "stroke-width": 2.2, "stroke-dasharray": sr.dash || "" }, s0); });
    [0, n - 1].forEach(i => { const tx = sv("text", { x: X(i), y: H - 6, "text-anchor": i ? "end" : "start", fill: "#6b6489", "font-size": 9.5 }, s0); tx.textContent = labels[i] || ""; });
    return s0;
  }
  function vTPnl(t, body) {
    const st = t.state, eq = st.equity || []; tradingTop(t, body);
    if (eq.length < 2) { body.append(empty("Chart starts after a few hours", "The bot records the account value every 30 minutes.")); return; }
    const s0 = eq.find(p => p.spy) || {}; const start = (st.account || {}).startEquity || eq[0].equity;
    const hold = eq.map(p => p.spy && s0.spy ? start * p.spy / s0.spy : null);
    const c = el("div", "card"); c.append(el("div", "label", "Bot (silver) vs putting the same money in SPY (blue, dashed)"));
    c.append(lineChart([{ vals: hold, color: "#6fd3ff", dash: "5 4" }, { vals: eq.map(p => p.equity), color: t.cfg.color }], eq.map(p => new Date(p.t).toLocaleDateString([], { month: "short", day: "numeric" }))));
    body.append(c);
  }
  function vTNews(t, body) {
    const st = t.state; const ds = st.decisions || [];
    const c = el("div", "card"); c.append(el("div", "label", "Decisions: what it did and why (newest first)"));
    if (!ds.length) c.append(el("div", "muted", "Nothing has passed the news filter yet. No trade is a valid decision."));
    ds.slice(0, 40).forEach(d => { const s2 = el("div", "shot"); s2.append(el("div", "t", `${d.symbol} · ${d.outcome}`)); s2.append(el("div", "m", ago(d.t) + (d.event ? " · " + d.event : ""))); s2.append(el("p", null, d.why)); c.append(s2); });
    body.append(c);
    const c2 = el("div", "card"); c2.append(el("div", "label", "Stories it is following (last 24h)"));
    (st.events || []).forEach(e => { const s2 = el("div", "shot"); s2.append(el("div", "t", e.summary)); const as = Object.entries(e.assets || {}).map(([k2, v]) => `${k2} ${v.direction === "up" ? "▲" : "▼"} ${Math.round(v.confidence * 100)}%`).join("  ");
      s2.append(el("div", "m", `${e.category || ""} · ${(e.publishers || []).length} source(s) · first seen ${ago(e.firstSeen)}` + (as ? " · " + as : ""))); s2.append(srcLinks(e.sources)); c2.append(s2); });
    if (!(st.events || []).length) c2.append(el("div", "muted", "No market-moving stories right now."));
    body.append(c2);
  }
  function vTCoins(t, body) {
    const w = t.state.watch || [], sm = t.state.watchSummary || {};
    body.append(el("div", "card", "Watch mode only: meme and brand-new celebrity coins are never bought, not even with paper money. This shows what the rules would have done, so you can review a week of results before deciding anything."));
    const k = el("div", "kpis"); k.append(tk(String(sm.closed || 0), "Finished", `${sm.wins || 0} would have won`)); k.append(tk(sm.avgPct == null ? "—" : pct(sm.avgPct), "Average result", `${sm.open || 0} still being watched`, sgn(sm.avgPct))); body.append(k);
    if (!w.length) { body.append(empty("No meme coins spotted yet", "When the news desk sees a meme-coin story it starts a pretend trade here.")); return; }
    const c = el("div", "card"); w.slice().reverse().forEach(x => { const r = el("div", "vid"); r.append(el("span", "t", `${x.coin} · ${x.event || ""}`)); r.append(el("span", "n " + sgn(x.pnlPct), x.status === "closed" ? pct(x.pnlPct) : "watching"));
      r.append(el("span", "m", `${ago(x.openedAt)} · entry $${x.entry == null ? "—" : Number(x.entry).toPrecision(4)}`)); r.append(el("span", "m", x.exitReason || (x.last ? "now $" + Number(x.last).toPrecision(4) : ""))); c.append(r); }); body.append(c);
  }
  function vTWeek(t, body) {
    const w = t.week; if (!w || w.status === "not_started") { body.append(empty("7-day test not started", "Starts on the bot's first run on the Oracle server. The report updates every evening.")); return; }
    const tr = w.trades || {}, a = w.account || {};
    body.append(el("div", "small", `PAPER only · ${w.status === "final" ? "FINAL report" : `day ${w.day} of ${w.days}, still running`} · ${new Date(w.from).toLocaleDateString()} to ${new Date(w.to).toLocaleDateString()} · updated ${ago(w.updatedAt)}`));
    const k = el("div", "kpis");
    k.append(tk(`${tr.opened || 0}`, "Trades", `${tr.closed || 0} closed · ${tr.open || 0} open`));
    k.append(tk(tr.winRate == null ? "—" : tr.winRate + "%", "Win rate", `${tr.wins || 0} won · ${tr.losses || 0} lost`));
    k.append(tk(a.pnl == null ? "—" : (a.pnl >= 0 ? "+$" : "-$") + Math.abs(a.pnl).toFixed(2), "Account P&L", `${pct(a.pnlPct)} vs SPY ${pct(a.spyPct)}`, sgn(a.pnl)));
    k.append(tk(pct(a.maxDrawdownPct), "Max drawdown", `realised $${(tr.realizedPnl || 0).toFixed(2)}`, "down"));
    body.append(k);
    const r = el("div", "card"); r.append(el("div", "label", `Risk rules that fired (${(w.riskRules || []).reduce((n, g) => n + g.count, 0)})`));
    if (!(w.riskRules || []).length) r.append(el("div", "small", "None yet."));
    (w.riskRules || []).forEach(g => { const x = el("div", "vid"); x.append(el("span", "t", g.label)); x.append(el("span", "n", "x" + g.count)); x.append(el("span", "m", (g.symbols || []).slice(0, 6).join(", ") || "account-wide")); x.append(el("span", "m", "last " + ago(g.last))); r.append(x); });
    body.append(r);
    const e = el("div", "card"); e.append(el("div", "label", `Errors (${(w.errors || []).reduce((n, g) => n + g.count, 0)}) · bot (re)starts: ${w.restarts || 0}`));
    if (!(w.errors || []).length) e.append(el("div", "small", "None."));
    (w.errors || []).forEach(g => { const x = el("div", "vid"); x.append(el("span", "t", g.rule)); x.append(el("span", "n down", "x" + g.count)); x.append(el("span", "m", g.example || "")); x.append(el("span", "m", "last " + ago(g.last))); e.append(x); });
    body.append(e);
    const c = el("div", "card"); c.append(el("div", "label", "Trades in the test week"));
    if (!(w.tradeList || []).length) c.append(el("div", "small", "No trades yet. No trade is a valid decision."));
    (w.tradeList || []).slice().reverse().forEach(x => { const row = el("div", "vid"); row.append(el("span", "t", `${x.symbol} · ${x.news || ""}`)); row.append(el("span", "n " + sgn(x.pnl), x.pnlPct == null ? x.status : pct(x.pnlPct))); row.append(el("span", "m", ago(x.openedAt))); row.append(el("span", "m", x.exitReason || "")); c.append(row); });
    body.append(c);
    const cv = el("div", "card"); cv.append(el("div", "label", "Read this before trusting it")); const ul = el("ul"); (w.caveats || []).forEach(x => ul.append(el("li", null, x))); cv.append(ul); body.append(cv);
  }
  function vTBacktest(t, body) {
    const b = t.backtest; if (!b) { body.append(empty("No backtest yet", "On the Oracle server run: ~/agent-hq-trading/trading_bot/server/tb backtest 365. It replays the rules over past news and prices.")); return; }
    const s2 = b.summary || {}, ta = b.tradingAgents || {};
    body.append(el("div", "small", `Last ${b.days} days · ${b.headlines} headlines → ${b.stories} stories · ran ${ago(b.ranAt)}` + (b.complete === false ? ` · PARTIAL: ${b.triagedPct}% of the news read so far, run it again to finish` : "")));
    const k = el("div", "kpis"); k.append(tk(String(s2.trades || 0), "Trades", `${s2.winRate == null ? "—" : s2.winRate + "%"} winners`)); k.append(tk(pct(s2.totalPct), "Total return", "SPY " + pct(b.spyPct), sgn((s2.totalPct || 0) - (b.spyPct || 0))));
    k.append(tk(pct(s2.avgPct), "Average trade", "max drop " + pct(s2.maxDrawdownPct), sgn(s2.avgPct))); k.append(tk(`${ta.approved || 0}/${ta.checked || 0}`, "TradingAgents approved", `approved avg ${pct(ta.approvedAvgPct)} · rejected avg ${pct(ta.rejectedAvgPct)}`)); body.append(k);
    if ((b.curve || []).length > 1) { const c = el("div", "card"); c.append(el("div", "label", "Backtest account value")); c.append(lineChart([{ vals: b.curve.map(p => p.equity), color: t.cfg.color }], b.curve.map(p => new Date(p.t).toLocaleDateString([], { month: "short", day: "numeric" })))); body.append(c); }
    if ((b.months || []).length) { const m = el("div", "card"); m.append(el("div", "label", "Month by month")); b.months.forEach(x => { const r = el("div", "vid"); r.append(el("span", "t", x.month)); r.append(el("span", "n " + sgn(x.pnl), "$" + x.pnl.toFixed(0))); r.append(el("span", "m", `${x.trades} trades · ${x.winRate == null ? "—" : x.winRate + "%"} won`)); r.append(el("span", "m", "")); m.append(r); }); body.append(m); }
    if (b.riskRules && Object.keys(b.riskRules).length) { const rr = el("div", "card"); rr.append(el("div", "label", "Risk rules that fired in the backtest")); Object.entries(b.riskRules).forEach(([n, v]) => { const r = el("div", "vid"); r.append(el("span", "t", n)); r.append(el("span", "n", "x" + v)); r.append(el("span", "m", "")); r.append(el("span", "m", "")); rr.append(r); }); body.append(rr); }
    const cv = el("div", "card"); cv.append(el("div", "label", "Read this before trusting it")); const ul = el("ul"); (b.caveats || []).forEach(x => ul.append(el("li", null, x))); cv.append(ul); body.append(cv);
    const c = el("div", "card"); c.append(el("div", "label", "Backtest trades")); (b.trades || []).slice().reverse().forEach(x => { const r = el("div", "vid"); r.append(el("span", "t", `${x.symbol} · ${x.event || ""}`)); r.append(el("span", "n " + sgn(x.pnl), pct(x.pnlPct)));
      r.append(el("span", "m", new Date(x.t).toLocaleDateString() + " · " + (x.exitReason || ""))); r.append(el("span", "m", x.tradingAgents ? "TradingAgents: " + x.tradingAgents : "")); c.append(r); }); body.append(c);
  }

  /* ---------------- fight & court ---------------- */
  const RES = { won: ["Won", "up"], lost: ["Lost", "down"], push: ["Void", ""], void: ["Void", ""], unresolved: ["Couldn't confirm", ""], open: ["", ""] };
  const usd = n => n == null ? "—" : (n < 0 ? "-$" : "+$") + Math.abs(n).toFixed(2);
  const when = iso => { const d = new Date(iso); return isNaN(d) ? "" : d.toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" }); };
  const STRC = { Strong: "#2fbf71", Medium: "#e5a93b", "Long shot": "#e2603c" };
  function tag(text, color) { const x = el("span", "pill", text); if (color) { x.style.color = color; x.style.borderColor = color; } return x; }
  function legLine(text, odds, status) {
    const r = el("div", "row between"); r.style.padding = "6px 0"; r.style.borderBottom = "1px solid rgba(255,255,255,.06)"; r.style.gap = "12px"; r.style.flexWrap = "nowrap"; r.style.alignItems = "flex-start";
    const t = el("div", null, text); t.style.fontWeight = "500"; t.style.flex = "1"; t.style.minWidth = "0";
    const o = el("div", null, odds + (status && RES[status] && RES[status][0] ? "  · " + RES[status][0] : "")); o.style.fontWeight = "700"; o.style.whiteSpace = "nowrap";
    r.append(t, o); return r;
  }
  function resultLine(b) {
    if (!b.status || b.status === "open") return null;
    const st = RES[b.status] || [b.status, ""];
    const x = el("div", "d " + st[1], `${st[0]}${b.profit != null ? " · " + usd(b.profit) + " on $100" : ""}`); x.style.fontWeight = "700"; return x;
  }
  function slip(p) {
    const c = el("div", "card");
    const h = el("div", "row between");
    h.append(el("h3", null, p.sgp ? `${p.game} · ${p.tier} same-game parlay` : `${p.sport.toUpperCase()} ${p.tier} parlay`), tag(p.strength, STRC[p.strength]));
    c.append(h);
    const book = el("div", null, p.sgp ? `Place on ${p.bookName} as a Same Game Parlay (${p.game})` : `Place on ${p.bookName} as one parlay`); book.style.fontWeight = "700"; book.style.margin = "4px 0 6px"; c.append(book);
    (p.legs || []).forEach(l => c.append(legLine(p.sgp ? (l.tap || l.text) : l.text, l.american, l.status)));
    const tot = el("div", "row between"); tot.style.marginTop = "8px"; const tl = el("div", null, p.sgp ? "Estimated total odds" : "Total odds"); const tv = el("div", null, (p.sgp ? "~" : "") + p.american); tv.style.fontWeight = "800"; tv.style.fontSize = "1.15em"; tot.append(tl, tv); c.append(tot);
    if (p.sgp) c.append(el("div", "small", `${p.bookName} prices same-game parlays itself, so the final number in the app can be different (usually a bit lower). Confirm the total odds in the app before placing.`));
    if (p.why) c.append(el("div", "why", p.why));
    const r = resultLine(p); if (r) c.append(r);
    const d = el("details"); d.append(el("summary", null, "Details"));
    d.append(el("div", "small", `Our estimate: hits about ${p.chancePct}% of the time (the odds imply ${p.impliedPct}%). Expected result ${usd(p.evPer100)} per $100 over many bets like this.`));
    const ul = el("ul"); (p.legs || []).forEach(l => { const li = el("li"); li.append(el("b", null, l.text)); li.append(el("div", "small", `Why: ${l.why}`)); li.append(el("div", "small", `In the app: ${l.where} · our chance ${l.chancePct}% vs ${l.impliedPct}% implied${l.final ? " · result: " + l.final : ""}`)); ul.append(li); });
    d.append(ul); d.append(el("div", "small", p.sgp ? "All legs are from one game and avoid combos the app blocks (both sides of a line, the same player and stat twice, moneyline + spread). Leg odds were live when posted; the chance assumes the legs are independent, so treat it as rough." : "One leg per game, so the app takes it as a normal parlay. Odds were live when posted; check the price in the app, it can move.")); c.append(d);
    return c;
  }
  function mainSlip(m) {
    const c = el("div", "card");
    const h = el("div", "row between"); h.append(el("h3", null, `Main event parlay · ${m.game}`)); if (m.strength) h.append(tag(m.strength, STRC[m.strength])); c.append(h);
    if ((m.legs || []).length) {
      const b = el("div", null, `Place on ${m.bookName} as a Same Game Parlay`); b.style.fontWeight = "700"; b.style.margin = "4px 0 6px"; c.append(b);
      m.legs.forEach(l => c.append(legLine(l.tap || l.text, l.american, l.status)));
    }
    if ((m.addOns || []).length) {
      c.append(el("div", "label", "Add in the app (odds not in our feed, you decide)"));
      m.addOns.forEach(a => { const r = legLine(a.bet, a.rating, null); c.append(r); if (a.why) c.append(el("div", "small", a.why)); });
    }
    if (m.american) { const tot = el("div", "row between"); tot.style.marginTop = "8px"; tot.append(el("div", null, "Estimated odds (checked legs only)")); const tv = el("div", null, "~" + m.american); tv.style.fontWeight = "800"; tot.append(tv); c.append(tot); }
    c.append(el("div", "small", "Adding legs changes the total. The app shows the final same-game parlay price, so confirm it before placing. The record tracks the checked legs only."));
    const r = resultLine(m); if (r) c.append(r);
    return c;
  }
  function dogCard(x) {
    const c = el("div", "card");
    const h = el("div", "row between"); h.append(el("h3", null, "UFC underdog pick"), tag(x.risk || "High risk", "#e2603c")); c.append(h);
    const book = el("div", null, `Place on ${x.bookName}`); book.style.fontWeight = "700"; book.style.margin = "4px 0 6px"; c.append(book);
    if (x.methodBet) c.append(legLine(x.methodBet, "price in app", null));
    c.append(legLine(x.methodBet ? `Or straight win: ${x.betText.split(": ").pop()}` : x.betText, x.american, (x.legs || [{}])[0].status));
    c.append(el("div", "why", `Why the odds look wrong: ${x.why || ""} Realistic path: ${x.path}.`));
    if (x.pathNote) c.append(el("div", "small", x.pathNote));
    const r = resultLine(x); if (r) c.append(r);
    const d = el("details"); d.append(el("summary", null, "Details")); const ul = el("ul");
    const L = { style: "Stance and style", matchup: "Matchup", form: "Form and activity", finishing: "Finishing record", weighIn: "Weigh-in", camp: "Camp and coaching", news: "Injuries and news", media: "Press and media", lineMove: "Line movement" };
    Object.entries(x.breakdown || {}).forEach(([k, v]) => { if (v) { const li = el("li"); li.append(el("b", null, (L[k] || k) + ": ")); li.append(document.createTextNode(v)); ul.append(li); } });
    d.append(ul); d.append(el("div", "small", `Our estimate: wins about ${x.chancePct}% of the time (the odds imply ${x.impliedPct}%).`)); c.append(d);
    return c;
  }
  function recordCard(t, body) {
    const R = t.state.record || {}; const c = el("div", "card"); c.append(el("div", "label", "Record (flat $100 per bet)"));
    (R.lines || []).forEach(l => { const x = el("div", null, l); x.style.fontWeight = "600"; x.style.padding = "3px 0"; c.append(x); });
    body.append(c);
  }
  function vFToday(t, body) {
    body.append(el("div", "small", "Research only: never places bets, never logs into a sportsbook. FanDuel and DraftKings only. No locks."));
    recordCard(t, body);
    const n = (t.state.cards || {}).nba;
    if (!n) { body.append(empty("No NBA slips yet", "NBA same-game parlays post every day at 1:27 PM.")); return; }
    body.append(el("div", "label", `NBA · ${n.date}`));
    if (n.propGameNames && n.propGameNames.length) body.append(el("div", "small", `Player props checked today (free plan): ${n.propGameNames.join(", ")}.`));
    if (n.message) body.append(el("div", "card", n.message));
    (n.parlays || []).forEach(p => body.append(slip(p)));
    const m = el("div", "card"); m.append(el("div", "label", "The #1 most-money play tonight"));
    const mr = n.money || [];
    if (!mr.length) m.append(el("div", "small", n.splitsMessage || "No splits yet today."));
    if (mr.length) { const top = el("div", null, `Most money: ${mr[0].game}: ${mr[0].line} (${mr[0].money}% of the money)${mr[0].fade ? " · opposite: " + mr[0].fade : ""}`); top.style.fontWeight = "800"; top.style.margin = "4px 0 8px"; m.append(top); }
    if (n.splitsAt) m.append(el("div", "small", `Updated ${ago(n.splitsAt)}.`));
    if (mr.length > 1) { const d = el("details"); d.append(el("summary", null, "All lines by money")); mr.forEach(r => d.append(legLine(`${r.game}: ${r.line}`, `${r.money}% money · ${r.bets}% bets`, null))); m.append(d); }
    m.append(el("div", "small", "% of money = share of the dollars bet on that side (DraftKings splits via VSiN / Action Network). It shows where the money is, not who wins."));
    body.append(m);
    if ((n.fades || []).length) {
      const f = el("div", "card"); f.append(el("div", "label", "Fade where the money is (tracked to test the theory, not a slip)"));
      n.fades.forEach(x => { f.append(legLine(x.betText.split(": ").pop() + ` · ${x.bookName}`, x.american, (x.legs || [{}])[0].status)); f.append(el("div", "small", `${x.betText.split(": ")[0]}. ${x.why}`)); });
      body.append(f);
    }
  }
  function keyFightCard(f) {
    const c = el("div", "card"); c.append(el("h3", null, `${f.role || "Key fight"} · ${f.fight}`));
    (f.picks || []).forEach(p => { c.append(legLine(p.bet, p.odds ? `${p.odds}${p.book ? " " + p.book : ""}${p.checked ? "" : " (check app)"}` : "check app", null)); if (p.why) c.append(el("div", "small", p.why)); });
    c.append(el("div", "small", "Winner and rounds odds come from our live FanDuel/DraftKings feed. Method, strikes and takedowns odds are from the research; confirm them in the app."));
    return c;
  }
  function vFUfc(t, body) {
    const u = (t.state.cards || {}).ufc;
    if (!u) { body.append(empty("No UFC card yet", "UFC posts every Friday at 8 PM (and Tuesdays when the Contender Series is on).")); return; }
    body.append(el("div", "label", `UFC · ${u.date}${u.event ? " · " + u.event : ""}`));
    if (u.noEvent || (u.message && !(u.parlays || []).length && !(u.keyFights || []).length)) { body.append(el("div", "card", u.message || "No UFC event this week")); return; }
    if (u.message) body.append(el("div", "card", u.message));
    (u.parlays || []).forEach(p => body.append(slip(p)));
    (u.keyFights || []).forEach(f => body.append(keyFightCard(f)));
    if (u.main) body.append(mainSlip(u.main));
    body.append(el("div", "label", "Underdogs that look mispriced · high risk"));
    if (u.dogMessage) body.append(el("div", "card", u.dogMessage));
    (u.underdogs || []).forEach(x => body.append(dogCard(x)));
  }
  function vFRecord(t, body) {
    recordCard(t, body); const R = t.state.record || {};
    if ((R.tierLines || []).length) { const c = el("div", "card"); c.append(el("div", "label", "By target odds")); R.tierLines.forEach(l => c.append(el("div", "small", l))); body.append(c); }
    body.append(el("div", "label", "Graded bets"));
    const h = t.state.history || []; if (!h.length) body.append(empty("Nothing graded yet", "Every parlay and underdog pick is graded automatically each morning."));
    h.forEach(b => body.append(b.kind === "ufc_dog" ? dogCard(b) : slip(b)));
  }
  function vFBooks(t, body) {
    const b = t.state.books || {}, cr = t.state.credits || {};
    const c = el("div", "card"); c.append(el("div", "label", "Books")); c.append(el("div", null, (b.active || []).join(" and ") + " only.")); c.append(el("div", "small", b.excluded || "")); body.append(c);
    const k = el("div", "kpis"); k.append(tk(cr.remaining == null ? "—" : String(cr.remaining), "Odds credits left this month", cr.plan || "")); body.append(k);
    const cost = el("div", "card"); cost.append(el("div", "label", "What the odds feed covers and costs"));
    const ul = el("ul"); (t.state.costInfo || []).forEach(x => ul.append(el("li", null, x))); cost.append(ul); body.append(cost);
    const rules = el("div", "card"); rules.append(el("div", "label", "Rules")); const ul2 = el("ul"); (t.state.rules || []).forEach(x => ul2.append(el("li", null, x))); rules.append(ul2); body.append(rules);
  }
  /* ---------------- HUD ---------------- */

  /* ---------------- Research Department: one study desk per business, a long report every Sunday for Claude ---------------- */
  const RD_DESKS = ["tiktok", "bounce", "ambient", "linkedai", "trading"];
  const RD_NAME = { tiktok: "TikTok", bounce: "Bounce Theory", ambient: "Ambient Escape", linkedai: "LinkedAI", trading: "Trading" };
  const RD_PROMPT = "Read every data/research-dept/*/latest.md in my repo omarjaradat2006-sudo/agent-hq. Compare each report with how my system works now (agents/SYSTEM_MAP.md, my skills, agent prompts, templates, editor). Apply every change that's clearly an improvement and safe; list anything that needs my decision or money. Then tell me in one short list what changed and what I should film or do this week.";
  async function commitInbox(mutate, message) {
    const path = "contents/data/research-dept/inbox.json";
    for (let attempt = 0; attempt < 3; attempt++) {
      const r = await gh(path + "?ref=main&t=" + Date.now(), { cache: "no-store" }).catch(e => { if (e.message === "access") return { ok: false, status: 404 }; throw e; });
      let st = { desks: {} }, sha;
      if (r.ok) { const f = await r.json(); sha = f.sha; st = JSON.parse(b64ToText(f.content)); } else if (r.status !== 404) throw new Error("http " + r.status);
      st.desks = st.desks || {}; mutate(st); st.updatedAt = new Date().toISOString().replace(/\.\d+Z$/, "Z");
      const put = await gh(path, { method: "PUT", body: JSON.stringify({ message, content: textToB64(JSON.stringify(st, null, 1) + "\n"), ...(sha ? { sha } : {}), branch: "main" }) });
      if (put.ok) return st; if (put.status !== 409 && put.status !== 422) throw new Error("http " + put.status);
    }
    throw new Error("busy");
  }
  function rdSave(t, mutate, msg, okMsg, btn) {
    if (!LS.get("hq.ghToken")) { openSettings("Connect GitHub once so your topic and inspo boxes save by themselves."); return; }
    if (btn) btn.disabled = true; toast("Saving…");
    commitInbox(mutate, msg).then(st => { t.inbox = st; toast(okMsg); renderPanel(); })
      .catch(e => { if (btn) btn.disabled = false; toast(e.message === "token" ? "GitHub token expired: open settings" : e.message === "access" ? "Token can't write to agent-hq." : "Couldn't save, try again"); });
  }
  function rdReports(list, c) {
    if (!(list || []).length) { c.append(el("div", "small", "No report yet. The first one lands Sunday by 9 AM.")); return; }
    list.slice(0, 12).forEach(r => { const row = el("div", "row between"); row.style.cssText = "padding:6px 0;border-top:1px solid rgba(255,255,255,.06);gap:10px";
      row.append(el("span", null, r.date + (r.pages ? ` · about ${r.pages} pages` : "")));
      const act = el("div", "row"); const v = el("a", "btn", "Open"); v.href = ROOT + r.path; v.target = "_blank"; v.rel = "noopener";
      const d = el("a", "btn primary", "Download"); d.href = ROOT + r.path; d.setAttribute("download", r.path.split("/").slice(-2).join("-")); act.append(v, d); row.append(act); c.append(row); });
  }
  function rdPromptCard(body) {
    const c = el("div", "card brief"); c.append(el("div", "label", "Every Sunday"));
    c.append(el("div", "why", "Reports land Sunday by 9 AM. Copy this, paste it into Claude, and Claude reads every desk's report and upgrades your system."));
    const b = el("button", "btn primary", "Copy Sunday prompt for Claude"); b.onclick = copyText(RD_PROMPT, c, "Copied. Paste it into Claude."); c.append(b); body.append(c);
  }
  function rdAdStudyCard(t, body) {
    const a = t.adStudy; const c = el("div", "card"); const top = el("div", "row between");
    top.append(el("strong", null, "Meta Ad Study (Growth Architect)")); top.append(pill(!a ? "idle" : a.finished ? "ok" : "working")); c.append(top);
    c.append(el("div", "small muted", "Daily 4:23 AM: real Meta ads by category (EU/UK reach only), scored by how long they run. Winning formulas every Sunday 5:23 AM."));
    if (!a) { c.append(el("div", "small", "First run tomorrow at 4:23 AM.")); body.append(c); return; }
    const k = el("div", "kpis"); k.append(tk(String(a.pulled || 0), "Ads pulled " + (a.day || ""), (a.newAds || 0) + " new"));
    k.append(tk(String(a.winners || 0), "Winners stored", (a.newWinners || 0) + " new today")); k.append(tk(`${a.geminiUsed || 0}/${a.geminiCap || 20}`, "Gemini calls today"));
    k.append(tk(String(a.tokenDaysLeft), "Token days left", "expires Feb 11 2027")); c.append(k);
    if (a.tokenWarning) c.append(el("div", "small", "Warning: the Meta token expires soon. Make a new one and replace META_ADLIB_TOKEN on the server."));
    (a.errors || []).slice(-2).forEach(e => c.append(el("div", "small muted", "Error: " + e)));
    const row = el("div", "row"); const st = el("a", "btn", "Status"); st.href = ROOT + "data/research-dept/ad-study/status.md"; st.target = "_blank"; st.rel = "noopener"; row.append(st);
    if (a.formulasAt) { const f = el("a", "btn primary", "Formulas " + a.formulasAt); f.href = ROOT + "data/research-dept/ad-study/formulas.md"; f.target = "_blank"; f.rel = "noopener"; row.append(f); }
    else row.append(el("span", "small muted", "First formulas: Sunday 5:23 AM"));
    c.append(row); body.append(c);
  }
  function vRDOverview(t, body) {
    rdPromptCard(body);
    rdAdStudyCard(t, body);
    const ds = t.state.desks || {};
    RD_DESKS.forEach(id => { const d = ds[id] || {}; const c = el("div", "card"); const top = el("div", "row between");
      top.append(el("strong", null, RD_NAME[id] + " desk")); const a = t.agents.find(x => x.id === id); top.append(pill(a ? a.status : "idle")); c.append(top);
      const ib = ((t.inbox || {}).desks || {})[id] || {};
      if (id === "trading") { const lab = t.lab || {}; c.append(el("div", "small", lab.week ? `Research Lab week ${lab.week} (${lab.focus}) · ${(lab.counts || {}).sourcesRead || 0} sources read · report ${lab.done ? "done" : "Sunday " + new Date(lab.endsAt).toLocaleDateString()}` : "Research Lab not started")); }
      else { c.append(el("div", "small", (d.focus ? "Focus: " + d.focus : "Picks its focus on its next chunk") + (d.mode === "topic" ? " (your topic)" : " (auto)")));
        c.append(el("div", "small muted", `${d.notes || 0} sources this week · ${d.callsToday || 0}${d.budget ? "/" + d.budget : ""} Gemini calls today · ${d.ownKey === false ? "on the team key (slower)" : "own key"}`)); }
      if (ib.topic && ib.topic.text) c.append(el("div", "small", "Your topic: " + ib.topic.text));
      const latest = (d.reports || [])[0]; const row = el("div", "row");
      const open = el("button", "btn", "Open desk"); open.onclick = () => { tab = id; renderPanel(); }; row.append(open);
      if (latest) { const dl = el("a", "btn primary", "Latest report " + latest.date); dl.href = ROOT + latest.path; dl.setAttribute("download", latest.path.split("/").slice(-2).join("-")); row.append(dl); }
      c.append(row); body.append(c); });
  }
  function rdTopicCard(t, id, body, hint) {
    const ib = ((t.inbox || {}).desks || {})[id] || {}; const d = (t.state.desks || {})[id] || {};
    const c = el("div", "card brief"); c.append(el("div", "label", "This week's topic"));
    c.append(el("div", "why", hint));
    if (ib.topic && ib.topic.text) { c.append(el("div", null, ib.topic.text)); c.append(el("div", "small muted", "Set " + ago(ib.topic.at) + (d.topicUsed ? " · already covered in a report: set a new one or clear it" : " · the desk spends most of the week on it"))); }
    else c.append(el("div", "small muted", "No topic: AUTO MODE. The desk picks its own focus from your weakest numbers and says why in the report."));
    const ta = el("textarea"); ta.className = "tokin"; ta.rows = 6; ta.style.width = "100%"; ta.maxLength = 4000; ta.placeholder = "e.g. \"How video structures are supposed to work\"";
    const row = el("div", "row"); const sv2 = el("button", "btn primary", "Save topic");
    sv2.onclick = () => { const v = ta.value.trim(); if (!v) return; const now = new Date().toISOString().replace(/\.\d+Z$/, "Z");
      rdSave(t, st => { st.desks[id] = st.desks[id] || {}; st.desks[id].topic = { text: v, at: now }; }, `Omar: ${id} topic`, "Saved · the desk picks it up within the hour", sv2); };
    row.append(sv2);
    if (ib.topic && ib.topic.text) { const cl = el("button", "btn", "Clear (back to auto)"); cl.onclick = () => rdSave(t, st => { st.desks[id] = st.desks[id] || {}; st.desks[id].topic = null; }, `Omar: clear ${id} topic`, "Cleared · auto mode from the next plan", cl); row.append(cl); }
    c.append(ta, row); body.append(c);
  }
  function rdInspoCard(t, id, body) {
    const ib = ((t.inbox || {}).desks || {})[id] || {}; const d = (t.state.desks || {})[id] || {}; const done = d.inspo || {};
    const c = el("div", "card"); c.append(el("div", "label", "Inspo box"));
    c.append(el("div", "why", "Paste links: videos, pages, channels or accounts. The desk studies each one first and explains what to copy in the report."));
    (ib.inspo || []).slice().reverse().slice(0, 15).forEach(x => { const r = el("div", "row between"); r.style.cssText = "padding:6px 0;border-top:1px solid rgba(255,255,255,.06);gap:10px";
      const l = el("div"); const u = safeUrl(x.url); const a = el(u ? "a" : "span", null, x.url.slice(0, 70)); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; } l.append(a);
      if (x.note) l.append(el("div", "small muted", x.note)); const st = done[x.id]; if (st && st.copy && st.copy.length) l.append(el("div", "small", "Copy: " + st.copy.join(" · ")));
      const s2 = id === "trading" ? "Sent to the lab" : st ? (st.status === "studied" ? "Studied" : st.v ? "Couldn't open" : "Retrying") : "Next chunks";
      if (st && st.why) l.append(el("div", "small muted", "Why: " + st.why));
      r.append(l, el("span", "pill s-" + (s2 === "Studied" || s2 === "Sent to the lab" ? "ok" : s2 === "Couldn't open" ? "error" : "waiting"), s2));
      const rm = el("button", "btn", "×"); rm.title = "Remove"; rm.onclick = () => rdSave(t, s3 => { s3.desks[id] = s3.desks[id] || {}; s3.desks[id].inspo = (s3.desks[id].inspo || []).filter(y => y.id !== x.id); }, `Omar: remove ${id} inspo`, "Removed", rm); r.append(rm);
      c.append(r); });
    const inp = el("input"); inp.className = "tokin"; inp.placeholder = "https://…"; inp.style.width = "100%";
    const note = el("input"); note.className = "tokin"; note.placeholder = "What to look at (optional)"; note.style.width = "100%"; note.maxLength = 300;
    const b = el("button", "btn primary", "Add link");
    b.onclick = () => { const urls = inp.value.split(/\s+/).map(v => safeUrl(v.trim())).filter(Boolean); if (!urls.length) { toast("Paste a full link starting with https://"); return; }
      const now = new Date().toISOString().replace(/\.\d+Z$/, "Z");
      rdSave(t, st => { st.desks[id] = st.desks[id] || {}; st.desks[id].inspo = [...(st.desks[id].inspo || []), ...urls.map((u, i) => ({ id: "i" + Date.now().toString(36) + i, url: u, note: note.value.trim(), at: now }))].slice(-40); },
        `Omar: ${id} inspo`, "Saved · studied in the next chunks", b); };
    c.append(inp, note, b); body.append(c);
  }
  function vRDDesk(t, body) {
    const id = tab; const d = (t.state.desks || {})[id] || {};
    const hints = { tiktok: "e.g. \"Study how the top discipline creators open their videos\" or \"Why do my 30-second videos die at 2 seconds?\"",
      bounce: "e.g. \"How marble race channels pick titles and thumbnails\" or \"Shorts vs long videos for simulation channels\"",
      ambient: "e.g. \"How the biggest rain channels pick video length\" or \"What makes Islamic reminder Shorts get shared\"",
      linkedai: "e.g. \"How Teal and Jobscan onboard new users\" or \"Which ads do AI resume tools run\"" };
    rdTopicCard(t, id, body, "Type what this desk should study this week. " + (hints[id] || ""));
    rdInspoCard(t, id, body);
    const p = el("div", "card"); p.append(el("div", "label", `This week · since ${d.weekStart || "-"}`));
    p.append(el("div", null, d.focus ? "Focus: " + d.focus : "The desk picks its focus on its next chunk."));
    if (d.why) p.append(el("div", "small muted", "Why: " + d.why));
    const k = el("div", "kpis"); k.append(tk(String(d.notes || 0), "Sources read", Object.entries(d.byKind || {}).map(([a, n]) => `${a} ${n}`).join(" · ")));
    k.append(tk(`${d.callsToday || 0}${d.budget ? "/" + d.budget : ""}`, "Gemini calls today", d.keyName || ""));
    k.append(tk(String(d.queue || 0), "Waiting to read", (d.frontier || 0) + " links found in pages"));
    p.append(k);
    if (d.guard) p.append(el("div", "small muted", d.guard));
    (d.recent || []).forEach(r => { const x = el("div", "vid"); const u = safeUrl(r.url); const a = el(u ? "a" : "span", "t", r.title || r.kind); if (u) { a.href = u; a.target = "_blank"; a.rel = "noopener"; }
      x.append(a, el("span", "n", (r.usefulness || "-") + "/10"), el("span", "m", r.kind || ""), el("span", "m", r.date || "")); p.append(x); });
    body.append(p);
    const rc = el("div", "card"); rc.append(el("div", "label", "Weekly reports (for Claude)")); rdReports(d.reports, rc); body.append(rc);
  }
  function vRDTrading(t, body) {
    const d = (t.state.desks || {}).trading || {}; const lab = t.lab || {};
    rdTopicCard(t, "trading", body, "The trading Research Lab reads this first (e.g. \"Read TJR's full bootcamp on YouTube, every video, analyze it fully\"). The department finds the real videos for free and hands them to the lab. Nothing about the bot or its trades changes.");
    rdInspoCard(t, "trading", body);
    const p = el("div", "card"); p.append(el("div", "label", "Research Lab this week"));
    if (lab.week) { p.append(el("div", null, `Week ${lab.week}, focus ${lab.focus}. Report ${lab.done ? "written" : "due " + new Date(lab.endsAt).toLocaleString([], { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}.`));
      const c = lab.counts || {}; const k = el("div", "kpis"); k.append(tk(String(c.sourcesRead || 0), "Sources read", `${c.videos || 0} videos · ${c.papers || 0} papers`)); k.append(tk(String(c.lessons || 0), "Lessons")); k.append(tk(`${c.passed || 0}`, "Rules passed", `${c.rulesTested || 0} tested`)); p.append(k);
      if (lab.done) p.append(el("div", "small", "The lab has finished this week. A new week starts when it's started again (tb lab start 7 crypto on the server)."));
      (lab.log || []).slice(0, 5).forEach(l => p.append(el("div", "small muted", l))); }
    else p.append(el("div", "small", "The Research Lab isn't running right now."));
    if (d.labTopic && d.labTopic.text) p.append(el("div", "small", `Topic handed to the lab: ${d.labTopic.text} (${d.labTopic.videos} videos found)`));
    body.append(p);
    const rc = el("div", "card"); rc.append(el("div", "label", "Weekly reports")); rdReports(d.reports, rc); body.append(rc);
  }
  function renderHUD() {
    const all = Object.values(M.teams); const working = all.reduce((n, t) => n + t.agents.filter(a => a.status === "working").length, 0);
    const pending = all.filter(t => !t.cfg.paused).reduce((n, t) => n + (t.cfg.id === "lab" ? labView(b => isSystem(b) || BIZ_ALL.includes(b)).state.ideas : (t.state.ideas || [])).filter(i => (i.status || "pending") === "pending").length, 0);
    const tk = (M.teams.tiktok.metrics || {}).kpis || []; const fol = tk.find(k => k.label === "Followers");
    const yk = (M.teams.youtube.metrics || {}).kpis || []; const subs = yk.filter(k => /subscribers$/.test(k.label)).reduce((n, k) => n + (k.value || 0), 0);
    const chips = $("#chips"); chips.replaceChildren();
    const chip = (v, k, d) => { const c = el("div", "chip"); c.append(el("div", "v", v)); c.append(el("div", "k", k)); if (d) c.append(d); chips.append(c); };
    chip(String(working), "Working now"); chip(String(pending), "Ideas to review");
    if (fol) chip(fmt(fol.value), "TikTok followers", fol.delta ? el("div", "d " + (fol.delta >= 0 ? "up" : "down"), (fol.delta >= 0 ? "+" : "") + fol.delta) : null);
    if (subs) chip(fmt(subs), "YouTube subs");
    const ta = M.teams.trading && M.teams.trading.state.account;
    if (ta && ta.totalPct != null) chip((ta.totalPct >= 0 ? "+" : "") + ta.totalPct.toFixed(2) + "%", "Paper P&L");
    const fr = M.teams.fight && (M.teams.fight.state.record || {}).all;
    if (fr && fr.bets) chip(`${fr.won}-${fr.lost}`, "Bets record", el("div", "d " + (fr.per100 >= 0 ? "up" : "down"), (fr.per100 >= 0 ? "+$" : "-$") + Math.abs(fr.per100).toFixed(2) + " per $100"));
    $("#liveText").textContent = "Live · " + all.filter(t => t.hired && !t.cfg.virtual).length + " of " + all.filter(t => !t.cfg.virtual).length + " teams hired";
    const bar = $("#teambar"); bar.replaceChildren();
    CFG.teams.forEach(c => { const t = M.teams[c.id]; const b = el("button"); b.dataset.id = c.id; const sw = el("span", "sw"); sw.style.background = c.color; b.append(sw, document.createTextNode(c.virtual ? "HQ" : c.name));
      if (t.agents.some(a => a.status === "working")) b.append(el("span", "live")); b.onclick = () => focusTeam(c.id); bar.append(b); });
    { const b = el("button"); b.dataset.id = "schedule"; const sw = el("span", "sw"); sw.style.background = "#e8e3ff"; b.append(sw, document.createTextNode("Schedule")); b.onclick = openCalendar; bar.append(b); }
    syncTeambar();
    const tr = $("#tickerTrack"); tr.replaceChildren();
    const items = all.flatMap(t => t.log.slice(0, 6).map(l => ({ ...l, team: t }))).sort((a, b) => (b.t || "").localeCompare(a.t || "")).slice(0, 24);
    (items.length ? items : [{ msg: "Waiting for the first agent run…", team: M.teams.hq }]).forEach(i => { const s = el("span"); const b = el("b", null, (i.team.cfg.virtual ? "" : i.team.cfg.name + " · ") + (i.agent || "") + "  "); b.style.color = i.team.cfg.color; s.append(b, document.createTextNode((i.msg || "") + (i.t ? "  · " + ago(i.t) : ""))); tr.append(s); });
  }

  /* ---------------- boot ---------------- */
  async function refresh(first) {
    const changed = await load(); if (!M) return;
    if (changed || first) { buildWorld(); renderHUD(); if (focused) renderPanel(); if (first) { setVB(fitBox(worldBox, .96)); if (START && M.teams[START]) setTimeout(() => focusTeam(START), 500); } else if (focused) setVB(vb); else setVB(fitBox(worldBox, .96)); }
  }
  $("#back").onclick = zoomOut;
  { const g = el("button", "gear", "⚙"); g.setAttribute("aria-label", "Settings"); g.title = "Settings"; g.onclick = () => openSettings(); $(".hud-top").append(g); }
  refresh(true).then(enablePanZoom);
  setInterval(refresh, 60000);
})();
