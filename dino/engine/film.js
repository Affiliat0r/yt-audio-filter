/* The story as a pure function of time: seek(t) draws any frame; __film has the length and every step that sounds. */
(function () {
  "use strict";
  const { start, ground, ss } = window.World, { pose, overGround, overCurve, bezier, ease, V } = window.Dinos, W = 1920, H = 1080;
  const rgb = (h) => [1, 3, 5].map((i) => (parseInt(h.slice(i, i + 2), 16) / 255) ** 2.2);
  const COL = [["#4f9f86", "#24695f", "#f3dfb0"], ["#ef9a45", "#c4622b", "#fde6bd"], ["#b79be0", "#7d61b4", "#f6e3ee"]].flat().map(rgb).flat();
  const TREES = [[-25, -5.5, 1.5], [-19.5, -8, 1.9], [-15, -5, 1.25], [-10.5, -9, 2.1], [-6.5, -5.8, 1.35], [5.6, -6.5, 1.7], [9, -4, 1.3], [12.5, -9, 2.2], [7.5, -12, 2.0], [-29, -11, 2.3], [-3.9, -13, 2.0], [15, -3, 1.6], [-22, -14, 2.2], [20, -12, 2.4]].map(([x, z, s]) => [x, ground(x, z) - 0.1, z, s]).flat();
  const ROCK = [1.05, -0.34, 0.0, 1.26], ROCKS = [ROCK, [-2.1, -0.55, 3.4, 0.55], [1.9, -0.62, -3.2, 0.7], [-1.0, -0.72, -5.2, 0.6], [3.6, 0.02, 2.6, 0.42], [-7.5, 0.05, -2.2, 0.55], [-16.5, 0.05, -1.6, 0.5]].flat();
  const rockTop = (x, z) => ROCK[1] + Math.sqrt(Math.max(0, ROCK[3] ** 2 - (x - ROCK[0]) ** 2 - (z - ROCK[2]) ** 2)) / 1.75 - 0.02;

  // ---- scene 1: home through the meadow, in a row
  const ROAD = overGround([[-44, 2.4], [-30, 2.0], [-22, 2.5], [-14, 1.9], [-4, 1.9]]);
  const home = (t) => { const s = 15 + 1.12 * t, hop = (u) => { const k = (t - u) / 0.62; return k > 0 && k < 1 ? 0.34 * 4 * k * (1 - k) : 0; };
    const look = ease((t - 3.2) / 0.9) * (1 - ease((t - 5.6) / 0.9)); return [
      pose({ kind: "mother", way: ROAD, s, t, head: [-0.25 * look, 0.05 * look, 0.55 * look], nod: 0.15 * look }),
      pose({ kind: "baby", way: ROAD, s: s - 4.55, t, head: [0, 0.04 * Math.sin(t * 2.1), 0.10 * Math.sin(t * 1.3)], lift: hop(4.1) + hop(4.85), wag: 3 }),
      pose({ kind: "baby", scale: 0.88, way: ROAD, s: s - 6.05 + 0.22 * Math.sin(t * 0.9), t: t + 2, head: [0, 0, 0.30 * Math.sin(t * 0.8)], wag: 3.4 })]; };
  // ---- scene 2 and 3: the rock in the river, and the neck that becomes a bridge
  const BANK = overGround([[-14, 0], [-8, 0], [-3.1, 0]]), STAND = BANK.length - 0.72;
  const REACH = { p: [0.02, 0.52, 0.0], c: [-1.35, 2.02, 0.0], d: V.norm([0.93, -0.34, 0]) }, T_SEE = 0, T_LOW = 8.6, T_GO = [12.0, 13.7];
  const NUZZLE = { p: [-2.95, 3.72, 0.20], c: [-1.75, 3.35, 0.10], d: V.norm([-0.80, -0.55, 0.05]) };
  const still = pose({ kind: "mother", way: BANK, s: STAND, t: 0, still: true, headAt: { ...REACH, k: 1 } });
  const bridgeFrom = (z0) => { const pts = [[1.85, z0], [1.6, z0], [1.35, z0], [1.05, z0 * 0.8], [0.75, z0 * 0.35]].map(([x, z]) => [x, rockTop(x, z), z, 2]);
    const nose = still.P[8]; pts.push([nose[0] - 0.02, nose[1] + nose[3], 0, 0.18]);
    for (let i = 0; i <= 12; i++) { const k = 0.93 - 0.90 * i / 12, q = bezier(still.base, still.ctrl, still.head, k), r = 0.40 + (0.185 - 0.40) * ss(0, 0.62, k); pts.push([q[0] - 0.05, q[1] + r * 0.97, 0, r]); }
    const c = still.che, p = still.pel; for (const k of [0.25, 0.5, 0.75, 1.0, 1.25]) pts.push([c[0] + (p[0] - c[0]) * k, c[1] + (p[1] - c[1]) * k + 0.57 + (k > 1 ? -0.08 : 0), 0, 0.56]); return overCurve(pts); }, ways = [bridgeFrom(-0.40), bridgeFrom(0.36)], bridge = ways[0];
  const ENDS = [ways[0].length - 0.42, ways[1].length - 1.30], FROM = [0.84, 0.36];
  const along = (t, i) => { const go = T_GO[i], v = 0.92, d = ENDS[i] - FROM[i], T = d / v + 0.7, k = Math.min(1, Math.max(0, (t - go) / T)), r = 0.35 / T; // starts and stops softly
    const f = k < r ? k * k / (2 * r) : k > 1 - r ? 1 - r - (1 - k) ** 2 / (2 * r) : k - r / 2; return { s: FROM[i] + d * f / (1 - r), moving: k > 0 && k < 1 }; };
  const river = (t) => {
    const walk = 1.15 * 5.0, came = Math.min(1, Math.max(0, (t - 1.2) / 6.2)), s = STAND - walk * (1 - (came < 0.85 ? came / 0.925 : 1 - (1 - came) ** 2 / (0.15 * 2 * 0.925)));
    const low = ease((t - T_LOW) / 2.6), up = ease((t - 21.4) / 2.6), k = low * (1 - up), ready = ss(7.0, 8.2, t) * (1 - low);
    const m = pose({ kind: "mother", way: BANK, s, t, still: came >= 1, freeTail: false, head: [0.35 * ready, -0.30 * ready, 0.10 * Math.sin(t * 0.7) * (1 - k) - 0.35 * up], nod: 0.25 * ready, headAt: low * (1 - up) > 0 ? { ...REACH, k } : { ...NUZZLE, k: ease((t - 23.7) / 2.0) * (t > 20 ? 1 : 0) } });
    const babies = [0, 1].map((i) => { const a = along(t, i), wait = t < T_GO[i], look = ss(2.6, 3.4, t) * (wait ? 1 : 0), shy = wait ? 1 : 0;
      return pose({ kind: "baby", scale: i ? 0.88 : 1, way: ways[i], s: a.s, t: t + i * 2, still: !a.moving, freeTail: true, wag: wait ? 1.6 : 3.2,
        head: [0.05 * look, 0.12 * look * (1 + 0.4 * Math.sin(t * 2.3 + i)), (0.34 * Math.sin(t * (1.1 + 0.2 * i) + i * 2) * (1 - look) + 0.05) * shy], nod: -0.25 * look, crouch: 0.07 * shy * (1 - look) + 0.008 * Math.sin(t * 31) * shy * (1 - look) }); });
    return [m, ...babies]; };

  const mix = (a, b, k) => a + (b - a) * k, SHOTS = [
    { len: 8.5, gold: 0.35, cast: home, cam: (t) => { const x = -44 + 15 + 1.12 * t - 1.75; return { pos: [x + 1.6 - 0.25 * t, 1.55 + 0.05 * t, 13.2], at: [x, 1.72, 2.0], lens: 1.72 }; } },
    { len: 7.4, gold: 0.5, cast: river, cam: (t) => ({ pos: [mix(3.3, 2.7, t / 7.4), mix(0.95, 1.12, t / 7.4), mix(5.9, 5.3, t / 7.4)], at: [mix(0.3, -0.25, ease(t / 7)), mix(0.75, 1.02, ease(t / 7)), 0], lens: 1.62 }) },
    { len: 21.0, gold: 0.5, cast: (t) => river(t + 7.4), cam: (t) => { const k = ease((t - 4) / 11); return { pos: [mix(1.0, -1.9, k), mix(2.15, 2.5, k), mix(9.9, 9.0, k)], at: [mix(-1.15, -2.0, k), mix(1.35, 1.75, k), 0], lens: 1.62 }; } },
  ];
  let T0 = 0; SHOTS.forEach((s) => { s.t0 = T0; T0 += s.len; }); const END = T0;
  const shotAt = (t) => { let i = SHOTS.length - 1; while (i > 0 && t < SHOTS[i].t0) i--; return SHOTS[i]; };

  // every foot that comes down, for the sound: [time, whose, how far to the side it is heard]
  const steps = []; SHOTS.forEach((s) => { let last = null; for (let u = 0; u < s.len; u += 1 / 60) { const c = s.cast(u), cam = s.cam(u); c.forEach((d, i) => d.steps.forEach((q, j) => { const on = q.n + (q.f < 0.68 ? 0 : 1); if (last && on > last[i][j]) steps.push({ t: +(s.t0 + u).toFixed(3), who: i, x: +((d.pel[0] - cam.at[0]) / 5).toFixed(2), water: false }); d.on = d.on || []; d.on[j] = on; })); last = c.map((d) => d.on); } });
  window.__film = { duration: END, shots: SHOTS.map((s) => s.t0), steps,
    calls: [[4.0, 1, 0.07, -0.2], [4.75, 1, 0.07, -0.2], [9.2, 1, 0.09, 0.2], [9.75, 2, 0.08, 0.3], [11.0, 1, 0.09, 0.2], [12.0, 0, 0.16, -0.7], [13.5, 2, 0.08, 0.3], [16.6, 0, 0.17, -0.3], [20.2, 1, 0.07, 0.3], [30.6, 1, 0.07, -0.3], [31.1, 2, 0.07, -0.2], [33.4, 0, 0.16, -0.2], [34.3, 1, 0.07, -0.3]] };   // [time, who, how loud, from where]

  const draw = start(W, H);
  window.seek = (t, n = 6) => {
    const s = shotAt(t), SH = 1 / 60, scenes = [];
    for (let i = 0; i < n; i++) { const u = Math.min(s.len, Math.max(0, t - s.t0 + (n > 1 ? ((i + 0.5) / n - 0.5) * SH : 0))), cast = s.cast(u), points = new Float32Array(cast.length * window.World.N * 4); cast.forEach((c, k) => points.set(c.out, k * window.World.N * 4)); scenes.push({ t: s.t0 + u, cam: s.cam(u), gold: s.gold, points, colours: COL, trees: TREES, rocks: ROCKS }); }
    const first = s.t0 === 0 ? ss(0, 0.6, t) : 1, cut = 1; draw(scenes, first * cut * (1 - ss(END - 0.9, END, t)), (t * 7.31) % 1); return n; };
  window.__probe = { home, river, bridge, still, SHOTS };
})();
