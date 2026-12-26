/* Elif-Ba video engine — "the tulip garden".
 *
 * Draws one frame of a lesson for any time t, on one canvas. Nothing runs on a
 * clock: every position, colour and opacity is computed from t and the
 * timeline, so render.py can step through frames one by one and get the same
 * video every time.
 *
 *   window.__TIMELINE   the storyboard (set before this script runs)
 *   window.seek(t)      draw the frame at t seconds
 *
 * The look: a soft 3D "clay" diorama at golden hour — an Ottoman tulip garden
 * with domes and minarets on the horizon, in layered parallax. The camera
 * glides right to left (the way Arabic is read) from tulip to tulip; each tulip
 * blooms and its letter rises out of it, bounces each time Diyanet says its
 * name, then flies up into a bunting that fills across the top as the lesson
 * goes on. At the end night falls, a crescent rises, lanterns float up.
 *
 * Rules carried over from the toddler reviews: no faces or creatures; nothing
 * small near a letter that could be read as part of it (no sparkles or
 * particles around letters: emphasis is light — a halo and a bounce).
 */
(() => {
  "use strict";

  const TL = window.__TIMELINE;
  const W = 1920, H = 1080;
  const cv = document.getElementById("world");
  const ctx = cv.getContext("2d");
  const overlay = document.getElementById("overlay");

  // ---------------------------------------------------------------- maths
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, k) => a + (b - a) * k;
  const prog = (t, a, b) => clamp((t - a) / Math.max(1e-6, b - a));
  const easeOutCubic = (k) => 1 - Math.pow(1 - k, 3);
  const easeInOut = (k) => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2);
  const easeOutBack = (k) => {
    const c1 = 1.70158, c3 = c1 + 1;
    return 1 + c3 * Math.pow(k - 1, 3) + c1 * Math.pow(k - 1, 2);
  };
  const hash = (n) => {
    const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
    return x - Math.floor(x);
  };

  // ---------------------------------------------------------------- colour
  const rgb = (hex) => { const v = parseInt(hex.slice(1), 16); return [(v >> 16) & 255, (v >> 8) & 255, v & 255]; };
  const mix = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k);
  const css = (c, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;
  /** Lighten (amt > 0, toward white) or darken (amt < 0, toward black). */
  const shade = (hex, amt) => (amt >= 0 ? mix(rgb(hex), [255, 255, 255], amt) : mix(rgb(hex), [0, 0, 0], -amt));

  // ---------------------------------------------------------------- beats
  const beatsByTarget = {};
  for (const b of TL.beats) (beatsByTarget[b.target] ||= []).push(b);
  const beatsIn = (target, a, b) => (beatsByTarget[target] || []).filter((x) => x.t >= a && x.t < b);
  function beatAt(target, t, tail = 0.35) {
    for (const b of beatsByTarget[target] || []) if (t >= b.t && t < b.t + b.dur + tail) return b;
    return null;
  }
  /** Loudness-like envelope of the sound on ``target``. */
  function env(target, t) {
    const b = beatAt(target, t);
    if (!b) return 0;
    const k = t - b.t;
    const body = k < b.dur ? 1 - 0.45 * (k / b.dur) : 0.55 * (1 - (k - b.dur) / 0.35);
    return clamp(clamp(k / 0.07) * body);
  }
  /** A springy squash-and-stretch after each beat on ``target`` in [a, b). */
  function bounce(target, t, a, b) {
    let v = 0;
    for (const x of beatsIn(target, a, b)) {
      const k = t - x.t;
      if (k >= 0 && k < 1.4) v += Math.exp(-4.5 * k) * Math.sin(13 * k);
    }
    return v;
  }

  // ---------------------------------------------------------------- the lesson's stations
  const HARAKAT = /[ً-ْٰ۪ٖ]/g;
  const scenes = TL.scenes;
  const stations = scenes.filter((s) => ["letter", "triple", "words", "build"].includes(s.type));
  stations.forEach((s, i) => {
    s.idx = i;
    s.base = s.letter || (s.word || s.text || s.forms[0].text).replace(HARAKAT, "");
  });
  const N = stations.length;
  const STEP = 1700;
  const stationX = (i) => -i * STEP;          // the camera travels left: right to left, as Arabic reads
  const TITLE_X = STEP;
  const firstStart = stations.length ? stations[0].start : 0;
  const lastEnd = stations.length ? stations[N - 1].end : TL.duration;
  const sceneAt = (t) => scenes.find((s) => t >= s.start && t < s.end) || scenes[scenes.length - 1];

  const TULIPS = ["#E8505B", "#F28AA0", "#F6B93B", "#9D7BD8", "#F3722C", "#E56399", "#5FA8D3"];
  const CLAY_INK = "#3E4A7A";                  // letters that carry coloured harakat

  // ---------------------------------------------------------------- camera and time of day
  function camera(t) {
    const sc = sceneAt(t);
    let x = TITLE_X, y = 0;
    if (sc.type === "thumb") return { x: TITLE_X, y: 0 };
    if (sc.type === "besmele") y = -430;
    else if (sc.type === "title") y = lerp(-430, 0, easeInOut(prog(t, sc.start, sc.start + 1.8)));
    else if (sc.type === "outro") { x = stationX(N - 1); y = lerp(0, -430, easeInOut(prog(t, sc.start + 0.4, sc.start + 2.6))); }
    else {
      const prev = sc.idx === 0 ? TITLE_X : stationX(sc.idx - 1);
      x = lerp(prev, stationX(sc.idx), easeInOut(prog(t, sc.start, sc.start + 1.15)));
    }
    return { x, y };
  }

  /** 0 = soft morning, 0.75 = golden hour (the lesson runs between), 1 = night (the ending). */
  function dayK(t) {
    const sc = sceneAt(t);
    if (sc.type === "besmele" || sc.type === "title") return 0;
    if (sc.type === "outro") return lerp(0.75, 1, easeInOut(prog(t, sc.start, sc.start + 2.4)));
    return 0.75 * prog(t, firstStart, lastEnd);
  }

  const SKY = {
    morning: { top: "#8EC5F5", mid: "#CFE8FA", hor: "#FFE7CC" },
    golden: { top: "#7FA6E6", mid: "#FFD2A4", hor: "#FFAD84" },
    night: { top: "#121944", mid: "#33296A", hor: "#A6607A" },
  };
  function skyAt(k) {
    const [a, b, f] = k <= 0.75 ? [SKY.morning, SKY.golden, k / 0.75] : [SKY.golden, SKY.night, (k - 0.75) / 0.25];
    return { top: mix(rgb(a.top), rgb(b.top), f), mid: mix(rgb(a.mid), rgb(b.mid), f), hor: mix(rgb(a.hor), rgb(b.hor), f) };
  }
  const nightOf = (k) => clamp((k - 0.75) / 0.25);

  // ---------------------------------------------------------------- sky
  function drawSky(t, cam, k) {
    const s = skyAt(k);
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, css(s.top));
    g.addColorStop(0.5, css(s.mid));
    g.addColorStop(0.82, css(s.hor));
    g.addColorStop(1, css(s.hor));
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);

    const night = nightOf(k);
    // the sun, sinking slowly through the lesson
    // high in the top-right corner, clear of every place a letter can stand
    const sx = W - 170, sy = 175 + 120 * Math.min(1, k / 0.8) - cam.y * 0.05;
    if (night < 1) {
      ctx.save();
      ctx.globalAlpha = 1 - night;
      // light rays, turning very slowly
      ctx.translate(sx, sy);
      ctx.rotate(t * 0.02);
      for (let i = 0; i < 14; i++) {
        ctx.rotate((Math.PI * 2) / 14);
        const rg = ctx.createLinearGradient(0, 0, 900, 0);
        rg.addColorStop(0, "rgba(255,244,214,0.16)");
        rg.addColorStop(1, "rgba(255,244,214,0)");
        ctx.fillStyle = rg;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(900, -55);
        ctx.lineTo(900, 55);
        ctx.closePath();
        ctx.fill();
      }
      ctx.restore();
      ctx.save();
      ctx.globalAlpha = 1 - night;
      const glow = ctx.createRadialGradient(sx, sy, 40, sx, sy, 380);
      glow.addColorStop(0, "rgba(255,246,222,0.95)");
      glow.addColorStop(0.3, "rgba(255,226,170,0.45)");
      glow.addColorStop(1, "rgba(255,210,150,0)");
      ctx.fillStyle = glow;
      ctx.fillRect(sx - 380, sy - 380, 760, 760);
      ctx.fillStyle = "rgba(255,250,232,1)";
      ctx.beginPath();
      ctx.arc(sx, sy, 92, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
    if (night > 0) drawMoon(t, night, cam);
  }

  const moonCanvas = (() => {
    const c = document.createElement("canvas");
    c.width = c.height = 360;
    const m = c.getContext("2d");
    const g = m.createRadialGradient(180, 180, 60, 180, 180, 180);
    g.addColorStop(0, "rgba(255,240,190,0.55)");
    g.addColorStop(1, "rgba(255,240,190,0)");
    m.fillStyle = g;
    m.fillRect(0, 0, 360, 360);
    const d = document.createElement("canvas");
    d.width = d.height = 360;
    const dm = d.getContext("2d");
    dm.fillStyle = "#FFF1C2";
    dm.beginPath();
    dm.arc(180, 180, 88, 0, Math.PI * 2);
    dm.fill();
    dm.globalCompositeOperation = "destination-out";
    dm.beginPath();
    dm.arc(214, 160, 80, 0, Math.PI * 2);
    dm.fill();
    m.drawImage(d, 0, 0);
    return c;
  })();
  function drawMoon(t, night, cam) {
    ctx.save();
    ctx.globalAlpha = night;
    const y = 250 + 120 * (1 - night) - (cam.y + 430) * 0.05;
    ctx.translate(W * 0.76, y);
    ctx.rotate(-0.35);
    ctx.drawImage(moonCanvas, -180, -180);
    ctx.restore();
  }

  // ---------------------------------------------------------------- clouds (pre-drawn, soft clay)
  const cloudSprites = [0, 1, 2, 3].map((v) => {
    const c = document.createElement("canvas");
    c.width = 520;
    c.height = 240;
    const m = c.getContext("2d");
    const puffs = 6 + v;
    for (let i = 0; i < puffs; i++) {
      const px = 90 + (340 * i) / (puffs - 1) + (hash(v * 31 + i) - 0.5) * 30;
      const r = 50 + 55 * Math.sin((Math.PI * i) / (puffs - 1)) + hash(v * 7 + i) * 18;
      const py = 150 - r * 0.35;
      const g = m.createLinearGradient(0, py - r, 0, py + r);
      g.addColorStop(0, "#FFFFFF");
      g.addColorStop(0.65, "#FFF4EC");
      g.addColorStop(1, "#F2D5C9");
      m.fillStyle = g;
      m.beginPath();
      m.arc(px, py, r, 0, Math.PI * 2);
      m.fill();
    }
    return c;
  });
  // Clouds keep to two bands — high up behind the bunting, and low along the
  // horizon — so the sky behind the letters stays clear: no edges near a letter.
  function drawClouds(t, cam, k) {
    const span = W + 900, night = nightOf(k);
    for (let i = 0; i < 8; i++) {
      const base = i * 520 + hash(i) * 300;
      let x = (base - cam.x * 0.08 + t * 9) % span;
      if (x < 0) x += span;
      x -= 450;
      const high = i % 2 === 0;
      const s = high ? 0.45 + hash(i + 3) * 0.3 : 0.55 + hash(i + 3) * 0.35;
      const y = (high ? -40 + hash(i + 9) * 50 : 520 + hash(i + 9) * 70) - cam.y * 0.18;
      ctx.save();
      ctx.globalAlpha = (0.9 - 0.25 * hash(i + 5)) * (1 - 0.55 * night);
      ctx.drawImage(cloudSprites[i % 4], x, y, 520 * s, 240 * s);
      ctx.restore();
    }
  }

  // ---------------------------------------------------------------- the horizon: domes and minarets
  function mosque(x, base, s, fill) {
    ctx.fillStyle = fill;
    ctx.beginPath();
    // body
    ctx.rect(x - 150 * s, base - 70 * s, 300 * s, 70 * s);
    // semi-domes
    ctx.ellipse(x - 105 * s, base - 70 * s, 55 * s, 48 * s, 0, Math.PI, 0);
    ctx.ellipse(x + 105 * s, base - 70 * s, 55 * s, 48 * s, 0, Math.PI, 0);
    // drum and great dome
    ctx.rect(x - 92 * s, base - 110 * s, 184 * s, 42 * s);
    ctx.ellipse(x, base - 110 * s, 96 * s, 92 * s, 0, Math.PI, 0);
    ctx.fill();
    // finial
    ctx.fillRect(x - 3 * s, base - 232 * s, 6 * s, 32 * s);
    // minarets
    for (const mx of [-215, 215]) {
      const cx = x + mx * s;
      ctx.fillRect(cx - 11 * s, base - 300 * s, 22 * s, 300 * s);
      ctx.fillRect(cx - 17 * s, base - 215 * s, 34 * s, 8 * s);
      ctx.fillRect(cx - 15 * s, base - 270 * s, 30 * s, 7 * s);
      ctx.beginPath();
      ctx.moveTo(cx - 12 * s, base - 300 * s);
      ctx.lineTo(cx, base - 372 * s);
      ctx.lineTo(cx + 12 * s, base - 300 * s);
      ctx.fill();
    }
  }
  function drawHorizon(t, cam, k) {
    const par = 0.22, s = skyAt(k);
    const haze = css(mix(mix(rgb("#B6A6DA"), s.hor, 0.35), [40, 30, 80], nightOf(k) * 0.55));
    const baseY = 760 - cam.y * par * 0.9;
    // far ridge
    ctx.fillStyle = haze;
    ctx.beginPath();
    ctx.moveTo(0, H);
    for (let x = 0; x <= W; x += 40) {
      const wx = cam.x + (x - W / 2) / par;
      ctx.lineTo(x, baseY + 10 * Math.sin(wx * 0.0011) + 6 * Math.sin(wx * 0.0031));
    }
    ctx.lineTo(W, H);
    ctx.fill();
    const from = Math.floor((cam.x - W / 2 / par) / 2600) - 1, to = Math.ceil((cam.x + W / 2 / par) / 2600) + 1;
    for (let m = from; m <= to; m++) {
      const wx = m * 2600 + hash(m) * 900;
      const x = (wx - cam.x) * par + W / 2;
      if (x < -500 || x > W + 500) continue;
      mosque(x, baseY + 6, 0.36 + hash(m + 40) * 0.14, haze);   // minaret tops stay below y ~ 620
    }
  }

  // ---------------------------------------------------------------- hills, cypresses, meadow
  function cypress(x, base, h, dark, light) {
    ctx.fillStyle = dark;
    ctx.beginPath();
    ctx.moveTo(x, base - h);
    ctx.bezierCurveTo(x + h * 0.2, base - h * 0.7, x + h * 0.17, base - h * 0.1, x, base);
    ctx.bezierCurveTo(x - h * 0.17, base - h * 0.1, x - h * 0.2, base - h * 0.7, x, base - h);
    ctx.fill();
    ctx.fillStyle = light;
    ctx.beginPath();
    ctx.moveTo(x, base - h);
    ctx.bezierCurveTo(x - h * 0.2, base - h * 0.7, x - h * 0.17, base - h * 0.1, x, base);
    ctx.bezierCurveTo(x - h * 0.06, base - h * 0.3, x - h * 0.08, base - h * 0.7, x, base - h);
    ctx.fill();
  }

  function hillLayer(cam, par, baseY, amp1, f1, amp2, f2, top, bottom) {
    const yAt = (wx) => baseY - cam.y * par + amp1 * Math.sin(wx * f1 + 1) + amp2 * Math.sin(wx * f2 + 2);
    ctx.beginPath();
    ctx.moveTo(0, H);
    for (let x = 0; x <= W + 20; x += 20) ctx.lineTo(x, yAt(cam.x + (x - W / 2) / par));
    ctx.lineTo(W, H);
    const g = ctx.createLinearGradient(0, baseY - 60 - cam.y * par, 0, H);
    g.addColorStop(0, top);
    g.addColorStop(1, bottom);
    ctx.fillStyle = g;
    ctx.fill();
    return yAt;
  }

  function drawHills(t, cam, k, trees = true) {
    const night = nightOf(k), dim = (hex, a) => css(mix(shade(hex, a || 0), [30, 30, 70], night * 0.6));
    // middle hills with cypress rows
    const par = 0.45;
    const midY = hillLayer(cam, par, 800, 38, 0.0021, 22, 0.0049, dim("#A9D795"), dim("#8CC27F"));
    const from = Math.floor((cam.x - W / par) / 430), to = Math.ceil((cam.x + W / par) / 430);
    for (let c = from; c <= to; c++) {
      if (!trees || hash(c + 77) < 0.35) continue;
      const wx = c * 430 + hash(c) * 200;
      const x = (wx - cam.x) * par + W / 2;
      if (x < -100 || x > W + 100) continue;
      const h = 95 + hash(c + 3) * 70;
      cypress(x, midY(wx) + 12, h, dim("#3F7D52"), dim("#5E9E6B"));
    }
    // the near meadow, with small tulips far below the letters
    const par2 = 0.75;
    const nearY = hillLayer(cam, par2, 905, 24, 0.0031, 13, 0.0077, dim("#A4DA8C"), dim("#7DBF69"));
    const f2 = Math.floor((cam.x - W / par2) / 70), t2 = Math.ceil((cam.x + W / par2) / 70);
    for (let c = f2; c <= t2; c++) {
      if (hash(c + 5) < 0.55) continue;
      const wx = c * 70 + hash(c + 1) * 50;
      const x = (wx - cam.x) * par2 + W / 2;
      if (x < -20 || x > W + 20) continue;
      const y = nearY(wx) + 28 + hash(c + 2) * 70;
      const col = TULIPS[Math.floor(hash(c + 8) * TULIPS.length)];
      ctx.strokeStyle = dim("#5C9E52");
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(x, y + 22);
      ctx.lineTo(x, y);
      ctx.stroke();
      ctx.fillStyle = css(mix(rgb(col), [40, 30, 70], night * 0.5));
      ctx.beginPath();
      ctx.ellipse(x, y - 4, 7, 10, 0, 0, Math.PI * 2);
      ctx.fill();
    }
    // the ground the big tulips stand in
    hillLayer(cam, 1.0, 985, 10, 0.004, 6, 0.011, dim("#83C46E"), dim("#5FA552"));
  }

  function drawGrass(t, cam, k) {
    const night = nightOf(k), par = 1.3;
    ctx.fillStyle = css(mix(rgb("#4E8F45"), [20, 25, 50], night * 0.6));
    const from = Math.floor((cam.x - W / par) / 26), to = Math.ceil((cam.x + W / par) / 26);
    for (let c = from; c <= to; c++) {
      const wx = c * 26;
      const x = (wx - cam.x) * par + W / 2;
      if (x < -40 || x > W + 40) continue;
      const h = 40 + hash(c) * 60, lean = Math.sin(t * 1.2 + c * 0.7) * 6 + (hash(c + 1) - 0.5) * 16;
      const base = H + 8 - cam.y * par;
      ctx.beginPath();
      ctx.moveTo(x - 7, base);
      ctx.quadraticCurveTo(x + lean * 0.4, base - h * 0.6, x + lean, base - h);
      ctx.quadraticCurveTo(x + lean * 0.3 + 2, base - h * 0.5, x + 7, base);
      ctx.fill();
    }
  }

  // ---------------------------------------------------------------- tulips
  function petal(w, h) {
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.bezierCurveTo(-w * 0.62, -h * 0.08, -w * 0.56, -h * 0.82, 0, -h);
    ctx.bezierCurveTo(w * 0.56, -h * 0.82, w * 0.62, -h * 0.08, 0, 0);
  }

  /** A big tulip. Returns where its cup opens, for the letter to rise from. */
  function tulip(x, ground, height, cupW, color, open, sway, night) {
    const dim = (c, a = 1) => css(mix(c, [30, 30, 70], night * 0.55), a);
    const top = { x: x + sway, y: ground - height };
    // stem and leaves
    ctx.strokeStyle = dim(rgb("#4F9A4A"));
    ctx.lineWidth = 14;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(x, ground);
    ctx.quadraticCurveTo(x - sway * 0.3, ground - height * 0.5, top.x, top.y);
    ctx.stroke();
    for (const side of [-1, 1]) {
      const lg = ctx.createLinearGradient(x, ground, x + side * 120, ground - 160);
      lg.addColorStop(0, dim(rgb("#4E9A47")));
      lg.addColorStop(1, dim(rgb("#7CC46E")));
      ctx.fillStyle = lg;
      ctx.beginPath();
      ctx.moveTo(x, ground);
      ctx.bezierCurveTo(x + side * 110, ground - 40, x + side * 120, ground - 140, x + side * (40 + sway * 0.2), ground - height * 0.62);
      ctx.bezierCurveTo(x + side * 40, ground - 100, x + side * 20, ground - 30, x, ground);
      ctx.fill();
    }
    // the cup: back petal, then two side petals that open
    const ph = cupW * 1.1, pw = cupW * 0.82, c = rgb(color);
    const angle = 0.08 + 0.42 * open;
    ctx.save();
    ctx.translate(top.x, top.y + 10);
    const grad = (a) => {
      const g = ctx.createLinearGradient(0, -ph, 0, 0);
      g.addColorStop(0, dim(mix(c, [255, 255, 255], 0.28 + a)));
      g.addColorStop(1, dim(mix(c, [0, 0, 0], 0.18)));
      return g;
    };
    ctx.fillStyle = grad(-0.1);
    petal(pw * 0.9, ph * 0.98);
    ctx.fill();
    for (const side of [-1, 1]) {
      ctx.save();
      ctx.rotate(side * angle);
      ctx.translate(side * pw * 0.12, 0);
      ctx.fillStyle = grad(0.05);
      petal(pw, ph);
      ctx.fill();
      ctx.fillStyle = "rgba(255,255,255,0.22)";
      ctx.beginPath();
      ctx.ellipse(-side * pw * 0.12, -ph * 0.62, pw * 0.1, ph * 0.22, side * 0.15, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
    ctx.restore();
    return { x: top.x, y: top.y - ph * 0.55 };
  }

  // ---------------------------------------------------------------- clay letters
  // Each letter is modelled once on its own canvas: an extruded body, a rim of
  // light along the top-left edges, a gradient face and a soft gloss. Harakat,
  // where taught, are their own colour: the whole text is drawn in the mark's
  // colour, then the same text over it in a copy of the font whose marks are
  // blank — what stays visible in that colour is the mark. (Stripping the marks
  // from the string instead shifts the letters: the font spaces letters apart
  // to keep marks from colliding, so سَاَلَ is narrower without them.)
  // A word whose harakat differ takes ``mark`` as {fetha, kesra, damme}: each
  // hareke is drawn from a font that holds only that mark, in its own colour.
  const spriteCache = {};
  const HAREKE_FONT = { fetha: '"Marks Fetha"', kesra: '"Marks Kesra"', damme: '"Marks Damme"' };
  function clay(text, { font = "700 400px Scheherazade", color = "#E4572E", mark = null, depth = 16 } = {}) {
    const key = `${text}|${font}|${color}|${JSON.stringify(mark)}|${depth}`;
    if (spriteCache[key]) return spriteCache[key];
    const probe = document.createElement("canvas").getContext("2d");
    probe.font = font;
    probe.direction = /[؀-ۿ]/.test(text) ? "rtl" : "ltr";
    probe.textAlign = "left";
    const m = probe.measureText(text);
    const inkW = Math.ceil(m.actualBoundingBoxLeft + m.actualBoundingBoxRight);
    const inkH = Math.ceil(m.actualBoundingBoxAscent + m.actualBoundingBoxDescent);
    const pad = 28;
    const c = document.createElement("canvas");
    c.width = inkW + pad * 2 + depth;
    c.height = inkH + pad * 2 + depth;
    const g = c.getContext("2d");
    g.font = font;
    g.direction = probe.direction;
    g.textAlign = "left";
    g.textBaseline = "alphabetic";
    const ox = pad + m.actualBoundingBoxLeft, oy = pad + m.actualBoundingBoxAscent;
    const markless = font.replace("Scheherazade", '"Markless Arabic"');
    // [font, colour] per mark pass: one colour over the full text, or one pass per hareke
    const marks = !mark ? [] : typeof mark === "string" ? [[font, mark]]
      : Object.entries(mark).map(([h, col]) => [font.replace("Scheherazade", HAREKE_FONT[h]), col]);
    const fills = (fn) => marks.map(([, col]) => fn(col));
    const paint = (dx, dy, baseFill, markFills) => {
      if (marks.length) {
        marks.forEach(([f], i) => {
          g.font = f;
          g.fillStyle = markFills[i];
          g.fillText(text, ox + dx, oy + dy);
        });
        g.fillStyle = baseFill;
        g.font = markless;
        g.fillText(text, ox + dx, oy + dy);
        g.font = font;
      } else {
        g.fillStyle = baseFill;
        g.fillText(text, ox + dx, oy + dy);
      }
    };
    for (let i = depth; i >= 1; i--) {
      const k = i / depth;
      paint(i * 0.45, i, css(mix(shade(color, -0.42), shade(color, -0.25), 1 - k)),
        fills((col) => css(mix(shade(col, -0.4), shade(col, -0.2), 1 - k))));
    }
    paint(-2.5, -2.5, css(shade(color, 0.6)), fills((col) => css(shade(col, 0.6))));       // rim light
    const face = (hex) => {
      const lg = g.createLinearGradient(0, pad, 0, pad + inkH);
      lg.addColorStop(0, css(shade(hex, 0.3)));
      lg.addColorStop(0.55, css(shade(hex, 0.05)));
      lg.addColorStop(1, css(shade(hex, -0.08)));
      return lg;
    };
    paint(0, 0, face(color), fills(face));
    // gloss, clipped to the face
    const gl = document.createElement("canvas");
    gl.width = c.width;
    gl.height = c.height;
    const gg = gl.getContext("2d");
    gg.font = font;
    gg.direction = probe.direction;
    gg.textAlign = "left";
    gg.fillStyle = "#fff";
    gg.fillText(text, ox, oy);
    gg.globalCompositeOperation = "source-in";
    const rg = gg.createRadialGradient(pad + inkW * 0.3, pad + inkH * 0.18, 0, pad + inkW * 0.3, pad + inkH * 0.18, Math.max(inkW, inkH) * 0.65);
    rg.addColorStop(0, "rgba(255,255,255,0.55)");
    rg.addColorStop(1, "rgba(255,255,255,0)");
    gg.fillStyle = rg;
    gg.fillRect(0, 0, gl.width, gl.height);
    g.drawImage(gl, 0, 0);
    return (spriteCache[key] = { c, ax: pad + inkW / 2, ay: pad + inkH / 2, inkW, inkH,
      text, font, markless: marks.length ? markless : null, dir: probe.direction, ox, oy, depth });
  }

  function drawSprite(sp, x, y, sx = 1, sy = sx, rot = 0, alpha = 1) {
    if (alpha <= 0.001 || sx <= 0.001) return;
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.translate(x, y);
    ctx.rotate(rot);
    ctx.scale(sx, sy);
    ctx.drawImage(sp.c, -sp.ax, -sp.ay);
    ctx.restore();
  }

  // ---------------------------------------------------------------- painting a letter
  // A letter writes itself: its glyph is thinned to a centre line, the line is
  // traced in the order a hand would write it (the body from its top-right end,
  // then dots, then the hareke), and a brush as wide as the stroke uncovers the
  // clay along that line. Nothing is drawn beside the letter while it paints (no
  // pen, no nib: a nib by a letter reads as a dot); the only sign of the brush
  // is the fresh paint shining at the tip and drying within half a second.
  const PLAN_SCALE = 0.35;                      // masks are traced at about a third of the sprite's size (finer
                                                // than a quarter: at 0.25 the two dots of ت merged into one)
  function maskOf(sp, fontFor) {
    const w = Math.ceil(sp.c.width * PLAN_SCALE), h = Math.ceil(sp.c.height * PLAN_SCALE);
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    const g = c.getContext("2d");
    g.scale(PLAN_SCALE, PLAN_SCALE);
    g.font = fontFor; g.direction = sp.dir; g.textAlign = "left"; g.textBaseline = "alphabetic";
    g.fillStyle = "#fff";
    if (sp.mask) g.drawImage(sp.mask, 0, 0); else g.fillText(sp.text, sp.ox, sp.oy);
    const d = g.getImageData(0, 0, w, h).data;
    const m = new Uint8Array(w * h);
    for (let i = 0; i < w * h; i++) m[i] = d[i * 4 + 3] > 110 ? 1 : 0;
    return { m, w, h };
  }
  function components(m, w, h) {
    const lab = new Int32Array(w * h).fill(-1), comps = [];
    for (let i = 0; i < w * h; i++) {
      if (!m[i] || lab[i] >= 0) continue;
      const px = [], stack = [i];
      lab[i] = comps.length;
      while (stack.length) {
        const j = stack.pop(); px.push(j);
        const x = j % w, y = (j / w) | 0;
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          const xx = x + dx, yy = y + dy;
          if (xx < 0 || yy < 0 || xx >= w || yy >= h) continue;
          const k = yy * w + xx;
          if (m[k] && lab[k] < 0) { lab[k] = comps.length; stack.push(k); }
        }
      }
      comps.push(px);
    }
    return comps;
  }
  function thin(px, w, h) {                        // Zhang-Suen, on one component
    const on = new Uint8Array(w * h);
    for (const j of px) on[j] = 1;
    const nb = (j) => { const x = j % w, y = (j / w) | 0;
      const g = (dx, dy) => { const xx = x + dx, yy = y + dy; return xx < 0 || yy < 0 || xx >= w || yy >= h ? 0 : on[yy * w + xx]; };
      return [g(0, -1), g(1, -1), g(1, 0), g(1, 1), g(0, 1), g(-1, 1), g(-1, 0), g(-1, -1)]; };
    let changed = true, alive = px.slice();
    while (changed) {
      changed = false;
      for (const step of [0, 1]) {
        const kill = [];
        for (const j of alive) {
          if (!on[j]) continue;
          const p = nb(j), B = p.reduce((a, v) => a + v, 0);
          if (B < 2 || B > 6) continue;
          let A = 0;
          for (let k = 0; k < 8; k++) if (!p[k] && p[(k + 1) % 8]) A++;
          if (A !== 1) continue;
          if (step === 0 ? (p[0] * p[2] * p[4] || p[2] * p[4] * p[6]) : (p[0] * p[2] * p[6] || p[0] * p[4] * p[6])) continue;
          kill.push(j);
        }
        for (const j of kill) on[j] = 0;
        if (kill.length) changed = true;
      }
      alive = alive.filter((j) => on[j]);
    }
    return alive;
  }
  function radii(m, w, h) {                        // distance to the edge (chamfer), for the brush width
    const INF = 1e9, d = new Float32Array(w * h);
    for (let i = 0; i < w * h; i++) d[i] = m[i] ? INF : 0;
    const pass = (xs, ys, offs) => { for (const y of ys) for (const x of xs) {
      const i = y * w + x; if (!d[i]) continue;
      for (const [dx, dy, c] of offs) { const xx = x + dx, yy = y + dy;
        if (xx < 0 || yy < 0 || xx >= w || yy >= h) { d[i] = Math.min(d[i], c); continue; }
        d[i] = Math.min(d[i], d[yy * w + xx] + c); } } };
    const r = (n) => [...Array(n).keys()];
    pass(r(w), r(h), [[-1, 0, 1], [0, -1, 1], [-1, -1, 1.41], [1, -1, 1.41]]);
    pass(r(w).reverse(), r(h).reverse(), [[1, 0, 1], [0, 1, 1], [1, 1, 1.41], [-1, 1, 1.41]]);
    return d;
  }
  /** One component's skeleton as an ordered pen path: [[x, y, r, lift], ...] in sprite pixels. */
  function trace(skel, dist, w, ltr = false) {
    const left = new Set(skel), out = [];
    const nbrs = (j) => { const x = j % w, y = (j / w) | 0, n = [];
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        if (!dx && !dy) continue; const k = (y + dy) * w + (x + dx); if (left.has(k)) n.push(k); }
      return n; };
    // where a hand starts: right and high in Arabic, left and high in Latin
    const score = (j) => (ltr ? -1 : 1) * (j % w) - 0.7 * ((j / w) | 0);
    let lift = 0, dirx = -1, diry = 0;
    while (left.size) {
      const ends = [...left].filter((j) => nbrs(j).length <= 1);
      const pool = ends.length ? ends : [...left];
      let cur = out.length
        ? pool.reduce((a, b) => { const [px, py] = out[out.length - 1];
            const da = Math.hypot(a % w - px / (1 / PLAN_SCALE), ((a / w) | 0) - py / (1 / PLAN_SCALE));
            const db = Math.hypot(b % w - px / (1 / PLAN_SCALE), ((b / w) | 0) - py / (1 / PLAN_SCALE));
            return db < da ? b : a; })
        : pool.reduce((a, b) => (score(b) > score(a) ? b : a));
      lift = out.length ? 1 : 0;
      while (cur !== undefined) {
        left.delete(cur);
        out.push([(cur % w) / PLAN_SCALE, ((cur / w) | 0) / PLAN_SCALE, dist[cur] / PLAN_SCALE, lift]);
        lift = 0;
        const n = nbrs(cur);
        if (!n.length) break;
        const x = cur % w, y = (cur / w) | 0;
        let best, bestDot = -9;
        for (const k of n) {                     // keep going the way the stroke was going
          const vx = k % w - x, vy = ((k / w) | 0) - y, l = Math.hypot(vx, vy);
          const dot = (vx * dirx + vy * diry) / l;
          if (dot > bestDot) { bestDot = dot; best = k; }
        }
        dirx = 0.6 * dirx + 0.4 * ((best % w) - x); diry = 0.6 * diry + 0.4 * (((best / w) | 0) - y);
        const l = Math.hypot(dirx, diry) || 1; dirx /= l; diry /= l;
        cur = best;
      }
    }
    return out;
  }
  /** A traced path steps pixel by pixel at a quarter scale; average it (between pen lifts) so strokes flow. */
  function smoothPath(path, k = 4) {
    const out = path.map((q) => q.slice());
    let a = 0;
    while (a < path.length) {
      let b = a + 1;
      while (b < path.length && !path[b][3]) b++;
      for (let i = a; i < b; i++) {
        let sx = 0, sy = 0, sr = 0, n = 0;
        for (let j = Math.max(a, i - k); j <= Math.min(b - 1, i + k); j++) { sx += path[j][0]; sy += path[j][1]; sr += path[j][2]; n++; }
        out[i][0] = sx / n; out[i][1] = sy / n; out[i][2] = sr / n;
      }
      a = b;
    }
    return out;
  }
  /** Arabic is written right to left and top to bottom (owner, 2026-12-19). The skeleton
   *  trace starts at an endpoint, and a loop has none: ف, ق, و, ه were written from the
   *  tail into the loop, and an ascender reached last was painted upward. So:
   *  1. a "lift" across a gap no wider than the stroke is no lift (the trace breaks at
   *     every spur; the brush must not hop along one stroke);
   *  2. each remaining stroke runs from its right/top end to its left/bottom end. */
  function writeOrder(path) {
    if (path.length < 2) return path;
    // the trace's fragments (it lifts wherever the skeleton branches)
    const frags = [];
    for (const q of path) {
      if (!frags.length || q[3]) frags.push([]);
      frags[frags.length - 1].push(q.slice());
    }
    let top = Infinity, bot = -Infinity;
    for (const q of path) { top = Math.min(top, q[1]); bot = Math.max(bot, q[1]); }
    const tall = bot - top;
    // 1. a mostly vertical fragment goes down, a mostly horizontal one goes left (a weighted
    //    "right and high" score put د's corner, right of its top, before the top)
    const backwards = (a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1];
      return Math.abs(dy) > 0.6 * Math.abs(dx) ? dy < 0 : dx > 0; };
    // 2. an ascender reached from the baseline (a joined final alif, سَا) ends a fragment
    //    going straight up: split off and painted from its top down. A curved upturn
    //    (ن's tip, ب's) is a flick at a stroke's end and stays.
    const pieces = [];
    for (const fr of frags) {
      let k = fr.length - 1;
      while (k > 0 && fr[k - 1][1] >= fr[k][1] - 0.5) k--;
      const rise = fr[k][1] - fr[fr.length - 1][1], drift = Math.abs(fr[k][0] - fr[fr.length - 1][0]);
      const parts = k > 2 && rise > 0.4 * tall && drift < 0.3 * rise ? [fr.slice(0, k + 1), fr.slice(k)] : [fr];
      for (const pt of parts) {
        const a = pt[0], b = pt[pt.length - 1];
        pieces.push(Math.hypot(b[0] - a[0], b[1] - a[1]) > 4 && backwards(a, b) ? pt.slice().reverse() : pt);
      }
    }
    // 3. one stroke where a fragment begins where the last one ended: no hop along a stroke
    //    (the order of whole strokes in a letter or word comes from STROKES, not from here:
    //    a geometric rule put ل's mid-stem first and broke every joined word)
    const out = [];
    for (const pc of pieces) {
      const prev = out[out.length - 1];
      const joined = prev && Math.hypot(pc[0][0] - prev[0], pc[0][1] - prev[1]) <= 2.2 * Math.max(pc[0][2], prev[2]) + 6;
      pc.forEach((q, i) => out.push([q[0], q[1], q[2], i === 0 && out.length && !joined ? 1 : 0]));
    }
    return out;
  }
  /** How each letter and each word of ders 3 is written, read off real hands writing
   *  Naskh (elifba/data/stroke_order.md; owner, 2026-12-19: "from right to left, from top
   *  to bottom ... learn how it's done"). A text is a list of strokes, each a list of
   *  waypoints on a 0..10 grid over the bounding box of its body (dots left out): the
   *  brush follows the letter's own skeleton from one waypoint to the next, and lifts
   *  between strokes. A waypoint repeated after a spur (a tooth, ج's head) goes out and
   *  back. The rules in it: every stem is drawn top-down (inside a word the pen lifts at
   *  the baseline, draws the ascender from its top, and carries on from its foot); ج ح خ
   *  start their head at its left hook, run right, and turn sharply down into the bowl;
   *  the loop of ص ض ط ظ starts at the joint and runs clockwise; the heads of ف ق و م
   *  go counter-clockwise from their right side. Dots and harakat come after the body. */
  const STROKES = {
    "ا": [[[5, 0], [5, 10]]],
    "ب": [[[9.7, 0.3], [9.6, 4], [5, 10], [0.5, 3]]],
    "ت": [[[9.7, 0.5], [9.6, 5], [5, 10], [0.5, 3]]],
    "ث": [[[9.7, 0.5], [9.6, 5], [5, 10], [0.5, 3]]],
    "ج": [[[0.3, 1.1], [2.5, 0.4], [4.7, 0.6], [9, 0], [4.7, 0.6], [3, 2.3], [0.3, 6.5], [2, 9.5], [5, 10], [9.4, 9.3]]],
    "ح": [[[0.3, 1.1], [2.5, 0.4], [5.2, 0.6], [9, 0], [5.2, 0.6], [3, 2.3], [0.3, 6.5], [2, 9.5], [5, 10], [9.4, 9.3]]],
    "خ": [[[0.3, 1.1], [2.5, 0.4], [4.7, 0.6], [9, 0], [4.7, 0.6], [3, 2.3], [0.3, 6.5], [2, 9.5], [5, 10], [9.4, 9.3]]],
    "د": [[[3.5, 0.3], [6.5, 2], [9.2, 6.5], [6, 9.6], [0, 10]]],
    "ذ": [[[3.5, 0.3], [6.5, 2], [9.2, 6.5], [6, 9.6], [0, 10]]],
    "ر": [[[8.3, 0], [9.3, 4], [6, 9.5], [0, 9]]],
    "ز": [[[8.3, 0], [9.3, 4], [6, 9.5], [0, 9]]],
    "س": [[[9.6, 0], [10, 2], [9.2, 3.7], [8, 3.1], [8, 1.3], [8, 3.1], [5.8, 4.5], [5.5, 2.7], [5.6, 4.6], [5.4, 8], [2, 10], [0, 8], [0.6, 5]]],
    "ش": [[[9.8, 0], [10, 3], [9.2, 3.9], [8.2, 3.3], [8.1, 1.5], [8.2, 3.3], [6, 4.6], [5.8, 2.5], [5.9, 4.7], [5, 8.5], [2, 10], [0, 8.5], [0.7, 5]]],
    // the loop from its joint, clockwise; the notch under the joint and the tooth out and back
    "ص": [[[6.4, 4.2], [7, 2], [9.5, 0.1], [10, 1.5], [8, 3.5], [6.4, 4.3], [5.8, 4.3], [5.7, 6.9], [5.8, 4.4], [5.2, 4.3], [4.6, 2.4], [4.7, 4.1], [5, 5.5], [4.8, 7.5], [2, 10], [0, 8], [0.7, 4.5]]],
    "ض": [[[6.5, 4.2], [7, 2.3], [9.3, 0], [10, 1.5], [8, 3.5], [6.5, 4.3], [5.8, 4.3], [5.7, 7], [5.8, 4.4], [5.1, 4.4], [4.6, 2.6], [4.7, 4.2], [4.9, 5.5], [4.7, 8], [2, 10], [0, 8], [0.7, 4.5]]],
    // isolated ط ظ: the loop first, then the stem from its top (both hands did so)
    "ط": [[[4.6, 7.8], [7, 6], [9.6, 6], [10, 7.5], [7, 9.5], [4.4, 10], [0, 9.2]], [[4.3, 0], [4.4, 9.9]]],
    "ظ": [[[4.6, 7.8], [7, 6], [9.6, 6], [10, 7.5], [7, 9.5], [4.4, 10], [0, 9.2]], [[4.3, 0], [4.4, 9.9]]],
    "ع": [[[4.3, 0.3], [3, 0], [1.2, 1], [1, 2.5], [2.8, 3], [7, 1.5], [2.8, 3], [0.3, 7], [2, 9.5], [5, 10], [10, 9.3]]],
    "غ": [[[4.3, 0.3], [3, 0], [1.2, 1], [1, 2.5], [2.8, 3], [7, 1.5], [2.8, 3], [0.3, 7], [2, 9.5], [5, 10], [10, 9.3]]],
    "ف": [[[9.2, 2.3], [8.6, 0.8], [7.6, 1.8], [8, 3.2], [9.3, 3.3], [9.7, 5.5], [5, 10], [0.4, 8], [0.7, 4.7]]],
    "ق": [[[9.1, 2.2], [8.6, 0.3], [6.6, 1.2], [7, 3.3], [9.1, 3], [9.8, 5], [7, 9.5], [4, 10], [0.3, 7], [1.2, 2]]],
    "ك": [[[8.6, 0.2], [9.4, 4], [9.2, 9.2], [5, 10], [0.6, 10], [0.2, 8]], [[5, 3.7], [3.6, 5.2], [5.2, 6], [5, 7.1], [2.3, 7.1]]],
    "ل": [[[8.7, 0], [9.1, 5], [8.6, 9], [5, 10], [2, 9.5], [0.4, 7.5], [0.8, 5.3]]],
    // this face's م has an open head: its top from the right over to the left, then its
    // underside right to left into the tail
    "م": [[[10, 2], [9, 0.3], [5, 0], [1, 1]], [[10, 2], [3, 2.5], [0.3, 4], [3, 10]]],
    "ن": [[[8.3, 0], [9, 5], [8, 9], [5, 10], [0.5, 7], [1, 3.6]]],
    // ھـ: the right eye from the top, clockwise; the left side from the top into the
    // joining stroke; the middle stroke top-down
    "هـ": [[[5.8, 0], [7.5, 2.3], [9.8, 6], [8.5, 9], [6.2, 7.6], [4.7, 7.6]], [[5.8, 0], [4.3, 2.5], [4, 5], [4.7, 7.6], [0, 10]], [[7.5, 2.3], [6.2, 7.6]]],
    "و": [[[9, 2], [8.3, 0.1], [6.6, 1], [7, 2.7], [9.1, 3], [9.4, 5], [7, 9], [3, 10], [0, 9.3]]],
    "ى": [[[10, 0.2], [9.4, 0.8], [7, 2], [6.2, 4.5], [8, 5.8], [9.5, 7.5], [8, 9.2], [4, 10], [0.3, 8], [1, 3]]],
    // ders 3 words (Diyanet's spelling; harakat stripped)
    "امر": [[[9.7, 0], [9.8, 7]],
            [[7.6, 4.8], [7.3, 3.8], [6.4, 4.4], [6.3, 5.5], [7.3, 5.7], [7.6, 4.8], [6.3, 5.5], [5, 6.2], [3.8, 6.4], [3.4, 5.4], [3.8, 6.4], [3.6, 8], [2, 9.8], [0, 9.8]]],
    "سال": [[[9.8, 4.5], [9.9, 6.6], [9.4, 7.5], [9, 7], [8.9, 5.5], [9, 7], [7.6, 7.9], [7.1, 7.3], [7.2, 6.2], [7.1, 7.4], [6, 8], [5.1, 7.6]],
            [[4.9, 0.6], [4.85, 2], [5, 7.6]],
            [[2.4, 0], [2.9, 5], [2.8, 8.8], [1.2, 10], [0, 9], [0.4, 6.1]]],
    "بعث": [[[9.8, 0], [9.9, 4], [8.6, 8.5], [7.6, 6], [7.4, 5], [7.4, 3.2], [7.4, 5], [6.3, 7.8], [5.2, 7.3], [4.3, 8], [2, 10], [0.1, 6], [0.3, 1.2]]],
    "سكت": [[[9.9, 5.3], [10, 7.5], [9.6, 8.6], [9.2, 8], [9.2, 6.8], [9.2, 8], [8.6, 9], [8.1, 8.6], [8.1, 7.3], [8.1, 8.6], [7, 9.4], [5.8, 7]],
            [[6.9, 0], [4.6, 3.8], [4.7, 4.8], [5.8, 7], [4.8, 9.4], [3.5, 9.1], [2, 9.7], [0.9, 10], [0, 8.8], [0.3, 6.2]]],
    "بدا": [[[9.5, 4.5], [9.6, 6.2], [9.8, 7.2], [9, 9], [8, 9.3], [6.1, 7.3]],
            [[5.9, 2.7], [6.1, 7.3], [5, 8.6], [3.5, 9.2], [2.6, 9], [2.6, 7.5]],
            [[0.3, 0], [0.5, 10]]],
    "فتح": [[[9.6, 1.3], [9.2, 0.1], [8.5, 1.2], [9, 1.9], [9.8, 1.8], [10, 3], [9.4, 4], [8, 4.2], [7.1, 3.6], [7.1, 2.6], [7.1, 3.6], [5, 4.2], [3.7, 4], [3.4, 2.1], [4.7, 1.4]],
            [[0.2, 2.3], [1.5, 1.8], [3.2, 2], [2.5, 2.1], [2.1, 3], [1, 4.5], [0, 7], [1, 9], [3, 10], [5.2, 9.4]]],
    "ختم": [[[6, 0.8], [7, 0], [8.2, 1], [10, 1], [8.2, 1], [6.5, 3], [4.9, 2.8], [4.8, 2.1], [4.9, 2.9], [3.5, 3.2], [1.5, 3], [1.6, 5], [1.5, 3], [0.4, 3.2], [0, 4.5], [0.3, 10]]],
    "عدد": [[[9.5, 2.8], [8.5, 2], [7.5, 2.6], [7.2, 4.5], [7.8, 7.6], [10, 5.5], [7.8, 7.6], [6.5, 9.6], [5.3, 8.7]],
            [[5.15, 0], [5.3, 7.6], [4.5, 9.5], [3.2, 9.3], [3, 7.5]],
            [[0.7, 3.6], [1.5, 4.5], [1.8, 7], [1, 9.5], [0, 9.7]]],
    "جعل": [[[6.5, 4.4], [7.5, 3.8], [8.4, 4.6], [10, 4.6], [8.4, 4.6], [6.5, 6.5], [4.9, 5], [4.9, 4.3], [4.9, 5], [3.5, 6.4], [2.6, 5.9]],
            [[2.5, 0], [2.6, 6], [2.5, 8.5], [1.2, 10], [0, 8.5], [0.4, 6.7]]],
    "مثل": [[[10, 4.8], [9.8, 4], [9.3, 4.3], [9.1, 5.1], [9.8, 5.6], [10, 4.8], [9.1, 5.2], [7.5, 6.2], [6.6, 5.9], [6.7, 5], [6.6, 5.9], [5, 6.3], [3.7, 5.8]],
            [[3.5, 0], [3.6, 5.8], [3.7, 8.5], [1.5, 10], [0, 9], [0.5, 6.7]]],
    "حذر": [[[6.5, 3.1], [7.5, 2.5], [8.5, 3.3], [10, 3.3], [8.5, 3.3], [6.5, 5.6], [5.3, 4.4]],
            [[5.2, 0], [5.3, 4.4], [4.2, 5.6], [3.5, 5.5], [3.4, 4.3]],
            [[2, 3.3], [2.3, 5], [2.4, 7], [1.5, 9.5], [1, 10], [0, 9.6]]],
    "شجر": [[[9.9, 0], [10, 3], [9.5, 3.6], [9, 3.2], [9, 1.5], [9, 3.2], [8, 4.3], [7.75, 3.3], [7.7, 4.4], [6, 4.6], [5.3, 4.5], [5.3, 1.8], [6.3, 1.6]],
            [[2.9, 1.5], [3.6, 1], [4.6, 1.8], [5.3, 1.8], [4.6, 1.85], [3.5, 3.3], [2.2, 4.6], [2, 3.6], [2.2, 4.6], [1.5, 8.5], [0.8, 10], [0, 9.9]]],
    "عبد": [[[9.3, 2.5], [8.3, 1.4], [7.3, 2.3], [6.9, 4.5], [7.6, 7.8], [10, 5], [7.6, 7.8], [6, 9.8], [5.2, 9], [5.3, 7], [5.2, 9], [4, 9.9], [2.6, 7.2]],
            [[2.4, 0], [2.5, 7.2], [1.8, 9], [0.6, 10], [0, 9.5], [0, 7]]],
    "خلق": [[[6.3, 4.6], [7, 4], [8.3, 4.9], [10, 4.9], [8.3, 4.9], [6, 6.8], [5, 5.9]],
            [[4.95, 0], [5, 5.9], [4, 6.8], [3.4, 6.95], [3.35, 6], [2.8, 5.3], [2.1, 6], [2.5, 6.9], [3.4, 6.95], [3.3, 8.3], [1, 10], [0, 9], [0.5, 6.3]]],
    "احد": [[[9.8, 0], [9.8, 10]],
            [[3.9, 6.2], [5, 5.2], [6.4, 6.3], [8, 6.4], [6.4, 6.3], [5, 8.5], [3.6, 9.3], [2.6, 8.5], [2.3, 7.3]],
            [[2.2, 2.6], [2.3, 7.3], [1.5, 8.5], [0.5, 9.1], [0, 7.3]]],
    // ders 5 words
    "امن": [[[9.8, 0], [10, 5], [9.85, 6.8]],
            [[7.9, 5], [7.5, 3.9], [6.9, 4.3], [6.7, 5.4], [7.5, 5.7], [7.9, 5.2], [7.5, 5.7], [6.7, 5.4], [5, 6.3], [4.2, 5.3], [4.35, 6.6], [4.2, 8.5], [1.8, 10], [0, 8.5], [0.6, 6.3]]],
    "سبل": [[[9.85, 3.2], [10, 5], [9.4, 5.6], [8.85, 4.1], [8.85, 5.2], [7.6, 6.2], [7.15, 4.9], [7.05, 5.8], [5.8, 6.3], [5.15, 4.9], [5.1, 5.8], [4, 6.3], [2.9, 5.6]],
            [[2.75, 0], [2.85, 5.6], [2.8, 8.5], [1.1, 10], [0, 9], [0.4, 6.5]]],
    "وطبع": [[[9.8, 4.8], [9.5, 3.7], [9, 4.2], [9, 5], [9.8, 5], [10, 6], [9.4, 8], [8.6, 8.5], [7.6, 8.1]],
             [[5.5, 0], [5.65, 4.3], [5.45, 5.4]],
             [[5.7, 4.3], [6.7, 3.5], [7.4, 3.2], [7.8, 3.8], [7.2, 4.9], [5.5, 5.5], [4.6, 5.5], [4.15, 4.4], [4.05, 5.1], [3, 5.5], [1.8, 5.1], [1.55, 3.8], [0.8, 3.8], [1.4, 4.4], [0.3, 6], [0, 7.8], [2, 10], [3.9, 9.5]]],
  };
  /** Where each syllable of a ders-3 word sits, as x on the STROKES grid (owner,
   *  2026-12-19: while the word is said, "point with the brush at where you are"). */
  const POINTS = {
    "امر": [9.7, 7, 3.3], "سال": [7.6, 4.9, 1.6], "بعث": [9.2, 7.4, 3], "سكت": [9, 5.8, 2],
    "بدا": [8.2, 4.3, 0.4], "فتح": [9.3, 7, 2.2], "ختم": [8, 4.9, 0.8], "عدد": [8.5, 4.2, 0.9],
    "جعل": [8.2, 4.9, 1.3], "مثل": [9.5, 6.6, 1.8], "حذر": [8.2, 4.4, 2.1], "شجر": [8.8, 4.6, 1.9],
    "عبد": [8.5, 5.2, 1.2], "خلق": [8.2, 5, 2], "احد": [9.8, 5.5, 1.2],
    "امن": [9.8, 7.3, 2], "سبل": [8.5, 5.1, 1.6], "وطبع": [9.2, 6.4, 4.1, 1.2],
  };
  /** ders 2: how a letter is written inside a word, by shape and place ("i" begins, "m"
   *  middle, "f" ends; a letter that joins nothing uses its own STROKES entry). */
  const FORMS = (() => {
    const F = {}, set = (letters, place, spec) => { for (const l of letters) F[l + place] = spec; };
    set("ا", "f", [[[10, 10], [3, 8.5]], [[0.3, 0], [2, 8.5]]]);          // the joint, then the stem top-down
    set("بتثني", "i", [[[7.5, 0], [10, 5], [0, 10]]]);                     // a tooth, down and on to the left
    set("بتثني", "m", [[[10, 10], [5, 0], [0, 10]]]);                      // up the tooth, down, on
    set("بتث", "f", [[[10, 8], [3.5, 10], [0, 6], [0.4, 0]]]);
    set("جحخ", "i", [[[0, 1], [5.6, 4], [10, 3], [5.6, 4.2], [0, 10]]]);   // the head from its left hook, back, down to the joint
    set("جحخ", "m", [[[10, 10], [7.5, 7], [8.5, 1.5]], [[0, 1], [4.5, 3], [8.8, 1.5], [4.5, 3.5], [0, 10]]]);
    set("جحخ", "f", [[[10, 3], [7.5, 1.3], [8.7, 0]], [[1, 0.6], [4.6, 1], [8.7, 0], [4.6, 1.2], [0, 6.7], [5.5, 10], [10, 9.4]]]);
    set("دذ", "f", [[[10, 10], [7.6, 7]], [[7, 0], [7.5, 7], [2, 10], [0, 8]]]);
    set("رز", "f", [[[10, 0], [9.5, 3], [6.5, 7.5], [0, 10]]]);
    set("سش", "i", [[[9.8, 0], [10, 6], [8.5, 8], [7, 4.3], [6.5, 8], [2.5, 7.3], [0, 10]]]);
    set("سش", "m", [[[10, 9], [8.7, 0], [6, 0.5], [2, 0.8], [0, 10]]]);
    set("سش", "f", [[[10, 3.3], [9, 1], [7.2, 1.3], [5.1, 2.6], [5, 8], [2.3, 10], [0, 8], [0.3, 4.5]]]);
    // ص ض: the loop from its joint, up and round clockwise, back along the line; the notch, the tooth
    set("صض", "i", [[[4.9, 5.6], [6.5, 1.8], [8.8, 0], [10, 2.5], [7.5, 6.3], [4.6, 6.7], [3.6, 6.8], [3.6, 10], [3.5, 6.6], [2.2, 6.6], [1.6, 4], [1.2, 6.2], [0, 6.9]]]);
    set("صض", "m", [[[10, 6.4], [8, 6.4]], [[4.6, 6], [6.5, 1.5], [8.4, 0], [9.5, 3], [8, 6.3], [5, 6.3], [3.5, 6.8], [3.5, 10], [3.4, 6.6], [2, 6.2], [1.6, 4], [1.2, 6], [0, 6.6]]]);
    set("صض", "f", [[[10, 4.2], [9, 4.2]], [[6.3, 3.6], [7.5, 1], [9, 0], [9.7, 1.6], [9, 3.9], [6.5, 4.2], [5.7, 4.3], [5.6, 6], [5.5, 4.2], [4.9, 2.4], [5, 5], [4.7, 8.3], [2, 10], [0, 8], [0.6, 4.6]]]);
    // ط ظ: begun, the loop then the stem (as alone); joined, the stem first, the loop from its foot
    set("طظ", "i", [[[2.4, 9], [4.5, 6.5], [8.5, 5.2], [10, 6], [8.5, 8.8], [3, 9.8], [0, 10]], [[1.2, 0], [1.6, 9]]]);
    set("طظ", "m", [[[10, 8.2], [7, 8.2]], [[1.5, 0], [2, 7.5]], [[2, 7.6], [4.5, 5], [7, 4.2], [7.7, 6], [6.5, 7.8], [2, 8], [0.7, 8.2], [0.8, 10], [0.7, 8.2], [0, 8.2]]]);
    set("طظ", "f", [[[10, 9.8], [8.5, 9.6]], [[3.5, 0], [4, 9]], [[4.2, 8.5], [5.5, 6], [8, 5], [9, 6.8], [7.8, 9], [4, 9.5], [0, 9.3]]]);
    set("عغ", "i", [[[7.8, 0.5], [5, 0], [2, 4.5], [3.2, 7], [10, 4.2], [3.2, 7.2], [0, 10]]]);
    set("عغ", "m", [[[10, 10], [6.5, 5], [7, 1], [4, 0], [2.5, 1.5], [5, 6], [0, 10]]]);
    set("عغ", "f", [[[7.2, 2.8], [4.5, 1.8], [3, 0], [3.6, 1.7], [0, 5.5], [1.5, 8.8], [5.5, 10], [10, 9.3]]]);
    // ف ق و and م: the head counter-clockwise from its right side, then the tail
    set("فق", "i", [[[6.8, 3.2], [6, 0.5], [2, 0], [0, 2.5], [2, 4.2], [6.5, 3.8], [10, 5.5], [8, 9], [0, 10]]]);
    set("فق", "m", [[[10, 10], [8, 8], [9, 4], [6.5, 0], [3.5, 4], [4, 8], [7, 8.6], [4, 8.8], [0, 10]]]);
    set("ف", "f", [[[10, 7.6], [8.2, 6.8], [9.3, 4], [8.7, 0], [7.5, 3.5], [7.7, 7], [3.4, 10], [0, 7.5], [0.3, 3.3]]]);
    set("ق", "f", [[[9.5, 2.5], [8, 0], [6.7, 1.7], [8, 3.3], [10, 3.9], [9, 7.6], [3.6, 10], [0, 7], [1, 2.9]]]);
    set("و", "f", [[[9.4, 2.6], [7.7, 0], [5.8, 1.7], [6.8, 3.3], [10, 3.7], [7.7, 7.4], [3, 10], [0, 9.5]]]);
    set("م", "i", [[[10, 4], [8, 0], [5, 4.5], [7, 7.7], [10, 5], [7, 7.7], [4.5, 6.5], [0, 10]]]);
    set("م", "m", [[[10, 10], [6.5, 6], [5, 0], [2.7, 4], [4.5, 9], [6.5, 7], [4.5, 9], [0, 9.5]]]);
    set("م", "f", [[[10, 1], [5, 0.3], [4.7, 2.2], [4.6, 0.3], [1, 1.5], [0, 10]]]);
    // ك: the arm from its top, down the slant, on along the line
    set("ك", "i", [[[10, 0], [0, 3.9], [5, 7], [4, 9], [0, 10]]]);
    set("ك", "m", [[[10, 10], [5, 7.5]], [[9.2, 0], [0.7, 4], [5, 7.5], [4, 9.5], [0, 10]]]);
    set("ك", "f", [[[10, 8.5], [8.7, 7.6]], [[8.4, 0], [8.7, 7.6], [3, 10], [0, 8.5], [0, 6.5]], [[4.4, 1.7], [3.8, 2.8], [4.6, 4], [4.1, 5.4], [3.4, 5.5]]]);
    set("ل", "i", [[[7, 0], [10, 8], [0, 10]]]);
    set("ل", "m", [[[10, 10], [5, 8]], [[5, 0], [5.2, 8], [0, 10]]]);
    set("ل", "f", [[[10, 6], [7.9, 5.8]], [[7.8, 0], [7.9, 6], [7.5, 8.7], [3.2, 10], [0, 8.5], [0.6, 6.7]]]);
    set("ن", "f", [[[9.7, 0], [9.5, 6], [4, 10], [0, 7], [0.7, 1.4]]]);
    F["هi"] = null;                                   // the shape of هـ alone: its own entry
    set("ه", "m", [[[10, 5.5], [5, 5.2], [2.6, 3.5], [4.5, 0.3], [7, 0.8], [4.8, 4.5], [3, 5]], [[7.2, 6.5], [7.5, 8.5], [5.5, 10], [2.3, 6.2]], [[3, 5], [0, 5.5]]]);
    set("ه", "f", [[[9.5, 10], [6.3, 6], [5.8, 0], [0, 6], [1, 9], [5, 7.5], [9, 9.5]]]);
    set("ى", "f", [[[10, 0], [6.5, 2.5], [6.5, 4.5], [9.3, 6.5], [8.5, 8.5], [4.5, 10], [0.6, 8.5], [1, 0.3]]]);
    return F;
  })();
  /** The numerals as children are taught to write them: from the top; 9's loop first and
   *  then its tail, 8 as an S and back up, 4 and 5 in two strokes, 1's foot last. */
  const DIGITS = {
    0: [[[5, 0], [0, 5], [5, 10], [10, 5], [5.4, 0]]],
    1: [[[0, 0.5], [4.5, 0], [5.4, 2], [5.4, 9.3]], [[0.8, 10], [10, 10]]],
    2: [[[0, 0.4], [5, 0], [9.6, 2.5], [6, 6.2], [2, 9.6], [10, 10]]],
    3: [[[0, 0.3], [5, 0], [9.2, 2], [7.5, 4.5], [4, 4.9], [8, 5.2], [10, 8], [6, 10], [0, 9.6]]],
    4: [[[8, 0], [3, 3], [0, 8.5], [10, 9]], [[8, 0], [8, 5], [8, 10]]],
    5: [[[1.5, 0], [0, 1], [0, 4.2], [6, 4.7], [10, 7], [7, 9.8], [0, 9.6]], [[1.5, 0], [7.8, 0]]],
    6: [[[9.6, 0.3], [5, 0], [0.7, 2.5], [0, 5.5], [1.5, 9], [5, 10], [9.5, 8.5], [10, 6.5], [7, 4.3], [1, 5.6]]],
    7: [[[0, 0], [9.5, 0], [8.5, 3.5], [2, 10]]],
    8: [[[9, 1.5], [5, 0], [0.8, 2], [2.3, 4.9], [7.8, 5], [10, 7.7], [5, 10], [0, 7.7], [2, 5.1], [7.8, 4.9], [9.5, 2.5], [8.8, 1.2]]],
    9: [[[9, 1.5], [6, 0], [0.6, 1.5], [0, 3.3], [3.5, 5.7], [9, 4.5], [9, 1.5], [10, 5], [8.5, 9], [3, 10], [0.5, 9.7]]],
  };
  // ---- a word taken apart into one letter and the rest (ders 2 paints only that letter)
  const NO_LEFT_JOIN = new Set([..."ادذرزوأإآؤةىء"]);
  const ZWJ = "\u200d";
  function wordParts(raw, size) {
    const key = `${raw}|${size}`;
    if (wordParts[key]) return wordParts[key];
    const at = raw.indexOf("{"), word = raw.replace(/[{}]/g, ""), L = [...word], ti = [...raw.slice(0, at)].length;
    const font = `700 ${size}px Scheherazade`, sp = clay(word, { font, color: WC_INK, depth: 0 });
    const g0 = document.createElement("canvas").getContext("2d"); g0.font = font; g0.direction = "rtl";
    const adv = (txt) => (txt ? g0.measureText(txt).width : 0), total = adv(word);
    const before = (i) => i > 0 && !NO_LEFT_JOIN.has(L[i - 1]), after = (i) => i < L.length - 1 && !NO_LEFT_JOIN.has(L[i]);
    const form = (i) => (before(i) ? ZWJ : "") + L[i] + (after(i) ? ZWJ : "");
    const left = (i) => sp.ox + total - adv(L.slice(0, i).join("") + (before(i) ? ZWJ : "")) - adv(form(i));
    const canvas = (draw) => { const c = document.createElement("canvas"); c.width = sp.c.width; c.height = sp.c.height;
      const g = c.getContext("2d"); g.font = font; g.direction = "rtl"; g.textAlign = "left"; g.textBaseline = "alphabetic";
      g.fillStyle = g.strokeStyle = "#fff"; g.lineJoin = "round"; g.lineWidth = 2; draw(g); return c; };
    // the letter held to the word's own ink; what is painted reaches 6 px over the seam, or
    // two ragged paint edges leave a white slit and the word falls apart
    const cutOut = (lw) => canvas((g) => { g.lineWidth = lw; g.fillText(form(ti), left(ti), sp.oy); g.strokeText(form(ti), left(ti), sp.oy);
      g.globalCompositeOperation = "destination-in"; g.fillText(word, sp.ox, sp.oy); });
    const exact = cutOut(2), letter = cutOut(12);
    const rest = canvas((g) => { g.fillText(word, sp.ox, sp.oy); g.globalCompositeOperation = "destination-out"; g.drawImage(exact, 0, 0); g.drawImage(exact, 0, 0); });
    const where = after(ti) ? (before(ti) ? "m" : "i") : before(ti) ? "f" : "";
    const part = (mask, name, form2) => ({ ...sp, mask, touch: name === "letter" && where ? rest : null,
      // a head or tooth whose joint is too short to have a stroke of its own: the paint reaches it
      reach: name === "letter" && where === "f" && "نرزوق".includes(L[ti]) ? 2.6 : 1.75, text: `${raw}|${name}`, markless: null, form: form2 });
    const xs = L.map((_, i) => [left(i), left(i) + adv(form(i))]);
    return (wordParts[key] = { sp, letter: part(letter, "letter", `${L[ti]}${where}`), rest: part(rest, "rest", "rest"), xs, L, ti,
      iso: !where });
  }
  const strokeKey = (text) => text.replace(/[ً-ْٰ]/g, "");
  /** STROKES made into pen paths on one mask: each waypoint snapped to the body's skeleton,
   *  the skeleton followed between them (shortest way, 8-neighbours), a lift where the
   *  next waypoint lies on another piece. Whatever the waypoints miss is reported, and
   *  traced after them, so no part of a letter is left unpainted. */
  function specStrokes(spec, comps, mk, d) {
    const w = mk.w, skel = new Set();
    for (const c of comps) for (const j of thin(c.px, w, mk.h)) skel.add(j);
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const j of skel) { const x = j % w, y = (j / w) | 0; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
    const all = [...skel];
    const snap = ([gx, gy]) => { const X = x0 + (x1 - x0) * gx / 10, Y = y0 + (y1 - y0) * gy / 10;
      let best = all[0], bd = 1e18;
      for (const j of all) { const dd = (j % w - X) ** 2 + (((j / w) | 0) - Y) ** 2; if (dd < bd) { bd = dd; best = j; } }
      return best; };
    const route = (a, b) => {                       // breadth-first along the skeleton
      if (a === b) return [a];
      const prev = new Map([[a, -1]]), q = [a];
      for (let h = 0; h < q.length; h++) {
        const j = q[h], x = j % w, y = (j / w) | 0;
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          const k = (y + dy) * w + (x + dx);
          if ((dx || dy) && skel.has(k) && !prev.has(k)) {
            prev.set(k, j);
            if (k === b) { const out = [k]; let p = j; while (p !== -1) { out.push(p); p = prev.get(p); } return out.reverse(); }
            q.push(k);
          }
        }
      }
      return null;
    };
    const P = (j, lift) => [(j % w) / PLAN_SCALE, ((j / w) | 0) / PLAN_SCALE, d[j] / PLAN_SCALE, lift];
    const out = [], drawn = [];
    for (const wps of spec) {
      const path = [];
      let cur = snap(wps[0]);
      path.push(P(cur, 0)); drawn.push(cur);
      for (const wp of wps.slice(1)) {
        const nxt = snap(wp), r = route(cur, nxt);
        if (r) for (const j of r.slice(1)) { path.push(P(j, 0)); drawn.push(j); }
        else { path.push(P(nxt, 1)); drawn.push(nxt); }
        cur = nxt;
      }
      out.push(smoothPath(path));
    }
    // the safety net: skeleton the waypoints never reached, painted after them
    const near = (j) => { const x = j % w, y = (j / w) | 0;
      return drawn.some((k) => (k % w - x) ** 2 + (((k / w) | 0) - y) ** 2 <= (1.3 * d[k] + 1) ** 2); };
    const missed = all.filter((j) => !near(j));
    if (missed.length >= 3) {
      const extra = writeOrder(smoothPath(trace(missed, d, w)));
      if (extra.length) out.push(extra);
    }
    out.missed = missed.length;
    out.box = { x0, y0, x1, y1 };
    return out;
  }
  /** A fatha or kasra is one slanted bar, written in one stroke from its upper right to
   *  its lower left (a qalam hand did so). Its skeleton breaks into fragments at the
   *  bar's ends, and the trace lifted mid-bar: so a bar is drawn along its long axis.
   *  Anything rounder (a damma, a sukun) is left to the trace. */
  function barPath(px, d, w) {
    let mx = 0, my = 0;
    for (const j of px) { mx += j % w; my += (j / w) | 0; }
    mx /= px.length; my /= px.length;
    let sxx = 0, syy = 0, sxy = 0;
    for (const j of px) { const dx = j % w - mx, dy = ((j / w) | 0) - my; sxx += dx * dx; syy += dy * dy; sxy += dx * dy; }
    const tr = sxx + syy, det = sxx * syy - sxy * sxy, l1 = tr / 2 + Math.sqrt(tr * tr / 4 - det), l2 = tr / 2 - Math.sqrt(tr * tr / 4 - det);
    if (l2 <= 0 || l1 / l2 < 6) return null;
    let ux = sxy, uy = l1 - sxx; if (Math.abs(ux) + Math.abs(uy) < 1e-9) { ux = 1; uy = 0; }
    const ul = Math.hypot(ux, uy); ux /= ul; uy /= ul;
    if (ux > 0) { ux = -ux; uy = -uy; }             // pointing left: from the right end
    let a = 1e9, b = -1e9;
    for (const j of px) { const t = (j % w - mx) * ux + (((j / w) | 0) - my) * uy; a = Math.min(a, t); b = Math.max(b, t); }
    const half = Math.sqrt(l2 / px.length) * 1.7, out = [];  // half the bar's thickness
    for (let t = a + half; t <= b - half + 0.01; t += 1) {
      const x = mx + ux * t, y = my + uy * t, j = Math.round(y) * w + Math.round(x);
      out.push([x / PLAN_SCALE, y / PLAN_SCALE, Math.max(half, d[j] || 0) / PLAN_SCALE, 0]);
    }
    return out.length >= 2 ? out : null;
  }
  const planCache = {}, plansMissed = {};
  const POINT_BELOW = 48;                        // the pointing tip this far under the ink
  /** The strokes of a sprite in writing order, with each stroke's share of the painting time. */
  function paintPlan(sp, byX = false) {
    const key = `${sp.text}|${sp.font}|${byX}`;
    const ltr = sp.dir === "ltr";
    if (planCache[key]) return planCache[key];
    const body = maskOf(sp, sp.markless || sp.font);
    const strokes = [];
    const addComps = (mk, kind) => {
      const comps = components(mk.m, mk.w, mk.h).filter((px) => px.length >= 4);
      const d = radii(mk.m, mk.w, mk.h);
      const info = comps.map((px) => {
        let cx = 0, cy = 0; for (const j of px) { cx += j % mk.w; cy += (j / mk.w) | 0; }
        return { px, n: px.length, cx: cx / px.length, cy: cy / px.length };
      });
      // the big strokes first (the body), right to left; then the small ones (dots), right to left, top first
      const big = Math.max(...info.map((c) => c.n));
      // a word or line (byX) is written in reading order; a single letter body first, then its dots
      if (byX) info.sort((a, b) => (ltr ? a.cx - b.cx : b.cx - a.cx));
      else info.sort((a, b) => ((b.n > big * 0.3) - (a.n > big * 0.3)) || (b.cx - a.cx) || (a.cy - b.cy));
      const spec = kind === "body" && !ltr && (sp.form ? FORMS[sp.form] || STROKES[sp.form === "هi" ? "هـ" : sp.form] : STROKES[strokeKey(sp.text)]);
      if (spec) {
        // the body as the hand writes it, then the dots: in a word all of them after the
        // skeleton, left to right on the pen's way back; in a letter top first, then left
        // to right (two hands put ت's left dot first, ث's top dot first)
        // the body: the big parts, and a long thin small one (ك's inner stroke); a dot,
        // or a touching pair, thins to a stub
        const isBody = (c) => c.n > big * 0.3 || (c.n > big * 0.1 && thin(c.px, mk.w, mk.h).length > 1.5 * Math.sqrt(c.n));
        for (const c of info) c.body = isBody(c);
        // a tooth is no bigger than its dots: in a word the body is what touches its neighbour
        if (sp.touch && sp.form !== "كf") {
          const near = maskOf({ ...sp, mask: sp.touch }, sp.font).m;
          const touches = (c) => c.px.some((j) => { for (let dy = -3; dy <= 3; dy++) for (let dx = -3; dx <= 3; dx++) if (near[j + dy * mk.w + dx]) return true; return false; });
          if (info.some(touches)) for (const c of info) c.body = touches(c);
        }
        const body = info.filter((c) => c.body);
        const ss = specStrokes(spec, body, mk, d);
        plansMissed[sp.text] = ss.missed;
        const px = POINTS[strokeKey(sp.text)];
        if (px) {
          // under each letter, clear of everything that hangs below it (a bowl, a dot): the
          // harakat are above, so the brush points from below
          const { x0, x1 } = ss.box, half = 0.07 * (x1 - x0);
          strokes.points = px.map((gx) => {
            const cx = x0 + (x1 - x0) * gx / 10;
            let low = 0;
            for (let y = 0; y < mk.h; y++) for (let x = Math.max(0, Math.round(cx - half)); x <= Math.min(mk.w - 1, Math.round(cx + half)); x++)
              if (mk.m[y * mk.w + x]) low = Math.max(low, y);
            return [cx / PLAN_SCALE, low / PLAN_SCALE + POINT_BELOW];
          });
        }
        for (const path of ss) strokes.push({ kind: "body", path });
        info.splice(0, info.length, ...info.filter((c) => !c.body));
        for (const c of info) {
          let xa = 1e9, xb = -1e9;
          for (const j of c.px) { const x = j % mk.w; xa = Math.min(xa, x); xb = Math.max(xb, x); }
          c.x0 = xa; c.x1 = xb;
        }
        info.sort((a, b) => (Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0) > 0 ? a.cy - b.cy : a.cx - b.cx));
      }
      if (kind === "body" && ltr && /^[0-9]+$/.test(sp.text) && info.length === sp.text.length) {
        info.forEach((c, i) => { for (const path of specStrokes(DIGITS[sp.text[i]], [c], mk, d)) strokes.push({ kind: "body", path }); });
        info.length = 0;
      }
      for (const c of info) {
        let path = smoothPath(trace(thin(c.px, mk.w, mk.h), d, mk.w, ltr));
        if (!ltr) path = (kind === "mark" || sp.asMark) && barPath(c.px, d, mk.w) || writeOrder(path);
        if (!path.length) {
          // a small dot can thin away to nothing (ث's top dot in a word did, and was never
          // painted): one dab at its thickest point
          let best = c.px[0];
          for (const j of c.px) if (d[j] > d[best]) best = j;
          path = [[(best % mk.w) / PLAN_SCALE, ((best / mk.w) | 0) / PLAN_SCALE, d[best] / PLAN_SCALE, 0]];   // sprite pixels, as trace() gives
        }
        // beside a tooth a dot is as big as the body: in a word, what is not the body is a dot
        // (ن's dot in نظر went as a one-point stroke and was never painted)
        // small, a touching pair thins to a stub of a few points: known by its shape instead
        // (twice as wide as high), and given two points to press at
        let pair = false;
        if ((sp.form || (sp.small && spec)) && kind === "body") {
          let xa = 1e9, xb = -1e9, ya = 1e9, yb = -1e9;
          for (const j of c.px) { const x = j % mk.w, y = (j / mk.w) | 0; xa = Math.min(xa, x); xb = Math.max(xb, x); ya = Math.min(ya, y); yb = Math.max(yb, y); }
          const bw = xb - xa + 1, bh = yb - ya + 1;
          pair = c.n < (sp.form ? 400 : 900) && bw > 1.6 * bh && bw < 2.6 * bh;
          if (pair) { const r = bh / 2 / PLAN_SCALE, y = (ya + yb + 1) / 2 / PLAN_SCALE;
            path = [[xa / PLAN_SCALE + r, y, r * 0.8, 0], [(xb + 1) / PLAN_SCALE - r, y, r * 0.8, 0]]; }
        }
        if (path.length) strokes.push({ pair, kind: sp.asMark ? "body" : pair || spec && sp.form ? "dot" : c.n > big * 0.3 ? kind : (kind === "body" ? "dot" : kind), path });
      }
    };
    addComps(body, "body");
    if (sp.markless) {
      const full = maskOf(sp, sp.font);
      for (let i = 0; i < full.m.length; i++) full.m[i] = full.m[i] && !body.m[i] ? 1 : 0;
      addComps(full, "mark");
    }
    // time: the body by its length, a dot a short dab, a mark a quick stroke; a small pause at each lift
    let total = 0;
    for (const st of strokes) {
      let len = 0;
      for (let i = 1; i < st.path.length; i++) len += st.path[i][3] ? 0 : Math.hypot(st.path[i][0] - st.path[i - 1][0], st.path[i][1] - st.path[i - 1][1]);
      st.len = len;
      st.time = st.kind === "body" ? len : st.kind === "dot" ? 160 : Math.max(150, len * 1.4);
      st.time += 60 * (1 + st.path.filter((p) => p[3]).length);
      total += st.time;
    }
    let acc = 0;
    for (const st of strokes) { st.t0 = acc / total; acc += st.time; st.t1 = acc / total; }
    return (planCache[key] = strokes);
  }
  // A letter painted on a linen canvas: bristle streaks along each stroke, paint
  // that runs dry toward a stroke's end, thickness that catches the light. The
  // paint is held to the glyph's own outline (plus a rough few pixels), so the
  // letterform stays exactly the font's.
  const rnd = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const strHash = (str) => { let h = 2166136261; for (const ch of str) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return h >>> 0; };
  const LINEN_PAD = 50;
  let linen = null;
  function linenPattern() {
    if (linen) return linen;
    const c = document.createElement("canvas"); c.width = c.height = 256;
    const g = c.getContext("2d"), r = rnd(7);
    g.fillStyle = "#F4ECDD"; g.fillRect(0, 0, 256, 256);
    for (let i = 0; i < 256; i += 2) {                 // the weave: warp and weft threads
      g.fillStyle = `rgba(150,120,80,${0.05 + 0.05 * r()})`; g.fillRect(0, i, 256, 1);
      g.fillStyle = `rgba(150,120,80,${0.04 + 0.05 * r()})`; g.fillRect(i, 0, 1, 256);
    }
    const id = g.getImageData(0, 0, 256, 256), d = id.data;
    for (let i = 0; i < d.length; i += 4) { const n = (r() - 0.5) * 14; d[i] += n; d[i + 1] += n; d[i + 2] += n; }
    g.putImageData(id, 0, 0);
    return (linen = c);
  }
  function glyphMask(sp, dilate) {
    const c = document.createElement("canvas"); c.width = sp.c.width; c.height = sp.c.height;
    const g = c.getContext("2d");
    g.font = sp.font; g.direction = sp.dir; g.textAlign = "left"; g.textBaseline = "alphabetic";
    g.fillStyle = g.strokeStyle = "#fff"; g.lineJoin = "round"; g.lineWidth = dilate;
    g.fillText(sp.text, sp.ox, sp.oy);
    if (dilate) g.strokeText(sp.text, sp.ox, sp.oy);
    return c;
  }
  /** The strokes' paint, up to progress p, on a sprite-sized canvas. */
  const paintCache = {};
  function paintLayer(sp, p, colors) {
    const key = `${sp.text}|${sp.font}|${colors.body}|${colors.mark}`;
    if (p >= 1 && paintCache[key]) return { c: paintCache[key], tip: null };
    const plan = paintPlan(sp);
    const c = document.createElement("canvas"); c.width = sp.c.width; c.height = sp.c.height;
    const g = c.getContext("2d"); g.lineCap = "round"; g.lineJoin = "round";
    let tip = null;
    plan.forEach((st, si) => {
      if (p <= st.t0) return;
      const f = clamp((p - st.t0) / (st.t1 - st.t0));
      const col = st.kind === "mark" ? colors.mark : colors.body;
      const r = rnd(strHash(sp.text) + si * 977);
      const pts = st.path, upto = Math.max(1, Math.round(pts.length * f));
      if (st.kind === "dot" || st.len < 30) {          // a dab: the brush pressed once and lifted
        const [cx, cy] = pts[(pts.length / 2) | 0];
        const rad = Math.max(...pts.map((q) => Math.hypot(q[0] - cx, q[1] - cy) + q[2])) * 1.6 * easeOutCubic(f);
        g.fillStyle = col; g.beginPath(); g.ellipse(cx, cy, rad, rad * 0.92, 0.4, 0, 7); g.fill();
        for (let j = 0; j < 14; j++) {                  // bristle marks across the dab
          const a = 0.4 + r() * 0.3, yy = cy - rad + (2 * rad * (j + 0.5)) / 14;
          g.strokeStyle = css(shade(col, (r() - 0.5) * 0.5)); g.globalAlpha = 0.35;
          g.lineWidth = rad / 9; g.beginPath(); g.moveTo(cx - rad, yy); g.lineTo(cx + rad, yy + (r() - 0.5) * rad * 0.3); g.stroke();
        }
        g.globalAlpha = 1;
        if (f < 1) tip = [cx, cy, rad];
        return;
      }
      // the normal at each point, smoothed, so the bristles fan around curves
      const nrm = pts.map((q, i) => { const a = pts[Math.max(0, i - 3)], b = pts[Math.min(pts.length - 1, i + 3)];
        const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1; return [-dy / l, dx / l]; });
      const along = [0]; for (let i = 1; i < pts.length; i++) along.push(along[i - 1] + (pts[i][3] ? 0 : Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])));
      const total = along[along.length - 1] || 1;
      // underpaint: an even coat, so no gap opens in the letter
      g.strokeStyle = col; g.globalAlpha = 0.92;
      for (let i = 1; i < upto; i++) { if (pts[i][3]) continue;
        g.lineWidth = 2 * pts[i][2] * 1.3; g.beginPath(); g.moveTo(pts[i - 1][0], pts[i - 1][1]); g.lineTo(pts[i][0], pts[i][1]); g.stroke(); }
      // bristles: each its own load of paint and shade, drying out toward the stroke's end
      const K = 26;
      for (let j = 0; j < K; j++) {
        const off = (j / (K - 1) - 0.5) * 1.25, load = 0.55 + 0.45 * r(), dry = 0.25 + 0.6 * r();
        g.strokeStyle = css(shade(col, (r() - 0.45) * 0.55));
        let started = false;
        for (let i = 1; i < upto; i++) {
          if (pts[i][3]) { started = false; continue; }
          const k = along[i] / total, a = load * (1 - dry * k * k);
          if (a < 0.15 || r() < 0.04 + 0.25 * dry * k) { started = false; continue; }   // dry: the bristle skips
          const wdt = 2 * pts[i][2] * 1.3;
          const x0 = pts[i - 1][0] + nrm[i - 1][0] * off * wdt, y0 = pts[i - 1][1] + nrm[i - 1][1] * off * wdt;
          const x1 = pts[i][0] + nrm[i][0] * off * wdt, y1 = pts[i][1] + nrm[i][1] * off * wdt;
          g.globalAlpha = a; g.lineWidth = (wdt / K) * 1.9;
          g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke();
          started = true;
        }
      }
      g.globalAlpha = 1;
      if (f < 1) { const q = pts[upto - 1]; tip = [q[0], q[1], q[2] * 1.3]; }
    });
    // held to the glyph's outline, a few rough pixels wider
    g.globalCompositeOperation = "destination-in";
    g.drawImage(glyphMask(sp, 7), 0, 0);
    g.globalCompositeOperation = "source-over";
    // thickness: paint casts a hairline shadow and catches light on its upper-left edge
    const lit = document.createElement("canvas"); lit.width = c.width; lit.height = c.height;
    const lg = lit.getContext("2d");
    lg.globalAlpha = 0.45; lg.drawImage(c, 2, 3);                       // shadow
    lg.globalCompositeOperation = "source-in"; lg.fillStyle = "rgba(60,40,25,1)"; lg.fillRect(0, 0, c.width, c.height);
    lg.globalCompositeOperation = "destination-over"; lg.globalAlpha = 1;
    lg.globalCompositeOperation = "source-over"; lg.drawImage(c, 0, 0);
    const hi = document.createElement("canvas"); hi.width = c.width; hi.height = c.height;
    const hg = hi.getContext("2d");
    hg.drawImage(c, 0, 0); hg.globalCompositeOperation = "source-in"; hg.fillStyle = "#fff"; hg.fillRect(0, 0, c.width, c.height);
    hg.globalCompositeOperation = "destination-out"; hg.drawImage(c, 1.5, 1.5);   // only the rim the shifted copy misses
    lg.globalAlpha = 0.35; lg.drawImage(hi, 0, 0); lg.globalAlpha = 1;
    if (tip) {                                         // wet paint shining where the brush is
      const [tx, ty, tr] = tip;
      lg.globalCompositeOperation = "source-atop";
      const gr = lg.createRadialGradient(tx, ty, 0, tx, ty, tr * 2.6);
      gr.addColorStop(0, "rgba(255,255,245,0.5)"); gr.addColorStop(1, "rgba(255,255,245,0)");
      lg.fillStyle = gr; lg.fillRect(tx - tr * 3, ty - tr * 3, tr * 6, tr * 6);
      lg.globalCompositeOperation = "source-over";
    }
    if (p >= 1) paintCache[key] = lit;
    return { c: lit, tip };
  }
  /** The linen canvas the letter is painted on, centred at (x, y). */
  function drawLinen(sp, x, y, scale, alpha, rot = 0) {
    if (alpha <= 0.001) return;
    const pad = LINEN_PAD, h = (sp.inkH + 2 * pad) * scale;
    const w = Math.max((sp.inkW + 2 * pad) * scale, h * 0.9);      // a narrow letter still gets a squarish canvas
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.translate(x, y); ctx.rotate(rot);
    ctx.shadowColor = "rgba(70,45,30,0.35)"; ctx.shadowBlur = 30 * scale; ctx.shadowOffsetY = 14 * scale;
    ctx.fillStyle = "#C9A77C";                          // the stretcher's edge, wrapped canvas
    ctx.fillRect(-w / 2 - 6 * scale, -h / 2 - 6 * scale, w + 12 * scale, h + 12 * scale);
    ctx.shadowColor = "transparent";
    ctx.fillStyle = ctx.createPattern(linenPattern(), "repeat");
    ctx.save(); ctx.translate(-w / 2, -h / 2); ctx.scale(scale * 1.4, scale * 1.4);
    ctx.fillRect(0, 0, w / (scale * 1.4), h / (scale * 1.4)); ctx.restore();
    const vg = ctx.createRadialGradient(0, 0, Math.min(w, h) * 0.3, 0, 0, Math.max(w, h) * 0.75);
    vg.addColorStop(0, "rgba(255,250,235,0)"); vg.addColorStop(1, "rgba(120,90,60,0.14)");
    ctx.fillStyle = vg; ctx.fillRect(-w / 2, -h / 2, w, h);
    ctx.restore();
  }
  function drawPaint(layer, sp, x, y, sx, sy, rot, alpha) {
    if (alpha <= 0.001) return;
    ctx.save(); ctx.globalAlpha = alpha;
    ctx.translate(x, y); ctx.rotate(rot); ctx.scale(sx, sy);
    ctx.drawImage(layer.c, -sp.ax, -sp.ay);
    ctx.restore();
  }

  function halo(x, y, r, strength, warm = "255,238,196") {
    if (strength <= 0.001) return;
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, `rgba(${warm},${0.6 * strength})`);
    g.addColorStop(0.5, `rgba(${warm},${0.22 * strength})`);
    g.addColorStop(1, `rgba(${warm},0)`);
    ctx.fillStyle = g;
    ctx.fillRect(x - r, y - r, 2 * r, 2 * r);
  }

  function beam(x0, y0, x1, y1, w0, w1, a) {
    if (a <= 0.001) return;
    const g = ctx.createLinearGradient(0, y0, 0, y1);
    g.addColorStop(0, `rgba(255,236,190,${a})`);
    g.addColorStop(1, "rgba(255,236,190,0)");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.moveTo(x0 - w0 / 2, y0);
    ctx.lineTo(x0 + w0 / 2, y0);
    ctx.lineTo(x1 + w1 / 2, y1);
    ctx.lineTo(x1 - w1 / 2, y1);
    ctx.closePath();
    ctx.fill();
  }

  // ---------------------------------------------------------------- the bunting
  const BUNT = { x0: 70, x1: W - 70, y: 40, sag: 46 };
  const flagSize = () => Math.min(66, ((BUNT.x1 - BUNT.x0) / Math.max(N, 1)) * 0.86);
  function flagPos(i) {
    const n = Math.max(N, 1), u = (i + 0.5) / n;      // the first letter hangs at the right
    const x = BUNT.x1 - u * (BUNT.x1 - BUNT.x0);
    const y = BUNT.y + 4 * BUNT.sag * u * (1 - u);
    return { x, y };
  }
  function drawBunting(t, alpha) {
    if (alpha <= 0.001 || !N) return;
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.strokeStyle = "rgba(120,80,50,0.7)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(BUNT.x0 - 40, BUNT.y - 10);
    ctx.quadraticCurveTo(W / 2, BUNT.y + BUNT.sag * 2, BUNT.x1 + 40, BUNT.y - 10);
    ctx.stroke();
    const fs = flagSize();
    stations.forEach((s, i) => {
      const { x, y } = flagPos(i);
      const got = t >= s.end - 0.05;
      const pop = got ? Math.exp(-5 * (t - s.end)) * Math.sin(14 * (t - s.end)) : 0;
      const swing = Math.sin(t * 1.7 + i * 0.9) * 0.05 + pop * 0.15;
      const col = TULIPS[i % TULIPS.length];
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(swing);
      ctx.scale(1 + 0.18 * pop, 1 + 0.18 * pop);
      ctx.fillStyle = css(shade(col, -0.25));
      ctx.beginPath();
      ctx.moveTo(-fs / 2 + 3, 3);
      ctx.lineTo(fs / 2 + 3, 3);
      ctx.lineTo(3, fs * 1.18 + 3);
      ctx.fill();
      const fg = ctx.createLinearGradient(0, 0, 0, fs * 1.15);
      fg.addColorStop(0, css(shade(col, got ? 0.15 : 0.45)));
      fg.addColorStop(1, css(shade(col, got ? -0.05 : 0.3)));
      ctx.fillStyle = fg;
      ctx.beginPath();
      ctx.moveTo(-fs / 2, 0);
      ctx.lineTo(fs / 2, 0);
      ctx.lineTo(0, fs * 1.15);
      ctx.fill();
      if (got) {
        ctx.fillStyle = "#FFFFFF";
        ctx.textAlign = "center";
        ctx.direction = "rtl";
        let size = Math.round(fs * 0.62);
        ctx.font = `700 ${size}px Scheherazade`;
        const wdt = ctx.measureText(s.base).width;
        if (wdt > fs * 0.78) size = Math.floor((size * fs * 0.78) / wdt);   // a whole word must fit its flag
        ctx.font = `700 ${size}px Scheherazade`;
        ctx.fillText(s.base, 0, fs * 0.62);
      }
      ctx.restore();
    });
    ctx.restore();
  }

  // ---------------------------------------------------------------- stations
  const GROUND = 985;
  /** Where a letter leaving for its flag is, at progress f (an arc up and to the bunting). */
  function flight(x0, y0, i, f, size0) {
    const { x, y } = flagPos(i), fs = flagSize();
    const e = easeInOut(f);
    return { x: lerp(x0, x, e), y: lerp(y0, y + fs * 0.42, e) - 220 * Math.sin(Math.PI * e), s: lerp(1, (fs * 0.62) / size0, e) };
  }

  function letterStation(s, t, cam, night) {
    const sx = stationX(s.idx) - cam.x + W / 2;
    if (sx < -700 || sx > W + 700) return;
    const ground = GROUND - cam.y;
    const open = t < s.start ? 0 : easeOutCubic(prog(t, s.start + 0.45, s.start + 1.05));
    const sway = Math.sin(t * 1.1 + s.idx) * 8;
    const col = TULIPS[s.idx % TULIPS.length];
    const cup = tulip(sx, ground, 175, 150, col, open, sway, night);
    if (t < s.start || t >= s.end) return;

    const sp = clay(s.text, { font: "700 470px Scheherazade", color: s.mark ? CLAY_INK : s.rim, mark: s.mark, depth: 20 });
    // a letter with its hareke is taller: it shrinks and hangs lower, so the mark stays
    // well clear of the bunting (a flag beside a mark reads as part of the letter)
    // the canvas hangs clear of the bunting and above the tulip: a tall letter (with
    // its hareke) is painted smaller and hangs a little lower
    const fit = Math.min(1, (s.mark ? 330 : 360) / sp.inkH);
    const hover = { x: cup.x, y: Math.max(360, 200 + ((sp.inkH + 2 * LINEN_PAD) * fit) / 2) - cam.y };
    // the letter paints itself in the air above the opening tulip: from when the cup
    // opens until just after its name begins (or, in a quiz, within the silence)
    const first = beatsIn("letter", s.start, s.end)[0];
    const p0 = s.start + 0.55, p1 = Math.min(s.start + 2.5, first ? first.t + 0.5 : s.start + 2.0);
    const paint = easeInOut(prog(t, p0, p1));
    const rise = easeOutCubic(prog(t, s.start + 0.35, s.start + 0.9));
    const e = env("letter", t), b = bounce("letter", t, s.start, s.end);
    const fly = prog(t, s.end - 0.75, s.end - 0.05);
    let x = cup.x, y = hover.y + Math.sin(t * 1.6 + s.idx) * 9 * rise;
    const x0 = x, y0 = y;
    let scale = fit;
    beam(cup.x, cup.y, x, y, 70, 300, 0.22 * rise * (1 - fly));
    halo(x, y, 420, (0.7 + 0.3 * e) * rise * (1 - fly));
    if (fly > 0) {
      const p = flight(x, y, s.idx, fly, 470 * fit);
      x = p.x; y = p.y; scale = p.s * fit;
    }
    const sway2 = Math.sin(t * 1.1 + s.idx) * 0.02;
    const board = easeOutBack(prog(t, s.start + 0.2, s.start + 0.75)) * (1 - easeInOut(prog(t, s.end - 0.9, s.end - 0.5)));
    drawLinen(sp, x0, y0, fit * (1 + 0.05 * b) * Math.max(0.001, board), clamp(board * 1.5), sway2);
    const layer = paintLayer(sp, paint, { body: s.mark ? CLAY_INK : s.rim, mark: s.mark || CLAY_INK });
    drawPaint(layer, sp, x, y, scale * (1 + 0.06 * b), scale * (1 - 0.07 * b), sway2 * (1 - fly), 1);
  }

  function tripleStation(s, t, cam, night) {
    const sx0 = stationX(s.idx) - cam.x + W / 2;
    if (sx0 < -1300 || sx0 > W + 1300) return;
    const ground = GROUND - cam.y;
    const offs = [470, 0, -470];                      // fetha on the right, then kesra, then damme
    const open = t < s.start ? 0 : easeOutCubic(prog(t, s.start + 0.45, s.start + 1.05));
    const cups = offs.map((o, k) => tulip(sx0 + o, ground, 150, 120, TULIPS[(s.idx + k) % TULIPS.length], open,
      Math.sin(t * 1.1 + s.idx + k) * 7, night));
    if (t < s.start || t >= s.end) return;
    const beats = [0, 1, 2].map((k) => beatsIn(`form:${k}`, s.start, s.end)[0]);
    const current = [2, 1, 0].find((k) => beats[k] && t >= beats[k].t);
    const settle = t >= s.end - 1.0;
    const fly = prog(t, s.end - 0.75, s.end - 0.05);
    s.forms.forEach((f, k) => {
      const sp = clay(f.text, { font: "700 300px Scheherazade", color: CLAY_INK, mark: f.mark, depth: 14 });
      const rise = easeOutBack(prog(t, s.start + 0.7 + k * 0.12, s.start + 1.3 + k * 0.12));
      const active = current === k && !settle;
      const focus = current === undefined || settle ? 1 : active ? 1 : 0;
      const lift = active ? 34 : 0;
      const e = env(`form:${k}`, t), b = active ? bounce(`form:${k}`, t, s.start, s.end) : 0;
      let x = cups[k].x, y = lerp(cups[k].y, 420 - cam.y - lift, rise) + Math.sin(t * 1.6 + k) * 7 * rise;
      let scale = lerp(0.15, 1, rise) * (active ? 1.12 : focus ? 1 : 0.86);
      const alpha = clamp(rise * 2) * (focus ? 1 : 0.45);
      halo(x, y, 300, (active ? 0.6 + 0.4 * e : 0.25) * rise * (1 - fly));
      if (fly > 0) {
        const p = flight(x, y, s.idx, fly, 300);
        x = p.x; y = p.y; scale = p.s;
      }
      drawSprite(sp, x, y, scale * (1 + 0.1 * b), scale * (1 - 0.12 * b), 0, alpha);
    });
  }

  // reading words: three syllables on three tulips, said one by one; they slide
  // together and become the joined word (the child sees the isolated letters
  // change shape as they connect), which is then read whole
  function buildStation(s, t, cam, night) {
    const sx0 = stationX(s.idx) - cam.x + W / 2;
    if (sx0 < -1300 || sx0 > W + 1300) return;
    const ground = GROUND - cam.y;
    const n = s.syllables.length;
    const gap = n > 3 ? 440 : 470;
    const offs = s.syllables.map((_, k) => ((n - 1) / 2 - k) * gap);   // the first syllable on the right
    const open = t < s.start ? 0 : easeOutCubic(prog(t, s.start + 0.45, s.start + 1.05));
    const cups = offs.map((o, k) => tulip(sx0 + o, ground, 150, 120, TULIPS[(s.idx + k) % TULIPS.length], open,
      Math.sin(t * 1.1 + s.idx + k) * 7, night));
    if (t < s.start || t >= s.end) return;
    const sylBeats = s.syllables.map((_, k) => beatsIn(`syl:${k}`, s.start, s.end)[0]);
    const current = [...sylBeats.keys()].reverse().find((k) => sylBeats[k] && t >= sylBeats[k].t);
    const jb = beatsIn("join", s.start, s.end)[0];
    // first the syllables slide together into the word's places (move), and only
    // once they sit there does the joined word take over (fade): no double image
    const move = jb ? easeInOut(prog(t, jb.t, jb.t + 0.7)) : 0;
    // an instant swap at the flash's peak: never a frame with both drawn
    const jk = jb && t >= jb.t + 0.72 ? 1 : 0;
    // a short warm "pop" as the letters click together hides the swap
    const pop = jb ? Math.max(0, 1 - Math.abs(t - (jb.t + 0.72)) / 0.18) : 0;
    const allSaid = sylBeats[n - 1] && t >= sylBeats[n - 1].t + sylBeats[n - 1].dur;
    const fly = prog(t, s.end - 0.75, s.end - 0.05);

    const word = clay(s.word, { font: "700 340px Scheherazade", color: CLAY_INK, mark: s.mark, depth: 18 });
    // a tall word (a damme over the stem of ط, a kesra under ب) is made smaller to
    // fit between the bunting and the tulips, rather than touch either
    const fit = Math.min(1, 450 / word.inkH);
    const wordX = sx0, wordY = Math.max(330, 205 + (word.inkH * fit) / 2) - cam.y;
    // where each syllable lands inside the word, right to left
    const slot = (k) => wordX + (word.inkW * fit) / 2 - ((k + 0.5) * word.inkW * fit) / n;

    if (jk < 1) {
      s.syllables.forEach((txt, k) => {
        const sp = clay(txt, { font: `700 ${n > 3 ? 270 : 300}px Scheherazade`, color: CLAY_INK, mark: s.mark, depth: 14 });
        const rise = easeOutBack(prog(t, s.start + 0.7 + k * 0.12, s.start + 1.3 + k * 0.12));
        const active = current === k && !allSaid;
        const focus = current === undefined || allSaid || active;
        const e = env(`syl:${k}`, t), b = active ? bounce(`syl:${k}`, t, s.start, s.end) : 0;
        const hx = cups[k].x, hy = lerp(cups[k].y, 430 - cam.y - (active ? 34 : 0), rise) + Math.sin(t * 1.6 + k) * 7 * rise;
        const x = lerp(hx, slot(k), move), y = lerp(hy, wordY, move);
        const scale = lerp(0.15, 1, rise) * (active ? 1.12 : focus ? 1 : 0.86) * lerp(1, 0.75, move);
        if (move === 0) halo(x, y, 280, (active ? 0.6 + 0.4 * e : 0.25) * rise);
        drawSprite(sp, x, y, scale * (1 + 0.1 * b), scale * (1 - 0.12 * b), 0, clamp(rise * 2) * (focus ? 1 : 0.45) * (1 - jk));
      });
    }
    if (pop > 0) halo(wordX, wordY, 420, 1.6 * pop, "255,246,214");
    if (jk > 0) {
      const e = env("word", t), b = bounce("word", t, s.start, s.end);
      let x = wordX, y = wordY + Math.sin(t * 1.5) * 8 * jk, scale = lerp(0.9, 1, jk) * fit;
      halo(x, y, 460, (0.55 + 0.45 * e) * jk * (1 - fly));
      if (fly > 0) {
        const p = flight(x, y, s.idx, fly, 340);
        x = p.x; y = p.y; scale = p.s;
      }
      drawSprite(word, x, y, scale * (1 + 0.08 * b), scale * (1 - 0.1 * b), 0, jk);
    }
  }

  // the letters-in-words lesson: the letter above, three clay plaques below (DOM, so a
  // letter inside a word can be coloured while the browser keeps the word joined)
  const WORD_LABELS = ["Başta", "Ortada", "Sonda"];
  const PLAQUE = { y: 600, w: 500, h: 300, xs: [1300, 710, 120] };
  let overlayHTML = "";
  function fitWord(text, width, max) {
    const p = document.createElement("canvas").getContext("2d");
    p.font = `700 ${max}px Scheherazade`;
    const w = p.measureText(text.replace(/[{}]/g, "")).width;
    return Math.min(max, Math.floor((max * width) / w));
  }
  const fitCache = {};

  /** The word as spans, one per letter, so the letter being said lights up while
   *  Diyanet spells it — a child has to see *which* letter is being read. Only
   *  colour and glow change (no underline: under a letter it reads as a kasra; no
   *  scaling: it would break the joining). The lesson's own letter keeps its colour. */
  const ARABIC = /[ء-ي]/;
  function spelledWord(word, spell, t, rim, rimShade) {
    let li = 0, inTarget = false, out = "";
    for (const ch of word) {
      if (ch === "{") { inTarget = true; continue; }
      if (ch === "}") { inTarget = false; continue; }
      if (!ARABIC.test(ch)) { out += ch; continue; }
      const seg = spell && spell[li];
      li += 1;
      const now = seg && t >= seg[0] && t < seg[1];
      if (now) {
        out += `<span style="color:#FF7A00;text-shadow:0 2px 0 #B04A00,0 4px 0 #B04A00,0 6px 0 #B04A00,0 0 26px rgba(255,170,40,.95),0 0 60px rgba(255,190,80,.8)">${ch}</span>`;
      } else if (inTarget) {
        out += `<span style="color:${rim};text-shadow:0 2px 0 ${rimShade},0 4px 0 ${rimShade},0 6px 0 ${rimShade},0 10px 14px rgba(0,0,0,.18)">${ch}</span>`;
      } else {
        out += `<span>${ch}</span>`;
      }
    }
    return out;
  }
  function wordsStation(s, t, cam, night) {
    const sx = stationX(s.idx) - cam.x + W / 2;
    if (sx < -700 || sx > W + 700) return;
    const ground = GROUND - cam.y;
    const open = t < s.start ? 0 : easeOutCubic(prog(t, s.start + 0.45, s.start + 1.05));
    const cup = tulip(sx, ground, 175, 150, TULIPS[s.idx % TULIPS.length], open, Math.sin(t * 1.1 + s.idx) * 8, night);
    if (t < s.start || t >= s.end) return;
    const sp = clay(s.letter, { color: s.rim, depth: 16 });
    const rise = easeOutBack(prog(t, s.start + 0.7, s.start + 1.3));
    const e = env("iso", t), b = bounce("iso", t, s.start, s.end);
    const fly = prog(t, s.end - 0.75, s.end - 0.05);
    let x = cup.x, y = lerp(cup.y, 290 - cam.y, rise) + Math.sin(t * 1.6) * 7 * rise;
    let scale = lerp(0.12, 0.62, rise);
    halo(x, y, 260, (0.5 + 0.5 * e) * rise * (1 - fly));
    if (fly > 0) {
      const p = flight(x, y, s.idx, fly, 400 * 0.62);
      x = p.x; y = p.y; scale = p.s * 0.62;
    }
    drawSprite(sp, x, y, scale * (1 + 0.1 * b), scale * (1 - 0.12 * b), 0, clamp(rise * 2));

    // plaques
    const wb = [0, 1, 2].map((k) => beatsIn(`word:${k}`, s.start, s.end)[0]);
    const current = [2, 1, 0].find((k) => wb[k] && t >= wb[k].t);
    const settle = t >= s.end - 0.9;
    const shift = sx - W / 2;                         // the plaques ride with the camera glide
    const fade = 1 - prog(t, s.end - 0.5, s.end);
    s.words.forEach((w, k) => {
      const pop = easeOutBack(prog(t, s.start + 1.0 + k * 0.12, s.start + 1.5 + k * 0.12));
      const active = current === k && !settle;
      const dim = current !== undefined && !settle && !active;
      const lift = active ? -18 : 0, sc = pop * (active ? 1.06 : dim ? 0.95 : 1);
      const bob = Math.sin(t * 1.4 + k * 1.3) * 5;
      const glow = active ? ", 0 0 0 14px rgba(255,214,120,.55), 0 0 60px 10px rgba(255,214,120,.45)" : "";
      const size = (fitCache[w] ||= fitWord(w, PLAQUE.w - 70, 150));
      const shadeCol = css(shade(s.rim, -0.45)), inkShade = "rgba(30,36,70,.55)";
      const html = spelledWord(w, s.spell && s.spell[k], t, s.rim, shadeCol);
      overlayHTML += `<div class="plaque" style="left:${PLAQUE.xs[k] + shift}px;top:${PLAQUE.y + lift + bob}px;
        width:${PLAQUE.w}px;height:${PLAQUE.h}px;transform:scale(${sc});opacity:${clamp(pop * 1.4) * fade};
        filter:${dim ? "saturate(.35) brightness(.93) contrast(.8)" : "none"};
        box-shadow:0 10px 0 #E2CDB4, 0 26px 40px rgba(80,50,20,.28), inset 0 3px 0 rgba(255,255,255,.9)${glow}">
        <div class="label">${WORD_LABELS[k]}</div>
        <div class="word" style="font-size:${size}px;color:${CLAY_INK};text-shadow:0 2px 0 ${inkShade},0 4px 0 ${inkShade},0 6px 0 ${inkShade},0 10px 14px rgba(0,0,0,.18)">${html}</div></div>`;
    });
  }

  // ---------------------------------------------------------------- besmele, title, outro
  function cartouche(cx, cy, w, h, alpha) {
    ctx.save();
    ctx.globalAlpha = alpha;
    const r = h / 2;
    const path = (inset) => {
      ctx.beginPath();
      ctx.moveTo(cx - w / 2 + r, cy - h / 2 + inset);
      ctx.lineTo(cx + w / 2 - r, cy - h / 2 + inset);
      ctx.arc(cx + w / 2 - r, cy, r - inset, -Math.PI / 2, Math.PI / 2);
      ctx.lineTo(cx - w / 2 + r, cy + h / 2 - inset);
      ctx.arc(cx - w / 2 + r, cy, r - inset, Math.PI / 2, (3 * Math.PI) / 2);
      ctx.closePath();
    };
    ctx.shadowColor = "rgba(90,60,20,0.35)";
    ctx.shadowBlur = 40;
    ctx.shadowOffsetY = 18;
    path(0);
    const fill = ctx.createLinearGradient(0, cy - h / 2, 0, cy + h / 2);
    fill.addColorStop(0, "rgba(255,252,240,0.94)");
    fill.addColorStop(1, "rgba(250,236,212,0.94)");
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.shadowColor = "transparent";
    const gold = ctx.createLinearGradient(cx - w / 2, 0, cx + w / 2, 0);
    gold.addColorStop(0, "#B8862B");
    gold.addColorStop(0.5, "#F2D27A");
    gold.addColorStop(1, "#B8862B");
    ctx.strokeStyle = gold;
    ctx.lineWidth = 9;
    path(10);
    ctx.stroke();
    ctx.lineWidth = 3;
    path(26);
    ctx.stroke();
    // eight-pointed stars at both ends
    for (const sx of [cx - w / 2 + r * 0.55, cx + w / 2 - r * 0.55]) {
      ctx.save();
      ctx.translate(sx, cy);
      ctx.fillStyle = gold;
      for (let i = 0; i < 2; i++) {
        ctx.rotate(Math.PI / 4);
        ctx.fillRect(-26, -26, 52, 52);
      }
      ctx.fillStyle = "#FFF6DD";
      ctx.beginPath();
      ctx.arc(0, 0, 14, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
    ctx.restore();
  }

  const BESMELE = "بِسْمِ اللّٰهِ الرَّحْمٰنِ الرَّحِيمِ";   // plain kasra: U+06EA reads as a dot in this font
  function drawBesmele(sc, t, cam) {
    const k = easeInOut(prog(t, sc.start + 0.2, sc.start + 1.6));
    const y = 470 + (1 - k) * 30;
    cartouche(W / 2, y, 1560, 330, k);
    const sp = clay(BESMELE, { font: "700 122px Scheherazade", color: "#D9A441", depth: 7 });
    drawSprite(sp, W / 2, y - 6, 1, 1, 0, k);
    // a slow band of light across the gold
    const band = prog(t, sc.start + 1.4, sc.start + 4.2);
    if (band > 0 && band < 1) {
      const tmp = shimmerCanvas(sp, band);
      ctx.save();
      ctx.globalAlpha = k;
      ctx.drawImage(tmp, W / 2 - sp.ax, y - 6 - sp.ay);
      ctx.restore();
    }
    ctx.save();
    ctx.globalAlpha = k * 0.9;
    ctx.fillStyle = "#8A6A3A";
    ctx.font = "600 44px Nunito";
    ctx.textAlign = "center";
    ctx.fillText("Bismillâhirrahmânirrahîm", W / 2, y + 225);
    ctx.restore();
  }
  let shimmer = null;
  function shimmerCanvas(sp, f) {
    shimmer ||= document.createElement("canvas");
    shimmer.width = sp.c.width;
    shimmer.height = sp.c.height;
    const g = shimmer.getContext("2d");
    g.clearRect(0, 0, shimmer.width, shimmer.height);
    g.drawImage(sp.c, 0, 0);
    g.globalCompositeOperation = "source-atop";
    const x = lerp(-300, shimmer.width + 300, f);
    const lg = g.createLinearGradient(x - 160, 0, x + 160, 0);
    lg.addColorStop(0, "rgba(255,255,240,0)");
    lg.addColorStop(0.5, "rgba(255,255,240,0.75)");
    lg.addColorStop(1, "rgba(255,255,240,0)");
    g.fillStyle = lg;
    g.fillRect(0, 0, shimmer.width, shimmer.height);
    g.globalCompositeOperation = "source-over";
    return shimmer;
  }

  const TITLE_COLORS = ["#F3722C", "#F6B93B", "#E8505B", "#9D7BD8", "#5FA8D3", "#43AA8B", "#F28AA0"];
  function drawTitle(sc, t, cam) {
    const word = "Elif-Ba";
    const font = "900 230px Nunito";
    const p = document.createElement("canvas").getContext("2d");
    p.font = font;
    const widths = [...word].map((ch) => p.measureText(ch).width);
    const total = widths.reduce((a, b) => a + b, 0);
    let x = W / 2 - total / 2;
    const baseY = 330 - cam.y * 0.0;
    [...word].forEach((ch, i) => {
      const at = sc.start + 0.9 + i * 0.09;
      const drop = prog(t, at, at + 0.55);
      const land = t - (at + 0.55);
      const sq = land > 0 ? Math.exp(-5 * land) * Math.sin(14 * land) : 0;
      const y = lerp(-250, baseY, easeOutCubic(drop)) + Math.sin(t * 1.5 + i * 0.7) * 6 * clamp(land);
      const sp = clay(ch, { font, color: ch === "-" ? "#E4572E" : TITLE_COLORS[i % TITLE_COLORS.length], depth: 14 });
      drawSprite(sp, x + widths[i] / 2, y, 1 + 0.12 * sq, 1 - 0.14 * sq, 0, clamp(drop * 3));
      x += widths[i];
    });
    const sub = clay(sc.subtitle, { font: "800 90px Nunito", color: "#7A5CC8", depth: 8 });
    const k = easeOutBack(prog(t, sc.start + 1.7, sc.start + 2.3));
    drawSprite(sub, W / 2, 545, k, k, 0, clamp(k * 2));
  }

  function lantern(x, y, s, glowK) {
    halo(x, y + 10 * s, 150 * s, 0.9 * glowK, "255,196,110");
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    ctx.strokeStyle = "rgba(120,80,40,0.8)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(0, -78);
    ctx.lineTo(0, -60);
    ctx.stroke();
    ctx.fillStyle = "#C2873A";
    ctx.beginPath();
    ctx.moveTo(-26, -40);
    ctx.lineTo(0, -64);
    ctx.lineTo(26, -40);
    ctx.fill();
    const body = ctx.createLinearGradient(0, -40, 0, 40);
    body.addColorStop(0, "#FFE9A8");
    body.addColorStop(1, "#FFB347");
    ctx.fillStyle = body;
    ctx.beginPath();
    ctx.moveTo(-30, -40);
    ctx.lineTo(30, -40);
    ctx.lineTo(36, 0);
    ctx.lineTo(24, 40);
    ctx.lineTo(-24, 40);
    ctx.lineTo(-36, 0);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = "#B5762C";
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(-12, 40);
    ctx.lineTo(-12, -40);
    ctx.moveTo(12, 40);
    ctx.lineTo(12, -40);
    ctx.stroke();
    ctx.fillStyle = "#C2873A";
    ctx.fillRect(-20, 40, 40, 10);
    ctx.restore();
  }

  function drawOutro(sc, t, cam) {
    // lanterns float up into the night (not on the paper style: there is no night there)
    const night = nightOf(dayK(t));
    for (let i = 0; i < (PAPER ? 0 : 11); i++) {
      const at = sc.start + 0.6 + hash(i + 50) * 1.6;
      const f = t - at;
      if (f < 0) continue;
      const x = 120 + hash(i + 60) * (W - 240) + Math.sin(t * 0.9 + i) * 26;
      const y = H + 120 - f * (90 + hash(i + 70) * 60);
      lantern(x, y, 0.75 + hash(i + 80) * 0.5, night);
    }
    const k = easeOutBack(prog(t, sc.start + 1.4, sc.start + 2.1));
    const land = t - (sc.start + 2.1);
    const sq = land > 0 ? Math.exp(-5 * land) * Math.sin(14 * land) : 0;
    const sp = clay("Aferin!", { font: "900 210px Nunito", color: "#FFC145", depth: 16 });
    halo(W / 2, 470, 560, 0.5 * k, "255,214,140");
    drawSprite(sp, W / 2, 470 + Math.sin(t * 1.4) * 8 * clamp(land), k * (1 + 0.1 * sq), k * (1 - 0.12 * sq), 0, clamp(k * 2));
  }

  // ---------------------------------------------------------------- the thumbnail
  // The lesson's name in clay over the garden, and what the lesson teaches:
  // three letters on their tulips, the three harakat, or a letter in its words.
  function drawThumb(sc, t, cam) {
    const head = clay(sc.brand || "Elif-Ba", { font: "900 210px Nunito", color: "#F3722C", depth: 16 });
    drawSprite(head, W / 2, 150);
    const sub = clay(sc.heading, { font: "800 104px Nunito", color: "#7A5CC8", depth: 10 });
    drawSprite(sub, W / 2, 318);
    const ground = GROUND - cam.y, xs = [1430, 960, 490];        // right to left
    if (sc.example) {
      // a letter and the three words it sits in, the letter lit in one of them
      const ex = sc.example;
      drawSprite(clay(ex.letter, { color: ex.rim, depth: 16 }), W / 2, 520, 0.55);
      ex.words.forEach((w, k) => {
        const html = spelledWord(w, null, 0, ex.rim, css(shade(ex.rim, -0.45)));
        overlayHTML += `<div class="plaque" style="left:${[1300, 710, 120][k]}px;top:660px;width:500px;height:300px">
          <div class="label">${WORD_LABELS[k]}</div>
          <div class="word" style="font-size:${fitWord(w, 430, 160)}px;color:${CLAY_INK};text-shadow:0 2px 0 rgba(30,36,70,.55),0 4px 0 rgba(30,36,70,.55),0 6px 0 rgba(30,36,70,.55)">${html}</div></div>`;
      });
      return;
    }
    if (sc.build) {
      // the reading lesson: a word, and the syllables it is built from
      halo(W / 2, 520, 420, 0.8);
      const bm = sc.build.mark || sc.mark, n = sc.build.syllables.length;
      // a tall word shrinks and keeps below the title (a damme over و reached the heading)
      const ws = clay(sc.build.word, { font: "700 300px Scheherazade", color: CLAY_INK, mark: bm, depth: 18 });
      const wfit = Math.min(1, 340 / ws.inkH);              // the band between title and syllables
      drawSprite(ws, W / 2, Math.max(530, 395 + (ws.inkH * wfit) / 2), wfit);
      sc.build.syllables.forEach((syl, k) => {
        const cup = tulip(W / 2 + ((n - 1) / 2 - k) * (n > 3 ? 380 : 470), ground + 60, 70, 90, TULIPS[(k + 1) % TULIPS.length], 1, 0, 0);
        drawSprite(clay(syl, { font: "700 170px Scheherazade", color: CLAY_INK, mark: bm, depth: 10 }), cup.x, cup.y - 70);
      });
      return;
    }
    const picks = sc.picks ? sc.picks.map((p) => ({ text: p.text, color: CLAY_INK, mark: p.mark }))
      : sc.triples ? sc.triples[1].map((f) => ({ text: f.text, color: CLAY_INK, mark: f.mark }))
      : sc.texts.slice(0, 3).map((x, i) => ({ text: x, color: sc.rims[i], mark: null }));
    picks.forEach((p, k) => {
      const cup = tulip(xs[k], ground + 30, 105, 120, TULIPS[(k + 1) % TULIPS.length], 1, 0, 0);
      halo(cup.x, 560, 300, 0.7);
      drawSprite(clay(p.text, { font: "700 340px Scheherazade", color: p.color, mark: p.mark, depth: 16 }), cup.x, 560);
    });
  }

  // ---------------------------------------------------------------- the paper style
  // (TL.style === "paper", the owner's call of 2026-12-12): an artist's desk seen
  // from above. Every scene is a sheet of watercolour paper: the brush paints the
  // besmele, the title, each letter and "Aferin!" on it. The brush follows one
  // timeline of events per scene (travel, dip, stroke, dab, rinse), so the paint's
  // front is always under its tip and it never jumps. Sheets slide in from the
  // right and out to the left, under the palette and the water glass.
  const PAPER = TL.style === "paper";
  const SHEET = { cx: W / 2 - 60, cy: H / 2 + 6, w: 1080, h: 880 };
  const CUP = { x: 1715, y: 150 };
  // The brush is a 3D object (brush3d.js, owner 2026-12-13: "ten times more realistic").
  // Here it is posed: where the hair touches, how the handle leans, how hard it presses.
  const B3 = window.Brush3D, DIM3 = B3 ? B3.DIM : null;
  const REST = { x: 1480, y: 1036, z: 28, el: 0, az: -0.06 };   // lying on the desk below the sheet
  const SPARE = { x: 150, y: 760, az: -1.35 };                  // a second brush lying at the left
  const EL = 0.93, AZ = -0.75;           // while painting: ~53° above the paper, the handle to the upper right
  const POINT_Z = 30, POINT_EL = 0.9, POINT_AZ = 0.75;   // pointing: just over the paper, the handle down and to the right
  const HOVER = 28;                      // the tip's height just before it touches down
  const TOUCH = 0.18, LIFT = 0.18;       // s: the hair settling onto the paper, and leaving it
  const DIP = 0.85, RINSE = 1.15;        // s: into the ink and wiped on the rim; stirred in the water and tapped
  const SHUTTER = 1 / 60;                // a 180° shutter at 30 fps: the brush blurs when it moves fast
  // slow and measured, so the child sees how the letter is formed (owner, 2026-12-12)
  const STROKE_SPEED = 260;                                // px a second along a stroke (on average)
  const DAB_SECONDS = 0.45;                                // a dot pressed and lifted
  // bottles of ink, one per colour the brush paints with, in a column beside the sheet
  const INKS = ["#232A55", "#D4441C", "#1E6FC4", "#1E8A4C", "#5B3A1E", "#D9601F", "#6B4FB8", "#C9401A"]
    .map((col, i) => [col, 1715, 300 + i * 93]);
  const WC_INK = "#232A55";                         // deep indigo-black: apart from the kesra's blue
  const DEEP = { "#E4572E": "#D4441C", "#1C7CB8": "#1E6FC4", "#2A9D5B": "#1E8A4C" };   // harakat, a shade deeper
  function rgbOf(hex) { const n = parseInt(hex.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; }
  const panOf = (hex) => { const [r0, g0, b0] = rgbOf(hex);           // the mouth of that colour's bottle
    const pn = INKS.reduce((a, b) => { const [r, g, bb] = rgbOf(b[0]); const d = (r - r0) ** 2 + (g - g0) ** 2 + (bb - b0) ** 2;
      return d < a[0] ? [d, b] : a; }, [1e9, INKS[0]])[1];
    return { x: pn[1], y: pn[2], col: pn[0], i: INKS.indexOf(pn) }; };

  let deskC = null, sheetC = null, paperSheet = null;
  function desk() {
    if (deskC) return deskC;
    const c = document.createElement("canvas"); c.width = W; c.height = H;
    const g = c.getContext("2d"), r = rnd(21);
    const base = g.createLinearGradient(0, 0, W, H);
    base.addColorStop(0, "#B9895A"); base.addColorStop(1, "#9C6B40");
    g.fillStyle = base; g.fillRect(0, 0, W, H);
    for (let i = 0; i < 4; i++) { g.fillStyle = "rgba(60,35,15,0.25)"; g.fillRect(0, (i + 1) * H / 4.2 + r() * 20, W, 2); }
    for (let i = 0; i < 520; i++) {
      const y0 = r() * H, amp = 3 + r() * 10, f = 0.002 + r() * 0.006, ph = r() * 6;
      g.strokeStyle = `rgba(${r() < 0.5 ? "80,45,20" : "230,190,140"},${0.04 + 0.08 * r()})`;
      g.lineWidth = 0.6 + r() * 2.2; g.beginPath();
      for (let x = 0; x <= W; x += 24) { const y = y0 + Math.sin(x * f + ph) * amp; x ? g.lineTo(x, y) : g.moveTo(x, y); }
      g.stroke();
    }
    const vg = g.createRadialGradient(W / 2, H / 2, H * 0.4, W / 2, H / 2, H * 1.1);
    vg.addColorStop(0, "rgba(0,0,0,0)"); vg.addColorStop(1, "rgba(30,15,5,0.35)");
    g.fillStyle = vg; g.fillRect(0, 0, W, H);
    return (deskC = c);
  }
  function paper() {
    if (paperSheet) return paperSheet;
    const c = document.createElement("canvas"); c.width = W; c.height = H;
    const g = c.getContext("2d"), r = rnd(11);
    g.fillStyle = "#FBF7EC"; g.fillRect(0, 0, W, H);
    for (let i = 0; i < 140; i++) {
      const x = r() * W, y = r() * H, rr = 60 + r() * 260, gr = g.createRadialGradient(x, y, 0, x, y, rr);
      const tone = r() < 0.5 ? "214,196,160" : "255,255,250";
      gr.addColorStop(0, `rgba(${tone},${0.04 + 0.04 * r()})`); gr.addColorStop(1, `rgba(${tone},0)`);
      g.fillStyle = gr; g.fillRect(x - rr, y - rr, 2 * rr, 2 * rr);
    }
    const id = g.getImageData(0, 0, W, H), d = id.data;            // cold-pressed tooth
    for (let i = 0; i < d.length; i += 4) { const n = (r() - 0.5) * 14; d[i] += n; d[i + 1] += n; d[i + 2] += n * 0.9; }
    g.putImageData(id, 0, 0);
    g.lineCap = "round";
    for (let i = 0; i < 300; i++) {
      const x = r() * W, y = r() * H, a = r() * Math.PI, l = 8 + r() * 26;
      g.strokeStyle = `rgba(150,125,90,${0.04 + 0.06 * r()})`; g.lineWidth = 0.6 + r() * 0.6;
      g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke();
    }
    return (paperSheet = c);
  }
  let grainData = null;                              // the paper's tooth, for granulation
  function grainAt(x, y) {
    if (!grainData) grainData = paper().getContext("2d").getImageData(0, 0, W, H).data;
    x = Math.max(0, Math.min(W - 1, x | 0)); y = Math.max(0, Math.min(H - 1, y | 0));
    return grainData[(y * W + x) * 4] / 255;
  }
  function sheet() {
    if (sheetC) return sheetC;
    const { w, h } = SHEET, c = document.createElement("canvas"); c.width = w; c.height = h;
    const g = c.getContext("2d"), r = rnd(5);
    g.beginPath();                                   // a deckled edge
    const edge = (x, y) => [x + (r() - 0.5) * 7, y + (r() - 0.5) * 7];
    g.moveTo(...edge(6, 6));
    for (let x = 6; x <= w - 6; x += 9) g.lineTo(...edge(x, 6));
    for (let y = 6; y <= h - 6; y += 9) g.lineTo(...edge(w - 6, y));
    for (let x = w - 6; x >= 6; x -= 9) g.lineTo(...edge(x, h - 6));
    for (let y = h - 6; y >= 6; y -= 9) g.lineTo(...edge(6, y));
    g.closePath(); g.save(); g.clip();
    g.drawImage(paper(), -(SHEET.cx - w / 2), -(SHEET.cy - h / 2));
    g.restore();
    return (sheetC = c);
  }
  // what each scene paints: pieces of text, each with its font, colours and place
  const BESMELE_TEXT = "بِسْمِ اللّٰهِ الرَّحْمٰنِ الرَّحِيمِ";
  // ---- numbers (owner, 2026-12-19): the numeral, then one dot per unit in a pencilled
  // ten-frame, two rows of five; from 11 on, the first ten-frame arrives full
  const TF = { S: 92, r: 31, y1: 64, y2: 268 };            // slot pitch, dot radius, each frame's top row (from cy)
  function tenFrameSlots(frame) {
    const out = [];
    for (let row = 0; row < 2; row++) for (let col = 0; col < 5; col++)
      out.push({ x: SHEET.cx + (col - 2) * TF.S, y: SHEET.cy + (frame ? TF.y2 : TF.y1) + row * TF.S });
    return out;
  }
  /** A sprite whose shape is a set of circles, not text (chanMask draws the circles). */
  function dotSprite(circles, key) {
    const pad = 28, x0 = Math.min(...circles.map((c) => c.x - c.r)) - pad, y0 = Math.min(...circles.map((c) => c.y - c.r)) - pad;
    const x1 = Math.max(...circles.map((c) => c.x + c.r)) + pad, y1 = Math.max(...circles.map((c) => c.y + c.r)) + pad;
    const c = document.createElement("canvas"); c.width = Math.ceil(x1 - x0); c.height = Math.ceil(y1 - y0);
    const shape = circles.map((q) => ({ x: q.x - x0, y: q.y - y0, r: q.r }));
    return { sp: { c, ax: c.width / 2, ay: c.height / 2, inkW: c.width, inkH: c.height, text: `dots:${key}`, font: "dots",
                   markless: null, dir: "ltr", ox: 0, oy: 0, depth: 0, shape },
             x: x0 + c.width / 2, y: y0 + c.height / 2 };
  }
  function numberPieces(sc) {
    const col = sc.rim, out = [];
    const sp = clay(sc.text, { font: "900 300px Nunito", color: col, depth: 0 });
    out.push({ sp, body: col, mark: null, x: SHEET.cx, y: SHEET.cy - 205, byX: true });
    const pre = sc.pre || 0, fresh = sc.count - pre;
    const slots = (frame, n) => tenFrameSlots(frame).slice(0, n).map((q) => ({ ...q, r: TF.r }));
    if (pre) {
      const d = dotSprite(slots(0, pre), `${sc.text}|pre|${col}`);
      out.push({ ...d, body: col, mark: null, byX: true, done: true,
                 plan: [{ kind: "dot", path: d.sp.shape.map((q, i) => [q.x, q.y, q.r, i ? 1 : 0]), len: 0, t0: 0, t1: 1,
                          _dabs: d.sp.shape.map((q) => ({ c: [q.x, q.y], rad: q.r })) }] });
    }
    if (fresh > 0) {
      const d = dotSprite(slots(pre ? 1 : 0, fresh), `${sc.text}|new|${col}`);
      // one dab after another, the brush hopping slot to slot: a hand dotting, 2.5 a second
      out.push({ ...d, body: col, mark: null, byX: true,
                 plan: [{ kind: "dot", path: d.sp.shape.map((q, i) => [q.x, q.y, q.r, i ? 1 : 0]), len: 0, t0: 0, t1: 1, dabTime: 0.4,
                          _dabs: d.sp.shape.map((q) => ({ c: [q.x, q.y], rad: q.r })) }] });
    }
    return out;
  }
  function piecesOf(sc) {
    if (sc._pieces) return sc._pieces;
    let out = [];
    if (sc.type === "letter" && sc.count) {
      out = numberPieces(sc);
    } else if (sc.type === "letter" && sc.mark && typeof sc.mark === "object") {
      // ders 5: a word with different harakat, each in its own colour: the body and its dots
      // first, then the harakat colour by colour, right to left within a colour
      let size = 560;
      const make = (z) => clay(sc.text, { color: WC_INK, mark: sc.mark, depth: 0, font: `700 ${z}px Scheherazade` });
      if (make(size).inkW > 860) size = Math.floor(size * 860 / make(size).inkW);
      if (make(size).inkH > 690) size = Math.floor(size * 690 / make(size).inkH);      // وَطُبِعَ: a damme over a stem, a kesra under a dot
      const sp = make(size), at = { x: SHEET.cx, y: SHEET.cy + (make(size).inkH > 600 ? -12 : 20) };
      out = [{ sp: { ...sp, font: sp.markless, markless: null }, body: WC_INK, mark: null, ...at, byX: false }];
      for (const [h, col] of Object.entries(sc.mark)) {
        const m = document.createElement("canvas"); m.width = sp.c.width; m.height = sp.c.height;
        const g = m.getContext("2d"); g.font = sp.font.replace("Scheherazade", HAREKE_FONT[h]); g.direction = "rtl"; g.textAlign = "left"; g.fillStyle = "#fff";
        g.fillText(sc.text, sp.ox, sp.oy);
        out.push({ sp: { ...sp, markless: null, mask: m, text: `${sc.text}|${h}`, asMark: true }, body: DEEP[col] || col, mark: null, ...at, byX: true });
      }
    } else if (sc.type === "letter") {
      const mark = sc.mark ? DEEP[sc.mark] || sc.mark : null;
      const opts = { color: sc.mark ? WC_INK : sc.rim, mark: sc.mark, depth: 0 };
      let size = 560;                                 // one size for every letter: harakat all alike
      const probe = clay(sc.text, { ...opts, font: `700 ${size}px Scheherazade` });
      if (probe.inkW > 860) size = Math.floor(size * 860 / probe.inkW);
      let tall = false;
      if (sc.said) {                                  // a word: its harakat and bowls inside the sheet too (فَتَحَ hung over the edge)
        const h = clay(sc.text, { ...opts, font: `700 ${size}px Scheherazade` }).inkH;
        if (h > 700) { size = Math.floor(size * 700 / h); tall = true; }
      }
      out = [{ sp: clay(sc.text, { ...opts, font: `700 ${size}px Scheherazade` }), body: sc.mark ? WC_INK : sc.rim,
               mark, x: SHEET.cx, y: SHEET.cy + (tall ? -14 : 20), byX: false }];
    } else if (sc.type === "triple") {
      // ders 3 and 5: three letters side by side, right to left, already in ink (the child
      // knows them from ders 1); the brush paints what is new, each letter's hareke
      const cell = 330, texts = sc.forms.map((f) => f.text);
      const make = (txt, i, size) => clay(txt, { color: WC_INK, mark: sc.forms[i].mark, depth: 0, font: `700 ${size}px Scheherazade` });
      const wide = Math.max(...texts.map((txt, i) => make(txt, i, 400).inkW));
      const size = Math.min(400, Math.floor(400 * 292 / wide));
      out = texts.map((txt, i) => {
        const sp = Object.assign(make(txt, i, size), { small: true }), plan = paintPlan(sp, false);
        // one baseline for all three: a sprite's middle moves with its mark
        return { sp, plan, body: WC_INK, mark: DEEP[sc.forms[i].mark] || sc.forms[i].mark, pre: plan.map((st) => st.kind !== "mark"),
                 x: SHEET.cx + (1 - i) * cell, y: SHEET.cy + 70 + sp.ay - sp.oy };
      });
    } else if (sc.type === "words") {
      // ders 2: the letter at the right, painted whole; at the left three words one under
      // another, in ink but for this letter, which the brush adds where it stands
      const one = clay(sc.letter, { color: sc.rim, depth: 0, font: "700 330px Scheherazade" });
      out = [{ sp: one, body: sc.rim, mark: null, x: SHEET.cx + 330, y: SHEET.cy + 40 + one.ay - one.oy, byX: false }];
      const wide = Math.max(...sc.words.map((w) => wordParts(w, 200).sp.inkW));
      const size = Math.min(212, Math.floor(200 * 560 / wide));
      sc._parts = sc.words.map((w) => wordParts(w, size));
      sc._parts.forEach((pt, k) => {
        const x = SHEET.cx - 205, y = SHEET.cy - 238 + k * 256 + pt.sp.ay - pt.sp.oy;
        const plan = paintPlan(pt.rest, true);
        out.push({ sp: pt.rest, plan, body: WC_INK, mark: null, x, y, done: true });
        out.push({ sp: pt.letter, body: sc.rim, mark: null, x, y, byX: false, word: k });
      });
    } else if (sc.type === "besmele") {
      // its harakat in their own channel: traced as strokes, never dabbed round (a round
      // kasra under ح would read الرَّجيم, "the accursed")
      out = [{ sp: clay(BESMELE_TEXT, { font: "700 92px Scheherazade", color: "#5B3A1E", mark: "#5B3A1E", depth: 0 }), body: "#5B3A1E",
               mark: "#5B3A1E", x: SHEET.cx, y: SHEET.cy - 10, byX: true }];
    } else if (sc.type === "title") {
      out = [{ sp: clay(sc.heading || "Elif-Ba", { font: "900 200px Nunito", color: "#D9601F", depth: 0 }), body: "#D9601F", mark: null,
               x: SHEET.cx, y: SHEET.cy - 70, byX: true },
             // the numbers' "1 tot 20" larger and heavier: at 84 px the 1's flag melted into the paint and it read as a J
             { sp: clay(sc.subtitle, { font: sc.heading ? "900 124px Nunito" : "800 84px Nunito", color: "#6B4FB8", depth: 0 }), body: "#6B4FB8", mark: null,
               x: SHEET.cx, y: SHEET.cy + 120, byX: true }];
    } else if (sc.type === "outro") {
      const cheer = (z) => clay(sc.cheer || "Aferin!", { font: `900 ${z}px Nunito`, color: "#C9401A", depth: 0 });
      const zf = Math.min(220, Math.floor(220 * 900 / cheer(220).inkW));      // "Well done!" ran over both edges of the sheet
      out = [{ sp: cheer(zf), body: "#C9401A", mark: null,
               x: SHEET.cx, y: SHEET.cy, byX: true }];
    }
    for (const pc of out) if (!pc.plan) pc.plan = paintPlan(pc.sp, pc.byX);
    return (sc._pieces = out);
  }
  /** The brush's whole performance for one scene: a list of timed events. */
  const sstep = (a, b, x) => { const k = clamp((x - a) / (b - a)); return k * k * (3 - 2 * k); };
  const minJerk = (k) => k * k * k * (10 - 15 * k + 6 * k * k);      // how a hand reaches: smooth start and stop
  /** When the brush reaches each point of a stroke, as fractions of the stroke: a hand slows
   *  in curves (the two-thirds power law: speed ~ curvature^-1/3), eases in and out at the
   *  ends, and lifts over a gap rather than jumping. */
  function strokeTiming(pts) {
    const n = pts.length, acc = [0];
    for (let i = 1; i < n; i++) acc.push(acc[i - 1] + (pts[i][3] ? 0 : Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])));
    const total = acc[n - 1] || 1, tt = [0];
    for (let i = 1; i < n; i++) {
      if (pts[i][3]) { tt.push(tt[i - 1] + 18 + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) * 0.5); continue; }
      const i0 = Math.max(0, i - 5), i1 = Math.min(n - 1, i + 5);
      const a0 = Math.atan2(pts[i][1] - pts[i0][1], pts[i][0] - pts[i0][0]), a1 = Math.atan2(pts[i1][1] - pts[i][1], pts[i1][0] - pts[i][0]);
      let da = Math.abs(a1 - a0); if (da > Math.PI) da = 2 * Math.PI - da;
      const kappa = da / Math.max(1, acc[i1] - acc[i0]) + 1 / 260;
      const v = Math.pow(kappa, -1 / 3) * (0.35 + 0.65 * sstep(0, 34, acc[i]) * sstep(0, 34, total - acc[i]));
      tt.push(tt[i - 1] + (acc[i] - acc[i - 1]) / v);
    }
    const end = tt[n - 1] || 1;
    return tt.map((x) => x / end);
  }
  /** A thinned glyph's stroke is one long run plus little side branches (spurs) where
   *  the skeleton forks. The brush follows the main run only, in writing order; a spur's
   *  paint appears when the brush passes its nearest point, since the pressed hair covers
   *  it there. ``reveal[i]``: the fraction of the stroke's time when point i is painted. */
  function runOf(st) {
    if (st._run) return st._run;
    const pts = st.path, n = pts.length, runs = [];
    let a = 0;
    for (let i = 1; i <= n; i++) if (i === n || pts[i][3]) { runs.push([a, i - 1]); a = i; }
    const lenOf = ([i0, i1]) => { let l = 0; for (let i = i0 + 1; i <= i1; i++) l += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); return l; };
    const lens = runs.map(lenOf), longest = lens.indexOf(Math.max(...lens));
    const mi = lens[0] >= 0.5 * lens[longest] ? 0 : longest;
    const [i0, i1] = runs[mi];
    const main = pts.slice(i0, i1 + 1).map((q, k) => (k ? [q[0], q[1], q[2], 0] : [q[0], q[1], q[2], 0]));
    const cum = strokeTiming(main);
    const reveal = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      if (i >= i0 && i <= i1) { reveal[i] = cum[i - i0]; continue; }
      let best = 0, bd = 1e18;
      for (let j = i0; j <= i1; j++) { const d = (pts[j][0] - pts[i][0]) ** 2 + (pts[j][1] - pts[i][1]) ** 2; if (d < bd) { bd = d; best = j; } }
      reveal[i] = cum[best - i0];
    }
    return (st._run = { main, cum, reveal, len: lens[mi], i0 });
  }
  /** Where the brush presses for a dot component: once, or twice when two dots touch at
   *  this size (ت's pair is one component): left one first, each with its own radius. */
  function dabsOf(st) {
    if (st._dabs) return st._dabs;
    const pts = st.path, n = pts.length, rMax = Math.max(...pts.map((q) => q[2]));
    // k dots: the skeleton's points clustered around k centres (farthest-point start,
    // then k-means), each dab as wide as its own points reach
    const cluster = (k) => {
      let cs = [[pts[(n / 2) | 0][0], pts[(n / 2) | 0][1]]];
      while (cs.length < k) {
        let best = pts[0], bd = -1;
        for (const p of pts) {
          const d = Math.min(...cs.map((c) => (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2));
          if (d > bd) { bd = d; best = p; }
        }
        cs.push([best[0], best[1]]);
      }
      let lab = [];
      for (let it = 0; it < 12; it++) {
        lab = pts.map((p) => { let b = 0, bd = 1e18; cs.forEach((c, j) => { const d = (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2; if (d < bd) { bd = d; b = j; } }); return b; });
        cs = cs.map((c, j) => { const m = pts.filter((_, i) => lab[i] === j); return m.length ? [m.reduce((s, p) => s + p[0], 0) / m.length, m.reduce((s, p) => s + p[1], 0) / m.length] : c; });
      }
      return cs.map((c, j) => ({ c, rad: Math.max(...pts.filter((_, i) => lab[i] === j).map((q) => Math.hypot(q[0] - c[0], q[1] - c[1]) + q[2])) }));
    };
    // one dot, or two when a pair touches at this size (ت's pair is one component; ث's
    // third dot stays apart, and paintPlan keeps it even when it thins away)
    const out = st.pair || (st.len > 1.2 * rMax && n >= 8) ? cluster(2) : cluster(1);
    // stacked: the top one first; side by side: the left one first (two hands did so)
    out.sort((a, b) => (Math.abs(a.c[1] - b.c[1]) > Math.max(a.rad, b.rad) ? a.c[1] - b.c[1] : a.c[0] - b.c[0]));
    return (st._dabs = out);
  }
  /** Pressed, not drawn: a dot or a touching pair. A long small part (the inner stroke
   *  of ك) is written as a stroke. */
  const isDab = (st) => st.kind === "dot" && st.len <= 4.5 * Math.max(...st.path.map((q) => q[2]));
  const hoverAt = (x, y, z = HOVER) => ({ x, y, z, el: EL, az: AZ });
  /** Sheets that arrive already painted while the brush rests: painting them in their
   *  short scenes would mean a brush in fast-forward (the title ran at 10x), and nothing
   *  in this style may move faster than a hand. Only letters are painted on screen. */
  const PREPAINTED = new Set(["besmele", "title", "outro"]);
  function brushPlan(sc) {
    if (sc._brush) return sc._brush;
    const pieces = piecesOf(sc);
    const i = paperScenes.indexOf(sc), prev = i > 0 ? brushPlan(paperScenes[i - 1]) : null;
    if (PREPAINTED.has(sc.type)) {
      const ev = [{ type: "rest", dur: 0, t0: sc.start, t1: sc.start }];
      return (sc._brush = { ev, end: sc.start, natural: 0, endColor: prev ? prev.endColor : null, startColor: prev ? prev.endColor : null });
    }
    if (sc.type === "words") return (sc._brush = planWords(sc, prev));
    const ev = [];
    let pose = { ...REST }, color = prev ? prev.endColor : null;
    const travel = (to) => {
      const d = Math.hypot(to.x - pose.x, to.y - pose.y) + Math.abs(to.z - pose.z);
      ev.push({ type: "travel", from: pose, to, dur: 0.18 + 0.1 * Math.log2(1 + d / 50) }); pose = to;   // Fitts: a reach takes log-distance time
    };
    let first = true;
    pieces.forEach((pc, pi) => {
      if (pc.done) return;                          // arrives painted (a full ten-frame)
      pc.plan.forEach((st, si) => {
        if (pc.pre && pc.pre[si]) return;           // this stroke arrives painted
        const col = st.kind === "mark" ? pc.mark : pc.body;
        if (col !== color || first) {
          if (color && col !== color && !first) {          // a new colour within a letter: rinse first
            const over = hoverAt(CUP.x, CUP.y + 20, DIM3.glass.h + 40), rim = rimOf();
            travel(over); ev.push({ type: "rinse", color, dur: RINSE });
            pose = { x: rim.x, y: rim.y, z: DIM3.glass.h + 14, el: 1.0 + (EL - 1.0) * 0.5, az: AZ };   // just over the rim it was tapped on
          }
          const pan = panOf(col), over = hoverAt(pan.x, pan.y, DIM3.bottle.top + 40);
          travel(over); ev.push({ type: "dip", at: pan, color: col, dur: DIP }); pose = over;
          color = col; first = false;
        }
        const scr = (q) => ({ x: pc.x - pc.sp.ax + q[0], y: pc.y - pc.sp.ay + q[1] });
        const dab = isDab(st);                       // harakat are always strokes, never round dabs
        const run = dab ? null : runOf(st), path = dab ? st.path : run.main;
        const dabs = dab ? dabsOf(st) : null;
        const a = scr(dab ? dabs[0].c : path[0]);
        travel(hoverAt(a.x, a.y));
        ev.push({ type: dab ? "dab" : "stroke", piece: pi, stroke: si, color: col,
                  dur: dab ? dabs.length * (st.dabTime || TOUCH + LIFT + DAB_SECONDS) : TOUCH + LIFT + Math.max(0.5, run.len / STROKE_SPEED) });
        const b = scr(dab ? dabs[dabs.length - 1].c : path[path.length - 1]);
        pose = hoverAt(b.x, b.y);
      });
    });
    travel({ ...REST });
    ev.push({ type: "rest", dur: 0 });
    // fit the performance into the scene's window, speeding it up if it would not fit
    let w0, w1;
    if (sc.type === "letter" || sc.type === "triple") { w0 = sc.paint ? sc.paint[0] : sc.start + 0.6; w1 = sc.paint ? sc.paint[1] : sc.start + 8.6; }
    else if (sc.type === "besmele") { w0 = sc.start + 0.4; w1 = sc.end - 0.6; }
    else if (sc.type === "title") { w0 = sc.start + 0.55; w1 = sc.end - 0.25; }
    else { w0 = sc.start + 0.6; w1 = sc.start + 4.2; }
    const natural = ev.reduce((a, e) => a + e.dur, 0);
    const k = Math.min(1, (w1 - w0) / natural);
    let t = w0;
    for (const e of ev) { e.t0 = t; t += e.dur * k; e.t1 = t; }
    const pts = sc.said && pieces[0] && pieces[0].plan.points;
    if (pts) t = pointAlong(sc, ev, pieces[0], pts);
    if (sc.type === "triple") t = pointForms(sc, ev, pieces);
    return (sc._brush = { ev, end: t, natural, endColor: color, startColor: prev ? prev.endColor : null });
  }
  /** Owner, 2026-12-19: while a word is said syllable by syllable, "point with the brush
   *  at where you are", so the child knows where to look. The brush stays over the sheet
   *  after its last stroke instead of going home; at each syllable it is under that
   *  letter (from below, the harakat are above), its handle turned down and away so it
   *  hides nothing; in the pause it waits under the first letter; after the second
   *  hearing it goes home. Returns when it is back at rest. */
  function pointAlong(sc, ev, pc, pts) {
    while (ev.length && ev[ev.length - 1].type !== "stroke" && ev[ev.length - 1].type !== "dab") ev.pop();
    const at = pts.map(([x, y]) => ({ x: pc.x - pc.sp.ax + x, y: pc.y - pc.sp.ay + y, z: POINT_Z, el: POINT_EL, az: POINT_AZ }));
    const last = ev[ev.length - 1];
    let pose = last ? hoverAt(...(() => { const lp = sc._pieces[last.piece], st = lp.plan[last.stroke], q = isDab(st) ? dabsOf(st).slice(-1)[0].c : runOf(st).main.slice(-1)[0];
      return [lp.x - lp.sp.ax + q[0], lp.y - lp.sp.ay + q[1]]; })()) : { ...REST };
    let t = last ? last.t1 : sc.start;
    const hold = (until) => { if (until > t + 1e-3) { ev.push({ type: "hold", at: pose, dur: until - t, t0: t, t1: until }); t = until; } };
    const move = (to, arrive, d) => {
      const t0 = Math.max(t, arrive - d), t1 = Math.max(t0 + 0.12, arrive);
      hold(t0); ev.push({ type: "travel", from: pose, to, dur: t1 - t0, t0, t1 }); pose = to; t = t1;
    };
    const hearings = beatsIn("letter", sc.start, sc.end + 0.01);
    hearings.forEach((h, hi) => {
      sc.said.forEach((o, j) => move(at[j], h.t + o - 0.04, j ? Math.min(0.24, 0.95 * (o - sc.said[j - 1])) : 0.38));   // spoken whole, the syllables follow quickly
      const end = h.t + h.dur;
      if (hi < hearings.length - 1) move(at[0], end + 0.9, 0.5);        // ready under the first letter
      else move({ ...REST }, end + 0.75, 0.6);
    });
    ev.push({ type: "rest", dur: 0, t0: t, t1: t });
    return t;
  }
  /** ders 2's sheet: the letter alone, then in each word; after each word the brush stands
   *  under its letters in turn while they are named (``sc.spell``). ``sc.segs`` says when the
   *  brush sets out for each of the four paintings; how long each takes (``groups``) follows
   *  from the geometry alone, so paint_times.py can measure it before the storyboard is timed. */
  function planWords(sc, prev) {
    const pieces = piecesOf(sc), ev = [], groups = [], col = sc.rim;
    let pose = { ...REST }, t = sc.segs ? sc.segs[0] : sc.start;
    const add = (e) => { e.t0 = t; t += e.dur; e.t1 = t; ev.push(e); };
    const travel = (to, dur) => { const d = Math.hypot(to.x - pose.x, to.y - pose.y) + Math.abs(to.z - pose.z);
      add({ type: "travel", from: pose, to, dur: dur || 0.18 + 0.1 * Math.log2(1 + d / 50) }); pose = to; };
    const wait = (until) => { if (until > t + 1e-3) add({ type: "hold", at: pose, dur: until - t }); };
    const painted = pieces.map((pc, pi) => [pc, pi]).filter(([pc]) => !pc.done);
    painted.forEach(([pc, pi], g) => {
      if (sc.segs && ev.length) wait(sc.segs[g]);
      const t0 = t, scr = (q) => ({ x: pc.x - pc.sp.ax + q[0], y: pc.y - pc.sp.ay + q[1] });
      if (!g) { const pan = panOf(col), over = hoverAt(pan.x, pan.y, DIM3.bottle.top + 40); travel(over); add({ type: "dip", at: pan, color: col, dur: DIP }); }
      pc.plan.forEach((st, si) => {
        const dab = isDab(st), run = dab ? null : runOf(st), dabs = dab ? dabsOf(st) : null;
        const a = scr(dab ? dabs[0].c : run.main[0]), b = scr(dab ? dabs[dabs.length - 1].c : run.main[run.main.length - 1]);
        travel(hoverAt(a.x, a.y));
        // a short joint is a short stroke: half a second at least was for a whole mark
        add({ type: dab ? "dab" : "stroke", piece: pi, stroke: si, color: col,
              dur: dab ? dabs.length * (TOUCH + LIFT + DAB_SECONDS) : TOUCH + LIFT + Math.max(0.3, run.len / STROKE_SPEED) });
        pose = hoverAt(b.x, b.y);
      });
      groups.push(+(t - t0).toFixed(3));
      if (!g) return;
      const pts = wordPoints(sc, pc);
      pts.forEach((q, i) => {
        const to = { ...q, z: POINT_Z, el: POINT_EL, az: POINT_AZ }, at = sc.spell ? sc.spell[g - 1][i][0] - 0.04 : 0, d = i ? 0.26 : 0.4;
        if (sc.spell) wait(at - d);
        travel(to, sc.spell ? Math.max(0.12, at - t) : d);
      });
      if (sc.spell) wait(sc.spell[g - 1][pts.length - 1][1] + 0.1);
    });
    const last = [...ev].reverse().find((e) => e.type === "stroke" || e.type === "dab");
    travel({ ...REST });
    add({ type: "rest", dur: 0 });
    return { ev, end: t, natural: groups.reduce((a, b) => a + b, 0), groups, endColor: col, startColor: prev ? prev.endColor : null };
  }
  /** Under each letter of a word, clear of its dots and bowls. */
  function wordPoints(sc, pc) {
    const pt = sc._parts[pc.word], mk = maskOf(pt.sp, pt.sp.font), out = [];
    pt.xs.forEach(([a, b], i) => {
      const cx = (a + b) / 2, half = 0.3 * (b - a);
      let low = 0;
      for (let y = 0; y < mk.h; y++) for (let x = Math.max(0, Math.round((cx - half) * PLAN_SCALE)); x <= Math.min(mk.w - 1, Math.round((cx + half) * PLAN_SCALE)); x++)
        if (mk.m[y * mk.w + x]) low = Math.max(low, y);
      out.push({ x: pc.x - pc.sp.ax + cx, y: pc.y - pc.sp.ay + low / PLAN_SCALE + 34 });
    });
    return out;
  }
  /** The same for three forms side by side: each was said as its hareke was painted; when
   *  they are said again in a row, the brush stands under each in turn. */
  function pointForms(sc, ev, pieces) {
    while (ev.length && ev[ev.length - 1].type !== "stroke" && ev[ev.length - 1].type !== "dab") ev.pop();
    const at = pieces.map((pc) => ({ x: pc.x, y: pc.y - pc.sp.ay + 28 + pc.sp.inkH + POINT_BELOW * 0.7, z: POINT_Z, el: POINT_EL, az: POINT_AZ }));
    const last = ev[ev.length - 1], q = runOf(pieces[last.piece].plan[last.stroke]).main.slice(-1)[0], pc = pieces[last.piece];
    let pose = hoverAt(pc.x - pc.sp.ax + q[0], pc.y - pc.sp.ay + q[1]), t = last.t1;
    const move = (to, arrive, d) => {
      const t0 = Math.max(t, arrive - d), t1 = Math.max(t0 + 0.12, arrive);
      if (t0 > t + 1e-3) ev.push({ type: "hold", at: pose, dur: t0 - t, t0: t, t1: t0 });
      ev.push({ type: "travel", from: pose, to, dur: t1 - t0, t0, t1 }); pose = to; t = t1;
    };
    const again = [0, 1, 2].map((k) => beatsIn(`form:${k}`, sc.start, sc.end + 0.01)[1]);
    if (again.every(Boolean)) {
      move(at[0], Math.max(last.t1 + 1.1, again[0].t - 0.6), 0.7);
      again.forEach((b, k) => { if (k) move(at[k], b.t - 0.04, 0.3); });
      t = Math.max(t, again[2].t + again[2].dur + 0.15);
      ev.push({ type: "hold", at: pose, dur: t - ev[ev.length - 1].t1, t0: ev[ev.length - 1].t1, t1: t });
    }
    move({ ...REST }, t + 0.6, 0.6);
    ev.push({ type: "rest", dur: 0, t0: t, t1: t });
    return t;
  }
  const axisOf = (el, az, lead) => {
    let x = Math.cos(el) * Math.cos(az), y = Math.cos(el) * Math.sin(az), z = Math.sin(el);
    if (lead) { x += lead.x; y += lead.y; }
    const l = Math.hypot(x, y, z); return { x: x / l, y: y / l, z: z / l };
  };
  // a living hand is never still: a slow, small sway of the handle
  const sway = (t) => ({ el: 0.010 * Math.sin(t * 2.3 + 1) + 0.006 * Math.sin(t * 5.9), az: 0.014 * Math.sin(t * 1.7) + 0.007 * Math.sin(t * 4.3 + 2) });
  const pressFor = (halfW) => clamp((halfW - 0.9 * DIM3.R) / (1.5 * DIM3.R), 0.12, 1);
  function restPose(paint, load) {
    return { tip: { x: REST.x, y: REST.y, z: REST.z }, axis: axisOf(REST.el, REST.az), drag: { x: 0, y: 0 }, press: 0,
             halfW: DIM3.R, floor: -1e9, paint, load, wet: paint ? 1 : 0.3, dip: null, stir: null };
  }
  /** At time t: each stroke's painted fraction, when each part was painted (for the wet
   *  shine), and the brush's pose for the 3D layer. */
  // ---- the hair is flexible (owner, 2026-12-13: "the brush must trail along, flexibly").
  // Its tip is a damped spring on the ferrule, simulated once per scene at 240 Hz (so
  // every frame stays a pure function of time). In the air the hair lags when the hand
  // accelerates and swings through when it stops; on the paper friction pulls it behind
  // the motion, and it comes round a bend late, the way wet hair is dragged.
  const FLEX = { dt: 1 / 240, w: 2 * Math.PI * 4.2, zeta: 0.3, inertia: 1.4, wc: 2 * Math.PI * 2.4, lag: 0.17, max: 90 };
  function flexOf(sc) {
    if (sc._flex) return sc._flex;
    const plan = brushPlan(sc), t0 = sc.start, t1 = Math.max(plan.end, sc.start) + 1.2;
    const n = Math.ceil((t1 - t0) / FLEX.dt) + 1, hx = new Float32Array(n), hy = new Float32Array(n);
    let x = 0, y = 0, vx = 0, vy = 0, px = null, py = null, ux = 0, uy = 0, ax = 0, ay = 0;
    for (let i = 0; i < n; i++) {
      const t = t0 + i * FLEX.dt, pose = brushAt(sc, t, true).pose, tip = pose.tip;
      const nux = px === null ? 0 : (tip.x - px) / FLEX.dt, nuy = py === null ? 0 : (tip.y - py) / FLEX.dt;
      const k = 1 - Math.exp(-FLEX.dt / 0.03);                       // the hand's acceleration, smoothed
      ax += k * ((nux - ux) / FLEX.dt - ax); ay += k * ((nuy - uy) / FLEX.dt - ay);
      ux = nux; uy = nuy; px = tip.x; py = tip.y;
      const c = sstep(0.03, 0.2, pose.press) * (tip.z < pose.floor + 3 ? 1 : 0);   // how much it is held by the paper
      let tx = -ux * FLEX.lag, ty = -uy * FLEX.lag;                   // on paper: trail behind the motion
      const tl = Math.hypot(tx, ty); if (tl > FLEX.max) { tx *= FLEX.max / tl; ty *= FLEX.max / tl; }
      const W = FLEX.w, Wc = FLEX.wc;
      const fx = (1 - c) * (-W * W * x - 2 * FLEX.zeta * W * vx - FLEX.inertia * ax) + c * (Wc * Wc * (tx - x) - 2 * Wc * vx);
      const fy = (1 - c) * (-W * W * y - 2 * FLEX.zeta * W * vy - FLEX.inertia * ay) + c * (Wc * Wc * (ty - y) - 2 * Wc * vy);
      vx += fx * FLEX.dt; vy += fy * FLEX.dt; x += vx * FLEX.dt; y += vy * FLEX.dt;
      const l = Math.hypot(x, y); if (l > FLEX.max) { x *= FLEX.max / l; y *= FLEX.max / l; }
      hx[i] = x; hy[i] = y;
    }
    return (sc._flex = { t0, hx, hy, n });
  }
  function flexAt(sc, t) {
    const f = flexOf(sc), u = (t - f.t0) / FLEX.dt;
    if (u <= 0) return { x: 0, y: 0 };
    const i = Math.min(f.n - 2, Math.floor(u)), k = Math.min(1, u - i);
    return { x: lerp(f.hx[i], f.hx[i + 1], k), y: lerp(f.hy[i], f.hy[i + 1], k) };
  }
  function brushAt(sc, t, raw = false) {
    const plan = brushPlan(sc), { ev } = plan, pieces = piecesOf(sc);
    if (PREPAINTED.has(sc.type))
      return { fr: pieces.map((pc) => pc.plan.map(() => 1)), wet: null, pose: restPose(plan.startColor, plan.startColor ? 0.7 : 0) };
    const fr = pieces.map((pc) => pc.plan.map((st, si) => (pc.pre && pc.pre[si] ? 1 : 0)));
    const wet = pieces.map((pc) => pc.plan.map(() => null));
    let paint = plan.startColor, load = plan.startColor ? 0.7 : 0;
    let pose = restPose(paint, load);
    for (const e of ev) {
      const span = Math.max(1e-6, e.t1 - e.t0);
      if (e.type === "stroke" || e.type === "dab") {
        const fT = TOUCH / e.dur, fL = LIFT / e.dur;
        wet[e.piece][e.stroke] = { t0m: e.t0 + fT * span, t1m: e.t1 - fL * span, dab: e.type === "dab" };
        if (t >= e.t1) fr[e.piece][e.stroke] = 1;
      }
      if (t >= e.t1 && e !== ev[ev.length - 1]) {               // a finished event leaves its mark on the hair
        if (e.type === "dip") { paint = e.color; load = 1; }
        else if (e.type === "rinse") load = 0;
        else if (e.type === "stroke" || e.type === "dab") load = Math.max(0.55, load - 0.06);
        continue;
      }
      if (t < e.t0) { pose = e.type === "travel" ? poseOfTravel(e, 0, paint, load) : pose; break; }
      const k = clamp((t - e.t0) / span);
      if (e.type === "travel") pose = poseOfTravel(e, k, paint, load);
      else if (e.type === "dip") { pose = poseOfDip(e, k, paint, load); }
      else if (e.type === "rinse") pose = poseOfRinse(e, k, t, paint, load);
      else if (e.type === "hold") pose = poseOfTravel({ from: e.at, to: e.at }, 1, paint, load);
      else if (e.type === "stroke" || e.type === "dab") {
        const r = poseOfStroke(pieces[e.piece], e, k, paint, load);
        fr[e.piece][e.stroke] = r.frac; pose = r.pose;
      } else pose = restPose(paint, load);
      break;
    }
    const sw = sway(t);
    if (pose.axis.z > 0.2) {                                    // not when it lies on the desk
      const el = Math.asin(clamp(pose.axis.z, -1, 1)) + sw.el, az = Math.atan2(pose.axis.y, pose.axis.x) + sw.az;
      pose.axis = axisOf(el, az);
    }
    if (!raw) {                                                  // where the flexible hair actually is
      const h = flexAt(sc, t), L = Math.hypot(h.x, h.y);
      pose.bend = h;
      if (pose.press > 0.02 && !pose.splay) {
        if (L > 0.5) pose.drag = { x: h.x / L, y: h.y / L };
        pose.trail = clamp(L / 26);
      }
    }
    return { fr, wet, pose };
  }
  function poseOfTravel(e, k, paint, load) {
    const m = minJerk(k), f = e.from, to = e.to;
    const dxy = Math.hypot(to.x - f.x, to.y - f.y);
    const arc = clamp(dxy * 0.16, 6, 150) * Math.sin(Math.PI * k);
    const elK = f.el === 0 ? minJerk(clamp(k / 0.55)) : to.el === 0 ? minJerk(clamp((k - 0.45) / 0.55)) : m;
    const el = lerp(f.el, to.el, elK), az = lerp(f.az, to.az, elK);
    const v = dxy > 1 ? { x: (to.x - f.x) / dxy, y: (to.y - f.y) / dxy } : { x: 0, y: 0 };
    const lead = el > 0.3 ? { x: v.x * 0.16 * Math.sin(Math.PI * k), y: v.y * 0.16 * Math.sin(Math.PI * k) } : null;
    return { tip: { x: lerp(f.x, to.x, m), y: lerp(f.y, to.y, m), z: lerp(f.z, to.z, m) + arc }, axis: axisOf(el, az, lead),
             drag: { x: -v.x, y: -v.y }, press: 0, halfW: DIM3.R, floor: -1e9, paint, load, wet: paint ? 1 : 0.3, dip: null, stir: null };
  }
  function poseOfDip(e, k, paint, load) {
    const b = DIM3.bottle, at = e.at, hand = axisOf(0, AZ);           // the rim on the handle's side
    let x = at.x, y = at.y, z, el = EL, press = 0, floor = -1e9, drag = { x: -hand.x, y: -hand.y };
    if (k < 0.3) { const u = minJerk(k / 0.3); z = lerp(b.top + 40, b.ink - 16, u); el = lerp(EL, 1.32, u); }
    else if (k < 0.48) { const u = (k - 0.3) / 0.18; z = b.ink - 16; el = 1.32; x += 3 * Math.cos(u * 4 * Math.PI); y += 3 * Math.sin(u * 4 * Math.PI); }
    else if (k < 0.72) { const u = minJerk((k - 0.48) / 0.24); z = lerp(b.ink - 16, b.top + 2, u); el = lerp(1.32, 1.05, u);
      x += hand.x * (b.neckIn - 7) * u; y += hand.y * (b.neckIn - 7) * u; }
    else if (k < 0.86) { const u = (k - 0.72) / 0.14;                // drawn over the lip: the hair presses and wipes
      z = b.top + 1.5; el = 1.05; press = 0.32 * Math.sin(Math.PI * u); floor = b.top;
      x += hand.x * lerp(b.neckIn - 7, b.neckOut + 6, u); y += hand.y * lerp(b.neckIn - 7, b.neckOut + 6, u); }
    else { const u = minJerk((k - 0.86) / 0.14); z = lerp(b.top + 1.5, b.top + 40, u); el = lerp(1.05, EL, u);
      x += hand.x * lerp(b.neckOut + 6, 0, u); y += hand.y * lerp(b.neckOut + 6, 0, u); }
    const inInk = k > 0.18;
    return { tip: { x, y, z }, axis: axisOf(el, AZ), drag, press, halfW: DIM3.R * 1.15, floor, paint: inInk ? e.color : paint,
             load: inInk ? 1 : load, wet: 1, dip: { i: at.i, k: clamp((k - 0.15) / 0.75) }, stir: null };
  }
  const rimOf = () => ({ x: CUP.x - 0.71 * (DIM3.glass.inner - 4), y: CUP.y + 0.71 * (DIM3.glass.inner - 4) });
  function poseOfRinse(e, k, t, paint, load) {
    const g = DIM3.glass, rim = rimOf();
    let x = CUP.x, y = CUP.y + 20, z, el = EL, floor = -1e9, stir = null;
    const deep = g.water - 46;
    if (k < 0.18) { const u = minJerk(k / 0.18); z = lerp(g.h + 40, deep, u); el = lerp(EL, 1.25, u);
      if (z < g.water) stir = { x, y, amp: 2.4 * clamp((g.water - z) / 40), phase: t * 14 }; }   // rings start as it goes in
    else if (k < 0.68) { const u = (k - 0.18) / 0.5, a = u * 4 * Math.PI, r = 34 * Math.sin(Math.PI * Math.min(1, u * 1.6)) ** 0.5;
      x = CUP.x + r * Math.cos(a); y = CUP.y + 20 + r * Math.sin(a) - 20 * u; z = deep + 4 * Math.sin(a * 0.5); el = 1.25;
      stir = { x, y, amp: 2.4, phase: t * 14 }; }
    else if (k < 0.8) { const u = minJerk((k - 0.68) / 0.12); x = lerp(CUP.x, rim.x, u); y = lerp(CUP.y, rim.y, u);
      z = lerp(deep, g.h + 10, u); el = lerp(1.25, 1.0, u); stir = { x: CUP.x, y: CUP.y, amp: 2.4 * (1 - u), phase: t * 14 }; }
    else if (k < 0.94) { const u = (k - 0.8) / 0.14; x = rim.x; y = rim.y; z = g.h + 2 + 12 * Math.abs(Math.sin(u * 2 * Math.PI)); el = 1.0; floor = g.h; }
    else { const u = minJerk((k - 0.94) / 0.06); x = rim.x; y = rim.y; z = lerp(g.h + 2, g.h + 14, u); el = lerp(1.0, 1.0 + (EL - 1.0) * 0.5, u); }
    const ld = load * (1 - sstep(0.2, 0.68, k));
    return { tip: { x, y, z }, axis: axisOf(el, AZ), drag: { x: 0, y: 0 }, press: 0, halfW: DIM3.R, floor, paint, load: ld, wet: 1,
             dip: null, stir };
  }
  function poseOfStroke(pc, e, k, paint, load) {
    const st = pc.plan[e.stroke], pts = st.path, n = pts.length;
    const scr = (q) => ({ x: pc.x - pc.sp.ax + q[0], y: pc.y - pc.sp.ay + q[1] });
    const fT = TOUCH / e.dur, fL = LIFT / e.dur;
    const tangent = (i, P = pts) => { const a = P[Math.max(0, i - 5)], b = P[Math.min(P.length - 1, i + 5)];
      const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return { x: (b[0] - a[0]) / l, y: (b[1] - a[1]) / l }; };
    let x, y, z = 0, press, halfW, frac, drag, lead = null, trail = 1;
    if (e.type === "dab") {
      const dabs = dabsOf(st), D = dabs.length, kd = Math.min(D - 1, Math.floor(k * D)), kk = k * D - kd;
      const cur = dabs[kd], nxt = dabs[kd + 1] || null;
      const p0 = scr(cur.c), p1 = nxt ? scr(nxt.c) : p0;
      const fT1 = TOUCH / (TOUCH + LIFT + DAB_SECONDS), fL1 = LIFT / (TOUCH + LIFT + DAB_SECONDS);
      x = p0.x; y = p0.y; halfW = Math.min(cur.rad, 1.45 * DIM3.R);
      const hand = axisOf(EL, AZ); drag = { x: -hand.x, y: -hand.y };
      let fk;
      if (kk < fT1) { const u = kk / fT1; z = HOVER * (1 - minJerk(u)); press = pressFor(halfW) * 0.4 * sstep(0.6, 1, u); fk = u > 0.8 ? 0.05 : 0; }
      else if (kk <= 1 - fL1) { const u = (kk - fT1) / (1 - fT1 - fL1); press = pressFor(halfW) * (0.4 + 0.6 * sstep(0, 0.4, u)); fk = Math.max(0.05, sstep(0, 0.6, u)); }
      else { const u = (kk - (1 - fL1)) / fL1, m = minJerk(u); z = (nxt ? 0.5 : 1) * HOVER * Math.sin(Math.PI * Math.min(1, nxt ? u : u / 2)) + (nxt ? 0 : 0);
        if (!nxt) z = HOVER * m;
        x = lerp(p0.x, p1.x, m); y = lerp(p0.y, p1.y, m); press = pressFor(halfW) * (1 - sstep(0, 0.45, u)); fk = 1; }
      frac = (kd + fk) / D;
      const tw = 0.22 * Math.sin(Math.PI * clamp((kk - fT1) / (1 - fT1 - fL1)));     // a slight roll of the wrist
      return { frac, pose: { tip: { x, y, z }, axis: axisOf(EL - 0.12 * press, AZ + tw), drag, press, halfW, floor: 0, paint, load, wet: 1, dip: null, stir: null, splay: 1 } };
    }
    const run = runOf(st), cum = run.cum;
    const mpts = run.main, mn = mpts.length;
    let fi, u = 0;
    if (k < fT) fi = 0;
    else if (k > 1 - fL) { fi = mn - 1; u = 1; }
    else {
      u = (k - fT) / (1 - fT - fL);
      let lo = 0, hi = mn - 1;
      while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (cum[mid] <= u) lo = mid; else hi = mid; }
      fi = Math.min(mn - 1, lo + clamp((u - cum[lo]) / Math.max(1e-9, cum[hi] - cum[lo])));   // a joint can be a single point
    }
    const i0 = Math.floor(fi), i1 = Math.min(mn - 1, i0 + 1), s = fi - i0;
    const q = [lerp(mpts[i0][0], mpts[i1][0], s), lerp(mpts[i0][1], mpts[i1][1], s), lerp(mpts[i0][2], mpts[i1][2], s)];
    const p = scr(q); x = p.x; y = p.y;
    halfW = q[2] * 1.3;
    // the hand's actual velocity: it slows to nothing in a cusp, so the handle's lean and the
    // hair's trailing side turn over smoothly instead of flipping with the path's tangent
    const at = (uu) => { uu = clamp(uu); let lo = 0, hi = mn - 1;
      while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (cum[mid] <= uu) lo = mid; else hi = mid; }
      const kk = clamp((uu - cum[lo]) / Math.max(1e-9, cum[hi] - cum[lo]));
      return [lerp(mpts[lo][0], mpts[hi][0], kk), lerp(mpts[lo][1], mpts[hi][1], kk)]; };
    const secs = e.dur * (1 - fT - fL), du = 0.035;
    const velAt = (uu) => { const pa = at(uu - du), pb = at(uu + du); return { x: (pb[0] - pa[0]) / (2 * du * secs), y: (pb[1] - pa[1]) / (2 * du * secs) }; };
    const vel = velAt(u), sp = Math.hypot(vel.x, vel.y);
    // the hair trails along the velocity averaged over ~0.15 s; where the stroke turns back,
    // that average shrinks to nothing and the hair stands pressed straight down as it turns
    let vs = { x: 0, y: 0 };
    for (let j = -3; j <= 3; j++) { const v = velAt(u + j * 0.02), wj = Math.exp(-j * j / 4); vs.x += v.x * wj; vs.y += v.y * wj; }
    const vsl = Math.hypot(vs.x, vs.y) / 3.54, tg = tangent(Math.round(fi), mpts);
    trail = sstep(15, 110, vsl);
    drag = vsl > 1e-6 ? { x: -vs.x / (vsl * 3.54), y: -vs.y / (vsl * 3.54) } : { x: -tg.x, y: -tg.y };
    const lk = 0.12 * clamp(sp / STROKE_SPEED, 0, 1.5);
    lead = { x: vel.x / (sp || 1) * lk, y: vel.y / (sp || 1) * lk };
    press = pressFor(halfW);
    // touch-down: the point meets the paper, then the hair spreads; lift-off: it closes, then leaves
    if (k < fT) { const u = k / fT; z = HOVER * (1 - minJerk(Math.min(1, u / 0.55))); press *= sstep(0.4, 1, u); lead = { x: lead.x * sstep(0, 1, u), y: lead.y * sstep(0, 1, u) }; frac = u > 0.75 ? 1e-4 : 0; }
    else if (k > 1 - fL) { const u = (k - (1 - fL)) / fL; z = HOVER * minJerk(Math.max(0, (u - 0.4) / 0.6)); press *= 1 - sstep(0, 0.6, u); lead = { x: lead.x * (1 - sstep(0, 1, u)), y: lead.y * (1 - sstep(0, 1, u)) }; frac = 1; }
    else frac = Math.max(1e-4, u);
    return { frac, pose: { tip: { x, y, z }, axis: axisOf(EL - 0.1 * press, AZ, lead), drag, press, halfW, floor: 0, paint, load, wet: 1, dip: null, stir: null, trail } };
  }
  // the water clouds a little with every rinse, in the colours rinsed out
  let rinseList = null;
  function waterAt(t) {
    if (!rinseList) rinseList = paperScenes.flatMap((sc) => brushPlan(sc).ev.filter((e) => e.type === "rinse"));
    let amount = 0, r = 0, g = 0, b = 0;
    for (const e of rinseList) {
      if (t <= e.t0) break;
      const w = 0.045 * sstep(e.t0 + 0.2 * (e.t1 - e.t0), e.t0 + 0.7 * (e.t1 - e.t0), t);
      const [cr, cg, cb] = rgbOf(e.color);
      amount += w; r += w * cr; g += w * cg; b += w * cb;
    }
    if (amount <= 0) return { tint: "#ffffff", amount: 0 };
    const mixw = (c) => Math.round(lerp(c / amount, 255, 0.3));
    const hex = (v) => v.toString(16).padStart(2, "0");
    return { tint: `#${hex(mixw(r))}${hex(mixw(g))}${hex(mixw(b))}`, amount: Math.min(0.75, amount) };
  }

  // ---- watercolour, per pixel
  const noiseCache = {};
  function valueNoise(w, h, cell, seed) {
    const key = `${w}|${h}|${cell}|${seed}`;
    if (noiseCache[key]) return noiseCache[key];
    const r = rnd(seed), gw = Math.ceil(w / cell) + 2, gh = Math.ceil(h / cell) + 2;
    const grid = new Float32Array(gw * gh).map(() => r());
    const out = new Float32Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const fx = x / cell, fy = y / cell, ix = fx | 0, iy = fy | 0, tx = fx - ix, ty = fy - iy;
      const sx = tx * tx * (3 - 2 * tx), sy = ty * ty * (3 - 2 * ty);
      const a = grid[iy * gw + ix], b = grid[iy * gw + ix + 1], c = grid[(iy + 1) * gw + ix], d = grid[(iy + 1) * gw + ix + 1];
      out[y * w + x] = lerp(lerp(a, b, sx), lerp(c, d, sx), sy);
    }
    return (noiseCache[key] = out);
  }
  function chanMask(sp, which) {                       // the body (markless) or the marks alone, as white on black
    const key = `${sp.text}|${sp.font}|${which}`;
    if (chanMask[key]) return chanMask[key];
    const c = document.createElement("canvas"); c.width = sp.c.width; c.height = sp.c.height;
    const g = c.getContext("2d");
    g.fillStyle = "#000"; g.fillRect(0, 0, c.width, c.height);
    g.direction = sp.dir; g.textAlign = "left"; g.textBaseline = "alphabetic"; g.fillStyle = g.strokeStyle = "#fff";
    g.lineJoin = "round"; g.lineWidth = 3;
    const draw = (font) => { g.font = font; g.fillText(sp.text, sp.ox, sp.oy); g.strokeText(sp.text, sp.ox, sp.oy); };
    if (sp.mask) g.drawImage(sp.mask, 0, 0);
    else if (sp.shape) { for (const q of sp.shape) { g.beginPath(); g.arc(q.x, q.y, q.r, 0, 7); g.fill(); } }
    else if (which === "body") draw(sp.markless || sp.font);
    else {
      draw(sp.font);
      g.globalCompositeOperation = "destination-out";
      g.font = sp.markless; g.lineWidth = 4; g.fillText(sp.text, sp.ox, sp.oy); g.strokeText(sp.text, sp.ox, sp.oy);
      g.globalCompositeOperation = "destination-over"; g.fillStyle = "#000"; g.fillRect(0, 0, c.width, c.height);
    }
    return (chanMask[key] = c);
  }
  const wcCache = {};
  // wet paint is darker and shines where its bead catches the window, then dries in seconds
  const wetness = (age) => (age < 0 ? 0 : age < 0.6 ? 1 : Math.exp(-(age - 0.6) / 1.8));
  function wetMapOf(pc, fracs, wet, t, cw, ch) {
    if (!wet || t == null) return null;
    const c = document.createElement("canvas"); c.width = cw; c.height = ch;
    const g = c.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, cw, ch);
    g.globalCompositeOperation = "lighten"; g.lineCap = "round"; g.lineJoin = "round";
    let any = false;
    pc.plan.forEach((st, si) => {
      const info = wet[si], f = fracs[si];
      if (!info || !(f > 0)) return;
      const pts = st.path, n = pts.length;
      const rv = info.dab ? null : runOf(st).reveal;
      const when = (j) => (info.dab ? (info.t0m + info.t1m) / 2 : info.t0m + rv[j] * (info.t1m - info.t0m));
      if (isDab(st)) {
        const dabs = dabsOf(st), D = dabs.length;
        dabs.forEach((dd, k) => {
          if (f * D - k <= 0) return;
          const w = wetness(t - (info.t0m + ((k + 0.5) / D) * (info.t1m - info.t0m))); if (w < 0.02) return;
          const v = Math.round(255 * w); g.fillStyle = `rgb(${v},${v},${v})`;
          g.beginPath(); g.arc(dd.c[0], dd.c[1], dd.rad * 1.3, 0, 7); g.fill(); any = true;
        });
        return;
      }
      for (let j = 1; j < n; j++) {
        if (pts[j][3] || rv[j] > f || rv[j - 1] > f) continue;
        const w = wetness(t - when(j)); if (w < 0.02) continue;
        const v = Math.round(255 * w); g.strokeStyle = `rgb(${v},${v},${v})`; g.lineWidth = 2 * pts[j][2] * 1.5;
        g.beginPath(); g.moveTo(pts[j - 1][0], pts[j - 1][1]); g.lineTo(pts[j][0], pts[j][1]); g.stroke(); any = true;
      }
    });
    if (!any) return null;
    const b = document.createElement("canvas"); b.width = cw; b.height = ch;
    const bg = b.getContext("2d"); bg.filter = "blur(3px)"; bg.drawImage(c, 0, 0);
    return bg.getImageData(0, 0, cw, ch).data;
  }
  function wcLayer(pc, fracs, wet, t, sx0, sy0) {
    const sp = pc.sp, done = fracs.every((f) => f >= 1);
    const key = `${sp.text}|${sp.font}|${pc.body}|${pc.mark}`;
    const cw = sp.c.width, ch = sp.c.height;
    const wm = done && wcCache[key] ? null : wetMapOf(pc, fracs, wet, t, cw, ch);
    if (done && !wm && wcCache[key]) return wcCache[key];
    const out = document.createElement("canvas"); out.width = cw; out.height = ch;
    const og = out.getContext("2d");
    const chans = [{ which: "body", col: pc.body, kinds: ["body", "dot"] }];
    if (pc.mark && sp.markless) chans.push({ which: "mark", col: pc.mark, kinds: ["mark"] });
    const fine = valueNoise(cw, ch, 3, 7), bloom = valueNoise(cw, ch, 46, 9 + strHash(sp.text) % 97);
    for (const chn of chans) {
      // density: each stroke heaviest where the brush touched down, paler toward its end;
      // strokes add up where they overlap, the way a second glaze darkens the first
      const D = document.createElement("canvas"); D.width = cw; D.height = ch;
      const dg = D.getContext("2d"); dg.fillStyle = "#000"; dg.fillRect(0, 0, cw, ch);
      // bristle streaks, kept apart from the density so the pigment rim does not outline them
      const SK = document.createElement("canvas"); SK.width = cw; SK.height = ch;
      const sk = SK.getContext("2d"); sk.fillStyle = "#fff"; sk.fillRect(0, 0, cw, ch);
      sk.globalCompositeOperation = "multiply"; sk.lineCap = "round"; sk.lineJoin = "round";
      let any = false;
      pc.plan.forEach((st, si) => {
        if (!chn.kinds.includes(st.kind) || !(fracs[si] > 0)) return;
        any = true;
        const S = document.createElement("canvas"); S.width = cw; S.height = ch;
        const g = S.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, cw, ch);
        g.globalCompositeOperation = "lighten"; g.lineCap = "round"; g.lineJoin = "round";
        const pts = st.path, f = fracs[si];
        if (isDab(st)) {
          const dabs = dabsOf(st), D = dabs.length;
          dabs.forEach((dd, k) => {
            const fk = clamp(f * D - k);
            if (fk <= 0) return;
            const [cx, cy] = dd.c, rad = dd.rad * 1.25 * easeOutCubic(Math.min(1, fk * 1.2));
            const gr = g.createRadialGradient(cx, cy, 0, cx, cy, rad);
            gr.addColorStop(0, "rgb(235,235,235)"); gr.addColorStop(0.8, "rgb(215,215,215)"); gr.addColorStop(1, "rgb(205,205,205)");
            g.fillStyle = gr; g.beginPath(); g.arc(cx, cy, rad, 0, 7); g.fill();
          });
        } else {
          const run = runOf(st), rv = run.reveal;
          let along = 0, drawn = 0;
          const total = st.len || 1;
          for (let i = 1; i < pts.length; i++) {
            if (pts[i][3]) continue;
            along += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
            if (rv[i] > f || rv[i - 1] > f) continue;
            drawn++;
            const load = 1 - 0.32 * (along / total);
            const v = Math.round(255 * load);
            g.strokeStyle = `rgb(${v},${v},${v})`; g.lineWidth = 2 * pts[i][2] * (sp.form ? sp.reach || 1.75 : 1.3);   // in a word: over the joint too
            g.beginPath(); g.moveTo(pts[i - 1][0], pts[i - 1][1]); g.lineTo(pts[i][0], pts[i][1]); g.stroke();
          }
          if (!drawn) { const q = run.main[0]; g.fillStyle = "#fff"; g.beginPath(); g.arc(q[0], q[1], q[2] * 1.3, 0, 7); g.fill(); }
          // bristle streaks: each hair leaves its own line along the stroke, paler where the
          // brush runs drier toward the stroke's end
          const rs = rnd(strHash(sp.text) + si * 131), m0 = run.i0, mn = run.main.length;
          for (let h = 0; h < 14; h++) {
            const off = (rs() * 2 - 1) * 0.85, depth = 0.9 + 0.07 * rs(), lw = 1.5 + 2.5 * rs();
            sk.lineWidth = lw; sk.beginPath();
            let started = false, along2 = 0;
            for (let i = m0 + 1; i < m0 + mn; i++) {
              if (rv[i] > f) break;
              const a = pts[Math.max(m0, i - 3)], c = pts[Math.min(m0 + mn - 1, i + 3)];
              const tx = c[0] - a[0], ty = c[1] - a[1], l = Math.hypot(tx, ty) || 1;
              const w = pts[i][2] * 1.3 * off, X = pts[i][0] - (ty / l) * w, Y = pts[i][1] + (tx / l) * w;
              along2 += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
              started ? sk.lineTo(X, Y) : sk.moveTo(X, Y); started = true;
            }
            const v = Math.round(255 * (depth - 0.06 * (along2 / total)));
            sk.strokeStyle = `rgb(${v},${v},${v})`; sk.stroke();
          }
        }
        // strokes glaze where they cross; a dab does not, or the reach of one dot's dab
        // darkens a crescent into the dot beside it (ث's top dot)
        dg.globalCompositeOperation = isDab(st) ? "lighten" : "lighter"; dg.globalAlpha = 0.86; dg.drawImage(S, 0, 0);
      });
      if (!any) continue;
      dg.globalAlpha = 1;
      dg.globalCompositeOperation = "multiply"; dg.drawImage(chanMask(sp, chn.which), 0, 0);   // each colour held to its own shape
      // coverage, blurred twice: a narrow one for a slightly ragged edge, a wide one for the pooled rim
      const B1 = document.createElement("canvas"); B1.width = cw; B1.height = ch;
      const b1 = B1.getContext("2d"); b1.filter = "blur(2px)"; b1.drawImage(D, 0, 0);
      const B2 = document.createElement("canvas"); B2.width = cw; B2.height = ch;
      const b2 = B2.getContext("2d"); b2.filter = "blur(4px)"; b2.drawImage(D, 0, 0);
      const dd = dg.getImageData(0, 0, cw, ch).data, d1 = b1.getImageData(0, 0, cw, ch).data, d2 = b2.getImageData(0, 0, cw, ch).data;
      const skC = document.createElement("canvas"); skC.width = cw; skC.height = ch;
      const skg = skC.getContext("2d"); skg.filter = "blur(0.8px)"; skg.drawImage(SK, 0, 0);
      const sd = skg.getImageData(0, 0, cw, ch).data;
      let d3 = null;                                     // the outline's slope, for the wet bead's shine
      if (wm) { const B3c = document.createElement("canvas"); B3c.width = cw; B3c.height = ch;
        const b3 = B3c.getContext("2d"); b3.filter = "blur(8px)"; b3.drawImage(chanMask(sp, chn.which), 0, 0);
        b3.globalCompositeOperation = "multiply"; b3.filter = "blur(8px)"; b3.drawImage(D, 0, 0);
        d3 = b3.getImageData(0, 0, cw, ch).data; }
      const img = og.createImageData(cw, ch), px = img.data;
      const [cr, cgc, cb] = rgbOf(chn.col);
      for (let i = 0, n = cw * ch; i < n; i++) {
        const raw = dd[i * 4] / 255;                    // 0.86 a single coat, more where strokes overlap
        const near = d1[i * 4] / 255;
        if (near < 0.04 && raw === 0) continue;
        const thr = 0.12 + 0.16 * fine[i];              // the edge wanders a pixel or two
        const cover = clamp((Math.max(raw, near) - thr) * 6);
        if (cover <= 0) continue;
        const wide = d2[i * 4] / 255;
        const rim = clamp((Math.max(raw, near) - wide) * 3.2);    // high just inside the edge
        const x = i % cw, y = (i / cw) | 0;
        const grain = grainAt(sx0 + x, sy0 + y);
        let dens = Math.min(1.3, Math.max(raw, near * 0.85)) * (0.9 + 0.42 * rim) * (0.8 + 0.36 * grain) * (0.84 + 0.3 * bloom[i]);
        const wv = wm ? wm[i * 4] / 255 : 0;
        dens = Math.min(1.45, dens * (1 + 0.2 * wv) * (sd[i * 4] / 255));   // wet paint is deeper; streaks a shade paler
        px[i * 4] = 255 - dens * (255 - cr); px[i * 4 + 1] = 255 - dens * (255 - cgc); px[i * 4 + 2] = 255 - dens * (255 - cb);
        if (wv > 0.02 && x > 0 && y > 0 && x < cw - 1 && y < ch - 1) {
          // the bead at a wet edge, on the side facing the window (upper left), catches its light
          const gx = (d3[(i + 1) * 4] - d3[(i - 1) * 4]) / 255, gy = (d3[(i + cw) * 4] - d3[(i - cw) * 4]) / 255;
          const spec = wv * (clamp((gx * 0.6 + gy * 0.8) * 7) * 0.6 + 0.04 * bloom[i]);
          for (let c = 0; c < 3; c++) px[i * 4 + c] += (255 - px[i * 4 + c]) * spec;
        }
        px[i * 4 + 3] = Math.round(255 * cover);
      }
      const L = document.createElement("canvas"); L.width = cw; L.height = ch;
      L.getContext("2d").putImageData(img, 0, 0);
      og.globalCompositeOperation = "multiply"; og.drawImage(L, 0, 0);
    }
    og.globalCompositeOperation = "source-over";
    if (done && !wm) wcCache[key] = out;
    return out;
  }

  const paperScenes = scenes.filter((x) => ["besmele", "title", "letter", "triple", "words", "outro"].includes(x.type));
  function drawSheetScene(g, sc, t, dx, finished) {
    g.save(); g.shadowColor = "rgba(40,20,5,0.45)"; g.shadowBlur = 26; g.shadowOffsetY = 12; g.shadowOffsetX = 6;
    g.drawImage(sheet(), SHEET.cx - SHEET.w / 2 + dx, SHEET.cy - SHEET.h / 2); g.restore();
    if (sc.count) {                                   // the ten-frames, pencilled on the sheet
      g.save(); g.strokeStyle = "rgba(70,70,80,0.42)"; g.lineWidth = 2.6; g.lineJoin = "round";
      const r = rnd(7 + sc.count);
      for (let f = 0; f < (sc.count > 10 ? 2 : 1); f++) for (const q of tenFrameSlots(f)) {
        const h = TF.S / 2 - 7, j = () => (r() - 0.5) * 2.2;
        g.beginPath(); g.moveTo(q.x - h + dx + j(), q.y - h + j()); g.lineTo(q.x + h + dx + j(), q.y - h + j());
        g.lineTo(q.x + h + dx + j(), q.y + h + j()); g.lineTo(q.x - h + dx + j(), q.y + h + j()); g.closePath(); g.stroke();
      }
      g.restore();
    }
    const pieces = piecesOf(sc);
    const at = finished ? { fr: pieces.map((pc) => pc.plan.map(() => 1)), wet: null, pose: null } : brushAt(sc, t);
    pieces.forEach((pc, pi) => {
      const fr = pc.done ? pc.plan.map(() => 1) : at.fr[pi];
      if (!fr.some((f) => f > 0)) return;
      const sx0 = pc.x - pc.sp.ax, sy0 = pc.y - pc.sp.ay;
      const layer = wcLayer(pc, fr, pc.done || !at.wet ? null : at.wet[pi], finished || pc.done ? null : t, sx0, sy0);
      g.save(); g.globalCompositeOperation = "multiply"; g.drawImage(layer, sx0 + dx, sy0); g.restore();
    });
    return at;
  }
  let bgC = null, bgG = null;
  function seekPaper(t, sc) {
    if (!bgC) {
      bgC = document.createElement("canvas"); bgC.width = W; bgC.height = H; bgG = bgC.getContext("2d");
      B3.init({ W, H, background: bgC, inks: INKS, cup: CUP, spare: SPARE });
    }
    bgG.drawImage(desk(), 0, 0);
    const i = paperScenes.indexOf(sc);
    let at = null;
    if (i >= 0) {
      const prev = paperScenes[i - 1];
      const e = prev ? easeInOut(prog(t, sc.start, sc.start + 0.55)) : 1;
      if (prev && e < 1) drawSheetScene(bgG, prev, t, -W * e, true);
      at = drawSheetScene(bgG, sc, t, W * (1 - e), false);
    }
    // the brush over the shutter's open time: a fast move blurs, as on film
    const poseAt = (tt) => (i >= 0 ? brushAt(sc, tt).pose : restPose(null, 0));
    const a = poseAt(t - SHUTTER / 2), b = poseAt(t + SHUTTER / 2);
    const move = Math.hypot(b.tip.x - a.tip.x, b.tip.y - a.tip.y, b.tip.z - a.tip.z)
      + 600 * Math.hypot(b.axis.x - a.axis.x, b.axis.y - a.axis.y, b.axis.z - a.axis.z);
    const n = Math.max(1, Math.min(12, Math.ceil(move / 4)));
    for (let k = 0; k < n; k++) {
      const tt = n === 1 ? t : t - SHUTTER / 2 + ((k + 0.5) / n) * SHUTTER;
      const pose = n === 1 && at ? at.pose : poseAt(tt);
      pose.water = { ...waterAt(tt), stir: pose.stir };
      const c = B3.render(pose, k === 0);
      ctx.globalAlpha = 1 / (k + 1); ctx.drawImage(c, 0, 0);
    }
    ctx.globalAlpha = 1;
  }

  // ---------------------------------------------------------------- frame
  function vignette() {
    const g = ctx.createRadialGradient(W / 2, H / 2, H * 0.45, W / 2, H / 2, H * 1.05);
    g.addColorStop(0, "rgba(40,20,50,0)");
    g.addColorStop(1, "rgba(40,20,50,0.32)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);
  }

  window.seek = function seek(t) {
    const cam = camera(t), k = dayK(t), night = nightOf(k);
    const sc = sceneAt(t);
    overlayHTML = "";
    if (PAPER) {
      seekPaper(t, sc);
      const fadeIn = 1 - prog(t, 0, 0.8), fadeOut = prog(t, TL.duration - 1.2, TL.duration);
      const dark = sc.type === "thumb" ? 0 : Math.max(fadeIn * 0.85, fadeOut);
      if (dark > 0) { ctx.fillStyle = `rgba(28,16,8,${dark})`; ctx.fillRect(0, 0, W, H); }
      overlay.innerHTML = overlayHTML;
      return;
    }
    drawSky(t, cam, k);
    drawClouds(t, cam, k);
    drawHorizon(t, cam, k);
    // no cypresses on a thumbnail: its letters sit low, right in the tree line,
    // where an upright trunk reads as an alif
    drawHills(t, cam, k, sc.type !== "thumb");
    for (const s of stations) {
      if (s.type === "letter") letterStation(s, t, cam, night);
      else if (s.type === "triple") tripleStation(s, t, cam, night);
      else if (s.type === "build") buildStation(s, t, cam, night);
      else wordsStation(s, t, cam, night);
    }
    drawGrass(t, cam, k);
    if (sc.type === "besmele") drawBesmele(sc, t, cam);
    if (sc.type === "title") drawTitle(sc, t, cam);
    if (sc.type === "outro") drawOutro(sc, t, cam);
    if (sc.type === "thumb") drawThumb(sc, t, cam);
    drawBunting(t, clamp((t - firstStart) / 0.8) * (sc.type === "besmele" || sc.type === "title" ? 0 : 1));
    vignette();
    // fade in from dark at the start, out to night at the end
    const fadeIn = 1 - prog(t, 0, 0.8), fadeOut = prog(t, TL.duration - 1.2, TL.duration);
    const dark = sc.type === "thumb" ? 0 : Math.max(fadeIn, fadeOut);   // a thumbnail is one still: no fades
    if (dark > 0) {
      ctx.fillStyle = `rgba(14,16,40,${dark})`;
      ctx.fillRect(0, 0, W, H);
    }
    overlay.innerHTML = overlayHTML;
  };

  window.__duration = TL.duration;
  // for the review pack: when each painted scene's last stroke ends and the brush is back
  // for probes: one painted scene's brush events (type, natural seconds, start, end)
  window.__brushEvents = (i) => brushPlan(paperScenes[i]).ev.map((e) => ({ type: e.type, dur: +e.dur.toFixed(3), t0: +e.t0.toFixed(3), t1: +e.t1.toFixed(3) }));
  window.__pose = (t) => { const sc = sceneAt(t); if (!paperScenes.includes(sc)) return null;
    const r = brushAt(sc, t); return { fr: r.fr, pose: r.pose, n: piecesOf(sc).map((pc) => pc.plan.map((st) => [st.kind, st.path.length, Math.round(st.len), st.path.filter((q) => q[3]).length,
      isDab(st) ? dabsOf(st).map((dd) => +(dd.rad / Math.max(...st.path.map((q) => q[2]))).toFixed(2)) : null])) }; };
  // for probes: each painted letter's strokes in writing order (sprite pixels; lift flag)
  window.__plans = () => paperScenes.filter((sc) => sc.type === "letter").map((sc) => ({ text: sc.text,
    pieces: piecesOf(sc).map((pc) => ({ w: pc.sp.c.width, h: pc.sp.c.height, img: pc.sp.c.toDataURL(),
      strokes: (pc.plan || []).map((st) => ({ kind: st.kind,
        path: st.path.filter((q, i) => i % 2 === 0 || q[3] || i === st.path.length - 1).map((q) => [Math.round(q[0]), Math.round(q[1]), q[3] ? 1 : 0]) })),
      missed: plansMissed[pc.sp.text] })) }));
  // for probes: the letter forms of ders 2, their strokes and the word they stand in
  window.__missed = () => plansMissed;
  /** The strokes of any word, for the picture book (picturebook/arabic.py): ``spec`` is an entry
   *  as in STROKES; without one the order is only traced, not taught. */
  window.__write = (text, spec, size = 400) => {
    if (spec) STROKES[strokeKey(text)] = spec;
    const sp = clay(text, { font: `700 ${size}px Scheherazade`, color: "#000000", mark: "#111111" });
    for (const k of Object.keys(planCache)) if (k.startsWith(`${text}|`)) delete planCache[k];
    return { w: sp.c.width, h: sp.c.height, ox: sp.ox, oy: sp.oy, size, strokes: paintPlan(sp).map((s) => ({ kind: s.kind, path: s.path })), missed: plansMissed[text] };
  };
  /** How wide each line on the besmele, title and closing sheets is, against the sheet. */
  window.__lines = () => paperScenes.filter((sc) => PREPAINTED.has(sc.type)).flatMap((sc) => piecesOf(sc).map((pc) => ({
    type: sc.type, share: pc.sp.inkW / SHEET.w })));
  /** For the test: how much of every connected part of every glyph is covered by paint once a
   *  sheet is finished. A dot left out makes another letter. */
  /** ders 2: the largest unpainted patch of each finished word (letter and rest together),
   *  in full-size pixels: a slit at a joint shows here. */
  window.__slits = () => paperScenes.filter((sc) => sc.type === "words").flatMap((sc) => { piecesOf(sc); return sc._parts.map((pt, k) => {
    const c = document.createElement("canvas"); c.width = pt.sp.c.width; c.height = pt.sp.c.height;
    const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.globalCompositeOperation = "multiply";
    for (const pc of piecesOf(sc).filter((q) => q.sp.text === pt.rest.text || q.sp.text === pt.letter.text))
      g.drawImage(wcLayer(pc, pc.plan.map(() => 1), null, null, pc.x - pc.sp.ax, pc.y - pc.sp.ay), 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height).data, f = document.createElement("canvas"); f.width = c.width; f.height = c.height;
    const fg = f.getContext("2d"); fg.font = pt.sp.font; fg.direction = "rtl"; fg.textAlign = "left"; fg.fillText(pt.sp.text, pt.sp.ox, pt.sp.oy);
    const fd = fg.getImageData(0, 0, c.width, c.height).data, m = new Uint8Array(c.width * c.height);
    for (let i = 0; i < m.length; i++) m[i] = fd[i * 4 + 3] > 200 && Math.min(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]) > 215 ? 1 : 0;
    return { word: sc.words[k], slit: Math.max(0, ...components(m, c.width, c.height).map((q) => q.length)) };
  }); });
  window.__coverage = () => paperScenes.filter((sc) => ["letter", "triple", "words"].includes(sc.type)).flatMap((sc) => {
    const out = [];
    for (const pc of piecesOf(sc)) {
      if (pc.sp.shape) continue;
      const L = wcLayer(pc, pc.plan.map(() => 1), null, null, pc.x - pc.sp.ax, pc.y - pc.sp.ay);
      const c = document.createElement("canvas"), mk = maskOf(pc.sp, pc.sp.font); c.width = mk.w; c.height = mk.h;
      const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, mk.w, mk.h); g.globalCompositeOperation = "multiply";
      g.scale(PLAN_SCALE, PLAN_SCALE); g.drawImage(L, 0, 0);
      const d = g.getImageData(0, 0, mk.w, mk.h).data;
      for (const px of components(mk.m, mk.w, mk.h)) {
        if (px.length < 6) continue;
        const hit = px.filter((j) => Math.min(d[j * 4], d[j * 4 + 1], d[j * 4 + 2]) < 225).length;
        out.push({ text: pc.sp.text, n: px.length, painted: +(hit / px.length).toFixed(2) });
      }
    }
    return out;
  });
  window.__forms = () => paperScenes.filter((sc) => sc.type === "words").flatMap((sc) => piecesOf(sc).filter((pc) => pc.word !== undefined).map((pc) => ({
    word: sc.words[pc.word], form: pc.sp.form, w: pc.sp.c.width, h: pc.sp.c.height, img: sc._parts[pc.word].sp.c.toDataURL(), mask: pc.sp.mask.toDataURL(),
    strokes: pc.plan.map((st) => ({ kind: st.kind, dab: isDab(st), path: st.path.map((q) => [+q[0].toFixed(1), +q[1].toFixed(1), q[3] ? 1 : 0]) })) })));
  window.__skel = () => paperScenes.filter((sc) => sc.type === "letter" && !sc.count).map((sc) => {
    const pc = piecesOf(sc)[0], sp = pc.sp, mk = maskOf(sp, sp.markless || sp.font);
    const comps = components(mk.m, mk.w, mk.h).filter((px) => px.length >= 4);
    return { text: sc.text, w: mk.w, h: mk.h, img: sp.c.toDataURL(), scale: PLAN_SCALE,
      comps: comps.map((px) => ({ n: px.length, skel: thin(px, mk.w, mk.h) })) };
  });
  window.__brushTimes = () => (PAPER ? paperScenes.map((sc) => {
    const { ev, end } = brushPlan(sc);
    const strokes = ev.filter((e) => e.type === "stroke" || e.type === "dab");
    const iLast = ev.lastIndexOf(strokes[strokes.length - 1]);
    const ends = [];                                // triple: the natural time each form's last stroke ends
    if (sc.type === "triple") { let a = 0; for (const e of ev) { a += e.dur; if (e.type === "stroke" || e.type === "dab") ends[e.piece] = +a.toFixed(3); } }
    return { type: sc.type, start: sc.start, text: sc.text || null, ends, groups: brushPlan(sc).groups || null, lastStroke: strokes.length ? strokes[strokes.length - 1].t1 : null, rest: end,
             natural: brushPlan(sc).natural, lastNatural: ev.slice(0, iLast + 1).reduce((a, e) => a + e.dur, 0) };
  }) : []);
  window.__ready = document.fonts.ready.then(() =>
    Promise.all([
      document.fonts.load('700 100px "Scheherazade"', "ب"),
      document.fonts.load('700 100px "Markless Arabic"', "ب"),
      document.fonts.load('700 100px "Marks Fetha"', "بَ"),
      document.fonts.load('700 100px "Marks Kesra"', "بِ"),
      document.fonts.load('700 100px "Marks Damme"', "بُ"),
      document.fonts.load('900 100px "Nunito"', "EŞ"),
      document.fonts.load('800 100px "Nunito"', "Hş"),
      document.fonts.load('600 40px "Nunito"', "â"),
    ]));
})();
