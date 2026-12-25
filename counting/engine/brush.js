/*
 * The brush, in 3D: hair that bends, presses flat to the width of its stroke and trails
 * behind, a crimped brass ferrule, a lacquered handle, and its soft shadow on the paper.
 * Made from the Elif-Ba brush (elifba/engine/brush3d.js, which the owner approved), but it
 * lives in the coordinates of the big sheet, so the camera can travel with it or leave it.
 * Generated once from that file, then its own: x right, y down, z up, in sheet pixels.
 */
(function () {
  "use strict";
  const T = window.THREE, Q = 1.32;                          // this brush is a size larger
  const DIM = { R: 26 * Q, LB: 175 * Q, LF: 105 * Q, LH: 620 * Q };
  const NS = 72, NT = 56;                  // bristle tuft: rings along, vertices around

  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, k) => a + (b - a) * k;
  const smooth = (a, b, x) => { const k = clamp((x - a) / (b - a)); return k * k * (3 - 2 * k); };
  const V = (x, y, z) => new T.Vector3(x, y, z);
  const W3 = (p) => V(p.x, -p.y, p.z || 0);                 // screen -> world

  // ---- contact-hardening soft shadows for a directional light (PCSS)
  const PCSS_SCALE = 0.05, PCSS_SEARCH = 0.02, PCSS_MIN = 0.0003;
  (function patchShadows() {
    let s = T.ShaderChunk.shadowmap_pars_fragment;
    const fn = `
	#define PCSS_N 40
	float pcssRand( vec2 co ) { return fract( sin( dot( co, vec2( 12.9898, 78.233 ) ) ) * 43758.5453 ); }
	vec2 pcssDisk( int i, float rot ) {
		float r = sqrt( ( float( i ) + 0.5 ) / float( PCSS_N ) );
		float a = float( i ) * 2.39996323 + rot;
		return vec2( cos( a ), sin( a ) ) * r;
	}
	float pcss( sampler2D map, vec4 c ) {
		float rot = pcssRand( c.xy * 1000.0 ) * 6.2831853;
		float zr = c.z, sum = 0.0, n = 0.0;
		for ( int i = 0; i < PCSS_N; i ++ ) {
			float d = unpackRGBAToDepth( texture2D( map, c.xy + pcssDisk( i, rot ) * ${PCSS_SEARCH.toFixed(5)} ) );
			if ( d < zr ) { sum += d; n += 1.0; }
		}
		if ( n < 0.5 ) return 1.0;
		float pen = clamp( ( zr - sum / n ) * ${PCSS_SCALE.toFixed(5)}, ${PCSS_MIN.toFixed(5)}, ${PCSS_SEARCH.toFixed(5)} );
		float lit = 0.0;
		for ( int i = 0; i < PCSS_N; i ++ )
			lit += step( zr, unpackRGBAToDepth( texture2D( map, c.xy + pcssDisk( i, rot + 1.7 ) * pen ) ) );
		return lit / float( PCSS_N );
	}
`;
    const head = "float getShadow( sampler2D shadowMap,";
    const at = s.indexOf(head);
    if (at < 0 || !s.includes("#if defined( SHADOWMAP_TYPE_PCF )")) throw new Error("three.js shadow chunk changed: PCSS patch does not apply");
    s = s.slice(0, at) + fn + s.slice(at);
    s = s.replace("#if defined( SHADOWMAP_TYPE_PCF )", "return pcss( shadowMap, shadowCoord );\n\t\t#if defined( SHADOWMAP_TYPE_PCF )");
    T.ShaderChunk.shadowmap_pars_fragment = s;
  })();

  // ---- textures made in code
  function hairTexture() {
    const c = document.createElement("canvas"); c.width = 512; c.height = 128;
    const g = c.getContext("2d");
    let seed = 7; const r = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    g.fillStyle = "#fff"; g.fillRect(0, 0, 512, 128);
    for (let y = 0; y < 128; y++) {                 // one hair per row: a slightly different shade along its length
      const v = 0.72 + 0.28 * r();
      const grad = g.createLinearGradient(0, 0, 512, 0);
      grad.addColorStop(0, `rgba(0,0,0,${(1 - v) * 0.8})`);
      grad.addColorStop(0.5 + 0.3 * (r() - 0.5), `rgba(0,0,0,${(1 - v) * 0.5})`);
      grad.addColorStop(1, `rgba(0,0,0,${(1 - v) * 1.1})`);
      g.fillStyle = grad; g.fillRect(0, y, 512, 1);
    }
    const t = new T.CanvasTexture(c);
    t.colorSpace = T.SRGBColorSpace; t.wrapS = T.ClampToEdgeWrapping; t.wrapT = T.RepeatWrapping;
    t.anisotropy = 8;
    return t;
  }
  function woodTexture() {                           // a faint grain for the spare brush's bare wood handle
    const c = document.createElement("canvas"); c.width = 1024; c.height = 64;
    const g = c.getContext("2d");
    g.fillStyle = "#fff"; g.fillRect(0, 0, 1024, 64);
    let seed = 3; const r = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < 70; i++) {
      g.strokeStyle = `rgba(90,55,25,${0.05 + 0.1 * r()})`; g.lineWidth = 0.6 + 1.6 * r();
      const y0 = r() * 64; g.beginPath(); g.moveTo(0, y0);
      for (let x = 0; x <= 1024; x += 32) g.lineTo(x, y0 + Math.sin(x * 0.004 + i) * 3);
      g.stroke();
    }
    const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.wrapT = T.RepeatWrapping;
    return t;
  }

  // ---- the brush: handle + ferrule (rigid) and a tuft of hair (rebuilt every frame)
  function lathe(points, seg = 64) { return new T.LatheGeometry(points.map(([r, y]) => new T.Vector2(r, y)), seg); }
  function handleProfile() {
    const L0 = DIM.LF - 4 * Q, L1 = DIM.LF + DIM.LH, pts = [];
    for (let i = 0; i <= 48; i++) {
      const u = i / 48, y = L0 + u * (L1 - L0);
      const r = u < 0.16 ? lerp(27.2, 30.5, Math.sin((u / 0.16) * Math.PI / 2))
        : lerp(30.5, 11, Math.pow((u - 0.16) / 0.84, 1.1));
      pts.push([r * Q, y]);
    }
    for (let i = 1; i <= 10; i++) { const a = (i / 10) * Math.PI / 2; pts.push([11 * Q * Math.cos(a), L1 + 10 * Q * Math.sin(a)]); }
    return pts;
  }
  const FERRULE = [[24.6, -0.5], [26.6, 0], [27.3, 2], [27.5, 62], [26.6, 65], [27.7, 68], [27.8, 75], [26.8, 78],
                   [28.0, 81], [28.2, 105], [27.3, 106.5]].map(([r, y]) => [r * Q, y * Q]);

  function makeRig(handleMat, ferruleMat) {
    const g = new T.Group();
    const h = new T.Mesh(lathe(handleProfile()), handleMat);
    const f = new T.Mesh(lathe(FERRULE), ferruleMat);
    for (const m of [h, f]) { m.castShadow = true; g.add(m); }
    return g;
  }
  /** Ring radius of the unpressed tuft at u (0 at the ferrule, 1 at the tip): a belly, then a point. */
  function profile(u) {
    if (u < 0.3) return 1 + 0.2 * Math.sin((u / 0.3) * Math.PI / 2);
    const k = (u - 0.3) / 0.7;
    return Math.max(0.02, 1.2 * Math.pow(Math.max(0, 1 - Math.pow(k, 1.7)), 0.8));
  }
  function makeTuft(mat) {
    const n = NS * NT;
    const pos = new Float32Array((n + 1) * 3), col = new Float32Array((n + 1) * 3), uv = new Float32Array((n + 1) * 2);
    const idx = [];
    for (let i = 0; i < NS - 1; i++) for (let j = 0; j < NT; j++) {
      const a = i * NT + j, b = i * NT + ((j + 1) % NT), c = (i + 1) * NT + j, d = (i + 1) * NT + ((j + 1) % NT);
      idx.push(a, c, b, b, c, d);
    }
    for (let j = 0; j < NT; j++) idx.push((NS - 1) * NT + j, n, (NS - 1) * NT + ((j + 1) % NT));
    for (let i = 0; i < NS; i++) for (let j = 0; j < NT; j++) { uv[(i * NT + j) * 2] = i / (NS - 1); uv[(i * NT + j) * 2 + 1] = j / NT; }
    uv[n * 2] = 1; uv[n * 2 + 1] = 0.5;
    const geo = new T.BufferGeometry();
    geo.setAttribute("position", new T.BufferAttribute(pos, 3));
    geo.setAttribute("color", new T.BufferAttribute(col, 3));
    geo.setAttribute("uv", new T.BufferAttribute(uv, 2));
    geo.setIndex(idx);
    const mesh = new T.Mesh(geo, mat);
    mesh.castShadow = true; mesh.frustumCulled = false;
    return mesh;
  }
  const HAIR_ROOT = new T.Color("#4a2c18"), HAIR_TIP = new T.Color("#8a5a32"), HAIR_WET = new T.Color("#3a2416");
  /**
   * Lay the tuft along its bent centre line. ``tip`` is where the hair meets the paper
   * (the paint's front), ``axis`` points from the tuft up the handle, ``drag`` is the
   * horizontal direction the hair trails in, ``press`` 0..1 how hard it is pressed and
   * ``halfW`` the half-width it must flatten to (the stroke's own).
   */
  function layTuft(mesh, st) {
    const a = st.axis.clone().normalize(), T0 = st.tip.clone(), p = clamp(st.press || 0);
    const tr = st.trail == null ? 1 : clamp(st.trail);           // how far the pressed hair trails behind
    const d = st.drag.clone(); d.z = 0; if (d.lengthSq() < 1e-6) d.set(-a.x, -a.y, 0); d.normalize();
    const line = [];
    let F;
    if (p < 0.01) {
      // in the air: the hair hangs from the ferrule and its tip swings by ``bend``
      F = T0.clone().addScaledVector(a, DIM.LB);
      const tipB = T0.clone().add(st.bend || V(0, 0, 0)), P1 = F.clone().addScaledVector(a, -DIM.LB * 0.55);
      for (let i = 0; i <= 90; i++) {
        const k = i / 90, m = 1 - k;
        line.push(V(0, 0, 0).addScaledVector(F, m * m).addScaledVector(P1, 2 * m * k).addScaledVector(tipB, k * k));
      }
    } else {
      F = T0.clone().addScaledVector(a, DIM.LB * (1 - 0.4 * p));
      const P1 = F.clone().addScaledVector(a, -DIM.LB * 0.36);
      const P2 = T0.clone().addScaledVector(d, -DIM.LB * 0.3 * p * tr); P2.z = T0.z + 3;
      for (let i = 0; i <= 70; i++) {
        const k = i / 70, m = 1 - k;
        line.push(V(0, 0, 0).addScaledVector(F, m * m * m).addScaledVector(P1, 3 * m * m * k)
          .addScaledVector(P2, 3 * m * k * k).addScaledVector(T0, k * k * k));
      }
      const flat = DIM.LB * 0.45 * p * (0.2 + 0.8 * tr);
      for (let i = 1; i <= 30; i++) line.push(T0.clone().addScaledVector(d, (flat * i) / 30));
    }
    // resample by arc length, and find where the contact point falls
    const acc = [0];
    for (let i = 1; i < line.length; i++) acc.push(acc[i - 1] + line[i].distanceTo(line[i - 1]));
    const total = acc[acc.length - 1] || 1;
    const atT0 = p < 0.01 ? 1 : acc[70] / total;
    const C = [];
    for (let i = 0, j = 0; i < NS; i++) {
      const s = (i / (NS - 1)) * total;
      while (j < line.length - 2 && acc[j + 1] < s) j++;
      const k = (s - acc[j]) / Math.max(1e-6, acc[j + 1] - acc[j]);
      C.push(line[j].clone().lerp(line[j + 1], clamp(k)));
    }
    const pos = mesh.geometry.attributes.position.array, col = mesh.geometry.attributes.color.array;
    const paint = st.paint ? new T.Color(st.paint) : HAIR_TIP, load = clamp(st.load || 0), wet = clamp(st.wet == null ? 1 : st.wet);
    const halfW = st.halfW || DIM.R, floor = st.floor == null ? -1e9 : st.floor;
    const Z = V(0, 0, 1);
    let A = null;
    const tmpC = new T.Color();
    const rings = mesh.userData.rings || (mesh.userData.rings = []);
    for (let i = 0; i < NS; i++) {
      const u = i / (NS - 1);
      const t = C[Math.min(NS - 1, i + 1)].clone().sub(C[Math.max(0, i - 1)]).normalize();
      let a1 = V(0, 0, 0).crossVectors(t, Z);
      if (a1.lengthSq() < 1e-6) a1 = A ? A.clone() : V(1, 0, 0);
      a1.normalize();
      if (A && a1.dot(A) < 0) a1.negate();
      A = a1;
      const B = V(0, 0, 0).crossVectors(A, t).normalize();
      const r0 = DIM.R * profile(u) * (i === 0 ? 0.97 : 1);
      // only hair that touches the surface spreads; the belly above it keeps its round shape
      const fw = p * smooth(atT0 - 0.32, atT0 - 0.02, u) * smooth(16 * Q, 3 * Q, C[i].z - floor);
      const past = (u - atT0) / Math.max(1e-3, 1 - atT0);   // pressed straight down (a dot) the hair splays round
      const splayed = st.splay ? 1 : 1 - tr;                // no trail: the hair spreads round, as on a dot
      const sh = u <= atT0 ? 1 : lerp(Math.max(0.05, 1 - Math.pow(past, 1.4)), 1 - 0.35 * past * past, splayed);
      const ra = r0 + fw * (Math.max(r0, halfW * sh) - r0);
      const rb = Math.max(1.2, r0 * (1 - 0.68 * fw));
      rings[i] = { c: C[i], A, B, ra, rb, u, fw, col: null };
      tmpC.copy(HAIR_ROOT).lerp(HAIR_TIP, u).lerp(HAIR_WET, 0.6 * wet);
      tmpC.lerp(paint, load * (0.55 + 0.4 * smooth(0.3, 0.85, u)) * smooth(0.02, 0.3, u));
      for (let j = 0; j < NT; j++) {
        const th = (j / NT) * Math.PI * 2;
        const q = C[i].clone().addScaledVector(A, ra * Math.cos(th)).addScaledVector(B, rb * Math.sin(th));
        const zz = q.z - floor - 0.5;                                   // pressed onto the paper: a soft flat, no crease
        if (zz < 4) q.z = floor + 0.5 + Math.log1p(Math.exp(zz * 1.2)) / 1.2;
        const o = (i * NT + j) * 3;
        pos[o] = q.x; pos[o + 1] = q.y; pos[o + 2] = q.z;
        col[o] = tmpC.r; col[o + 1] = tmpC.g; col[o + 2] = tmpC.b;
      }
      rings[i].col = [tmpC.r, tmpC.g, tmpC.b];
      if (i === NS - 1) {
        const o = NS * NT * 3, q = C[i].clone().addScaledVector(t, 1.5);
        if (q.z < floor + 0.5) q.z = floor + 0.5;
        pos[o] = q.x; pos[o + 1] = q.y; pos[o + 2] = q.z;
        col[o] = tmpC.r; col[o + 1] = tmpC.g; col[o + 2] = tmpC.b;
      }
    }
    mesh.geometry.attributes.position.needsUpdate = true;
    mesh.geometry.attributes.color.needsUpdate = true;
    mesh.geometry.computeVertexNormals();
    if (mesh.userData.hairs) layHairs(mesh.userData.hairs, rings, floor, p, st.drag ? d : null, !!st.splay);
    return F;
  }
  /** Single hairs over the tuft: they break its outline into fibres, fan out where it is
   *  pressed, and a few stray past the point. Fixed per hair: where it sits around the
   *  tuft, how far out, how much longer, how much lighter. */
  const HAIRS = 300, HFROM = Math.floor(NS * 0.12);
  function makeHairs() {
    let seed = 11; const r = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const spec = Array.from({ length: HAIRS }, () => ({ th: r() * Math.PI * 2, rho: 0.96 + 0.1 * r(), ext: r() < 0.2 ? 1 + 3 * r() : r() * 1.2,
      fan: (r() - 0.5) * 2, tone: r() < 0.3 ? 1.5 + 0.6 * r() : 0.7 + 0.5 * r(), /* wet hair: some catch the light */ stop: r() < 0.15 ? 0.55 + 0.4 * r() : 1 }));
    const nPer = NS - HFROM;
    const geo = new T.BufferGeometry();
    geo.setAttribute("position", new T.BufferAttribute(new Float32Array(HAIRS * (nPer - 1) * 2 * 3), 3));
    geo.setAttribute("color", new T.BufferAttribute(new Float32Array(HAIRS * (nPer - 1) * 2 * 3), 3));
    const lines = new T.LineSegments(geo, new T.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.85, depthWrite: false }));
    lines.frustumCulled = false; lines.renderOrder = 2;
    lines.userData.spec = spec;
    return lines;
  }
  function layHairs(lines, rings, floor, p, d, splay) {
    const pos = lines.geometry.attributes.position.array, col = lines.geometry.attributes.color.array;
    let o = 0;
    for (const h of lines.userData.spec) {
      let prev = null;
      for (let i = HFROM; i < NS; i++) {
        const R = rings[i], last = i === NS - 1;
        const fan = 1 + (splay ? 0.6 : 0.35) * R.fw * Math.abs(h.fan);         // pressed hair spreads
        const ang = h.th + 0.25 * R.fw * h.fan;
        const q = R.c.clone().addScaledVector(R.A, R.ra * h.rho * fan * Math.cos(ang)).addScaledVector(R.B, R.rb * h.rho * Math.sin(ang));
        if (last && d) q.addScaledVector(d, h.ext * (1 + p));                     // strays past the point
        if (q.z < floor + 0.6) q.z = floor + 0.6;
        const shade = (0.55 + 0.45 * Math.max(0, Math.sin(ang))) * h.tone;        // the underside is darker
        const cut = R.u > h.stop;                                                 // a short hair ends early
        if (prev) {                                                               // one segment from the ring before
          if (!cut) {
            pos.set([prev.x, prev.y, prev.z, q.x, q.y, q.z], o * 3);
            const c = R.col; col.set([c[0] * shade, c[1] * shade, c[2] * shade, c[0] * shade, c[1] * shade, c[2] * shade], o * 3);
          } else { pos.set([0, 0, -9999, 0, 0, -9999], o * 3); col.fill(0, o * 3, o * 3 + 6); }
          o += 2;
        }
        prev = q;
      }
    }
    lines.geometry.attributes.position.needsUpdate = true; lines.geometry.attributes.color.needsUpdate = true;
  }
  function placeRig(rig, F, axis) {
    rig.position.copy(F);
    rig.quaternion.setFromUnitVectors(V(0, 1, 0), axis.clone().normalize());
  }

  let tuft, rig, group, key, shade;
  function envMap(renderer) {
    // a dim room with one large window to the upper left: reflections in the metal, the
    // lacquer and the glass need dark around the light, or everything reads as plastic
    const env = new T.Scene();
    env.add(new T.Mesh(new T.BoxGeometry(20, 20, 20), new T.MeshBasicMaterial({ color: new T.Color(0.06, 0.045, 0.035), side: T.BackSide })));
    const soft = (r, g, b) => {                       // a light with soft edges: brightest in its middle
      const c = document.createElement("canvas"); c.width = c.height = 128;
      const x = c.getContext("2d"), gr = x.createRadialGradient(64, 64, 8, 64, 64, 64);
      gr.addColorStop(0, "#fff"); gr.addColorStop(0.55, "#bbb"); gr.addColorStop(1, "#000");
      x.fillStyle = gr; x.fillRect(0, 0, 128, 128);
      const t = new T.CanvasTexture(c);
      return new T.MeshBasicMaterial({ map: t, color: new T.Color(r, g, b), side: T.DoubleSide });
    };
    const panel = (w, h, mat, dir) => {
      const m = new T.Mesh(new T.PlaneGeometry(w, h), mat);
      m.position.copy(dir.clone().normalize().multiplyScalar(9)); m.lookAt(0, 0, 0); env.add(m);
    };
    panel(10, 8, soft(9, 8.4, 7.6), V(-0.45, 0.35, 0.82));          // the window, upper left
    panel(8, 3, soft(0.7, 0.66, 0.6), V(0.55, -0.35, 0.75));         // the pale wall opposite, faint
    panel(30, 30, new T.MeshBasicMaterial({ color: new T.Color(0.2, 0.18, 0.15), side: T.DoubleSide }), V(0, 0, -1));   // the paper, throwing light back up
    const pm = new T.PMREMGenerator(renderer);
    const tex = pm.fromScene(env, 0.02).texture;
    pm.dispose();
    return tex;
  }
  function init(scene, renderer) {
    scene.environment = envMap(renderer);
    group = new T.Group(); scene.add(group);
    shade = new T.Mesh(new T.PlaneGeometry(3600, 2600), new T.ShadowMaterial({ color: 0x33241a, opacity: 0.4 }));
    shade.receiveShadow = true; shade.position.z = 0.3; group.add(shade);
    key = new T.DirectionalLight(0xfff0dc, 2.6);             // the window, upper left
    key.castShadow = true; key.shadow.mapSize.set(4096, 4096);
    Object.assign(key.shadow.camera, { left: -1500, right: 1500, top: 1500, bottom: -1500, near: 10, far: 5000 });
    key.shadow.bias = -0.0004; key.shadow.normalBias = 0.6;
    group.add(key, key.target, new T.HemisphereLight(0xfff4e6, 0x8a7a66, 0.9));
    const tuftMat = new T.MeshPhysicalMaterial({ vertexColors: true, map: hairTexture(), roughness: 0.38, metalness: 0,
      clearcoat: 0.8, clearcoatRoughness: 0.22, sheen: 0.5, sheenRoughness: 0.35, sheenColor: new T.Color(0.35, 0.3, 0.25), envMapIntensity: 0.9 });
    const lacquer = new T.MeshPhysicalMaterial({ color: "#134358", roughness: 0.42, clearcoat: 0.7, clearcoatRoughness: 0.16, envMapIntensity: 0.62 });
    const brass = new T.MeshStandardMaterial({ color: "#d9b064", metalness: 1, roughness: 0.22, envMapIntensity: 1.35 });
    tuft = makeTuft(tuftMat); rig = makeRig(lacquer, brass); tuft.userData.hairs = makeHairs();
    group.add(tuft, rig, tuft.userData.hairs);
  }
  /** Pose it: { tip, axis, drag, press, halfW, floor, paint, load, wet, splay, trail, bend }, or null to put it away. */
  function pose(s) {
    group.visible = !!s; if (!s) return;
    const tip = W3(s.tip), axis = W3(s.axis), drag = W3({ x: s.drag.x, y: s.drag.y, z: 0 });
    const F = layTuft(tuft, { tip, axis, drag, press: s.press, halfW: s.halfW, floor: s.floor, paint: s.paint, load: s.load, wet: s.wet,
      splay: s.splay, trail: s.trail, bend: s.bend ? W3({ x: s.bend.x, y: s.bend.y, z: 0 }) : null });
    placeRig(rig, F, axis);
    const cx = tip.x, cy = tip.y;
    shade.position.x = cx; shade.position.y = cy;
    key.position.set(cx - 0.38 * 3000, cy + 0.3 * 3000, 0.88 * 3000); key.target.position.set(cx, cy, 0);
    key.target.updateMatrixWorld();
  }
  window.Brush = { init, pose, DIM };
})();
