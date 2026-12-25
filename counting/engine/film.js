/*
 * One big painting that grows. A large sheet carries a pencil sketch of twenty places:
 * the sky, the orchard, the garden, the water. The camera goes from place to place; the
 * brush paints a numeral, then that many things, each counted as it gets its colour, so
 * every word is said once in a place. From 11 on ten are painted already and the counting
 * goes on from there. Nothing disappears: at the end the camera draws back and the whole
 * picture is there, counted once more.
 *
 * Every frame is a pure function of time: seek(t). window.__CFG gives the language, how
 * long each spoken number lasts and the title; window.__film gives back the timeline.
 */
(function () {
  "use strict";
  const T = window.THREE, P = window.Paint, A = window.Art, B = window.Brush;
  const { clamp, lerp, smooth, fbm, hash } = P;
  const CFG = window.__CFG;
  const W = 1920, H = 1080, COLS = 5, ROWS = 4, MX = 260, MY = 960, PW = COLS * W + 2 * MX, PH = MY + ROWS * H + 300;
  /** Arabic runs from right to left, and so does its number line: the first place is the top
   *  right one, the numeral stands right of its things, and the things are counted from the right. */
  const RTL = CFG.lang === "ar", mirror = (x) => (RTL ? W - x : x);
  const HC = 2600, WIDE = W / (PW * 1.1), R = B.DIM.R;

  // ------------------------------------------------------------------ strokes
  const minJerk = (k) => { k = clamp(k); return k * k * k * (10 - 15 * k + 6 * k * k); };
  /** A curve through the control points [x, y, r], a point every ~3 px. */
  function curve(c) {
    const out = [];
    for (let i = 0; i < c.length - 1; i++) {
      const p0 = c[Math.max(0, i - 1)], p1 = c[i], p2 = c[i + 1], p3 = c[Math.min(c.length - 1, i + 2)];
      const n = Math.max(2, Math.ceil(Math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / 3));
      for (let j = i ? 1 : 0; j <= n; j++) {
        const u = j / n, u2 = u * u, u3 = u2 * u;
        const q = (a) => 0.5 * (2 * p1[a] + (p2[a] - p0[a]) * u + (2 * p0[a] - 5 * p1[a] + 4 * p2[a] - p3[a]) * u2 + (3 * p1[a] - p0[a] - 3 * p2[a] + p3[a]) * u3);
        out.push([q(0), q(1), lerp(p1[2], p2[2], u)]);
      }
    }
    return out;
  }
  /** When the brush is where, as fractions of the stroke: a hand slows in curves (speed ~
   *  curvature^-1/3) and at both ends. */
  function timing(pts) {
    const n = pts.length, acc = [0];
    for (let i = 1; i < n; i++) acc.push(acc[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    const total = acc[n - 1] || 1, tt = [0];
    for (let i = 1; i < n; i++) {
      const i0 = Math.max(0, i - 6), i1 = Math.min(n - 1, i + 6);
      let da = Math.abs(Math.atan2(pts[i1][1] - pts[i][1], pts[i1][0] - pts[i][0]) - Math.atan2(pts[i][1] - pts[i0][1], pts[i][0] - pts[i0][0]));
      if (da > Math.PI) da = 2 * Math.PI - da;
      const kap = da / Math.max(1, acc[i1] - acc[i0]) + 1 / 330;
      const v = Math.pow(kap, -1 / 3) * (0.4 + 0.6 * smooth(0, 40, acc[i]) * smooth(0, 40, total - acc[i]));
      tt.push(tt[i - 1] + (acc[i] - acc[i - 1]) / v);
    }
    return { cum: tt.map((x) => x / (tt[n - 1] || 1)), len: total, acc };
  }
  function makeStroke(pts, speed, touch, o = {}) {
    const tm = timing(pts);
    return { pts, ...tm, touch, lift: touch, dur: 2 * touch + Math.max(o.min || 0.25, tm.len / speed), ...o };
  }

  // ------------------------------------------------------------------ what each cell holds
  const NUM_SPEED = 455, THING_SPEED = 560;
  /** Where each digit's box starts, how thick it is and its strokes; the tens first, in Arabic too. */
  function digits(n) {
    const s = String(n), two = s.length > 1, HH = two ? 415 : 530, r = two ? 38 : 50;
    if (RTL) {
      const D = [...s].map((d) => A.ARABIC[String.fromCharCode(0x660 + +d)]), gap = 100, total = D.reduce((a, d) => a + d[0] * HH, 0) + (D.length - 1) * gap;
      let x = mirror(two ? 415 : 425) - total / 2;
      return { HH, list: D.map(([w, k, way]) => { const ox = x; x += w * HH + gap; return { ox, r: r * k, way, dot: k > 1.2 }; }) };
    }
    const wid = 0.66 * HH, gap = two ? (s[0] === "2" ? 62 : 42) : 0, x0 = (two ? (s[0] === "2" ? 430 : 392) : 425) - (s.length * wid + (s.length - 1) * gap) / 2;
    // "1" fills only the left part of its box: moved to the middle of it
    return { HH, list: [...s].map((ch, k) => ({ ox: x0 + k * (wid + gap) + (ch === "1" ? 0.07 * HH : 0), r, way: A.DIGITS[ch] })) };
  }
  function numeral(n) {
    const { HH, list } = digits(n), y0 = 540 - HH / 2, strokes = [];
    list.forEach(({ ox, r, way, dot }) => {
      way.split("/").forEach((st) => {
        let pts = [];
        st.split("|").forEach((c) => {
          const q = curve(c.trim().split(/\s+/).map((xy) => { const [x, y] = xy.split(",").map(Number); return [ox + x * HH, y0 + y * HH, 1]; }));
          pts = pts.concat(pts.length ? q.slice(1) : q);
        });
        const tm = timing(pts), L = tm.len;
        pts = pts.map(([x, y], i) => {                       // the hair thicker one way than the other, like any flat-pressed brush
          const a = pts[Math.max(0, i - 8)], b = pts[Math.min(pts.length - 1, i + 8)], th = Math.atan2(b[1] - a[1], b[0] - a[0]);
          const w = 0.88 + 0.2 * Math.abs(Math.sin(th - 0.45));
          if (dot) return [x, y, r * w];                     // zero is one dab, all of it at full width
          return [x, y, r * w * (0.74 + 0.26 * smooth(0, 46, tm.acc[i])) * (0.72 + 0.28 * smooth(0, 70, L - tm.acc[i]))];
        });
        strokes.push(makeStroke(pts, NUM_SPEED, 0.16, { numeral: true }));
      });
    });
    return strokes;
  }
  function things(n) {
    const kind = A.THINGS[n - 1], art = A.ART[kind];
    return A.places(n).map(([x0, y, s], k) => {
      const x = mirror(x0);
      const rot = (hash(n, k, 3) - 0.5) * (kind === "sun" || kind === "boat" || kind === "lantern" ? 0.05 : 0.2), sc = s * (0.97 + 0.06 * hash(n, k, 4));
      const jx = (hash(n, k, 5) - 0.5) * 12, jy = (hash(n, k, 6) - 0.5) * 12, c = Math.cos(rot), sn = Math.sin(rot);
      const map = (u, v) => [x + jx + sc * (u * c - v * sn), y + jy + sc * (u * sn + v * c)];
      const strokes = art.way.map((w) => makeStroke(curve(w.map(([u, v, r]) => [...map(u, v), Math.min(r * sc, 1.95 * R)])), THING_SPEED * Math.max(1, Math.sqrt(sc) * 0.9), 0.11, { min: 0.28 }));
      return { kind, art, k, x: x + jx, y: y + jy, sc, rot, map, strokes, done: n > 10 && k < 10 };
    });
  }

  // ------------------------------------------------------------------ the timeline
  const reach = (d) => 0.16 + 0.085 * Math.log2(1 + d / 50);              // Fitts: a reach takes log-distance time
  const cells = [], audio = [], chapters = [];
  const cellAt = (n) => ({ X: MX + (RTL ? COLS - 1 - ((n - 1) % COLS) : (n - 1) % COLS) * W, Y: MY + (((n - 1) / COLS) | 0) * H });
  const word = (n, t, what) => { audio.push({ t: +t.toFixed(3), n, what }); return CFG.durs[n - 1]; };
  const INTRO = 2.1, DIVE = 2.5, NUMERAL = 21;                            // the numeral's place among the pulses; the things have 1..20
  let t = INTRO;
  for (let n = 1; n <= 20; n++) {
    const c = { n, ...cellAt(n), ev: [], pulses: [] };
    const kind = A.THINGS[n - 1];
    c.ink = A.INK[kind]; c.num = numeral(n); c.things = things(n);
    c.leave = t;                                                          // the camera sets out for this place
    const newRow = n > 1 && (n - 1) % COLS === 0;
    c.arrive = t + (n === 1 ? DIVE : newRow ? 1.9 : 1.32);
    let at = c.arrive - (n === 1 ? 0.45 : 0.3), pose = "off";
    const go = (to, dur) => { c.ev.push({ type: "travel", from: pose, to, t0: at, t1: at + dur }); at += dur; pose = to; };
    const pt = (st, i) => { const q = st.pts[i < 0 ? st.pts.length + i : i]; return { x: c.X + q[0], y: c.Y + q[1] }; };
    const doStroke = (st, col) => { st.t0 = at; st.t1 = at + st.dur; c.ev.push({ type: "stroke", st, col, t0: st.t0, t1: st.t1 }); at = st.t1; pose = pt(st, -1); };
    c.num.forEach((st, i) => { const a = pt(st, 0); go(a, i ? reach(Math.hypot(a.x - pose.x, a.y - pose.y)) : 0.62); doStroke(st, c.ink[0]); });
    chapters.push({ n, t: c.leave });
    // no word twice in one place (owner, 2026-12-25): the numeral is written in silence and
    // the count says it, once, as the last thing gets its colour; the numeral lights up with it
    let next = at + 0.05;                                                 // when the first thing may be touched
    if (n > 10) {                                                         // ten are there already: "ten", and on from there
      const tt = at + 0.12, d = word(10, tt, "ten");
      for (let k = 0; k < 10; k++) c.pulses.push({ id: k + 1, t: tt - 0.05 + 0.035 * k, d: 0.9 });
      next = tt + d + 0.08;
    }
    c.things.forEach((th) => {
      if (th.done) return;
      th.strokes.forEach((st, i) => {
        const a = pt(st, 0), d = reach(Math.hypot(a.x - pose.x, a.y - pose.y));
        const touch = i ? at + d : Math.max(at + d, next);
        if (touch - d > at + 1e-3) { c.ev.push({ type: "hold", at: pose, t0: at, t1: touch - d }); at = touch - d; }
        go(a, d);
        if (!i) { const s = at + 0.1, dur = word(th.k + 1, s, "count"); next = s + dur + 0.05;
          if (th.k === n - 1) c.pulses.push({ id: NUMERAL, t: s - 0.04, d: dur + 0.7 }); }
        doStroke(st, A.ART[kind].pig[0]);
      });
    });
    const last = Math.max(at + 0.05, next - 0.05);
    go("off", 0.6);
    for (let k = 0; k < n && n > 1; k++) c.pulses.push({ id: k + 1, t: last + 0.1, d: 0.75 });      // all of them light up together: that many
    t = Math.max(at - 0.1, last + (n > 1 ? 0.95 : 0.75));
    c.end = t;
    cells.push(c);
  }
  const BACK = t, BACKDUR = 3.2, recap = [];
  t = BACK + BACKDUR + 0.45;
  for (let n = 1; n <= 20; n++) { const d = word(n, t, "recap"); recap.push({ n, t, d }); t += Math.max(0.74, d + 0.12); }
  const FADE = t + 1.6, END = FADE + 0.9;
  window.__film = { duration: +END.toFixed(3), audio, chapters, recap: BACK, cells: cells.map((c) => ({ n: c.n, leave: c.leave, arrive: c.arrive, end: c.end })) };

  // ------------------------------------------------------------------ the camera
  const wide = { x: PW / 2, y: PH / 2, z: WIDE };
  const home = (c, u) => ({ x: c.X + W / 2 + 10 * u, y: c.Y + H / 2 - 4 * u, z: 1 + 0.028 * u });     // a slow push in while it is painted
  const within = (c, tt) => home(c, clamp((tt - c.arrive) / Math.max(1, c.end - c.arrive)));
  function dolly(a, b, k) {                                                // zoom and travel as one move towards the target
    const z = Math.exp(lerp(Math.log(a.z), Math.log(b.z), k)), f = (1 / z - 1 / b.z) / (1 / a.z - 1 / b.z);
    return { x: b.x + (a.x - b.x) * f, y: b.y + (a.y - b.y) * f, z };
  }
  function camera(tt) {
    if (tt < INTRO) return { ...wide, z: WIDE * (1 + 0.012 * tt / INTRO) };
    const c1 = cells[0];
    if (tt < c1.arrive) return dolly({ ...wide, z: WIDE * 1.012 }, home(c1, 0), minJerk((tt - c1.leave) / (c1.arrive - c1.leave)));
    if (tt >= BACK) {
      const k = minJerk((tt - BACK) / BACKDUR), end = { ...wide, z: WIDE * (1 + 0.02 * smooth(BACK + BACKDUR, END, tt)) };
      return k >= 1 ? end : dolly(home(cells[19], 1), end, k);
    }
    let i = cells.length - 1; while (i > 0 && tt < cells[i].leave) i--;
    const c = cells[i];
    if (tt >= c.arrive || !i) return within(c, tt);
    const k = minJerk((tt - c.leave) / (c.arrive - c.leave)), a = home(cells[i - 1], 1), b = home(c, 0), far = Math.hypot(b.x - a.x, b.y - a.y) > 2500;
    return { x: lerp(a.x, b.x, k), y: lerp(a.y, b.y, k), z: lerp(a.z, b.z, k) * (1 - (far ? 0.42 : 0.06) * Math.sin(Math.PI * k)) };
  }

  // ------------------------------------------------------------------ the brush's pose
  const EL = 0.93, AZ = -0.75, HOVER = 34;                                 // ~53° above the paper, the handle to the upper right
  const axisOf = (el, az, lead) => { let x = Math.cos(el) * Math.cos(az), y = Math.cos(el) * Math.sin(az), z = Math.sin(el);
    if (lead) { x += lead.x; y += lead.y; } const l = Math.hypot(x, y, z); return { x: x / l, y: y / l, z: z / l }; };
  const pressFor = (hw) => clamp((hw - 0.9 * R) / (1.5 * R), 0.12, 1);
  const offAt = (tt) => { const c = camera(tt); return { x: c.x + 1130, y: c.y - 420, z: 420 }; };       // out of the frame, upper right
  const resolve = (p, tt) => (p === "off" ? offAt(tt) : { x: p.x, y: p.y, z: HOVER });
  function strokePose(c, e, tt) {
    const st = e.st, pts = st.pts, n = pts.length, k = tt - e.t0, D = e.t1 - e.t0, run = D - st.touch - st.lift;
    const at = (u) => { u = clamp(u); let lo = 0, hi = n - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (st.cum[m] <= u) lo = m; else hi = m; }
      const f = clamp((u - st.cum[lo]) / Math.max(1e-9, st.cum[hi] - st.cum[lo])); return [0, 1, 2].map((a) => lerp(pts[lo][a], pts[hi][a], f)); };
    const u = clamp((k - st.touch) / run), q = at(u), du = Math.min(0.08, 0.05 / run);
    const vel = (uu) => { const a = at(uu - du), b = at(uu + du); return { x: (b[0] - a[0]) / (2 * du * run), y: (b[1] - a[1]) / (2 * du * run) }; };
    const v = vel(u), sp = Math.hypot(v.x, v.y);
    let vx = 0, vy = 0; for (let j = -3; j <= 3; j++) { const w = vel(u + j * 0.03 / run), g = Math.exp(-j * j / 4); vx += w.x * g; vy += w.y * g; }
    const vl = Math.hypot(vx, vy) / 3.54, hw = q[2] * 1.06;
    let press = pressFor(hw), z = 0, lk = 0.12 * clamp(sp / 420, 0, 1.4);
    if (k < st.touch) { const m = k / st.touch; z = HOVER * (1 - minJerk(Math.min(1, m / 0.6))); press *= smooth(0.45, 1, m); lk *= m; }
    else if (k > D - st.lift) { const m = (k - (D - st.lift)) / st.lift; z = HOVER * minJerk((m - 0.35) / 0.65); press *= 1 - smooth(0, 0.6, m); lk *= 1 - m; }
    return { tip: { x: c.X + q[0], y: c.Y + q[1], z }, axis: axisOf(EL - 0.1 * press, AZ, { x: (v.x / (sp || 1)) * lk, y: (v.y / (sp || 1)) * lk }),
             drag: vl > 1e-6 ? { x: -vx / (vl * 3.54), y: -vy / (vl * 3.54) } : { x: -0.7, y: 0.7 }, trail: smooth(20, 150, vl), press, halfW: hw, floor: 0 };
  }
  function travelPose(e, tt) {
    const f = resolve(e.from, tt), to = resolve(e.to, tt), k = clamp((tt - e.t0) / (e.t1 - e.t0)), m = minJerk(k), d = Math.hypot(to.x - f.x, to.y - f.y);
    const arc = clamp(d * 0.12, 8, 130) * Math.sin(Math.PI * k), v = d > 1 ? { x: (to.x - f.x) / d, y: (to.y - f.y) / d } : { x: 0, y: 0 }, l = 0.15 * Math.sin(Math.PI * k);
    return { tip: { x: lerp(f.x, to.x, m), y: lerp(f.y, to.y, m), z: lerp(f.z, to.z, m) + arc }, axis: axisOf(EL, AZ, { x: v.x * l, y: v.y * l }),
             drag: { x: -v.x, y: -v.y }, press: 0, halfW: R, floor: -1e9 };
  }
  function rawPose(c, tt) {
    const ev = c.ev; if (tt < ev[0].t0 || tt > ev[ev.length - 1].t1) return null;
    let i = 0; while (i < ev.length - 1 && tt >= ev[i].t1) i++;
    const e = ev[i];
    const p = e.type === "stroke" ? strokePose(c, e, tt) : travelPose(e.type === "hold" ? { from: e.at, to: e.at, t0: e.t0, t1: e.t1 + 1 } : e, tt);
    let col = c.ink[0]; for (let j = i; j >= 0; j--) if (ev[j].type === "stroke") { col = ev[j].col; break; }
    p.paint = col; p.load = 0.94; p.wet = 1;
    return p;
  }
  // the hair is flexible: a damped spring on the ferrule in the air, dragged behind on the paper
  const FLEX = { dt: 1 / 240, w: 2 * Math.PI * 4.0, zeta: 0.3, inertia: 1.4, wc: 2 * Math.PI * 2.4, lag: 0.15, max: 110 };
  function flexOf(c) {
    if (c._flex) return c._flex;
    const t0 = c.ev[0].t0, n = Math.ceil((c.ev[c.ev.length - 1].t1 - t0) / FLEX.dt) + 2, hx = new Float32Array(n), hy = new Float32Array(n);
    let x = 0, y = 0, vx = 0, vy = 0, px = null, py, ux = 0, uy = 0, ax = 0, ay = 0;
    for (let i = 0; i < n; i++) {
      const p = rawPose(c, t0 + i * FLEX.dt); if (!p) { hx[i] = x; hy[i] = y; continue; }
      const cam = camera(t0 + i * FLEX.dt), X = p.tip.x - (p.tip.z > 100 ? cam.x : 0), Y = p.tip.y - (p.tip.z > 100 ? cam.y : 0);
      let nx = px === null ? 0 : (X - px) / FLEX.dt, ny = px === null ? 0 : (Y - py) / FLEX.dt;
      if (Math.abs(nx) > 6000 || Math.abs(ny) > 6000) { nx = ux; ny = uy; }
      const k = 1 - Math.exp(-FLEX.dt / 0.03); ax += k * ((nx - ux) / FLEX.dt - ax); ay += k * ((ny - uy) / FLEX.dt - ay); ux = nx; uy = ny; px = X; py = Y;
      const g = smooth(0.03, 0.2, p.press) * (p.tip.z < p.floor + 3 ? 1 : 0);
      let tx = -ux * FLEX.lag, ty = -uy * FLEX.lag; const tl = Math.hypot(tx, ty); if (tl > FLEX.max) { tx *= FLEX.max / tl; ty *= FLEX.max / tl; }
      const Wn = FLEX.w, Wc = FLEX.wc;
      vx += ((1 - g) * (-Wn * Wn * x - 2 * FLEX.zeta * Wn * vx - FLEX.inertia * ax) + g * (Wc * Wc * (tx - x) - 2 * Wc * vx)) * FLEX.dt;
      vy += ((1 - g) * (-Wn * Wn * y - 2 * FLEX.zeta * Wn * vy - FLEX.inertia * ay) + g * (Wc * Wc * (ty - y) - 2 * Wc * vy)) * FLEX.dt;
      x += vx * FLEX.dt; y += vy * FLEX.dt; const l = Math.hypot(x, y); if (l > FLEX.max) { x *= FLEX.max / l; y *= FLEX.max / l; }
      hx[i] = x; hy[i] = y;
    }
    return (c._flex = { t0, n, hx, hy });
  }
  function brushAt(tt) {
    const c = cells.find((q) => tt >= q.ev[0].t0 && tt <= q.ev[q.ev.length - 1].t1); if (!c) return null;
    const p = rawPose(c, tt); if (!p) return null;
    const f = flexOf(c), u = clamp((tt - f.t0) / FLEX.dt, 0, f.n - 1.001), i = Math.floor(u), b = { x: lerp(f.hx[i], f.hx[i + 1], u - i), y: lerp(f.hy[i], f.hy[i + 1], u - i) };
    const L = Math.hypot(b.x, b.y); p.bend = b;
    if (p.press > 0.02) { if (L > 0.5) p.drag = { x: b.x / L, y: b.y / L }; p.trail = clamp(L / 32); }
    // the handle is long and the hand behind it heavy: its lean is the mean over a third of a second
    let hx = 0, hy = 0, hz = 0;
    for (let j = -6; j <= 6; j++) { const q = rawPose(c, tt + j * 0.035), g = Math.exp(-j * j / 9); if (q) { hx += q.axis.x * g; hy += q.axis.y * g; hz += q.axis.z * g; } }
    const hl = Math.hypot(hx, hy, hz) || 1; p.axis = { x: hx / hl, y: hy / hl, z: hz / hl };
    const el = Math.asin(clamp(p.axis.z, -1, 1)) + 0.010 * Math.sin(tt * 2.3 + 1) + 0.006 * Math.sin(tt * 5.9), az = Math.atan2(p.axis.y, p.axis.x) + 0.014 * Math.sin(tt * 1.7) + 0.007 * Math.sin(tt * 4.3 + 2);
    p.axis = axisOf(el, az);                                               // a living hand is never quite still
    return p;
  }

  // ------------------------------------------------------------------ painting the sheet's parts
  const samplesOf = (strokes, grow) => strokes.flatMap((st, s) => { const run = st.dur - st.touch - st.lift, out = [];
    st.pts.forEach((q, i) => { if (i % 2 && i !== st.pts.length - 1) return; const a = st.pts[Math.max(0, i - 4)], b = st.pts[Math.min(st.pts.length - 1, i + 4)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      out.push({ x: q[0], y: q[1], r: q[2] * grow, t: st.t0 + st.touch * 0.75 + st.cum[i] * run, dx: (b[0] - a[0]) / l, dy: (b[1] - a[1]) / l, len: st.acc[i], u: st.acc[i] / st.len, s }); });
    return out; });
  const boxOf = (S) => S.reduce((b, q) => [Math.min(b[0], q.x - q.r), Math.min(b[1], q.y - q.r), Math.max(b[2], q.x + q.r), Math.max(b[3], q.y + q.r)], [1e9, 1e9, -1e9, -1e9]);
  function pathBox(d, map) { const b = [1e9, 1e9, -1e9, -1e9]; P.along(d, 6).forEach((pts) => pts.forEach(([x, y]) => { const [X, Y] = map(x, y); b[0] = Math.min(b[0], X); b[1] = Math.min(b[1], Y); b[2] = Math.max(b[2], X); b[3] = Math.max(b[3], Y); })); return b; }
  function buildCell(c) {
    const tile = new P.Tile(W, H);
    scenery(tile, c);
    c.num.forEach((st, i) => {                                            // a stroke at a time, so a crossing keeps both
      const S = samplesOf([st], 1);
      P.paint(tile, { samples: S, box: boxOf(S), pig: c.ink, dens: 1.04, seed: c.n * 40 + i, volume: 0.22, streak: 0.5, bloom: 0, mixDir: [0.2, 0.9], over: true, id: NUMERAL });
    });
    c.things.forEach((th) => {
      const { art, map, sc, rot } = th, seed = c.n * 100 + th.k * 7 + 3;
      const fill = (d) => (g) => { g.save(); g.translate(th.x, th.y); g.rotate(rot); g.scale(sc, sc); g.fill(new Path2D(d)); g.restore(); };
      (art.pre || []).forEach(([d, c1, c2, dn], i) => P.paint(tile, { shape: fill(d), box: pathBox(d, map), pig: [c1, c2], dens: 0.82 * dn, seed: seed + 50 + i, bloom: 0, loose: Math.min(1, sc * 0.7) }));
      const hl = (art.hl || []).map(([x, y, rx, ry, a]) => { const [X, Y] = map(x, y); return [X, Y, rx * sc, ry * sc, (a || 0) + rot]; });
      th.late = P.paint(tile, { shape: fill(art.fill), box: pathBox(art.fill, map), samples: th.done ? null : samplesOf(th.strokes, 1.04), pig: art.pig, dens: 1.0, seed, hl, id: th.k + 1,
        streak: 0.16, loose: Math.min(1.2, 0.55 + sc * 0.35), flow: (art.flow || 230) * Math.max(1, sc * 0.75), bloom: sc > 1.2 ? 1 : 0.7 });
      P.pencil(tile, art.line, map, { seed, width: 2.5 + 0.55 * Math.min(2, sc), alpha: 0.74 });
    });
    return tile.finish();
  }
  /** The sketch of the land itself: ridges, the shore, grass and ripples, all kept to the
   *  edges of the cells, away from what is counted. */
  const ridge = (y, a, f, s) => { let d = ""; for (let x = MX - 40; x <= PW - MX + 40; x += 60) d += `${d ? "L" : "M"}${x} ${(y + a * Math.sin(x * f + s) + 0.6 * a * Math.sin(x * f * 2.3 + s * 2)).toFixed(1)} `; return d; };
  const HILL = (x) => MY + H * 1.045 + 26 * Math.sin(x * 0.0011 + 0.6) + 16 * Math.sin(x * 0.0025 + 1.2);
  const MEAD = (x) => MY + H * 2.035 + 20 * Math.sin(x * 0.0013 + 2.0) + 12 * Math.sin(x * 0.003 + 4.0);
  const SHORE = (x) => MY + H * 3.045 + 16 * Math.sin(x * 0.0016 + 4.1) + 9 * Math.sin(x * 0.0041 + 1.0);
  const lineOf = (f) => { let d = ""; for (let x = MX - 40; x <= PW - MX + 40; x += 40) d += `${d ? "L" : "M"}${x} ${f(x).toFixed(1)} `; return d; };
  const LAND = [lineOf(HILL), lineOf(MEAD), lineOf(SHORE)];
  function scenery(tile, c) {
    const map = (x, y) => [x - c.X, y - c.Y], row = ((c.n - 1) / COLS) | 0;
    LAND.forEach((d, i) => { const y = [HILL, MEAD, SHORE][i](c.X + W / 2); if (y > c.Y - 80 && y < c.Y + H + 80) {
      const f = [HILL, MEAD, SHORE][i]; let part = ""; for (let x = c.X - 40; x <= c.X + W + 40; x += 30) part += `${part ? "L" : "M"}${x} ${f(x).toFixed(1)} `;
      P.pencil(tile, part, map, { seed: 900 + i, width: 2.8, alpha: 0.42, passes: 2, step: 3 }); } });
    const r = P.rng(700 + c.n);
    if (row === 1 || row === 2) for (let i = 0; i < 9; i++) {              // tufts of grass along the bottom
      const x = c.X + 60 + r() * (W - 120), y = c.Y + H - 14 - r() * 26; let d = "";
      for (let j = -2; j <= 2; j++) { const l = 20 + 20 * r(); d += `M${x + j * 7} ${y} Q${x + j * 8} ${y - l * 0.6} ${x + j * 14 + 6 * (r() - 0.5)} ${y - l} `; }
      P.pencil(tile, d, map, { seed: 40 + i, width: 2.4, alpha: 0.4, passes: 1 });
    }
    if (row === 3) for (let i = 0; i < 8; i++) {                           // ripples
      const x = c.X + 60 + r() * (W - 300), y = c.Y + (i % 2 ? H - 16 - r() * 34 : 100 + r() * 24), l = 70 + 90 * r();
      P.pencil(tile, `M${x} ${y} q${l / 4} -12 ${l / 2} 0 t${l / 2} 0`, map, { seed: 60 + i, width: 2.4, alpha: 0.34, passes: 1 });
    }
  }
  /** The title across the top of the sheet, every letter in another number's colour. */
  function buildHead() {
    if (RTL) return buildHeadArabic();
    const s = 0.5, tile = new P.Tile(PW * s, (MY - 130) * s), g = document.createElement("canvas").getContext("2d");
    const font = "900 250px Nunito"; g.font = font; if ("letterSpacing" in g) g.letterSpacing = "8px";
    const text = CFG.title, total = g.measureText(text).width, y = (MY - 130) * s * 0.5 + 118; let i = 0;
    [...text].forEach((ch, k) => {
      if (ch === " ") return;
      const x = (PW * s - total) / 2 + g.measureText(text.slice(0, k)).width, w = g.measureText(ch).width, kind = A.THINGS[[2, 0, 5, 4, 11, 9, 10, 17, 18, 6, 7, 3, 13][i++ % 13]];
      P.paint(tile, { shape: (q) => { q.font = font; q.fillText(ch, x, y); }, box: [x - 4, y - 215, x + w + 4, y + 75], pig: A.INK[kind], dens: 1.05, seed: 500 + k, bloom: 0, loose: 0.8, volume: 0.5 });
    });
    return tile.finish();
  }
  /** In Arabic the letters of a word are joined, so a colour per word, set from the right. */
  function buildHeadArabic() {
    const s = 0.5, tile = new P.Tile(PW * s, (MY - 130) * s), g = document.createElement("canvas").getContext("2d");
    const font = "700 300px Scheherazade", y = (MY - 130) * s * 0.5 + 58, words = CFG.title.split(" "); g.font = font; g.direction = "rtl";
    const w = words.map((q) => g.measureText(q).width), gap = 74; let x = (PW * s + w.reduce((a, b) => a + b, 0) + gap * (words.length - 1)) / 2;
    words.forEach((q, k) => {
      const right = x; x -= w[k] + gap;
      P.paint(tile, { shape: (c) => { c.font = font; c.direction = "rtl"; c.textAlign = "right"; c.fillText(q, right, y); }, box: [right - w[k] - 20, 4, right + 20, (MY - 130) * s - 4],
        pig: A.INK[A.THINGS[[2, 4, 5, 9][k % 4]]], dens: 1.05, seed: 500 + k, bloom: 0, loose: 0.7, volume: 0.5 });
    });
    return tile.finish();
  }
  /** The washes under everything, painted long before: pale, so what is painted on them stands out. */
  function buildWash() {
    const s = 0.25, w = Math.round(PW * s), h = Math.round(PH * s), d = new Uint8Array(w * h * 4);
    const sky = P.pigment("#86bdea"), hill = P.pigment("#a9cf86"), mead = P.pigment("#d3da86"), water = P.pigment("#84cfd0"), warm = P.pigment("#ffd9a8");
    const x0 = MX - 70, x1 = PW - MX + 70, yT = MY - 60, yB = MY + ROWS * H + 70;
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const x = i / s, y = j / s, n1 = fbm(x / 520, y / 420, 1, 4), n2 = fbm(x / 150, y / 130, 5, 3), wob = 26 * (fbm(x / 90, y / 90, 9, 2) - 0.5);
      // the clean edge left by the tape round the picture
      const inside = Math.min(x - x0, x1 - x, y - yT, yB - y) + 0.5 * wob; if (inside < -8) continue;
      const cov = smooth(-5, 5, inside), rim = 0.35 * Math.exp(-Math.pow((inside - 9) / 8, 2));
      const yh = HILL(x) + wob, ym = MEAD(x) + wob, ys = SHORE(x) + wob;
      let k = [0, 0, 0], amt, pool = 0;
      const add = (p, a) => { for (let c = 0; c < 3; c++) k[c] += p[c] * a; };
      const edge = (q) => 0.4 * Math.exp(-Math.pow((q - 9) / 9, 2));                 // pigment gathers where a wash stopped
      if (y < yh) { const v = clamp((y - yT) / (yh - yT)); amt = lerp(0.52, 0.16, v) * (0.45 + 1.0 * smooth(0.3, 0.72, n1)) * (0.85 + 0.3 * n2); add(sky, amt); add(warm, 0.35 * smooth(0.55, 1, v)); pool = edge(yh - y) * 0.3; }
      else if (y < ym) { const v = (y - yh) / (ym - yh); amt = lerp(0.42, 0.26, v) * (0.55 + 0.8 * n1) * (0.85 + 0.3 * n2); add(hill, amt); add(sky, 0.05); pool = edge(y - yh); }
      else if (y < ys) { const v = (y - ym) / (ys - ym); amt = lerp(0.46, 0.3, v) * (0.55 + 0.8 * n1) * (0.85 + 0.3 * n2); add(mead, amt); add(hill, 0.1 * n2); pool = edge(y - ym); }
      else { const v = (y - ys) / (yB - ys), st = fbm(x / 700, y / 34, 21, 3); amt = lerp(0.3, 0.52, v) * (0.5 + 0.9 * st) * (0.8 + 0.4 * n1); add(water, amt); add(sky, 0.12 * v); pool = edge(y - ys); }
      for (let c = 0; c < 3; c++) d[(j * w + i) * 4 + c] = 255 * clamp(k[c] * cov * (1 + rim * 1.2 + pool) * 0.72 / 1.2);
      d[(j * w + i) * 4 + 3] = 255;
    }
    return { d, w, h };
  }

  // ------------------------------------------------------------------ GPU
  const canvas = document.createElement("canvas"); canvas.width = W; canvas.height = H; document.body.appendChild(canvas);
  const renderer = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1); renderer.setSize(W, H, false);
  renderer.toneMapping = T.NoToneMapping; renderer.useLegacyLights = false;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFShadowMap; renderer.autoClear = true;
  const cam = new T.PerspectiveCamera((2 * Math.atan(H / 2 / HC) * 180) / Math.PI, W / H, 60, 60000);
  const scene = new T.Scene();
  const tex = (data, w, h, fmt, type, mip) => { const x = new T.DataTexture(data, w, h, fmt, type); x.minFilter = mip ? T.LinearMipmapLinearFilter : T.LinearFilter; x.magFilter = T.LinearFilter;
    x.generateMipmaps = !!mip; x.anisotropy = mip ? 8 : 1; x.needsUpdate = true; x.onUpdate = () => { x.image.data = null; x.onUpdate = null; }; return x; };
  const toothTex = (() => { const x = new T.DataTexture(P.tooth(1024), 1024, 1024, T.RedFormat, T.UnsignedByteType); x.wrapS = x.wrapT = T.RepeatWrapping; x.minFilter = T.LinearMipmapLinearFilter; x.magFilter = T.LinearFilter; x.generateMipmaps = true; x.anisotropy = 8; x.needsUpdate = true; return x; })();
  const washD = buildWash(), washTex = tex(washD.d, washD.w, washD.h, T.RGBAFormat, T.UnsignedByteType, true);
  const blank4 = tex(new Uint8Array(4), 1, 1, T.RGBAFormat, T.UnsignedByteType), blank1 = tex(new Float32Array([1e5]), 1, 1, T.RedFormat, T.FloatType);
  const VERT = "varying vec2 vUv; varying vec2 vP; void main(){ vUv = vec2(uv.x, 1.0 - uv.y); vec4 w = modelMatrix * vec4(position, 1.0); vP = vec2(w.x, -w.y); gl_Position = projectionMatrix * viewMatrix * w; }";
  const COMMON = `
    varying vec2 vUv; varying vec2 vP;
    uniform sampler2D tK, tB, tT, tWash, tTooth; uniform vec2 uRes; uniform float uT, uDone, uGlow, uTime, uPulse[24], uIsTile; uniform vec3 uSpot[3]; uniform float uDim;
    const vec3 PAPER = vec3(${P.PAPER.map((v) => v.toFixed(4)).join(",")});
    float hsh(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hsh(i), hsh(i + vec2(1,0)), f.x), mix(hsh(i + vec2(0,1)), hsh(i + vec2(1,1)), f.x), f.y); }
    float tooth(vec2 p){ return texture2D(tTooth, p / 1024.0).r; }
    // the light of the room: a window, and leaves outside it that hardly move
    vec3 daylight(vec2 p){ vec2 q = p / 620.0; float a = vn(q * 1.0 + vec2(uTime * 0.045, uTime * 0.02)) * 0.6 + vn(q * 2.3 - vec2(uTime * 0.06, 0.0)) * 0.4;
      vec3 l = mix(vec3(0.945, 0.952, 0.975), vec3(1.03, 1.015, 0.985), smoothstep(0.28, 0.68, a));
      if (uDim > 0.001) {                               // the last count: a pool of light on the number being said, the rest in shade
        float s = 0.0; for (int i = 0; i < 3; i++) { vec2 e = abs(p - uSpot[i].xy) / vec2(1010.0, 590.0); s = max(s, uSpot[i].z * (1.0 - smoothstep(0.80, 1.16, pow(pow(e.x, 3.4) + pow(e.y, 3.4), 1.0 / 3.4)))); }
        l *= mix(vec3(1.0), mix(vec3(0.50, 0.515, 0.58), vec3(1.07, 1.05, 1.0), s), uDim);
      }
      return l; }
    vec3 sheet(){
      float h = tooth(vP), hu = tooth(vP + vec2(-1.6, -1.3));
      vec3 paper = PAPER * (1.0 + 0.115 * (h - hu));
      vec3 wash = texture2D(tWash, vec2(vP.x / ${PW.toFixed(1)}, vP.y / ${PH.toFixed(1)})).rgb * 1.2 * (1.0 + 0.42 * (0.5 - h));
      if (uIsTile < 0.5) return paper * exp(-wash);
      vec4 K = texture2D(tK, vUv), B = texture2D(tB, vUv); float arr = texture2D(tT, vUv).r;
      float age = uT - arr;
      float on = uDone > 0.5 ? 1.0 : smoothstep(0.0, 0.15, age + 0.10 * (h - 0.5));
      float wet = uDone > 0.5 ? 0.0 : on * exp(-max(age - 0.8, 0.0) / 3.2);
      float p = uGlow; int id = int(floor(B.b * 255.0 + 0.5)); if (id > 0 && id < 24 && fract(B.b * 255.0 + 0.02) < 0.04) p = max(p, uPulse[id]);
      p *= on; float w2 = max(wet, 0.75 * p);
      float edge = B.r, dens = mix(0.94 + 1.25 * edge, 1.12 + 0.45 * edge, w2);
      dens *= 1.0 + 0.46 * (0.5 - h) * (1.0 - 0.6 * w2); dens *= 1.0 + 0.16 * p;
      vec3 ab = K.rgb * ${P.KMAX.toFixed(2)} * on * dens;
      vec3 c = paper * exp(-ab - wash * (1.0 - 0.65 * B.a * on));
      float ln = K.a * smoothstep(0.10, 0.62, K.a * 0.75 + (h - 0.42) * 0.9 + 0.12);
      c *= mix(vec3(1.0), vec3(0.20, 0.175, 0.17), 0.86 * ln);
      if (w2 > 0.01) {                                  // a film of water: it bulges at its edge and catches the window
        vec2 e = 2.0 / uRes;
        vec2 g = vec2(texture2D(tB, vUv + vec2(e.x, 0.0)).g - texture2D(tB, vUv - vec2(e.x, 0.0)).g, texture2D(tB, vUv + vec2(0.0, e.y)).g - texture2D(tB, vUv - vec2(0.0, e.y)).g) * 0.25;
        vec2 wav = vec2(vn(vP / 23.0 + 3.0) - 0.5, vn(vP / 23.0 + 40.0) - 0.5) * 0.30 + vec2(vn(vP / 70.0 + 9.0) - 0.5, vn(vP / 70.0 + 71.0) - 0.5) * 0.34;
        vec3 nrm = normalize(vec3(-g * 9.0 - wav * B.g + (hu - h) * 0.05, 1.0)), hv = normalize(normalize(vec3(-0.38, -0.30, 0.88)) + vec3(0.0, 0.0, 1.0));
        float d = max(dot(nrm, hv), 0.0);
        c += w2 * B.a * (0.05 * pow(d, 110.0) + 0.15 * pow(d, 34.0)) * vec3(1.0, 0.97, 0.92);
      }
      return c;
    }`;
  const spots = [new T.Vector3(), new T.Vector3(), new T.Vector3()], dim = { value: 0 };      // shared by every part of the sheet
  const uni = (o) => ({ tK: { value: blank4 }, tB: { value: blank4 }, tT: { value: blank1 }, tWash: { value: washTex }, tTooth: { value: toothTex }, uRes: { value: new T.Vector2(1, 1) },
    uT: { value: -1 }, uDone: { value: 0 }, uGlow: { value: 0 }, uTime: { value: 0 }, uPulse: { value: new Float32Array(24) }, uIsTile: { value: 0 }, uSpot: { value: spots }, uDim: dim, ...o });
  const flat = (frag, u) => new T.ShaderMaterial({ vertexShader: VERT, fragmentShader: frag, uniforms: u, depthTest: false, depthWrite: false });
  // the table (linen), and the sheet lying on it with its torn edge and its shadow
  const ground = new T.Mesh(new T.PlaneGeometry(PW * 1.7, PH * 1.9), flat(COMMON + `
    void main(){
      vec2 c = vec2(${(PW / 2).toFixed(1)}, ${(PH / 2).toFixed(1)}), b = c, q = abs(vP - c) - b;
      float rag = 16.0 * (vn(vP / 46.0) - 0.5) + 9.0 * (vn(vP / 13.0) - 0.5);
      float sd = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) + rag;
      vec2 s = abs(vP - c - vec2(46.0, 60.0)) - b + 40.0; float sh = length(max(s, 0.0)) + min(max(s.x, s.y), 0.0);
      float weave = 0.5 + 0.25 * sin(vP.x * 0.21 + 2.0 * vn(vP / 60.0)) * sin(vP.y * 0.21) + 0.4 * (vn(vP * vec2(0.012, 0.35)) + vn(vP * vec2(0.35, 0.012)) - 1.0);
      vec3 linen = vec3(0.235, 0.185, 0.135) * (0.86 + 0.28 * weave) * (0.9 + 0.2 * vn(vP / 900.0));
      linen *= 1.0 - 0.62 * (1.0 - smoothstep(-40.0, 210.0, sh));
      float px = fwidth(sd) + 0.5;
      gl_FragColor = vec4(mix(sheet(), linen, smoothstep(-px, px, sd)) * daylight(vP), 1.0);
    }`, uni()));
  ground.position.set(PW / 2, -PH / 2, 0); ground.renderOrder = -20; ground.frustumCulled = false; scene.add(ground);
  const TILE_FRAG = COMMON + " void main(){ gl_FragColor = vec4(sheet() * daylight(vP), 1.0); }";
  function addTile(tile, x, y, w, h) {
    const u = uni({ tK: { value: tex(tile.K, tile.w, tile.h, T.RGBAFormat, T.UnsignedByteType, true) }, tB: { value: tex(tile.B, tile.w, tile.h, T.RGBAFormat, T.UnsignedByteType, true) },
      tT: { value: tex(tile.T, tile.w, tile.h, T.RedFormat, T.FloatType, false) }, uRes: { value: new T.Vector2(tile.w, tile.h) }, uIsTile: { value: 1 } });
    const m = new T.Mesh(new T.PlaneGeometry(w, h), flat(TILE_FRAG, u)); m.position.set(x + w / 2, -(y + h / 2), 0); m.renderOrder = -10; m.frustumCulled = false; scene.add(m);
    tile.K = tile.B = tile.T = null; return m;
  }
  let head = null;
  const visible = (cx, cy, z, x, y, w, h) => Math.abs(x + w / 2 - cx) < (W / z + w) / 2 + 30 && Math.abs(y + h / 2 - cy) < (H / z + h) / 2 + 30;
  B.init(scene, renderer);

  // the frame is the mean of moments across the shutter, in linear light, then developed
  const rt = (samples) => new T.WebGLRenderTarget(W, H, { type: T.HalfFloatType, samples, depthBuffer: samples > 0, minFilter: T.LinearFilter, magFilter: T.LinearFilter, generateMipmaps: false });
  const shot = rt(4), sum = rt(0), quadCam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), quadGeo = new T.PlaneGeometry(2, 2);
  const QV = "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }";
  const addMat = new T.ShaderMaterial({ vertexShader: QV, fragmentShader: "varying vec2 vUv; uniform sampler2D t; uniform float k; void main(){ gl_FragColor = vec4(min(texture2D(t, vUv).rgb, vec3(8.0)) * k, 1.0); }",
    uniforms: { t: { value: shot.texture }, k: { value: 1 } }, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor, blendEquation: T.AddEquation, depthTest: false, depthWrite: false });
  const outMat = new T.ShaderMaterial({ vertexShader: QV, depthTest: false, depthWrite: false, uniforms: { t: { value: sum.texture }, fade: { value: 1 }, seed: { value: 0 }, vig: { value: 1 } }, fragmentShader: `
    varying vec2 vUv; uniform sampler2D t; uniform float fade, seed, vig;
    float h(vec2 p){ p = fract(p * vec2(123.34, 456.21) + seed); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    void main(){
      vec3 c = texture2D(t, vUv).rgb;
      vec2 q = (vUv - 0.5) * vec2(1.0, 0.86); c *= 1.0 - vig * smoothstep(0.32, 0.78, length(q)) * 0.22;
      c = mix(c, 1.0 - 0.14 * exp(-(c - 0.86) / 0.14), step(0.86, c));          // highlights roll off
      c = mix(c * 12.92, 1.055 * pow(max(c, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)) * fade;
      c += (h(gl_FragCoord.xy) + h(gl_FragCoord.xy + 17.0) - 1.0) / 255.0;
      gl_FragColor = vec4(c, 1.0);
    }` });
  const quad = new T.Mesh(quadGeo, addMat), quadScene = new T.Scene(); quad.frustumCulled = false; quadScene.add(quad);

  const env = (tt, p) => { const k = tt - p.t; return k < 0 || k > p.d + 0.35 ? 0 : smooth(0, 0.14, k) * (1 - smooth(p.d - 0.1, p.d + 0.35, k)); };
  function once(tt) {
    const c = camera(tt);
    cam.position.set(c.x, -c.y, HC / c.z); cam.up.set(0, 1, 0); cam.lookAt(c.x, -c.y, 0); cam.near = Math.max(60, HC / c.z - 2400); cam.far = HC / c.z + 400; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    ground.material.uniforms.uTime.value = tt;
    if (visible(c.x, c.y, c.z, 0, 130, PW, MY - 130) && !head) head = addTile(buildHead(), 0, 130, PW, MY - 130);
    if (head) { head.visible = visible(c.x, c.y, c.z, 0, 130, PW, MY - 130); head.material.uniforms.uTime.value = tt; head.material.uniforms.uT.value = 0; }
    for (const q of cells) {
      const v = visible(c.x, c.y, c.z, q.X, q.Y, W, H);
      if (v && !q.mesh) q.mesh = addTile(buildCell(q), q.X, q.Y, W, H);
      if (!q.mesh) continue;
      q.mesh.visible = v; if (!v) continue;
      const u = q.mesh.material.uniforms; u.uTime.value = tt; u.uT.value = tt; u.uDone.value = tt >= BACK && q.n < 20 ? 1 : 0;
      const a = u.uPulse.value; a.fill(0); for (const p of q.pulses) a[p.id] = Math.max(a[p.id], env(tt, p));
      u.uGlow.value = tt >= BACK ? env(tt, recap[q.n - 1]) : 0;
    }
    // each number lit from just before its word until the next one's turn
    dim.value = tt < BACK ? 0 : smooth(recap[0].t - 0.75, recap[0].t - 0.1, tt) * (1 - smooth(recap[19].t + recap[19].d + 0.1, recap[19].t + recap[19].d + 0.9, tt));
    if (dim.value > 0) {
      const lit = recap.map((r, i) => ({ n: r.n, w: smooth(r.t - 0.2, r.t + 0.04, tt) * (i < 19 ? 1 - smooth(recap[i + 1].t - 0.16, recap[i + 1].t + 0.1, tt) : 1) })).filter((q) => q.w > 0).slice(-3);
      spots.forEach((s, i) => { const q = lit[i]; if (!q) return s.set(0, 0, 0); const c = cellAt(q.n); s.set(c.X + W / 2, c.Y + H / 2, q.w); });
    }
    B.pose(tt < BACK ? brushAt(tt) : null);
    renderer.setRenderTarget(shot); renderer.render(scene, cam);
  }
  /** How far things move on screen during the shutter, px. */
  function motion(tt, s) {
    const a = camera(tt - s / 2), b = camera(tt + s / 2); let m = Math.hypot((b.x - a.x) * b.z, (b.y - a.y) * b.z) + Math.abs(b.z / a.z - 1) * 900;
    const p = tt < BACK ? brushAt(tt - s / 2) : null, q = tt < BACK ? brushAt(tt + s / 2) : null;
    if (p && q) m = Math.max(m, Math.hypot((q.tip.x - p.tip.x) - (b.x - a.x), (q.tip.y - p.tip.y) - (b.y - a.y)));
    return m;
  }
  window.seek = (tt) => {
    const S = 1 / 60, n = clamp(Math.ceil(motion(tt, S) / 2.5), 1, 24);
    renderer.setRenderTarget(sum); renderer.setClearColor(0, 1); renderer.clear();
    for (let i = 0; i < n; i++) {
      once(clamp(tt + ((i + 0.5) / n - 0.5) * S * (n > 1 ? 1 : 0), 0, END));
      quad.material = addMat; addMat.uniforms.k.value = 1 / n; renderer.autoClear = false; renderer.setRenderTarget(sum); renderer.render(quadScene, quadCam); renderer.autoClear = true;
    }
    quad.material = outMat; outMat.uniforms.fade.value = smooth(0, 0.5, tt) * (1 - smooth(FADE, END, tt)); outMat.uniforms.seed.value = (tt * 7.31) % 1; renderer.setRenderTarget(null); renderer.render(quadScene, quadCam);
    return n;
  };
  window.__probe = { camera, brushAt, cells, END, BACK,
    /** When each thing the brush paints is fully coloured, against when the camera leaves it. */
    late: () => cells.map((c) => { if (!c.mesh) buildCell(c); return { n: c.n, end: c.end, late: Math.max(...c.things.filter((q) => !q.done).map((q) => q.late)) }; }) };
})();
