/*
 * A picture book on a table. On one page the brush paints a thing, the word is said, on the
 * other page the brush writes it; then the page turns. In Arabic the book opens from the right:
 * the picture stands on the right page, the word on the left, and the leaves go the other way.
 *
 * Every frame is a pure function of time: seek(t). window.__CFG gives { lang, pages: [{ pic,
 * word, dur }], arabic }; window.__film gives back the timeline. World pixels, x to the right
 * from the spine, y down from the middle of the page.
 */
(function () {
  "use strict";
  const T = window.THREE, P = window.Paint, B = window.Brush, L = window.Letters, PICS = window.Pictures;
  const { clamp, lerp, smooth, fbm } = P, { minJerk, curve, makeStroke, reach, samplesOf, boxOf, pathBox } = window.Hand;
  const CFG = window.__CFG, W = 1920, H = 1080, HC = 2600, PW = 1000, PH = 1120, R = B.DIM.R;
  const RTL = CFG.lang === "ar", S = RTL ? -1 : 1;                         // the side the word page is on
  const picX = -S * PW / 2, wordX = S * PW / 2;

  // ------------------------------------------------------------------ strokes, in page pixels from the page's middle
  const PIC_SPEED = CFG.speed || 980, WORD_SPEED = 780;
  const place = (st, X, col) => Object.assign(st, { X, Y: 0, col });
  function pictureParts(name) {
    return PICS[name].parts.map((q) => ({ ...q, strokes: (q.way || []).map((w) => place(makeStroke(curve(w), q.glaze ? 520 : PIC_SPEED, q.glaze ? 0.07 : 0.09, { min: q.glaze ? 0.12 : 0.25 }), picX, q.pig[0])) }));
  }
  function latin(word, col) {
    const GAP = 0.40, ls = [...word].map((c) => { if (!L[c]) throw new Error("no letter " + c); return L[c]; });
    const units = ls.reduce((a, l) => a + l[0], 0) + GAP * (ls.length - 1), x = Math.min(178, 800 / units), r = 0.125 * x, y0 = 72, strokes = [];
    let ox = -units * x / 2;
    ls.forEach(([w, way]) => {
      if (way) way.split("/").forEach((s) => {
        let pts = [];
        s.split("|").forEach((c) => {
          const q = c.trim().split(/\s+/).map((xy) => { const [a, b] = xy.split(",").map(Number); return [ox + a * x, y0 + b * x, r]; });
          const f = q.length > 1 ? curve(q) : [[q[0][0] - 1.5, q[0][1] - 3, r * 1.22], [q[0][0] + 1.5, q[0][1] + 3, r * 1.22]];
          pts = pts.concat(pts.length ? f.slice(1) : f);
        });
        let acc = 0; const A = pts.map((p, i) => (acc += i ? Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) : 0));
        if (acc > 20) pts = pts.map(([a, b, q], i) => [a, b, q * (0.8 + 0.2 * smooth(0, 26, A[i])) * (0.76 + 0.24 * smooth(0, 40, acc - A[i]))]);
        strokes.push(place(makeStroke(pts, WORD_SPEED, 0.07, { min: 0.08 }), wordX, col));
      });
      ox += (w + GAP) * x;
    });
    return { strokes };
  }
  function arabic(word, col) {
    const q = CFG.arabic[word]; if (!q) throw new Error("no strokes for " + word);
    const k = Math.min(800 / q.w, 620 / q.h, 1.5), X0 = -q.w * k / 2, Y0 = -q.h * k / 2 - 10, strokes = [];
    q.strokes.forEach(({ kind, path }) => {
      let run = [];
      const end = () => { if (!run.length) return; if (run.length === 1) run.push([run[0][0] + 3, run[0][1] + 3, run[0][2]]);
        strokes.push(place(makeStroke(run, WORD_SPEED * (kind === "mark" ? 1 : 1.2), 0.07, { min: kind === "body" ? 0.16 : 0.1 }), wordX, col)); run = []; };
      path.forEach(([x, y, r, lift]) => { if (lift) end(); const p = [X0 + x * k, Y0 + y * k, r * k * 1.12], z = run[run.length - 1]; if (!z || Math.hypot(p[0] - z[0], p[1] - z[1]) > 0.5) run.push(p); });
      end();
    });
    return { strokes, shape: (g) => { g.font = `700 ${q.size * k}px Scheherazade`; g.direction = "rtl"; g.textAlign = "left"; g.textBaseline = "alphabetic"; g.fillText(word, X0 + q.ox * k, Y0 + q.oy * k); },
      box: [X0, Y0, X0 + q.w * k, Y0 + q.h * k] };
  }

  // ------------------------------------------------------------------ the timeline
  const TURN = 1.5, pages = [], audio = [], keys = [{ t0: -1, t1: -1, x: 0, y: 6, z: 0.87 }];
  const look = (t0, t1, x, y, z) => keys.push({ t0, t1, x, y, z });
  let t = CFG.intro == null ? 2.6 : CFG.intro;                             // the title page, read out by nobody: a parent reads it
  CFG.pages.forEach(({ pic, word, dur }, n) => {
    const p = { n, pic, text: word, ev: [], ink: PICS[pic].word, parts: pictureParts(pic), X: 0, Y: 0 };
    p.word = (RTL ? arabic : latin)(word, p.ink[0]);
    p.turn = t; t += TURN;                                                 // the leaf that brings this page
    p.open = t;
    look(t - 0.75, t + 0.55, -S * 300, 0, 1.15);
    let at = t - 0.12, pose = "off";
    const go = (to, d, col) => { p.ev.push({ type: "travel", from: pose, to, t0: at, t1: at + d, col }); at += d; pose = to; };
    const pt = (st, i) => { const q = st.pts[i < 0 ? st.pts.length + i : i]; return { x: st.X + q[0], y: st.Y + q[1] }; };
    const paint = (strokes) => strokes.forEach((st) => {
      const a = pt(st, 0);
      go(a, pose === "off" ? 0.46 : reach(Math.hypot(a.x - pose.x, a.y - pose.y)) * (st.len < 130 ? 0.68 : 0.85), st.col);
      st.t0 = at; st.t1 = at + st.dur; p.ev.push({ type: "stroke", st, col: st.col, t0: st.t0, t1: st.t1 }); at = st.t1; pose = pt(st, -1);
    });
    p.parts.filter((q) => q.strokes.length).forEach((q, i) => {
      if (i) go("off", 0.36, null);                                         // off to rinse and take the next colour
      paint(q.strokes);
    });
    const done = at;
    go("off", 0.45, null);
    p.said = done + 0.4; audio.push({ t: +p.said.toFixed(3), n, what: "word" });
    look(p.said + 0.1, p.said + 1.35, S * 40, 0, 1.0);
    const start = Math.max(at, p.said + dur * 0.6);
    if (start > at) { p.ev.push({ type: "hold", at: "off", t0: at, t1: start }); at = start; }
    paint(p.word.strokes);
    p.written = at; go("off", 0.5, null);
    t = p.end = at + 0.35;
    look(t - 0.2, t + 0.7, 0, 6, 0.87);
    pages.push(p);
  });
  // at the end the book is leafed back to its title, and every word is heard once more
  const BACK = 0.85, backs = [];
  t += 1.2;
  for (let n = pages.length - 1; n >= 0; n--) {
    const p = pages[n]; p.again = t; audio.push({ t: +t.toFixed(3), n, what: "again" });
    t += CFG.pages[n].dur + (CFG.gap || 0.7); backs.push({ n, t0: t }); t += BACK - (n ? 0.1 : 0);
  }
  const END = t + 2.4;
  /** Which spread lies open: ``n`` (-1 = the title), and how far the leaf that brings it is over. */
  function spread(tt) {
    let i = backs.length - 1; while (i >= 0 && tt < backs[i].t0) i--;
    if (i >= 0) { const k = 1 - (tt - backs[i].t0) / BACK; return k > 0 ? { n: backs[i].n, k: Math.min(k, 1) } : { n: backs[i].n - 1, k: 1 }; }
    let n = -1; while (n < pages.length - 1 && tt >= pages[n + 1].turn) n++;
    return { n, k: n < 0 ? 1 : clamp((tt - pages[n].turn) / TURN) };
  }
  window.__film = { duration: +END.toFixed(3), audio, pages: pages.map((p) => ({ n: p.n, pic: p.pic, turn: p.turn, open: p.open, said: p.said, written: p.written, end: p.end, again: p.again })) };

  function camera(tt) {
    let i = keys.length - 1; while (i > 0 && tt < keys[i].t0) i--;
    const at = (j, u) => { const k = keys[j]; if (j <= 0) return { x: k.x, y: k.y, z: k.z * (1 + 0.004 * u) }; const f = minJerk((u - k.t0) / (k.t1 - k.t0)); const a = at(j - 1, k.t0);
      return { x: lerp(a.x, k.x, f), y: lerp(a.y, k.y, f), z: lerp(a.z, k.z, f) * (1 + 0.021 * (1 - Math.exp(-Math.max(0, u - k.t1) / 6))) }; };   // never quite still, and never so close that the book is cut off
    return at(i, tt);
  }
  const brushAt = window.Hand.brush({ camera, cells: pages });

  // ------------------------------------------------------------------ painting the pages
  const SP = PW, OX = PW / 2, OY = PH / 2;
  const shift = (S0) => S0.map((q) => ({ ...q, x: q.x + OX, y: q.y + OY }));
  const shapeOf = (d, hole) => (g) => { g.save(); g.translate(OX, OY); for (const q of [].concat(d)) g.fill(new Path2D(q), hole ? "evenodd" : "nonzero"); g.restore(); };
  const mv = (x, y) => [x + OX, y + OY];
  function buildPicture(p) {
    const base = new P.Tile(SP, PH), glaze = new P.Tile(SP, PH), art = PICS[p.pic]; let any = false; p.late = 0;
    p.parts.forEach((q, i) => {
      const seed = 100 + p.n * 40 + i, tile = q.glaze ? glaze : base, smp = q.strokes.length ? shift(samplesOf(q.strokes, 1.04)) : null; any = any || q.glaze;
      if (!q.fill) return q.strokes.forEach((st, k) => { const s = shift(samplesOf([st], 1)); P.paint(tile, { samples: s, box: boxOf(s), pig: q.pig, dens: q.dens || 1, seed: seed + k * 3, volume: 0.1, streak: 0.4, bloom: 0, over: true }); });
      const late = P.paint(tile, { shape: shapeOf(q.fill, q.hole), box: pathBox([].concat(q.fill).join(" "), mv), samples: smp, pig: q.pig, dens: q.dens || 1, seed, hl: (q.hl || []).map(([x, y, a, b, c]) => [x + OX, y + OY, a, b, c]),
        streak: 0.2, loose: 1.15, flow: q.flow || 260, bloom: 0.35, grain: q.grain || 2 });
      if (smp) p.late = Math.max(p.late, late);
    });
    P.pencil(base, art.line, mv, { seed: 7 + p.n, width: 3.6, alpha: 0.72 });
    return { base: base.finish(), glaze: any ? glaze.finish() : null, wash: washOf(art.wash, p.n) };
  }
  function buildWord(p) {
    const tile = new P.Tile(SP, PH), ink = p.ink, w = p.word, seed = 900 + p.n * 30;
    if (w.shape) P.paint(tile, { shape: (g) => { g.save(); g.translate(OX, OY); w.shape(g); g.restore(); }, tight: true, loose: 0.45, box: [w.box[0] + OX, w.box[1] + OY, w.box[2] + OX, w.box[3] + OY],
      samples: shift(samplesOf(w.strokes, 1)), pig: ink, dens: 1.08, seed, volume: 0.2, streak: 0.4, bloom: 0, mixDir: [0.3, 0.8] });
    else w.strokes.forEach((st, i) => { const s = shift(samplesOf([st], 1)); P.paint(tile, { samples: s, box: boxOf(s), pig: ink, dens: 1.06, seed: seed + i, volume: 0.2, streak: 0.45, bloom: 0, mixDir: [0.2, 0.9], over: true }); });
    return { base: tile.finish(), glaze: null, wash: washOf([], p.n + 50) };
  }
  /** The title spread, painted long ago: a butterfly, and the title in two or three lines. */
  function buildTitle(kind) {
    if (kind === "p") {
      const parts = pictureParts(CFG.cover || "butterfly"); parts.forEach((q) => q.strokes.forEach((st) => { st.t0 = -90; st.t1 = -89; }));
      return buildPicture({ n: -1, pic: CFG.cover || "butterfly", parts });
    }
    const tile = new P.Tile(SP, PH), px = RTL ? 235 : 148, step = RTL ? 330 : 178, y0 = OY - ((CFG.title.length - 1) * step) / 2 + (RTL ? 40 : 50);
    const cols = [PICS.house.word[0], PICS.apple.word[0], PICS.fish.word[0]];
    CFG.title.forEach((line, i) => P.paint(tile, { shape: (g) => { g.save(); g.font = RTL ? `700 ${px}px Scheherazade` : `900 ${px}px Nunito`; g.direction = RTL ? "rtl" : "ltr"; g.textAlign = "center"; g.textBaseline = "alphabetic"; g.fillText(line, OX, y0 + i * step); g.restore(); },
      tight: true, loose: 0.4, box: [30, y0 + (i - 1.0) * step, SP - 30, y0 + (i + 0.55) * step], pig: [cols[i % 3], cols[i % 3]], dens: 1.05, seed: 40 + i, volume: 0.2, streak: 0.3, bloom: 0 }));
    return { base: tile.finish(), glaze: null, wash: washOf([], 49) };
  }
  /** The pale colour behind a picture, laid on wet long before: soft, uneven, darker where it stopped. */
  function washOf(blobs, seed) {
    const s = 0.25, w = Math.round(PW * s), h = Math.round(PH * s), d = new Uint8Array(w * h * 4), col = blobs.map((b) => P.pigment(b[0]));
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const x = i / s - OX, y = j / s - OY, k = [0, 0, 0];
      blobs.forEach(([, cx, cy, rx, ry, a], b) => {
        const e = Math.hypot((x - cx) / rx, (y - cy) / ry) + 0.62 * (fbm(x / 170, y / 170, seed * 7 + b * 11, 4) - 0.5), cov = smooth(1.0, 0.86, e);
        if (cov <= 0) return;
        const v = a * cov * (0.55 + 0.9 * fbm(x / 240, y / 200, seed * 5 + b, 3)) * (1 + 0.5 * Math.exp(-Math.pow((0.90 - e) / 0.035, 2)));
        for (let c = 0; c < 3; c++) k[c] += col[b][c] * v;
      });
      for (let c = 0; c < 3; c++) d[(j * w + i) * 4 + c] = 255 * clamp(k[c] / 1.2);
      d[(j * w + i) * 4 + 3] = 255;
    }
    return { d, w, h };
  }

  // ------------------------------------------------------------------ GPU
  const canvas = document.createElement("canvas"); canvas.width = W; canvas.height = H; document.body.appendChild(canvas);
  const renderer = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1); renderer.setSize(W, H, false); renderer.toneMapping = T.NoToneMapping; renderer.useLegacyLights = false;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFShadowMap;
  const cam = new T.PerspectiveCamera((2 * Math.atan(H / 2 / HC) * 180) / Math.PI, W / H, 60, 60000), scene = new T.Scene();
  const tex = (data, w, h, fmt, type, mip) => { const x = new T.DataTexture(data, w, h, fmt, type); x.minFilter = mip ? T.LinearMipmapLinearFilter : T.LinearFilter; x.magFilter = T.LinearFilter;
    x.generateMipmaps = !!mip; x.anisotropy = mip ? 8 : 1; x.needsUpdate = true; x.onUpdate = () => { x.image.data = null; x.onUpdate = null; }; return x; };
  const RGBA = [T.RGBAFormat, T.UnsignedByteType];
  const toothTex = (() => { const x = new T.DataTexture(P.tooth(1024), 1024, 1024, T.RedFormat, T.UnsignedByteType); x.wrapS = x.wrapT = T.RepeatWrapping; x.minFilter = T.LinearMipmapLinearFilter; x.magFilter = T.LinearFilter; x.generateMipmaps = true; x.anisotropy = 8; x.needsUpdate = true; return x; })();
  const blank4 = tex(new Uint8Array(4), 1, 1, ...RGBA), blank1 = tex(new Float32Array([1e5]), 1, 1, T.RedFormat, T.FloatType);
  const leafU = { value: new T.Vector4(0, 0, 1, 0) }, leafY = { value: 0 }, timeU = { value: 0 };
  const COMMON = `
    uniform float uTime, uLeafY; uniform vec4 uLeaf;
    float hsh(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hsh(i), hsh(i + vec2(1,0)), f.x), mix(hsh(i + vec2(0,1)), hsh(i + vec2(1,1)), f.x), f.y); }
    float fb(vec2 p){ return 0.5 * vn(p) + 0.3 * vn(p * 2.1 + 7.0) + 0.2 * vn(p * 4.3 + 19.0); }
    vec3 daylight(vec2 p){ vec2 q = p / 620.0; float a = vn(q + vec2(uTime * 0.045, uTime * 0.02)) * 0.6 + vn(q * 2.3 - vec2(uTime * 0.06, 0.0)) * 0.4;
      return mix(vec3(0.945, 0.952, 0.975), vec3(1.03, 1.015, 0.985), smoothstep(0.28, 0.68, a)); }
    // the turning leaf keeps the window's light from what lies under it
    float leafShade(vec2 p){ float w = uLeaf.z, s = smoothstep(uLeaf.x - w, uLeaf.x + w, p.x) * (1.0 - smoothstep(uLeaf.y - w, uLeaf.y + w, p.x));
      s *= smoothstep(${(-PH / 2).toFixed(1)} - 0.3 * w, ${(-PH / 2).toFixed(1)} + w, p.y) * (1.0 - smoothstep(${(PH / 2).toFixed(1)} + uLeafY - w, ${(PH / 2).toFixed(1)} + uLeafY + w, p.y)); return 1.0 - uLeaf.w * s; }`;
  const VERT = "varying vec2 vP; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vP = vec2(w.x, -w.y); gl_Position = projectionMatrix * viewMatrix * w; }";
  // the table (oak), the book's boards, and the edges of the leaves under the open page
  const table = new T.Mesh(new T.PlaneGeometry(5200, 3400), new T.ShaderMaterial({ vertexShader: VERT, depthTest: false, depthWrite: false, uniforms: { uTime: timeU, uLeaf: leafU, uLeafY: leafY }, fragmentShader: `varying vec2 vP;` + COMMON + `
    float box(vec2 p, vec2 b, float r){ vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }
    void main(){
      float plank = floor((vP.y + 190.0) / 410.0), v = fract((vP.y + 190.0) / 410.0) * 410.0, sh = hsh(vec2(plank, 3.0)) * 900.0;
      vec2 g = vec2((vP.x + sh) / 900.0, v / 46.0); float wav = fb(vec2(vP.x / 420.0 + sh, vP.y / 120.0));
      float ring = 0.5 + 0.5 * sin(38.0 * (g.y * 0.11 + wav * 0.9 + 0.10 * g.x)), fine = vn(vec2((vP.x + sh) / 70.0, v / 2.3));
      vec3 wood = mix(vec3(0.50, 0.31, 0.165), vec3(0.355, 0.195, 0.095), 0.62 * ring * (0.55 + 0.6 * wav) + 0.30 * fine) * (0.92 + 0.16 * hsh(vec2(plank, 9.0)));
      wood *= 1.0 - 0.55 * exp(-pow((v - 2.0) / 2.6, 2.0));
      float cover = box(vP - vec2(0.0, 6.0), vec2(${(PW + 34).toFixed(1)}, ${(PH / 2 + 30).toFixed(1)}), 40.0), px = fwidth(cover) + 0.6;
      float sd = box(vP - vec2(30.0, 48.0), vec2(${(PW + 30).toFixed(1)}, ${(PH / 2 + 26).toFixed(1)}), 60.0);
      wood *= 1.0 - 0.60 * (1.0 - smoothstep(-34.0, 70.0, sd));
      float cloth = 0.90 + 0.12 * sin(vP.x * 1.9) * sin(vP.y * 1.9) + 0.10 * (vn(vP / 3.0) - 0.5);
      vec3 board = vec3(0.045, 0.150, 0.185) * cloth * (1.0 + 0.9 * smoothstep(-14.0, -2.0, cover));
      vec3 c = mix(board, wood, smoothstep(-px, px, cover));
      float ax = abs(vP.x) - ${PW.toFixed(1)}, ay = abs(vP.y - 1.0) - ${(PH / 2).toFixed(1)};          // the block of leaves, a little proud of the page
      float block = box(vP - vec2(0.0, 5.0), vec2(${(PW + 13).toFixed(1)}, ${(PH / 2 + 8).toFixed(1)}), 40.0), bx = fwidth(block) + 0.5, d = max(ax, ay);
      vec3 leaves = vec3(0.83, 0.79, 0.71) * (0.78 + 0.22 * step(0.45, fract(block / 3.2))) * (0.82 + 0.18 * smoothstep(0.0, -10.0, block));
      c = mix(leaves, c, smoothstep(-bx, bx, block));
      gl_FragColor = vec4(c * daylight(vP) * leafShade(vP), 1.0);
    }` }));
  table.renderOrder = -30; table.frustumCulled = false; scene.add(table);

  const PAGE = `
    varying vec2 vL; varying vec2 vP; varying float vLit;
    uniform sampler2D tK, tB, tT, tK2, tB2, tT2, tWash, tTooth; uniform float uT, uGlow, uSpine, uSeed, uFlat; ` + COMMON + `
    const vec3 PAPER = vec3(${P.PAPER.map((v) => v.toFixed(4)).join(",")});
    float tooth(vec2 p){ return texture2D(tTooth, (p + uSeed * 137.0) / 1024.0).r; }
    void coat(sampler2D K_, sampler2D B_, sampler2D T_, vec2 uv, float h, inout vec3 ab, inout float wetB, inout float line, out vec4 b, out float on){
      vec4 K = texture2D(K_, uv); b = texture2D(B_, uv); float age = uT - texture2D(T_, uv).r;
      on = smoothstep(0.0, 0.15, age + 0.10 * (h - 0.5)); float wet = max(on * exp(-max(age - 0.8, 0.0) / 3.2), 0.75 * uGlow * on);
      float dens = mix(0.94 + 1.25 * b.r, 1.12 + 0.45 * b.r, wet) * (1.0 + 0.46 * (0.5 - h) * (1.0 - 0.6 * wet)) * (1.0 + 0.14 * uGlow);
      ab += K.rgb * ${P.KMAX.toFixed(2)} * on * dens; wetB = max(wetB, wet * step(0.004, b.a)); line = max(line, K.a);
    }
    void main(){
      vec2 uv = vL / vec2(${PW.toFixed(1)}, ${PH.toFixed(1)}), px = 1.0 / vec2(${PW.toFixed(1)}, ${PH.toFixed(1)});
      float far = uSpine > 0.5 ? ${PW.toFixed(1)} - vL.x : vL.x;                           // how far from the spine
      vec2 q = vec2(far - ${(PW - 34).toFixed(1)}, abs(vL.y - ${(PH / 2).toFixed(1)}) - ${(PH / 2 - 34).toFixed(1)});
      float sd = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - 34.0, a = 1.0 - smoothstep(-0.8, 0.8, sd);
      if (a < 0.004) discard;
      float h = tooth(vL), hu = tooth(vL + vec2(-1.6, -1.3));
      vec3 paper = PAPER * 1.02 * (1.0 + 0.105 * (h - hu));
      vec3 wash = texture2D(tWash, uv).rgb * 1.2 * (1.0 + 0.42 * (0.5 - h)), ab = vec3(0.0); float wet = 0.0, ln = 0.0, on1, on2; vec4 b1, b2;
      coat(tK, tB, tT, uv, h, ab, wet, ln, b1, on1); coat(tK2, tB2, tT2, uv, h, ab, wet, ln, b2, on2);
      vec3 c = paper * exp(-ab - wash * (1.0 - 0.94 * b1.a * on1));
      ln *= smoothstep(0.10, 0.62, ln * 0.75 + (h - 0.42) * 0.9 + 0.12);
      c *= mix(vec3(1.0), vec3(0.20, 0.175, 0.17), 0.86 * ln);
      if (wet > 0.01) {
        vec2 e = 2.0 * px; vec2 g = vec2(texture2D(tB, uv + vec2(e.x, 0.0)).g - texture2D(tB, uv - vec2(e.x, 0.0)).g, texture2D(tB, uv + vec2(0.0, e.y)).g - texture2D(tB, uv - vec2(0.0, e.y)).g) * 0.25;
        vec2 wav = vec2(vn(vL / 23.0 + 3.0) - 0.5, vn(vL / 23.0 + 40.0) - 0.5) * 0.30 + vec2(vn(vL / 70.0 + 9.0) - 0.5, vn(vL / 70.0 + 71.0) - 0.5) * 0.34;
        vec3 nrm = normalize(vec3(-g * 9.0 - wav * b1.g + (hu - h) * 0.05, 1.0)), hv = normalize(normalize(vec3(-0.38, -0.30, 0.88)) + vec3(0.0, 0.0, 1.0)); float d = max(dot(nrm, hv), 0.0);
        c += wet * b1.a * (0.05 * pow(d, 110.0) + 0.15 * pow(d, 34.0)) * vec3(1.0, 0.97, 0.92);
      }
      // the page dips into the spine and is lit from the upper left
      float dip = exp(-far / 34.0), swell = exp(-pow((far - 120.0) / 90.0, 2.0));
      c *= 1.0 - (uSpine > 0.5 ? 0.52 : 0.40) * dip - 0.12 * exp(-far / 150.0) + (uSpine > 0.5 ? -0.02 : 0.025) * swell;
      c *= vLit * daylight(vP) * (uFlat > 0.5 ? leafShade(vP) : 1.0);
      gl_FragColor = vec4(c, a);
    }`;
  const PV = "attribute vec2 aL; attribute float aLit; varying vec2 vL; varying vec2 vP; varying float vLit; void main(){ vL = aL; vLit = aLit; vP = vec2(position.x, -position.y); gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0); }";
  const sheetMat = (flat, side) => new T.ShaderMaterial({ vertexShader: PV, fragmentShader: PAGE, side, blending: T.CustomBlending, blendSrc: T.SrcAlphaFactor, blendDst: T.OneMinusSrcAlphaFactor, depthTest: !flat, depthWrite: !flat, uniforms: {
    tK: { value: blank4 }, tB: { value: blank4 }, tT: { value: blank1 }, tK2: { value: blank4 }, tB2: { value: blank4 }, tT2: { value: blank1 }, tWash: { value: blank4 }, tTooth: { value: toothTex },
    uT: { value: 0 }, uGlow: { value: 0 }, uSpine: { value: 0 }, uSeed: { value: 0 }, uFlat: { value: flat ? 1 : 0 }, uTime: timeU, uLeaf: leafU, uLeafY: leafY } });
  const upload = (b) => { const f = (q) => (q ? [tex(q.K, q.w, q.h, ...RGBA, true), tex(q.B, q.w, q.h, ...RGBA, true), tex(q.T, q.w, q.h, T.RedFormat, T.FloatType, false)] : [blank4, blank4, blank1]);
    return { a: f(b.base), b: f(b.glaze), wash: tex(b.wash.d, b.wash.w, b.wash.h, ...RGBA, true) }; };
  const skins = new Map();
  function skin(n, kind) {                                                 // a page's textures, painted when it is first seen
    if (n < -1 || n >= pages.length) return null;
    const key = `${n}${kind}`; if (!skins.has(key)) skins.set(key, upload(n < 0 ? buildTitle(kind) : kind === "p" ? buildPicture(pages[n]) : buildWord(pages[n])));
    return skins.get(key);
  }
  function dress(mat, n, kind, tt) {
    const s = skin(n, kind), u = mat.uniforms, p = pages[n];
    [u.tK.value, u.tB.value, u.tT.value] = s ? s.a : [blank4, blank4, blank1]; [u.tK2.value, u.tB2.value, u.tT2.value] = s ? s.b : [blank4, blank4, blank1]; u.tWash.value = s ? s.wash : blank4;
    u.uSeed.value = n * 2 + (kind === "p" ? 0 : 1); u.uT.value = tt; u.uSpine.value = (kind === "p") === (S > 0) ? 1 : 0;
    const k = p && kind === "p" ? tt - (tt < p.again - 0.1 ? p.said : p.again) + 0.05 : -1; u.uGlow.value = k < 0 ? 0 : smooth(0, 0.16, k) * (1 - smooth(0.9, 1.5, k));
  }
  const NS = 72;
  function strip() { const g = new T.BufferGeometry(), n = (NS + 1) * 2, idx = []; g.setAttribute("position", new T.BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute("aL", new T.BufferAttribute(new Float32Array(n * 2), 2)); g.setAttribute("aLit", new T.BufferAttribute(new Float32Array(n), 1));
    for (let i = 0; i < NS; i++) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 2, a + 1, a + 3); } g.setIndex(idx); return g; }
  /** Lay a page's strip along the curve ``pts`` [x, z, lit]; ``onRight`` = its spine is at its left edge. */
  function lay(g, pts, onRight) {
    const p = g.attributes.position.array, l = g.attributes.aL.array, b = g.attributes.aLit.array;
    pts.forEach(([x, z, lit], i) => { const s = (i / NS) * PW, lx = onRight ? s : PW - s; for (let j = 0; j < 2; j++) { const k = i * 2 + j; p[k * 3] = x; p[k * 3 + 1] = j ? -PH / 2 : PH / 2; p[k * 3 + 2] = z; l[k * 2] = lx; l[k * 2 + 1] = j ? PH : 0; b[k] = lit; } });
    Object.values(g.attributes).forEach((a) => { a.needsUpdate = true; });
  }
  const sheets = {};
  for (const side of ["p", "w"]) {                                         // the two pages lying open
    const right = (side === "p") === (S < 0), g = strip(), m = new T.Mesh(g, sheetMat(true, T.DoubleSide));
    lay(g, Array.from({ length: NS + 1 }, (_, i) => [(right ? 1 : -1) * (i / NS) * PW, 0, 1]), right);
    m.renderOrder = -20; m.frustumCulled = false; scene.add(m); sheets[side] = m;
  }
  const front = new T.Mesh(strip(), sheetMat(false, S > 0 ? T.FrontSide : T.BackSide)), back = new T.Mesh(strip(), sheetMat(false, S > 0 ? T.BackSide : T.FrontSide));
  for (const m of [front, back]) { m.renderOrder = -10; m.frustumCulled = false; scene.add(m); }
  /** The leaf ``k`` of the way over: it is lifted by its edge, which leads at first and drags behind in the air at the end. */
  function leafCurve(k) {
    const th = Math.PI * k, c = 1.25 * Math.sin(2 * Math.PI * k), out = [], ds = PW / NS, LX = -0.38, LZ = 0.88; let x = 0, z = 1.5;
    for (let i = 0; i <= NS; i++) {
      const u = i / NS, f = clamp(th + c * (u * u - 0.22) + 0.25 * Math.sin(Math.PI * k) * (u - 0.5), 0.0, Math.PI);
      out.push([S * x, z, f]); x += Math.cos(f) * ds; z += Math.sin(f) * ds;
    }
    const lit = (f, up) => { const nx = -Math.sin(f) * S * up, nz = Math.cos(f) * up; return 0.60 + 0.40 * clamp((nx * LX + nz * LZ) / LZ, 0, 1.25); };
    return { front: out.map(([a, b, f]) => [a, b, lit(f, 1)]), back: out.map(([a, b, f]) => [a, b, lit(f, -1)]), out };
  }
  B.init(scene, renderer);

  // the frame is the mean of moments across the shutter, in linear light, then developed
  const rt = (samples) => new T.WebGLRenderTarget(W, H, { type: T.HalfFloatType, samples, depthBuffer: samples > 0, minFilter: T.LinearFilter, magFilter: T.LinearFilter, generateMipmaps: false });
  const shot = rt(4), sum = rt(0), quadCam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), QV = "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }";
  const addMat = new T.ShaderMaterial({ vertexShader: QV, fragmentShader: "varying vec2 vUv; uniform sampler2D t; uniform float k; void main(){ gl_FragColor = vec4(min(texture2D(t, vUv).rgb, vec3(8.0)) * k, 1.0); }",
    uniforms: { t: { value: shot.texture }, k: { value: 1 } }, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor, blendEquation: T.AddEquation, depthTest: false, depthWrite: false });
  const outMat = new T.ShaderMaterial({ vertexShader: QV, depthTest: false, depthWrite: false, uniforms: { t: { value: sum.texture }, fade: { value: 1 }, seed: { value: 0 } }, fragmentShader: `
    varying vec2 vUv; uniform sampler2D t; uniform float fade, seed;
    float h(vec2 p){ p = fract(p * vec2(123.34, 456.21) + seed); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    void main(){
      vec3 c = texture2D(t, vUv).rgb; vec2 q = (vUv - 0.5) * vec2(1.0, 0.86); c *= 1.0 - smoothstep(0.32, 0.78, length(q)) * 0.24;
      c = mix(c, 1.0 - 0.14 * exp(-(c - 0.86) / 0.14), step(0.86, c));
      c = mix(c * 12.92, 1.055 * pow(max(c, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)) * fade;
      gl_FragColor = vec4(c + (h(gl_FragCoord.xy) + h(gl_FragCoord.xy + 17.0) - 1.0) / 255.0, 1.0);
    }` });
  const quad = new T.Mesh(new T.PlaneGeometry(2, 2), addMat), quadScene = new T.Scene(); quad.frustumCulled = false; quadScene.add(quad);

  function once(tt) {
    const c = camera(tt); timeU.value = tt;
    cam.position.set(c.x, -c.y, HC / c.z); cam.up.set(0, 1, 0); cam.lookAt(c.x, -c.y, 0); cam.near = Math.max(60, HC / c.z - 2400); cam.far = HC / c.z + 400; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    const { n, k } = spread(tt), turning = k < 1, e = minJerk(k) * 0.75 + 0.25 * smooth(0, 1, k);
    dress(sheets.p.material, turning ? n - 1 : n, "p", tt); dress(sheets.w.material, n, "w", tt);
    front.visible = back.visible = turning; leafU.value.w = 0;
    if (turning) {
      const q = leafCurve(e); lay(front.geometry, q.front, S > 0); lay(back.geometry, q.back, S > 0 ? true : false);
      const lb = back.geometry.attributes.aL.array; for (let i = 0; i <= NS; i++) { const s = (i / NS) * PW; lb[i * 4] = lb[i * 4 + 2] = S > 0 ? PW - s : s; }   // its other side reads the other way
      dress(front.material, n - 1, "w", tt); dress(back.material, n, "p", tt);
      let a = 1e9, b = -1e9, z = 0; q.out.forEach(([x, h]) => { const xs = x + 0.43 * h; a = Math.min(a, xs); b = Math.max(b, xs); z = Math.max(z, h); });
      leafU.value.set(a, b, 14 + 0.16 * z, 0.42 * smooth(0, 60, z)); leafY.value = 0.2 * z;
    }
    B.pose(brushAt(tt));
    renderer.setRenderTarget(shot); renderer.render(scene, cam);
  }
  function motion(tt, s) {
    const a = camera(tt - s / 2), b = camera(tt + s / 2); let m = Math.hypot((b.x - a.x) * b.z, (b.y - a.y) * b.z) + Math.abs(b.z / a.z - 1) * 900;
    const p = brushAt(tt - s / 2), q = brushAt(tt + s / 2); if (p && q) m = Math.max(m, Math.hypot((q.tip.x - p.tip.x) - (b.x - a.x), (q.tip.y - p.tip.y) - (b.y - a.y)));
    if (spread(tt).k < 1) m = Math.max(m, 24);
    return m;
  }
  window.seek = (tt) => {
    const SH = 1 / 60, n = clamp(Math.ceil(motion(tt, SH) / 2.5), 1, 24);
    renderer.setRenderTarget(sum); renderer.setClearColor(0, 1); renderer.clear();
    for (let i = 0; i < n; i++) {
      once(clamp(tt + ((i + 0.5) / n - 0.5) * SH * (n > 1 ? 1 : 0), 0, END));
      quad.material = addMat; addMat.uniforms.k.value = 1 / n; renderer.autoClear = false; renderer.setRenderTarget(sum); renderer.render(quadScene, quadCam); renderer.autoClear = true;
    }
    quad.material = outMat; outMat.uniforms.fade.value = smooth(0, 0.5, tt) * (1 - smooth(END - 0.6, END, tt)); outMat.uniforms.seed.value = (tt * 7.31) % 1; renderer.setRenderTarget(null); renderer.render(quadScene, quadCam);
    return n;
  };
  window.__probe = { camera, brushAt, pages, END, TURN };
})();
