/*
 * Watercolour, computed. A shape is painted once, on the CPU, into three textures per
 * part of the sheet: how much light the dry paint takes out (Beer-Lambert absorbance, so
 * layers and thickness behave like transparent pigment), where it pools (the dark rim,
 * the backruns), and *when* the brush, or the water running ahead of it, got there. The
 * shader (film.js) then draws any moment: before the brush, wet and shining, drying.
 */
(function () {
  "use strict";
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, k) => a + (b - a) * k;
  const smooth = (a, b, x) => { const k = clamp((x - a) / (b - a)); return k * k * (3 - 2 * k); };
  function hash(ix, iy, s) {
    let h = Math.imul(ix, 374761393) ^ Math.imul(iy, 668265263) ^ Math.imul(s + 11, 1274126177);
    h = Math.imul(h ^ (h >>> 13), 1274126177); h ^= h >>> 16;
    return (h >>> 0) / 4294967296;
  }
  function noise(x, y, s = 0) {
    const ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
    const u = fx * fx * (3 - 2 * fx), v = fy * fy * (3 - 2 * fy);
    const a = hash(ix, iy, s), b = hash(ix + 1, iy, s), c = hash(ix, iy + 1, s), d = hash(ix + 1, iy + 1, s);
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  }
  const fbm = (x, y, s = 0, o = 3) => { let a = 0, w = 0.5, n = 0; for (let i = 0; i < o; i++) { a += w * noise(x, y, s + i * 17); n += w; x *= 2.03; y *= 2.03; w *= 0.5; } return a / n; };
  const rng = (seed) => { let k = 0; return () => hash(++k, seed, 91); };

  // ---- colour: a pigment is given as the colour of one full coat on this paper
  const PAPER = [0.955, 0.925, 0.86];                       // linear light off the bare sheet
  const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const KMAX = 2.6;
  function pigment(hex) {
    const n = parseInt(hex.slice(1), 16);
    return [n >> 16, (n >> 8) & 255, n & 255].map((v, i) => clamp(-Math.log(Math.max(0.012, lin(v)) / PAPER[i]), 0, 4.4));
  }

  // ---- distance (squared) and nearest source pixel, for a small rectangle (Felzenszwalb)
  function edt(src, w, h) {
    const INF = 1e12, n = Math.max(w, h), f = new Float64Array(n), v = new Int32Array(n), z = new Float64Array(n + 1);
    const d = new Float32Array(w * h), at = new Int32Array(w * h), g = new Float64Array(w * h), gx = new Int32Array(w * h);
    for (let y = 0; y < h; y++) {                           // along rows: nearest source in the row
      let last = -1; const o = y * w;
      for (let x = 0; x < w; x++) { if (src[o + x]) last = x; g[o + x] = last < 0 ? INF : x - last; gx[o + x] = last; }
      last = -1;
      for (let x = w - 1; x >= 0; x--) { if (src[o + x]) last = x; if (last >= 0 && last - x < g[o + x]) { g[o + x] = last - x; gx[o + x] = last; } }
    }
    for (let x = 0; x < w; x++) {
      for (let y = 0; y < h; y++) { const q = g[y * w + x]; f[y] = q >= INF ? INF : q * q; }
      let k = 0; v[0] = 0; z[0] = -INF; z[1] = INF;
      for (let q = 1; q < h; q++) {
        let s = (f[q] + q * q - (f[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k]);
        while (s <= z[k]) { k--; s = (f[q] + q * q - (f[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k]); }
        v[++k] = q; z[k] = s; z[k + 1] = INF;
      }
      k = 0;
      for (let q = 0; q < h; q++) {
        while (z[k + 1] < q) k++;
        d[q * w + x] = Math.min(1e9, (q - v[k]) * (q - v[k]) + f[v[k]]); at[q * w + x] = v[k] * w + Math.max(0, gx[v[k] * w + x]);
      }
    }
    return { d, at };
  }

  /** One part of the sheet, at its own resolution. */
  class Tile {
    constructor(w, h) {
      this.w = w; this.h = h;
      this.K = new Uint8Array(w * h * 4);                   // absorbance r g b / KMAX, pencil line
      this.B = new Uint8Array(w * h * 4);                   // rim and pools, film thickness, object id, -
      this.T = new Float32Array(w * h).fill(1e5);           // when the paint arrives (s, the part's own clock)
      this.line = document.createElement("canvas"); this.line.width = w; this.line.height = h;
      this.lg = this.line.getContext("2d", { willReadFrequently: true });
      this.lg.fillStyle = "#000"; this.lg.fillRect(0, 0, w, h);
    }
    finish() {
      const L = this.lg.getImageData(0, 0, this.w, this.h).data;
      for (let i = 0, n = this.w * this.h; i < n; i++) this.K[i * 4 + 3] = L[i * 4];
      this.line = this.lg = null;
      return this;
    }
  }

  /**
   * Paint one shape into a tile.
   *  shape(g)   fills the region in white on ``g`` (tile coordinates); omit it for a bare brush stroke
   *  samples    the brush's way over it: [{x, y, r, t, dx, dy, u}] every few px, in time order; none = painted before the film
   *  tight      with a shape: no water running ahead, a part is coloured when the hair is there (writing)
   *  grain      how much larger than usual the clouds of pigment are (a large picture needs large ones)
   *  pig        [colour, second colour it runs into]; dens = how rich the coat is
   */
  function paint(tile, o) {
    const pad = 14, S = o.samples || [], sd = o.seed || 1;
    let [x0, y0, x1, y1] = o.box;
    x0 = Math.max(0, Math.floor(x0 - pad)); y0 = Math.max(0, Math.floor(y0 - pad));
    x1 = Math.min(tile.w, Math.ceil(x1 + pad)); y1 = Math.min(tile.h, Math.ceil(y1 + pad));
    const w = x1 - x0, h = y1 - y0, N = w * h;
    if (w < 3 || h < 3) return;
    // 1. what the brush itself covers: when, and where across and along the stroke
    const arr = new Float32Array(N).fill(1e5), best = new Float32Array(N).fill(1e9), who = new Int32Array(N).fill(-1);
    S.forEach((q, k) => {
      const r = q.r, last = k === S.length - 1 || S[k + 1].s !== q.s;
      const ax = Math.max(0, Math.floor(q.x - r - x0)), bx = Math.min(w - 1, Math.ceil(q.x + r - x0));
      const ay = Math.max(0, Math.floor(q.y - r - y0)), by = Math.min(h - 1, Math.ceil(q.y + r - y0));
      for (let y = ay; y <= by; y++) for (let x = ax; x <= bx; x++) {
        const px = x + x0 - q.x, py = y + y0 - q.y, d2 = px * px + py * py;
        if (d2 > r * r) continue;
        const i = y * w + x;
        // whose hair covers it deepest, not whose middle is nearest: where the stroke narrows in
        // a corner, the thin sample's edge would leave a white sliver inside the thick one
        const e2 = d2 / (r * r);
        if (e2 < best[i]) { best[i] = e2; who[i] = k; }
        const ahead = px * q.dx + py * q.dy;                 // the paint's front stays under the hair
        if (!last && ahead > 0.3 * r) continue;
        if (q.t < arr[i]) arr[i] = q.t;
      }
    });
    // 2. the shape, its edge wandering the way a wet edge does
    let m;
    if (o.shape) {
      const c = document.createElement("canvas"); c.width = w; c.height = h;
      const g = c.getContext("2d", { willReadFrequently: true }); g.translate(-x0, -y0); g.fillStyle = "#fff"; o.shape(g);
      const a = g.getImageData(0, 0, w, h).data, src = new Float32Array(N);
      for (let i = 0; i < N; i++) src[i] = a[i * 4 + 3] / 255;
      m = new Float32Array(N);
      const loose = o.loose == null ? 1 : o.loose;
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        const X = x + x0, Y = y + y0;
        const sx = x + loose * (7 * (fbm(X / 46, Y / 46, sd, 2) - 0.5) + 2.6 * (noise(X / 7, Y / 7, sd + 5) - 0.5));
        const sy = y + loose * (7 * (fbm(X / 46, Y / 46, sd + 3, 2) - 0.5) + 2.6 * (noise(X / 7, Y / 7, sd + 8) - 0.5));
        const ix = Math.max(0, Math.min(w - 2, Math.floor(sx))), iy = Math.max(0, Math.min(h - 2, Math.floor(sy)));
        const fx = clamp(sx - ix), fy = clamp(sy - iy), i = iy * w + ix;
        m[y * w + x] = lerp(lerp(src[i], src[i + 1], fx), lerp(src[i + w], src[i + w + 1], fx), fy);
      }
    } else {
      m = new Float32Array(N);
      for (let i = 0; i < N; i++) {
        if (who[i] < 0) continue;
        const q = S[who[i]], X = (i % w) + x0, Y = ((i / w) | 0) + y0;
        const e = Math.sqrt(best[i]) + (1.3 * (noise(X / 5, Y / 5, sd) - 0.5) + 3.4 * (fbm(X / 60, Y / 60, sd + 2, 2) - 0.5)) / q.r;
        m[i] = 1 - smooth(1 - 2.2 / q.r, 1, e + 0.03);
      }
    }
    // a highlight left as bare paper
    if (o.hl) for (const [hx, hy, rx, ry, ang] of o.hl) {
      const ca = Math.cos(ang || 0), sa = Math.sin(ang || 0);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        const px = x + x0 - hx, py = y + y0 - hy, u = (px * ca + py * sa) / rx, v = (-px * sa + py * ca) / ry;
        const d = Math.hypot(u, v) + 0.5 * (noise((x + x0) / 9, (y + y0) / 9, sd + 21) - 0.5);
        if (d < 1.25) m[y * w + x] *= smooth(0.72, 1.12, d);
      }
    }
    // 3. depth inside the shape, for the rim
    const out = new Uint8Array(N); let any = false;
    for (let i = 0; i < N; i++) { out[i] = m[i] < 0.5 ? 1 : 0; if (!out[i]) any = true; }
    if (!any) return;
    const depth = edt(out, w, h).d;
    // 4. where the brush did not go, the water carries the colour there
    if (S.length && (!o.shape || o.tight)) {                              // a bare stroke: only where the hair has been (at the crossing of an 8 it must not run on ahead)
      const got = new Uint8Array(N); for (let i = 0; i < N; i++) got[i] = arr[i] < 1e4 ? 1 : 0;
      const near = edt(got, w, h).at; for (let i = 0; i < N; i++) if (!got[i]) arr[i] = arr[near[i]];
    } else if (S.length) {
      const cost = new Float32Array(N), sl = 1 / (o.flow || 230);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) cost[y * w + x] = sl * (0.45 + 1.3 * fbm((x + x0) / 30, (y + y0) / 30, sd + 31, 2)) * (m[y * w + x] > 0.3 ? 1 : 3);
      const upd = (i, x, y) => {                             // the eikonal equation, one point
        const a = Math.min(x ? arr[i - 1] : 1e5, x < w - 1 ? arr[i + 1] : 1e5), b = Math.min(y ? arr[i - w] : 1e5, y < h - 1 ? arr[i + w] : 1e5), f = cost[i];
        const v = Math.abs(a - b) >= f ? Math.min(a, b) + f : (a + b + Math.sqrt(2 * f * f - (a - b) * (a - b))) / 2;
        if (v < arr[i]) arr[i] = v;
      };
      for (let r = 0; r < 2; r++) {
        for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) upd(y * w + x, x, y);
        for (let y = 0; y < h; y++) for (let x = w - 1; x >= 0; x--) upd(y * w + x, x, y);
        for (let y = h - 1; y >= 0; y--) for (let x = w - 1; x >= 0; x--) upd(y * w + x, x, y);
        for (let y = h - 1; y >= 0; y--) for (let x = 0; x < w; x++) upd(y * w + x, x, y);
      }
    } else arr.fill(-1e3);
    let late = -1e3; for (let i = 0; i < N; i++) if (m[i] > 0.5 && arr[i] > late) late = arr[i];
    // 5. how much pigment lies where
    const P1 = pigment(o.pig[0]), P2 = pigment(o.pig[1] || o.pig[0]), D = o.dens || 1;
    const bw = o.box[2] - o.box[0], bh = o.box[3] - o.box[1], vol = o.volume == null ? 1 : o.volume;
    const G = o.grain || 1, bl = o.bloom == null ? 1 : o.bloom, bcx = lerp(o.box[0], o.box[2], 0.3 + 0.5 * hash(sd, 1, 7)), bcy = lerp(o.box[1], o.box[3], 0.45 + 0.4 * hash(sd, 2, 7));
    const bR = Math.min(bw, bh) * (0.2 + 0.12 * hash(sd, 3, 7));
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const i = y * w + x, j = (y + y0) * tile.w + x + x0;
      if (m[i] <= 0.004) {
        if (tile.T[j] > 1e4 && depth[i] === 0 && nearMask(m, w, h, x, y)) tile.T[j] = arr[i];     // so the edge's own pixels blend cleanly
        continue;
      }
      const X = x + x0, Y = y + y0, d = Math.sqrt(depth[i]);
      const u = (X - o.box[0]) / bw * 2 - 1, v = (Y - o.box[1]) / bh * 2 - 1;
      const low = fbm(X / (120 * G), Y / (120 * G), sd + 40, 3), mid = fbm(X / (38 * G), Y / (38 * G), sd + 44, 3);
      let den = D * (0.72 + 0.42 * low + 0.14 * (mid - 0.5));
      den *= lerp(1, 0.66 + 0.62 * smooth(-0.9, 1.0, 0.55 * u + 0.75 * v + 0.35 * (low - 0.5)), vol);     // light from the upper left
      if (who[i] >= 0 && o.streak !== 0) {                   // the hairs' own lines, and a drier brush toward the end
        const q = S[who[i]], lat = ((X - q.x) * -q.dy + (Y - q.y) * q.dx) / q.r;
        const st = fbm(lat * 5.5 + sd * 3.1, q.len / 170 + 9, sd + 60, 3);
        den *= 1 + (o.streak || 0.34) * (st - 0.5) * (0.7 + 0.9 * q.u) - 0.1 * q.u * (o.streak ? 1 : 0.4);
      }
      const mix = smooth(0.34, 0.74, 0.5 + 0.34 * u * (o.mixDir ? o.mixDir[0] : 0.5) + 0.34 * v * (o.mixDir ? o.mixDir[1] : 0.8) + 1.05 / Math.sqrt(G) * (fbm(X / (88 * G), Y / (88 * G), sd + 70, 3) - 0.5));
      // pools: a dark line just inside the edge, and a backrun where a drop of water pushed the pigment out
      let rim = 0.62 * Math.exp(-Math.pow((d - 1.6) / 2.2, 2)) + 0.2 * Math.exp(-d / 11);
      if (bl) {
        const e = Math.hypot(X - bcx, Y - bcy) / bR + 0.7 * (fbm(X / 24, Y / 24, sd + 80, 3) - 0.5);
        rim += bl * (0.26 * Math.exp(-Math.pow((e - 1) / 0.07, 2)) * smooth(6, 16, d));
        den *= 1 - bl * 0.2 * (1 - smooth(0.7, 1.0, e));
      }
      const a = m[i];
      if (o.over && tile.B[j * 4 + 3] > 20) {                // a second stroke of the same wet colour runs into the first: no seam
        const k0 = tile.B[j * 4 + 3] / 255;                  // the first coat stays as it is; only its faded edge is filled up
        for (let c = 0; c < 3; c++) tile.K[j * 4 + c] = Math.max(tile.K[j * 4 + c], (1 - k0) * clamp(a * den * lerp(P1[c], P2[c], mix) / KMAX) * 255 + k0 * tile.K[j * 4 + c]);
        tile.B[j * 4] = Math.min(tile.B[j * 4], clamp(rim) * 255); tile.B[j * 4 + 1] = Math.max(tile.B[j * 4 + 1], 255 * a * smooth(0, 30, d));
        tile.B[j * 4 + 3] = Math.max(tile.B[j * 4 + 3], 255 * a); tile.T[j] = Math.min(tile.T[j], arr[i]);
        continue;
      }
      for (let c = 0; c < 3; c++) tile.K[j * 4 + c] = clamp(a * den * lerp(P1[c], P2[c], mix) / KMAX) * 255;
      tile.B[j * 4] = clamp(rim) * 255;
      tile.B[j * 4 + 1] = 255 * a * smooth(0, 30, d);
      tile.B[j * 4 + 2] = o.id || 0;
      tile.B[j * 4 + 3] = 255 * a;
      tile.T[j] = arr[i];
    }
    return late;                                              // when the last of it is coloured
  }
  function nearMask(m, w, h, x, y) {
    for (let b = Math.max(0, y - 2); b <= Math.min(h - 1, y + 2); b++) for (let a = Math.max(0, x - 2); a <= Math.min(w - 1, x + 2); a++) if (m[b * w + a] > 0.004) return true;
    return false;
  }

  // ---- pencil: a line drawn by hand, twice over in places, its pressure changing
  const NS = "http://www.w3.org/2000/svg";
  function along(d, step) {                                  // points along SVG path data, one list per sub-path
    const out = [];
    for (const part of d.match(/M[^M]+/g) || []) {
      const p = document.createElementNS(NS, "path"); p.setAttribute("d", part);
      const L = p.getTotalLength(), n = Math.max(2, Math.ceil(L / step)), pts = [];
      for (let i = 0; i <= n; i++) { const q = p.getPointAtLength((L * i) / n); pts.push([q.x, q.y]); }
      out.push(pts);
    }
    return out;
  }
  function pencil(tile, d, map, o = {}) {
    const g = tile.lg, sd = o.seed || 1, wid = o.width || 3.2, al = o.alpha == null ? 0.72 : o.alpha;
    g.lineCap = "round"; g.lineJoin = "round"; g.globalCompositeOperation = "lighten";
    const passes = o.passes || 2;
    along(d, o.step || 2.5).forEach((pts, si) => {
      for (let p = 0; p < passes; p++) {
        const q = pts.map(([x, y], i) => { const [X, Y] = map(x, y);
          const a = (o.wobble == null ? 1 : o.wobble) * (p ? 1.25 : 1);
          return [X + a * 4.4 * (fbm(X / 60, Y / 60, sd + si * 7 + p * 31, 2) - 0.5), Y + a * 4.4 * (fbm(X / 60, Y / 60, sd + 13 + si * 7 + p * 31, 2) - 0.5)]; });
        for (let i = 1; i < q.length; i++) {
          const pr = 0.55 + 0.75 * noise(i / 26, si, sd + p * 5);
          const taper = Math.min(1, 0.45 + i / 10, 0.45 + (q.length - i) / 10);
          const v = Math.round(255 * al * (p ? 0.42 : 0.95) * clamp(0.6 + 0.5 * pr)); g.strokeStyle = `rgb(${v},${v},${v})`;
          g.lineWidth = wid * pr * taper * (p ? 0.7 : 1);
          g.beginPath(); g.moveTo(q[i - 1][0], q[i - 1][1]); g.lineTo(q[i][0], q[i][1]); g.stroke();
        }
      }
    });
    g.globalCompositeOperation = "source-over";
  }

  /** The paper's tooth, a tile that repeats without a seam. */
  function tooth(size = 1024) {
    const a = new Float32Array(size * size);
    const per = (x, y, cells, s) => {                        // value noise that wraps
      const fx = x / size * cells, fy = y / size * cells, ix = Math.floor(fx), iy = Math.floor(fy), u = fx - ix, v = fy - iy;
      const U = u * u * (3 - 2 * u), V = v * v * (3 - 2 * v), q = (i, j) => hash((i + cells) % cells, (j + cells) % cells, s);
      return lerp(lerp(q(ix, iy), q(ix + 1, iy), U), lerp(q(ix, iy + 1), q(ix + 1, iy + 1), U), V);
    };
    let lo = 9, hi = -9;
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
      const v = 0.36 * per(x, y, 190, 1) + 0.32 * per(x, y, 310, 2) + 0.2 * per(x, y, 480, 3) + 0.12 * per(x, y, 74, 4);
      a[y * size + x] = v; lo = Math.min(lo, v); hi = Math.max(hi, v);
    }
    const out = new Uint8Array(size * size);
    for (let i = 0; i < out.length; i++) out[i] = 255 * smooth(0.08, 0.92, (a[i] - lo) / (hi - lo));
    return out;
  }

  window.Paint = { Tile, paint, pencil, tooth, noise, fbm, hash, rng, clamp, lerp, smooth, pigment, along, PAPER, KMAX };
})();
