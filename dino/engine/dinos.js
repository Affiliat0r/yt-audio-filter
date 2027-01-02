/*
 * A dinosaur as points and radii. Its feet are planted: where a foot stands follows from how far
 * the animal has walked, so nothing slides. Own design: long neck, soft stripes, no face.
 */
(function () {
  "use strict";
  const { ground, N } = window.World, V = {
    add: (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k], sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
    len: (a) => Math.hypot(a[0], a[1], a[2]), norm: (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }, mix: (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k],
    cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]] };
  const ease = (x) => { x = Math.min(1, Math.max(0, x)); return x * x * x * (10 + x * (6 * x - 15)); };
  const bezier = (a, b, c, t) => V.add(V.add([a[0] * (1 - t) ** 2, a[1] * (1 - t) ** 2, a[2] * (1 - t) ** 2], b, 2 * t * (1 - t)), c, t * t);

  /** A way to walk: at(s) = the point on it, s along it; under(s, side) = where a foot stands. */
  function overGround(pts) {
    const len = [0]; for (let i = 1; i < pts.length; i++) len.push(len[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    const flat = (s) => { let i = 1; while (i < pts.length - 1 && s > len[i]) i++; const k = (s - len[i - 1]) / (len[i] - len[i - 1]); return [pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * k, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * k]; };
    const soft = (s) => { let x = 0, z = 0; for (let j = -3; j <= 3; j++) { const p = flat(s + j * 0.16); x += p[0] / 7; z += p[1] / 7; } return [x, z]; };
    const at = (s) => { const [x, z] = soft(s); return [x, ground(x, z), z]; };
    return { at, under: (s, side) => { const a = soft(s - 0.05), b = soft(s + 0.05), l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, p = soft(s), x = p[0] - (b[1] - a[1]) / l * side, z = p[1] + (b[0] - a[0]) / l * side; return [x, ground(x, z), z]; }, length: len[len.length - 1] };
  }
  /** Along a line of [x, y, z, radius]: over a rock, a neck, a back. A foot beside the middle stands lower. */
  function overCurve(pts) {
    const len = [0]; for (let i = 1; i < pts.length; i++) len.push(len[i - 1] + V.len(V.sub(pts[i], pts[i - 1])));
    const raw = (s) => { let i = 1; while (i < pts.length - 1 && s > len[i]) i++; const k = (s - len[i - 1]) / (len[i] - len[i - 1]); return pts[i].map((v, j) => pts[i - 1][j] + (v - pts[i - 1][j]) * k); };
    const at = (s) => { const o = [0, 0, 0, 0]; for (let j = -2; j <= 2; j++) raw(s + j * 0.07).forEach((v, c) => { o[c] += v / 5; }); return o; };
    return { at, under: (s, side) => { const p = at(s), a = at(s - 0.05), b = at(s + 0.05), l = Math.hypot(b[0] - a[0], b[2] - a[2]) || 1, r = Math.max(p[3], Math.abs(side) * 1.05); return [p[0] - (b[2] - a[2]) / l * side, p[1] - (r - Math.sqrt(r * r - side * side)), p[2] + (b[0] - a[0]) / l * side]; }, length: len[len.length - 1] };
  }

  const KIND = {
    mother: { s: 1, half: 0.68, hip: 1.32, rp: 0.60, rc: 0.55, wide: 0.37, leg: [0.27, 0.20, 0.185], neck: [0.40, 0.185], head: [0.255, 0.165, 0.30], rest: [1.05, 2.05], bend: [0.95, 0.35], tail: [0.36, 0.035, 2.5], stride: 1.9 },
    baby: { s: 0.40, half: 0.56, hip: 0.98, rp: 0.60, rc: 0.54, wide: 0.36, leg: [0.27, 0.22, 0.21], neck: [0.36, 0.23], head: [0.43, 0.29, 0.40], rest: [0.66, 1.18], bend: [0.62, 0.20], tail: [0.34, 0.05, 1.5], stride: 1.5 },
  };
  /**
   * o: kind, way, s (how far along), t, head [forward, up, side] from its rest in body sizes, headAt (a world
   * point that wins by ``k``), nod (how far the nose points down), lift (a jump), crouch, wag.
   */
  function pose(o) {
    const K = KIND[o.kind], S = K.s * (o.scale || 1), P = [], put = (i, p, r) => { P[i] = [p[0], p[1], p[2], r]; };
    const L = K.stride * S, legs = [[-1, -1, 0], [1, -1, 0.25], [-1, 1, 0.5], [1, 1, 0.75]], feet = [], duty = 0.68;   // [front?, side, when]
    const steps = [];
    legs.forEach(([fr, sd, off], i) => {
      const p = o.s / L + off, n = Math.floor(p), f = p - n, plant = (m) => L * (m + duty / 2 - off) + fr * K.half * S, k = f < duty ? 0 : ease((f - duty) / (1 - duty));
      const a = o.way.under(plant(n), sd * K.wide * S), b = o.way.under(plant(n + 1), sd * K.wide * S), q = V.mix(a, b, k); q[1] += Math.sin(Math.PI * k) * 0.26 * S * (o.still ? 0 : 1);
      feet.push(q); steps.push({ n, f });
    });
    const gp = V.mix(feet[0], feet[2], 0.5), gc = V.mix(feet[1], feet[3], 0.5), wave = Math.sin(4 * Math.PI * (o.s / L) + 0.6), breath = Math.sin(o.t * 1.7 + S * 9) * 0.008;
    const a0 = o.way.at(o.s - K.half * S), a1 = o.way.at(o.s + K.half * S), h = (K.hip + 0.24 - (o.crouch || 0)) * S;
    const pel = [a0[0], (a0[1] * 2 + gp[1]) / 3 + h + (0.028 * wave + breath) * S + (o.lift || 0), a0[2]], che = [a1[0], (a1[1] * 2 + gc[1]) / 3 + h + 0.05 * S + (-0.028 * wave + breath) * S + (o.lift || 0), a1[2]];
    const fwd = V.norm(V.sub(che, pel)), side = V.norm(V.cross(fwd, [0, 1, 0])), up = V.cross(side, fwd), level = V.norm([fwd[0], 0, fwd[2]]);
    const loc = (b, f, u, s2 = 0) => V.add(V.add(V.add(b, level, f * S), [0, 1, 0], u * S), side, s2 * S);
    put(0, pel, K.rp * S); put(1, che, K.rc * S);
    const base = V.add(V.add(che, fwd, 0.20 * S), up, 0.16 * S), hd = o.head || [0, 0, 0], bob = 0.035 * Math.sin(4 * Math.PI * (o.s / L) - 0.5);
    let head = loc(base, K.rest[0] + hd[0], K.rest[1] + hd[1] + bob, hd[2]), ctrl = loc(base, K.bend[0] + hd[0] * 0.35, K.bend[1] + hd[1] * 0.1, hd[2] * 0.25), nd = V.norm(V.add(V.add(level, side, hd[2] * 0.7), [0, 1, 0], -0.22 - (o.nod || 0)));
    if (o.headAt) { head = V.mix(head, o.headAt.p, o.headAt.k); ctrl = V.mix(ctrl, o.headAt.c, o.headAt.k); nd = V.norm(V.mix(nd, o.headAt.d, o.headAt.k)); }
    put(2, ctrl, K.neck[0] * S); put(3, base, 0); put(4, head, K.neck[1] * S); put(7, V.add(head, nd, 0.05 * S), K.head[0] * S); put(8, V.add(head, nd, (0.05 + K.head[2]) * S), K.head[1] * S);
    const sw = 0.30 * Math.sin(2 * Math.PI * (o.s / L) + 1) * (o.still ? 0 : 1) + 0.16 * Math.sin(o.t * (o.wag || 1.1) + S * 5), T = K.tail[2];
    const tip = loc(pel, -T, -0.50 + 0.05 * wave, sw * T * 0.55), g = o.way.at(o.s - (K.half + T) * S); if (!o.freeTail) tip[1] = Math.max(tip[1], ground(tip[0], tip[2]) + 0.16 * S);
    put(5, loc(pel, -T * 0.50, 0.08, sw * 0.35), K.tail[0] * S); put(6, tip, K.tail[1] * S); void g;
    legs.forEach(([fr, sd], i) => {
      const hip = V.add(V.add(fr < 0 ? pel : che, side, -sd * -1 * K.wide * 0.86 * S), up, -0.20 * S), foot = V.add(feet[i], [0, 1, 0], K.leg[2] * 0.72 * S + (o.lift || 0) * (o.tuck ? 1 : 1)), mid = V.mix(hip, foot, 0.5), d = V.len(V.sub(hip, foot)), full = (K.hip - 0.10) * S;
      const b = Math.sqrt(Math.max(0, (full * full - d * d))) * 0.34, knee = V.add(mid, level, b * (fr > 0 ? 1 : 0.9)), q = 9 + i * 3; put(q, hip, K.leg[0] * S); put(q + 1, knee, K.leg[1] * S); put(q + 2, foot, K.leg[2] * S);
    });
    let lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; P.forEach((p) => { if (p && p[3] >= 0) for (let c = 0; c < 3; c++) { lo[c] = Math.min(lo[c], p[c] - p[3]); hi[c] = Math.max(hi[c], p[c] + p[3]); } });
    const mid = V.mix(lo, hi, 0.5); put(21, mid, V.len(V.sub(hi, mid)) * 0.98); put(22, up, S); put(23, side, 0);
    const out = new Float32Array(N * 4); for (let i = 0; i < N; i++) if (P[i]) out.set(P[i], i * 4);
    return { out, steps, pel, che, base, ctrl, head, nd, S, K, P };
  }
  window.Dinos = { pose, overGround, overCurve, bezier, ease, V, KIND };
})();
