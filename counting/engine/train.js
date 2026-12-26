/*
 * The number train. A locomotive stands on a long watercolour; for every number the brush
 * paints one more wagon behind it: the wagon, that many things on top in one sweep, and the
 * numeral on its side. Then the number is said. Once, in the whole film: how many there are
 * is seen, never counted again (owner, 2026-12-25). At the end the train drives past.
 *
 * Arabic runs the other way: the locomotive stands on the right and looks right.
 * seek(t) draws any frame; window.__CFG = { lang, durs, title, count }; window.__film = the timeline.
 */
(function () {
  "use strict";
  const T = window.THREE, P = window.Paint, A = window.Art, B = window.Brush;
  const { clamp, lerp, smooth, fbm, hash } = P, { minJerk, curve, timing, makeStroke, reach, samplesOf, boxOf, pathBox } = window.Hand;
  const CFG = window.__CFG, W = 1920, H = 1080, HC = 2600, N = CFG.count || 20, RTL = CFG.lang === "ar", S = RTL ? -1 : 1;
  const PITCH = 880, RAIL = 300, R = B.DIM.R, st = window.Stage({ W, H, HC });
  const slot = (n) => S * n * PITCH;

  // ------------------------------------------------------------------ what a wagon is
  const CARGO = ["apple", "pear", "plum", "berry", "shell", "leaf", "lantern", "mushroom", "drop", "carrot", "tulip", "pebble", "flower", "apple", "pear", "plum", "berry", "lantern", "shell", "drop"];
  const COAT = { red: ["#e8604c", "#c23c3c"], orange: ["#f3a04a", "#dd7431"], yellow: ["#f6cf5c", "#e6a63c"], green: ["#8fc25a", "#4f9852"], teal: ["#58bdb2", "#2d8a94"], blue: ["#6fa9e2", "#4275c0"], violet: ["#a98bd8", "#7257b4"], pink: ["#f09ab8", "#d4628e"] };
  const COATS = ["teal", "violet", "yellow", "blue", "green", "violet", "teal", "yellow", "orange", "blue", "green", "orange", "yellow", "teal", "pink", "yellow", "blue", "violet", "green", "orange"];
  const BODY = "M-372 -252 L372 -252 L372 166 L-372 166 Z", PANEL = "M-262 -176 C-262 -190 -256 -196 -242 -196 L242 -196 C256 -196 262 -190 262 -176 L262 92 C262 106 256 112 242 112 L-242 112 C-256 112 -262 106 -262 92 Z";
  const FRAME = "M-376 164 L376 164 L376 200 L-376 200 Z M374 174 L444 174 L444 190 L374 190 Z M-374 174 L-374 190 L-444 190 L-444 174 Z";
  const EYE = -42;                                                         // the middle of the panel
  function numeral(n, X) {
    const s = String(n), two = s.length > 1, HH = two ? 236 : 258, r = two ? 25 : 28, strokes = [], list = [];
    if (RTL) {
      const D = [...s].map((d) => A.ARABIC[String.fromCharCode(0x660 + +d)]), gap = 62, total = D.reduce((a, d) => a + d[0] * HH, 0) + (D.length - 1) * gap;
      let x = -total / 2; D.forEach(([w, k, way]) => { list.push({ ox: x, r: r * k, way, dot: k > 1.2 }); x += w * HH + gap; });
    } else {
      const wid = 0.66 * HH, gap = two ? (s[0] === "2" ? 44 : 26) : 0, x0 = -(s.length * wid + (s.length - 1) * gap) / 2 - (two && s[0] === "1" ? 14 : 0);
      [...s].forEach((ch, k) => list.push({ ox: x0 + k * (wid + gap) + (ch === "1" ? 0.07 * HH : 0), r, way: A.DIGITS[ch] }));
    }
    list.forEach(({ ox, r, way, dot }) => way.split("/").forEach((part) => {
      let pts = [];
      part.split("|").forEach((c) => { const q = curve(c.trim().split(/\s+/).map((xy) => { const [x, y] = xy.split(",").map(Number); return [ox + x * HH, EYE - HH / 2 + y * HH, 1]; })); pts = pts.concat(pts.length ? q.slice(1) : q); });
      const tm = timing(pts), L = tm.len;
      pts = pts.map(([x, y], i) => { const a = pts[Math.max(0, i - 8)], b = pts[Math.min(pts.length - 1, i + 8)], th = Math.atan2(b[1] - a[1], b[0] - a[0]), w = 0.88 + 0.2 * Math.abs(Math.sin(th - 0.45));
        return [x, y, dot ? r * w : r * w * (0.78 + 0.22 * smooth(0, 30, tm.acc[i])) * (0.76 + 0.24 * smooth(0, 44, L - tm.acc[i]))]; });
      strokes.push(Object.assign(makeStroke(pts, 430, 0.11, { min: 0.16 }), { X, Y: 0 }));
    }));
    return strokes;
  }
  /** That many things on top: up to ten in a row; from 11 on a full row of ten and the rest above it. */
  function cargo(n, X) {
    const art = A.ART[CARGO[(n - 1) % 20]], rows = n > 10 ? [10, n - 10] : [n], pitch = Math.min(172, 706 / Math.max(...rows)), s = pitch / 196, items = [], strokes = [];
    rows.forEach((m, r) => {
      const y = -252 - 84 * s - r * 170 * s, xs = Array.from({ length: m }, (_, i) => S * (i - (m - 1) / 2) * pitch);
      if (r) xs.forEach((_, i) => { xs[i] = S * (i - 4.5) * pitch; });      // over the first ones of the row below, so ten and some reads at once
      xs.forEach((x) => items.push([x, y, s]));
      const a = xs[0] - S * 0.3 * pitch, b = xs[m - 1] + S * 0.3 * pitch, wob = 16 * s, k = Math.max(2, m + 1);
      strokes.push(Object.assign(makeStroke(curve(Array.from({ length: k }, (_, i) => [lerp(a, b, i / (k - 1)), y + 6 * s + (i % 2 ? wob : -wob), Math.min(92 * s, 1.9 * R)])), 760, 0.09, { min: 0.24 }), { X, Y: 0 }));
    });
    return { art, items, strokes, s };
  }

  // ------------------------------------------------------------------ the locomotive, looking left (mirrored in Arabic)
  const mx = (d) => (RTL ? d.replace(/(-?[\d.]+) (-?[\d.]+)/g, (_, x, y) => `${-x} ${y}`) : d), mw = (w) => w.map((c) => c.map(([x, y, r]) => [S * x, y, r]));
  const BOILER = "M-400 -64 C-424 -60 -434 -20 -434 34 C-434 92 -424 130 -400 134 L84 134 L84 -64 Z", DOME = "M-176 -62 C-176 -138 -72 -138 -72 -62 Z", CAB = "M84 164 L84 -248 L350 -248 L350 164 Z", CABWIN = "M132 -200 L302 -200 L302 -72 L132 -72 Z";
  const ROOF = "M50 -296 C130 -318 304 -318 384 -296 L384 -248 L50 -248 Z", CHIMNEY = "M-346 -62 L-336 -186 L-376 -240 L-240 -240 L-280 -186 L-270 -62 Z", BASE = "M-446 134 L84 134 L84 164 L362 164 L362 200 L-446 200 Z M360 174 L440 174 L440 190 L360 190 Z", CATCH = "M-446 160 L-536 272 L-410 272 L-410 200 L-446 200 Z";
  const LOCO = { strokes: null, parts: [
    { fill: CHIMNEY, pig: ["#5b5f6e", "#3a3c4c"] }, { fill: BASE, pig: ["#6a6672", "#46424f"] }, { fill: CATCH, pig: ["#e9b13a", "#c9852a"] }, { fill: ROOF, pig: ["#5b5f6e", "#3a3c4c"] },
    { fill: [BOILER, DOME], pig: ["#e8503f", "#b22c37"], way: [[[-376, -22, 38], [-200, -28, 38], [-124, -92, 30], [-60, -26, 38], [46, -20, 38], [46, 50, 40], [-370, 50, 42], [-376, 98, 34], [44, 98, 36]]] },
    { fill: `${CAB} ${CABWIN}`, hole: true, pig: ["#4f9fd6", "#2d65a8"], way: [[[108, 120, 28], [108, -222, 24], [328, -222, 24], [326, -60, 26], [324, 0, 34], [150, 4, 40], [150, 86, 40], [312, 96, 40]]] } ],
    line: `${BOILER} ${DOME} ${CAB} ${CABWIN} ${ROOF} ${CHIMNEY} ${CATCH} M-300 -62 L-300 134 M-30 -62 L-30 134 M-376 -214 L-240 -214 M-470 190 L-456 272 M-500 228 L-480 272` };

  // ------------------------------------------------------------------ the timeline
  const cells = [], audio = [], keys = [{ t0: -1, t1: -1, x: slot(0) + S * 60, y: -210, z: 0.7 }], look = (t0, t1, x, y, z) => keys.push({ t0, t1, x, y, z });
  function cell(n, X, t0) {
    const c = { n, X, Y: 0, ev: [], ink: ["#888"], at: t0, pose: "off" };
    c.go = (to, d, col) => { c.ev.push({ type: "travel", from: c.pose, to, t0: c.at, t1: c.at + d, col }); c.at += d; c.pose = to; };
    c.paint = (strokes, col, first = 0.44) => strokes.forEach((q) => { const p = q.pts[0], e = q.pts[q.pts.length - 1], a = { x: X + p[0], y: p[1] };
      c.go(a, c.pose === "off" ? first : reach(Math.hypot(a.x - c.pose.x, a.y - c.pose.y)) * 0.85, col); q.t0 = c.at; q.t1 = c.at + q.dur; q.col = col; c.ev.push({ type: "stroke", st: q, col, t0: q.t0, t1: q.t1 }); c.at = q.t1; c.pose = { x: X + e[0], y: e[1] }; });
    cells.push(c); return c;
  }
  let t = 1.3;
  { const c = cell(0, slot(0), t); c.parts = LOCO.parts.map((q) => ({ ...q, strokes: (q.way ? mw(q.way) : []).map((w) => Object.assign(makeStroke(curve(w), 1150, 0.09, { min: 0.3 }), { X: c.X, Y: 0 })) }));
    c.parts.filter((q) => q.strokes.length).forEach((q, i) => { if (i) c.go("off", 0.34, null); c.paint(q.strokes, q.pig[0]); }); c.go("off", 0.45, null); t = c.at - 0.25; }
  for (let n = 1; n <= N; n++) {
    look(t, t + 1.05, slot(n) - S * 150, -46, 1);
    const c = cell(n, slot(n), t + 0.62), coat = COAT[COATS[n - 1]]; c.coat = coat; c.kind = CARGO[(n - 1) % 20]; c.inkn = A.INK[c.kind];
    c.body = [Object.assign(makeStroke(curve([[-300, -224, 34], [0, -224, 34], [312, -222, 40], [318, -120, 58], [318, 40, 58], [308, 134, 44], [0, 140, 34], [-308, 134, 44], [-318, 40, 58], [-318, -120, 58], [-300, -205, 40]].map(([x, y, r]) => [S * x, y, r])), 1250, 0.09), { X: c.X, Y: 0 })];
    c.cargo = cargo(n, c.X); c.num = numeral(n, c.X);
    c.paint(c.body, coat[0], 0.5); c.go("off", 0.34, null); c.paint(c.cargo.strokes, c.cargo.art.pig[0]); c.paint(c.num, c.inkn[0]);
    c.said = c.at + 0.03; audio.push({ t: +c.said.toFixed(3), n, what: "number" }); c.go("off", 0.48, null);
    t = Math.max(c.at - 0.1, c.said + CFG.durs[n - 1] + 0.2); c.end = t;
  }
  // back along the train to its front, and off it goes
  const GLIDE = t + 0.1, GLIDET = 1.6 + 0.17 * N, DEPART = GLIDE + GLIDET + 0.25, VMAX = 1750, ACC = 2.6, DIST = N * PITCH + 2900;
  look(GLIDE, GLIDE + GLIDET, slot(0) + S * 260, -190, 0.68);
  const ride = (tt) => { const u = Math.max(0, tt - DEPART); return u < ACC ? (VMAX * u * u) / (2 * ACC) : VMAX * (u - ACC / 2); };
  const END = DEPART + ACC / 2 + DIST / VMAX + 0.4;
  window.__film = { duration: +END.toFixed(3), audio, depart: DEPART, cells: cells.filter((c) => c.n).map((c) => ({ n: c.n, said: c.said, end: c.end })) };
  function camera(tt) {
    const at = (j, u) => { const k = keys[j]; if (j <= 0) return k; const f = minJerk((u - k.t0) / (k.t1 - k.t0)), a = at(j - 1, k.t0); return { x: lerp(a.x, k.x, f), y: lerp(a.y, k.y, f), z: lerp(a.z, k.z, f) }; };
    let i = keys.length - 1; while (i > 0 && tt < keys[i].t0) i--;
    const c = at(i, tt); return { x: c.x, y: c.y, z: c.z * (1 + 0.004 * Math.sin(tt * 0.5)) };
  }
  const brushAt = window.Hand.brush({ camera, cells });

  // ------------------------------------------------------------------ painting: every vehicle on its own sheet of glass
  const TW = 1160, TH = 860, OX = TW / 2, OY = 500, mv = (x, y) => [x + OX, y + OY];
  const shift = (q) => q.map((p) => ({ ...p, x: p.x + OX, y: p.y + OY }));
  const shapeOf = (d, hole) => (g) => { g.save(); g.translate(OX, OY); for (const q of [].concat(d)) g.fill(new Path2D(q), hole ? "evenodd" : "nonzero"); g.restore(); };
  function buildLoco(c) {
    const tile = new P.Tile(TW, TH);
    c.parts.forEach((q, i) => { const d = [].concat(q.fill).map(mx); P.paint(tile, { shape: shapeOf(d, q.hole), box: pathBox(d.join(" "), mv), samples: q.strokes.length ? shift(samplesOf(q.strokes, 1.04)) : null, pig: q.pig, dens: 1, seed: 20 + i, streak: 0.2, loose: 1, flow: 320, bloom: 0.3, grain: 1.7 }); });
    P.pencil(tile, mx(LOCO.line), mv, { seed: 5, width: 3.6, alpha: 0.74 });
    return tile.finish();
  }
  function buildWagon(c) {
    const tile = new P.Tile(TW, TH), { art, items, strokes, s } = c.cargo, seed = 100 + c.n * 30, map = ([x, y]) => (u, v) => [x + s * u + OX, y + s * v + OY];
    const fillAt = (d) => (g) => items.forEach(([x, y]) => { g.save(); g.translate(x + OX, y + OY); g.scale(s, s); g.fill(new Path2D(d)); g.restore(); });
    const span = items.reduce((b, [x, y]) => [Math.min(b[0], x - 105 * s), Math.min(b[1], y - 105 * s), Math.max(b[2], x + 105 * s), Math.max(b[3], y + 105 * s)], [1e9, 1e9, -1e9, -1e9]), box = [span[0] + OX, span[1] + OY, span[2] + OX, span[3] + OY];
    (art.pre || []).forEach(([d, c1, c2, dn], i) => P.paint(tile, { shape: fillAt(d), box, pig: [c1, c2], dens: 0.85 * dn, seed: seed + 9 + i, bloom: 0, loose: 0.3 }));
    const hl = items.flatMap(([x, y]) => (art.hl || []).slice(0, 2).map(([a, b, rx, ry, w]) => [x + s * a + OX, y + s * b + OY, rx * s * 1.1, ry * s * 1.1, w || 0]));
    P.paint(tile, { shape: fillAt(art.fill), box, samples: shift(samplesOf(strokes, 1)), pig: art.pig, dens: 1, seed, hl, streak: 0.12, loose: 0.45, flow: 420, bloom: 0 });
    items.forEach((p, i) => P.pencil(tile, art.line, map(p), { seed: seed + i, width: 2.3, alpha: 0.7 }));
    P.paint(tile, { shape: shapeOf(FRAME), box: pathBox(FRAME, mv), pig: ["#6a6672", "#46424f"], dens: 1, seed: seed + 3, bloom: 0, loose: 0.7 });
    P.paint(tile, { shape: shapeOf(`${BODY} ${PANEL}`, true), box: pathBox(BODY, mv), samples: shift(samplesOf(c.body, 1.05)), pig: c.coat, dens: 1, seed: seed + 5, streak: 0.22, loose: 1, flow: 420, bloom: 0.3, grain: 1.7 });
    P.pencil(tile, `${BODY} ${PANEL} M-318 -252 L-318 166 M318 -252 L318 166 M-372 -224 L372 -224`, mv, { seed: seed + 6, width: 3.2, alpha: 0.66 });
    c.num.forEach((q, i) => { const a = shift(samplesOf([q], 1)); P.paint(tile, { samples: a, box: boxOf(a), pig: c.inkn, dens: 1.08, seed: seed + 11 + i, volume: 0.2, streak: 0.45, bloom: 0, mixDir: [0.2, 0.9], over: true, id: 21 }); });
    return tile.finish();
  }
  function buildWheel() {
    const t = new P.Tile(200, 200), ring = (r) => `M${100 - r} 100 A${r} ${r} 0 1 1 ${100 + r} 100 A${r} ${r} 0 1 1 ${100 - r} 100 Z`, id = (x, y) => [x, y];
    P.paint(t, { shape: (g) => g.fill(new Path2D(`${ring(88)} ${ring(62)}`), "evenodd"), box: [8, 8, 192, 192], pig: ["#6a6672", "#3f3b48"], dens: 1.1, seed: 3, bloom: 0, loose: 0.6 });
    P.paint(t, { shape: (g) => g.fill(new Path2D(ring(20))), box: [78, 78, 122, 122], pig: ["#e9b13a", "#c9852a"], dens: 1.05, seed: 4, bloom: 0, loose: 0.4 });
    P.pencil(t, `${ring(88)} ${ring(62)} ${ring(20)} ` + [0, 1, 2, 3, 4].map((i) => { const a = i * 1.2566 + 0.3; return `M${100 + 20 * Math.cos(a)} ${100 + 20 * Math.sin(a)} L${100 + 62 * Math.cos(a)} ${100 + 62 * Math.sin(a)}`; }).join(" "), id, { seed: 8, width: 4.4, alpha: 0.8 });
    return t.finish();
  }
  function buildTitle() {
    const tw = 2300, th = 420, s = 0.7, tile = new P.Tile(tw * s, th * s), g = document.createElement("canvas").getContext("2d"), text = CFG.title, cols = ["tulip", "leaf", "tree", "drop", "plum", "apple", "boat"];
    const font = RTL ? `700 ${290 * s}px Scheherazade` : `900 ${230 * s}px Nunito`; g.font = font; g.direction = RTL ? "rtl" : "ltr"; const y = (RTL ? 250 : 285) * s;
    const bits = RTL ? text.split(" ") : [...text], gap = RTL ? 60 * s : 0, w = bits.map((b) => g.measureText(b).width), total = w.reduce((a, b) => a + b, 0) + gap * (bits.length - 1); let x = RTL ? (tw * s + total) / 2 : (tw * s - total) / 2, k = 0;
    bits.forEach((b, i) => { const at = x; x += RTL ? -(w[i] + gap) : w[i]; if (b === " ") return; const l = RTL ? at - w[i] : at;
      P.paint(tile, { shape: (q) => { q.font = font; q.direction = g.direction; q.textAlign = RTL ? "right" : "left"; q.fillText(b, at, y); }, box: [l - 6, 2, l + w[i] + 6, th * s - 2], pig: A.INK[cols[k++ % 7]], dens: 1.05, seed: 700 + i, bloom: 0, loose: 0.8, volume: 0.5 }); });
    return { tile: tile.finish(), tw, th };
  }

  // ------------------------------------------------------------------ GPU
  const { scene, tex, RGBA } = st, VERT = "varying vec2 vUv; varying vec2 vP; void main(){ vUv = vec2(uv.x, 1.0 - uv.y); vec4 w = modelMatrix * vec4(position, 1.0); vP = vec2(w.x, -w.y); gl_Position = projectionMatrix * viewMatrix * w; }";
  const PAPER = `const vec3 PAPER = vec3(${P.PAPER.map((v) => v.toFixed(4)).join(",")}); uniform sampler2D tTooth; float tooth(vec2 p){ return texture2D(tTooth, p / 1024.0).r; }`;
  const pg = (hex) => `vec3(${P.pigment(hex).map((v) => v.toFixed(3)).join(",")})`;
  // the land the line runs through: sky, far hills, meadow, the bed of the rails. The day goes by along it.
  const land = new T.Mesh(new T.PlaneGeometry(1, 1), new T.ShaderMaterial({ vertexShader: VERT, depthTest: false, depthWrite: false, uniforms: { uTime: st.time, tTooth: { value: st.tooth } }, fragmentShader: `varying vec2 vUv; varying vec2 vP;` + st.NOISE + PAPER + `
    float edge(float d){ return 0.5 * exp(-pow((d - 9.0) / 9.0, 2.0)); }
    void main(){
      float x = vP.x, y = vP.y, day = clamp(${S.toFixed(1)} * x / ${(20 * PITCH).toFixed(1)}, 0.0, 1.0), wob = 22.0 * (vn(vP / 90.0) - 0.5), n1 = fb(vP / vec2(560.0, 430.0)), n2 = fb(vP / 150.0 + 5.0);
      float far = -470.0 + 46.0 * sin(x * 0.0011 + 0.6) + 24.0 * sin(x * 0.0027 + 1.2) + wob, near = 150.0 + 26.0 * sin(x * 0.0016 + 2.0) + 10.0 * sin(x * 0.0043) + wob, h = tooth(vP), hu = tooth(vP + vec2(-1.6, -1.3));
      vec3 k = vec3(0.0); float rim = 0.0;
      if (y < far) { float v = clamp((far - y) / 900.0, 0.0, 1.0); vec3 sky = mix(${pg("#86bdea")}, mix(${pg("#f3b98a")}, ${pg("#9a8fd0")}, smoothstep(0.62, 1.0, day)), smoothstep(0.45, 0.85, day) * (0.95 - 0.5 * v));
        k = sky * mix(0.16, 0.62, v) * (0.45 + smoothstep(0.3, 0.72, n1)) * (0.85 + 0.3 * n2); rim = edge(far - y) * 0.3; }
      else if (y < near) { float v = (y - far) / (near - far); k = mix(${pg("#a9cf86")}, ${pg("#d3da86")}, smoothstep(0.2, 0.9, vn(vec2(x / 2600.0, 3.0)))) * mix(0.40, 0.20, v) * (0.55 + 0.8 * n1) * (0.85 + 0.3 * n2); rim = edge(y - far); }
      else { float v = (y - near) / 600.0; k = ${pg("#93c06a")} * mix(0.34, 0.62, clamp(v, 0.0, 1.0)) * (0.55 + 0.8 * n1) * (0.85 + 0.3 * n2); rim = edge(y - near) * 0.8; }
      k *= 0.72 * (1.0 + rim * 1.6) * (1.0 + 0.42 * (0.5 - h));
      // the bed, the sleepers, the rail
      float bed = smoothstep(286.0, 296.0, y + 0.3 * wob) * (1.0 - smoothstep(350.0, 372.0, y + 0.6 * wob)); k = mix(k, ${pg("#c9ad86")} * 0.62 * (0.7 + 0.6 * n2), bed * 0.9);
      float sl = abs(fract(x / 92.0) - 0.5) * 92.0, sleeper = (1.0 - smoothstep(15.0, 18.0, sl + 2.0 * (vn(vP / 9.0) - 0.5))) * smoothstep(311.0, 314.0, y) * (1.0 - smoothstep(334.0, 338.0, y)); k = mix(k, ${pg("#8a6242")} * (0.8 + 0.5 * n2), sleeper);
      float rail = smoothstep(298.5, 301.0, y) * (1.0 - smoothstep(310.0, 312.5, y)); k = mix(k, ${pg("#5f6272")} * 1.05, rail * 0.95);
      vec3 paper = PAPER * (1.0 + 0.115 * (h - hu));
      gl_FragColor = vec4(paper * exp(-k) * daylight(vP), 1.0);
    }` }));
  land.renderOrder = -30; land.frustumCulled = false; scene.add(land);
  // paint on glass: it takes light out of whatever lies under it, so a wagon can roll over the land
  const GLASS = `varying vec2 vUv; varying vec2 vP; varying float vK;` + st.NOISE + PAPER + `
    uniform sampler2D tK, tB, tT; uniform vec2 uRes; uniform float uT, uGlow;
    void main(){
      vec2 q = vUv * uRes; float h = tooth(q + 31.0); vec4 K = texture2D(tK, vUv), B = texture2D(tB, vUv);
      float age = uT - texture2D(tT, vUv).r, on = smoothstep(0.0, 0.15, age + 0.10 * (h - 0.5)), glow = step(20.5, B.b * 255.0) * step(B.b * 255.0, 21.5) * uGlow, wet = max(on * exp(-max(age - 0.8, 0.0) / 3.2), 0.8 * glow * on);
      float dens = mix(0.94 + 1.25 * B.r, 1.12 + 0.45 * B.r, wet) * (1.0 + 0.46 * (0.5 - h) * (1.0 - 0.6 * wet)) * (1.0 + 0.16 * glow);
      vec3 c = exp(-K.rgb * ${P.KMAX.toFixed(2)} * on * dens); float ln = K.a * smoothstep(0.10, 0.62, K.a * 0.75 + (h - 0.42) * 0.9 + 0.12);
      c *= mix(vec3(1.0), vec3(0.20, 0.175, 0.17), 0.86 * ln);
      if (wet > 0.01) { vec2 e = 2.0 / uRes, g = vec2(texture2D(tB, vUv + vec2(e.x, 0.0)).g - texture2D(tB, vUv - vec2(e.x, 0.0)).g, texture2D(tB, vUv + vec2(0.0, e.y)).g - texture2D(tB, vUv - vec2(0.0, e.y)).g) * 0.25;
        vec2 wav = vec2(vn(q / 23.0 + 3.0) - 0.5, vn(q / 23.0 + 40.0) - 0.5) * 0.30; vec3 nr = normalize(vec3(-g * 9.0 - wav * B.g, 1.0)), hv = normalize(normalize(vec3(-0.38, -0.30, 0.88)) + vec3(0.0, 0.0, 1.0)); float d = max(dot(nr, hv), 0.0);
        c += wet * B.a * (0.05 * pow(d, 110.0) + 0.15 * pow(d, 34.0)); }
      gl_FragColor = vec4(c, 1.0);
    }`;
  const mult = { transparent: false, blending: T.CustomBlending, blendSrc: T.DstColorFactor, blendDst: T.ZeroFactor, depthTest: false, depthWrite: false };
  function glass(tile, w, h) {
    const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.ShaderMaterial({ vertexShader: VERT.replace("void main(){", "varying float vK; void main(){ vK = 1.0;"), fragmentShader: GLASS, ...mult, uniforms: { uTime: st.time, tTooth: { value: st.tooth },
      tK: { value: tex(tile.K, tile.w, tile.h, ...RGBA, true) }, tB: { value: tex(tile.B, tile.w, tile.h, ...RGBA, true) }, tT: { value: tex(tile.T, tile.w, tile.h, T.RedFormat, T.FloatType, false) }, uRes: { value: new T.Vector2(tile.w, tile.h) }, uT: { value: 0 }, uGlow: { value: 0 } } }));
    m.renderOrder = -10; m.frustumCulled = false; scene.add(m); return m;
  }
  const visible = (c, x, y, w, h) => Math.abs(x - c.x) < (W / c.z + w) / 2 + 40 && Math.abs(y - c.y) < (H / c.z + h) / 2 + 40;
  // trees, clouds and flowers along the line: they stand between the wagons, never behind a numeral
  const decor = [], TX = slot(0) + S * 60;
  for (let i = -2; i <= 21; i++) {
    const x = slot(i) + PITCH / 2, r = (k) => hash(i + 40, k, 77);
    const under = (at) => Math.abs(at - TX) < 1180;                        // the title has the sky to itself
    const cx = x + 300 * (r(1) - 0.5); if (!under(cx)) decor.push(["cloud", cx, -760 - 120 * r(2), 1.5 + 0.7 * r(3)]);
    if (!under(x)) decor.push(["tree", x - 60 + 60 * r(4), -560 + 20 * r(5), 0.95 + 0.3 * r(6)]); if (r(7) > 0.45 && !under(x + 110)) decor.push(["tree", x + 90 + 40 * r(8), -530, 0.7 + 0.2 * r(9)]);
    decor.push([["tulip", "flower", "mushroom"][Math.floor(3 * r(10))], x + 500 * (r(11) - 0.5), 440 + 60 * r(12), 0.62 + 0.2 * r(13)], ["tulip", x + 420 * (r(14) - 0.5) + 330, 560 + 110 * r(15), 0.8]);
  }
  const stamps = {}, decorMesh = decor.map(([kind, x, y, s], i) => ({ kind, x, y, s, i, m: null }));
  function stamp(kind) {
    if (stamps[kind]) return stamps[kind];
    const art = A.ART[kind], k = 1.7, t = new P.Tile(230 * k, 230 * k), map = (x, y) => [(x + 115) * k, (y + 115) * k], sh = (d) => (g) => { g.save(); g.translate(115 * k, 115 * k); g.scale(k, k); g.fill(new Path2D(d)); g.restore(); };
    (art.pre || []).forEach(([d, a, b, n], i) => P.paint(t, { shape: sh(d), box: pathBox(d, map), pig: [a, b], dens: 0.7 * n, seed: 60 + i, bloom: 0, loose: 0.8 }));
    P.paint(t, { shape: sh(art.fill), box: pathBox(art.fill, map), pig: art.pig, dens: kind === "cloud" ? 0.42 : 0.72, seed: 61, bloom: 0.5, loose: 1, grain: 1.4 }); P.pencil(t, art.line, map, { seed: 62, width: 2.6, alpha: 0.5 });
    return (stamps[kind] = t.finish());
  }
  const shared = {};
  function decorAt(d) { if (d.m) return d.m; const first = shared[d.kind]; if (!first) { d.m = shared[d.kind] = glass(stamp(d.kind), 230, 230); } else { d.m = new T.Mesh(first.geometry, first.material); d.m.frustumCulled = false; scene.add(d.m); }
    d.m.renderOrder = -20; d.m.position.set(d.x, -d.y, 0); d.m.scale.set(d.s * (d.i % 2 ? -1 : 1), d.s, 1); d.m.material.side = T.DoubleSide; d.m.material.uniforms.uT.value = 1e4; return d.m; }
  let title = null, wheelTile = null; const wheels = [];
  const AXLES = (n) => (n ? [[-236, 82], [236, 82]] : [[S * -330, 76], [S * -110, 104], [S * 150, 104]]);
  // steam: a soft wash that swells, drifts back and thins out
  const steam = new T.Mesh(new T.PlaneGeometry(1, 1), new T.ShaderMaterial({ vertexShader: VERT, ...mult, uniforms: { uTime: st.time, uPuff: { value: Array.from({ length: 10 }, () => new T.Vector4(0, 0, 1, 0)) } }, fragmentShader: `varying vec2 vUv; varying vec2 vP; uniform vec4 uPuff[10];` + st.NOISE + `
    void main(){ float k = 0.0; for (int i = 0; i < 10; i++) { vec4 p = uPuff[i]; float e = length(vP - p.xy) / p.z + 0.55 * (fb(vP / 60.0 + float(i) * 3.1) - 0.5); float c = smoothstep(1.0, 0.72, e); k = max(k, p.w * c * (0.7 + 0.9 * exp(-pow((0.86 - e) / 0.07, 2.0)))); }
      gl_FragColor = vec4(exp(-vec3(0.80, 0.50, 0.30) * k), 1.0); }` }));
  steam.renderOrder = -5; steam.frustumCulled = false; scene.add(steam);
  B.init(scene, st.renderer);

  function once(tt) {
    const c = camera(tt), go = -S * ride(tt); st.time.value = tt; st.aim(c);
    land.position.set(c.x, -c.y, 0); land.scale.set(W / c.z * 1.12, H / c.z * 1.12, 1);
    for (const d of decorMesh) { const v = visible(c, d.x, d.y, 240 * d.s, 240 * d.s); if (v) decorAt(d); if (d.m) d.m.visible = v; }
    if (visible(c, slot(0) + S * 60, -640, 2300, 420)) { if (!title) { const b = buildTitle(); title = glass(b.tile, b.tw, b.th); title.position.set(TX, 700, 0); title.material.uniforms.uT.value = 1e4; } title.visible = true; } else if (title) title.visible = false;
    let w = 0; if (!wheelTile) wheelTile = glass(buildWheel(), 200, 200), wheels.push(wheelTile);
    for (const q of cells) {
      const x = q.X + go, v = visible(c, x, 0, TW, TH) && (q.n === 0 || tt > cells[q.n].ev[0].t0 - 1.4);
      if (v && !q.m) q.m = glass(q.n ? buildWagon(q) : buildLoco(q), TW, TH); if (!q.m) continue; q.m.visible = v; if (!v) continue;
      const roll = ride(tt), bob = roll > 1 ? 2.2 * Math.sin(roll / 92 * Math.PI + q.n) * smooth(0, 200, roll) : 0;
      q.m.position.set(x, -(TH / 2 - OY) - bob, 0); const u = q.m.material.uniforms; u.uT.value = tt; const g = q.n ? tt - q.said + 0.04 : -1; u.uGlow.value = g < 0 ? 0 : smooth(0, 0.14, g) * (1 - smooth(0.7, 1.2, g));
      for (const [ax, d] of AXLES(q.n)) { let m = wheels[w]; if (!m) { m = new T.Mesh(wheelTile.geometry, wheelTile.material); m.frustumCulled = false; m.renderOrder = -9; scene.add(m); wheels.push(m); }
        m.visible = true; m.scale.setScalar(d / 88); m.position.set(x + ax, -(RAIL - d), 0); m.rotation.z = -go / d + (ax + q.n) * 0.7; w++; }
    }
    for (; w < wheels.length; w++) wheels[w].visible = false; wheelTile.material.uniforms.uT.value = 1e4;
    // a puff every 0.7 s once the locomotive has its colour; quicker as it pulls away
    const born = cells[0].at, pf = steam.material.uniforms.uPuff.value; let k = 0; pf.forEach((p) => { p.w = 0; });
    const lead = tt > GLIDE ? 1 : 0;
    for (let i = 0; i < 400 && k < 10; i++) { const b = tt < DEPART ? Math.floor(tt / 0.9 - i) * 0.9 : DEPART + Math.floor((tt - DEPART) / 0.32 - i) * 0.32, a = tt - b; if (a > 3 || b < born) break; if (a < 0) continue;
      const r = -S * ride(b), big = b >= DEPART ? 1.35 : 0.8; pf[k++].set(slot(0) - S * 308 + r + S * (20 * a + 14 * Math.sin(i * 2.1 + b * 5)), -262 - 150 * Math.pow(a, 0.75) * big, (34 + 62 * Math.pow(a, 0.8)) * big, 0.34 * smooth(0, 0.15, a) * (1 - smooth(0.9, 3, a))); }
    steam.visible = k > 0; if (k) { steam.position.set(c.x, -c.y, 0); steam.scale.set(W / c.z * 1.1, H / c.z * 1.1, 1); }
    B.pose(tt < GLIDE ? brushAt(tt) : null); void lead;
  }
  function motion(tt, s) {
    const a = camera(tt - s / 2), b = camera(tt + s / 2); let m = Math.hypot((b.x - a.x) * b.z, (b.y - a.y) * b.z) + Math.abs(b.z / a.z - 1) * 900;
    const p = brushAt(tt - s / 2), q = brushAt(tt + s / 2); if (p && q) m = Math.max(m, Math.hypot((q.tip.x - p.tip.x) - (b.x - a.x), (q.tip.y - p.tip.y) - (b.y - a.y)));
    return Math.max(m, (ride(tt + s / 2) - ride(tt - s / 2)) * a.z);
  }
  window.seek = (tt) => st.frame(tt, motion(tt, 1 / 60), once, smooth(0, 0.5, tt) * (1 - smooth(END - 0.7, END, tt)), END);
  window.__probe = { camera, brushAt, cells, END, DEPART, keys };
})();
