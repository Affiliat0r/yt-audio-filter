/*
 * The hand: a curve becomes a stroke with the timing of a real one, strokes become the
 * brush's way through space (reach, touch, press, lift, the hair lagging behind, the long
 * handle leaning), and the way becomes the samples the paint is made from. Shared by the
 * counting films and the picture book; what is painted and when is each film's own.
 */
(function () {
  "use strict";
  const P = window.Paint, B = window.Brush, { clamp, lerp, smooth } = P, R = B.DIM.R;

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

  const reach = (d) => 0.16 + 0.085 * Math.log2(1 + d / 50);              // Fitts: a reach takes log-distance time
  const samplesOf = (strokes, grow) => strokes.flatMap((st, s) => { const run = st.dur - st.touch - st.lift, out = [];
    st.pts.forEach((q, i) => { if (i % 2 && i !== st.pts.length - 1) return; const a = st.pts[Math.max(0, i - 4)], b = st.pts[Math.min(st.pts.length - 1, i + 4)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      out.push({ x: q[0], y: q[1], r: q[2] * grow, t: st.t0 + st.touch * 0.75 + st.cum[i] * run, dx: (b[0] - a[0]) / l, dy: (b[1] - a[1]) / l, len: st.acc[i], u: st.acc[i] / st.len, s }); });
    return out; });
  const boxOf = (S) => S.reduce((b, q) => [Math.min(b[0], q.x - q.r), Math.min(b[1], q.y - q.r), Math.max(b[2], q.x + q.r), Math.max(b[3], q.y + q.r)], [1e9, 1e9, -1e9, -1e9]);
  function pathBox(d, map) { const b = [1e9, 1e9, -1e9, -1e9]; P.along(d, 6).forEach((pts) => pts.forEach(([x, y]) => { const [X, Y] = map(x, y); b[0] = Math.min(b[0], X); b[1] = Math.min(b[1], Y); b[2] = Math.max(b[2], X); b[3] = Math.max(b[3], Y); })); return b; }

  /** A film's brush: ``cells`` hold the events (stroke, travel, hold; ``ev``), ``camera(t)``
   *  says where the frame is, so the brush can wait outside it. Gives brushAt(t). */
  function brush({ camera, cells }) {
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
      return { tip: { x: (st.X == null ? c.X : st.X) + q[0], y: (st.Y == null ? c.Y : st.Y) + q[1], z }, axis: axisOf(EL - 0.1 * press, AZ, { x: (v.x / (sp || 1)) * lk, y: (v.y / (sp || 1)) * lk }),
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
      let col = c.ink[0]; for (let j = i; j >= 0; j--) if (ev[j].col) { col = ev[j].col; break; }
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
    return brushAt;
  }
  window.Hand = { minJerk, curve, timing, makeStroke, reach, samplesOf, boxOf, pathBox, brush };
})();
