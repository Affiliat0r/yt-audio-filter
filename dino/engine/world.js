/*
 * The clay world: one fragment shader that marches rays through distance fields. No model, no
 * picture and no texture comes from outside. Everything that moves arrives as points and radii
 * (dinos.js) in world units; the ground is the same formula here and in GLSL, so feet stand on it.
 */
(function () {
  "use strict";
  const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  const riverX = (z) => 1.5 * Math.sin(z * 0.16) * ss(3, 12, Math.abs(z));
  const ground = (x, z) => {
    const d = Math.abs(x - riverX(z)), near = ss(-7, -30, z), flat = ss(3, 9, d);
    let h = 0.22 * Math.sin(x * 0.33 + 1) * Math.sin(z * 0.27 + 0.4) * flat;
    h += near * (3.4 + 2.2 * Math.sin(x * 0.13 + 0.6) + 1.5 * Math.sin(x * 0.29 + z * 0.1)) * ss(2, 16, d);
    return h - 1.15 * (1 - ss(1.55, 2.75, d));
  };
  const N = 32;                                                             // points per dinosaur

  const FRAG = `#version 300 es
  precision highp float; precision highp int;
  out vec4 O;
  uniform vec2 uRes, uJit; uniform float uT; uniform vec3 uCam, uAt; uniform float uLens, uGold;
  uniform vec4 P[${N * 3}]; uniform vec3 C[9]; uniform vec4 uTree[14]; uniform vec4 uRock[7]; uniform int uZero;
  const float WL = -0.34;
  #define SS smoothstep
  float h1(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
  float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(h1(i), h1(i+vec2(1,0)), f.x), mix(h1(i+vec2(0,1)), h1(i+vec2(1,1)), f.x), f.y); }
  float fb(vec2 p){ return 0.5*vn(p) + 0.27*vn(p*2.07+7.1) + 0.15*vn(p*4.3+19.7) + 0.08*vn(p*8.9+3.3); }
  float riverX(float z){ return 1.5 * sin(z * 0.16) * SS(3.0, 12.0, abs(z)); }
  float down(float a, float b, float x){ float t = clamp((x - a) / (b - a), 0.0, 1.0); return t*t*(3.0-2.0*t); }
  float ground(vec2 p){
    float d = abs(p.x - riverX(p.y)), near = down(-7.0, -30.0, p.y), flatt = SS(3.0, 9.0, d);
    float h = 0.22 * sin(p.x * 0.33 + 1.0) * sin(p.y * 0.27 + 0.4) * flatt;
    h += near * (3.4 + 2.2 * sin(p.x * 0.13 + 0.6) + 1.5 * sin(p.x * 0.29 + p.y * 0.1)) * SS(2.0, 16.0, d);
    return h - 1.15 * (1.0 - SS(1.55, 2.75, d));
  }
  float smin(float a, float b, float k){ float h = max(k - abs(a - b), 0.0) / k; return min(a, b) - h*h*k*0.25; }
  float cone(vec3 p, vec4 a, vec4 b){ vec3 d = b.xyz - a.xyz, q = p - a.xyz; float h = clamp(dot(q, d) / dot(d, d), 0.0, 1.0); return length(q - d*h) - mix(a.w, b.w, h); }
  // the nearest place on a quadratic curve: (distance, where along it)
  vec2 bez(vec3 pos, vec3 A, vec3 B, vec3 C_){
    vec3 a = B - A, b = A - 2.0*B + C_, c = a * 2.0, d = A - pos;
    float kk = 1.0 / max(dot(b, b), 1e-4), kx = kk * dot(a, b), ky = kk * (2.0*dot(a, a) + dot(d, b)) / 3.0, kz = kk * dot(d, a);
    float p = ky - kx*kx, p3 = p*p*p, q = kx*(2.0*kx*kx - 3.0*ky) + kz, h = q*q + 4.0*p3;
    if (h >= 0.0) { h = sqrt(h); vec2 x = (vec2(h, -h) - q) / 2.0, uv = sign(x) * pow(abs(x), vec2(1.0/3.0)); float t = clamp(uv.x + uv.y - kx, 0.0, 1.0); return vec2(length(d + (c + b*t)*t), t); }
    float z = sqrt(-p), v = acos(clamp(q / (p*z*2.0), -1.0, 1.0)) / 3.0, m = cos(v), n = sin(v) * 1.732050808;
    vec2 t = clamp(vec2(m + m, -n - m) * z - kx, 0.0, 1.0); vec3 u = d + (c + b*t.x)*t.x, w = d + (c + b*t.y)*t.y; float du = dot(u, u), dw = dot(w, w);
    return du < dw ? vec2(sqrt(du), t.x) : vec2(sqrt(dw), t.y);
  }
  float dino(int i, vec3 p){
    int o = i * ${N}; vec4 bd = P[o+21]; float far = length(p - bd.xyz) - bd.w; if (far > 0.5) return far;
    float s = P[o+22].w, d = cone(p, P[o], P[o+1]);
    vec2 n = bez(p, P[o+3].xyz, P[o+2].xyz, P[o+4].xyz), t = bez(p, P[o].xyz, P[o+5].xyz, P[o+6].xyz);
    d = smin(d, n.x - mix(P[o+2].w, P[o+4].w, SS(0.0, 0.62, n.y)), 0.60*s);
    d = smin(d, t.x - mix(P[o+5].w, P[o+6].w, SS(-0.12, 1.0, t.y)), 0.34*s);
    d = smin(d, cone(p, P[o+7], P[o+8]), 0.16*s);
    for (int k = uZero; k < 4; k++) { int q = o + 9 + k*3; float l = smin(cone(p, P[q], P[q+1]), cone(p, P[q+1], P[q+2]), 0.02*s);
      vec3 f = p - P[q+2].xyz; f.y *= 1.35; l = smin(l, (length(f) - P[q+2].w * 1.22) * 0.8, 0.10*s); d = smin(d, l, 0.22*s); }
    return d;
  }
  float tree(vec4 T, vec3 p){
    float s = T.w; vec3 q = (p - T.xyz) / s; float far = length(q - vec3(0.0, 1.9, 0.0)) - 2.1; if (far > 0.6) return far * s;
    float id = fract(T.x * 0.37 + T.z * 0.71);
    float d = cone(q, vec4(0.0, -0.2, 0.0, 0.20), vec4(0.10*sin(id*9.0), 1.7, 0.0, 0.11));
    float c = length(q - vec3(0.0, 2.35, 0.0)) - 0.92; c = smin(c, length(q - vec3(0.75, 1.95, 0.25*id)) - 0.62, 0.25); c = smin(c, length(q - vec3(-0.72, 2.0, 0.2)) - 0.66, 0.25);
    c = smin(c, length(q - vec3(0.1, 1.95, 0.72)) - 0.6, 0.25); c += 0.035 * sin(q.x*9.0 + id*6.0) * sin(q.y*8.0) * sin(q.z*9.0);
    return min(d, c) * s * 0.72;
  }
  float rock(vec4 R, vec3 p){ vec3 q = p - R.xyz; q.y *= 1.75; return (length(q) - R.w + 0.05 * sin(q.x*3.1 + R.x) * sin(q.z*3.7 + R.z)) * 0.57; }
  // little tufts and flowers, one to a cell
  float tuft(vec3 p, float g, out float kind){
    vec2 c = floor(p.xz / 0.9), r = vec2(h1(c), h1(c + 31.7)), m = (c + 0.5 + (r - 0.5) * 0.45) * 0.9; kind = h1(c + 77.0);
    float d = abs(m.x - riverX(m.y)); if (d < 2.95 || kind < 0.42) return 0.35;
    vec3 q = vec3(p.x - m.x, p.y - g, p.z - m.y); float H = 0.16 + 0.17 * r.x, e = 1e3;
    for (int k = uZero; k < 3; k++) { float a = 2.1 * float(k) + r.y * 6.0; vec3 b = vec3(cos(a) * 0.10, H * (k == 0 ? 1.15 : 0.8), sin(a) * 0.10); b.x += 0.02 * sin(uT * 1.7 + m.x * 2.0 + m.y); e = min(e, cone(q, vec4(0, 0, 0, 0.032), vec4(b, 0.012))); 
      if (k == 0 && kind > 0.86) { vec3 f = q - b; f.y *= 1.5; e = min(e, (length(f) - 0.062) * 0.7); } }
    return min(e, 0.35);
  }
  /** (distance, what): 0 ground, 1-3 a dinosaur, 4 tree, 5 rock, 6 tuft */
  vec2 map(vec3 p){
    float g = ground(p.xz), dy = p.y - g; vec2 r = vec2(dy * (p.z < -6.0 ? 0.62 : 0.72), 0.0);
    if (dy < 0.5 && p.z > -9.0) { float k, f = tuft(p, g, k); if (f < r.x) r = vec2(f, 6.0); }
    for (int i = uZero; i < 3; i++) { float d = dino(i, p); if (d < r.x) r = vec2(d, 1.0 + float(i)); }
    for (int i = uZero; i < 7; i++) { float d = rock(uRock[i], p); if (d < r.x) r = vec2(d, 5.0); }
    if (p.y < 9.0) for (int i = uZero; i < 14; i++) { float d = tree(uTree[i], p); if (d < r.x) r = vec2(d, 4.0); }
    return r;
  }
  vec2 march(vec3 o, vec3 d, float t, float far, int steps){
    for (int i = uZero; i < steps; i++) { vec2 m = map(o + d*t); if (m.x < 0.0006 * t + 0.0004) return vec2(t, m.y); t += m.x; if (t > far) break; }
    return vec2(-1.0);
  }
  vec3 normal(vec3 p, float e){ vec3 n = vec3(0.0); for (int i = uZero; i < 4; i++) { vec3 k = 0.5773 * (2.0 * vec3(float((i + 3) >> 1 & 1), float(i >> 1 & 1), float(i & 1)) - 1.0); n += k * map(p + k*e).x; } return normalize(n); }
  float shadow(vec3 o, vec3 d){
    float r = 1.0, t = 0.03; for (int i = uZero; i < 44; i++) { float h = map(o + d*t).x; r = min(r, 0.5 + 0.5 * h / (0.045 * t + 0.004)); if (r < 0.0) break; t += clamp(h, 0.02, 0.9); if (t > 16.0) break; }
    r = max(r, 0.0); return r*r*(3.0 - 2.0*r);
  }
  float ao(vec3 p, vec3 n){ float a = 0.0, w = 1.0; for (int i = uZero; i < 5; i++) { float h = 0.02 + 0.13 * float(i); a += (h - map(p + n*h).x) * w; w *= 0.78; } return clamp(1.0 - 1.15 * a, 0.0, 1.0); }

  const vec3 SUN = normalize(vec3(-0.52, 0.56, 0.58));
  vec3 sky(vec3 d, bool clouds){
    float y = max(d.y, 0.0); vec3 c = mix(mix(vec3(0.72, 0.87, 0.95), vec3(1.0, 0.80, 0.58), uGold), mix(vec3(0.12, 0.42, 0.84), vec3(0.17, 0.42, 0.78), uGold), 1.0 - exp(-3.2 * y));
    if (clouds) { vec2 q = d.xz / (y + 0.16); float n = fb(q * 0.85 + vec2(uT * 0.012, 3.0)), k = SS(0.56, 0.70, n) * SS(0.0, 0.10, d.y), l = SS(0.45, 0.8, fb(q * 0.85 + vec2(uT * 0.012 - 0.10, 3.12)));
      c = mix(c, mix(vec3(1.5, 1.47, 1.40), vec3(1.12, 1.15, 1.22), l * 0.6), k * 0.9); }
    return c;
  }
  vec3 dinoCol(int i, vec3 p, vec3 n){
    int o = i * ${N}; float s = P[o+22].w; vec3 up = P[o+22].xyz, main = C[i*3], dark = C[i*3+1], pale = C[i*3+2], ax = P[o+1].xyz - P[o].xyz;
    float h = dot(p - P[o].xyz, ax) / dot(ax, ax);
    vec2 a = bez(p, P[o+3].xyz, P[o+2].xyz, P[o+4].xyz), t = bez(p, P[o].xyz, P[o+5].xyz, P[o+6].xyz);
    float u = h * 2.0;   // one measure from the tail's tip to the head, without a step where they join
    u = mix(u, 2.3 + 4.8 * a.y, SS(0.02, 0.20, a.y)); u = mix(u, -3.7 * t.y, SS(0.02, 0.20, t.y) * (1.0 - SS(0.02, 0.20, a.y)));
    float top = dot(n, up), st = sin(u * 3.14159 * 0.92 + 0.5), head = min(length(p - P[o+7].xyz) / P[o+7].w, length(p - P[o+8].xyz) / P[o+8].w);
    vec3 c = mix(main, dark, SS(0.05, 0.70, st) * SS(0.12, 0.62, top + 0.10 * sin(u * 7.0)) * SS(1.0, 1.35, head) * 0.85);
    float leg = 1e3; for (int k = uZero; k < 4; k++) { vec4 f = P[o + 11 + k*3]; leg = min(leg, (length(p - f.xyz) - f.w) / s); }
    c = mix(c, pale, SS(-0.30, -0.72, top) * SS(0.02, 0.25, leg));
    return mix(c, dark, SS(0.16, 0.05, leg) * 0.8);
  }
  vec3 shade(vec3 ro, vec3 rd, float t, float id, bool full){
    vec3 p = ro + rd*t, n = normal(p, 0.0012 * t + 0.0006), c; float spec = 0.05, sub = 0.0, rough = 26.0;
    float clay = (fb(p.xz * 5.0 + p.y * 4.0) - 0.5);
    if (id < 0.5) {
      float d = abs(p.x - riverX(p.z)), m = fb(p.xz * 0.55), f = fb(p.xz * 3.1);
      c = mix(vec3(0.30, 0.47, 0.13), vec3(0.47, 0.60, 0.19), SS(0.32, 0.66, m)); c *= 0.86 + 0.28 * f;
      c = mix(c, vec3(0.20, 0.37, 0.17), down(-9.0, -34.0, p.z) * 0.45);
      c = mix(vec3(0.66, 0.52, 0.33) * (0.84 + 0.32 * f), c, SS(2.45, 3.0, d + 0.5 * (f - 0.5))); c *= mix(0.55, 1.0, SS(WL - 0.1, WL + 0.10, p.y)); sub = 0.10;
    } else if (id < 3.5) { c = dinoCol(int(id - 0.5), p, n); spec = 0.16; rough = 34.0; sub = 0.30; n = normalize(n + 0.035 * (vec3(vn(p.zy * 26.0), vn(p.xz * 26.0), vn(p.xy * 26.0)) - 0.5)); }
    else if (id < 4.5) { float tr = 1e3, top = 0.0; for (int i = uZero; i < 14; i++) { float e = length(p.xz - uTree[i].xz) / uTree[i].w; if (e < tr) { tr = e; top = (p.y - uTree[i].y) / uTree[i].w; } }
      c = mix(vec3(0.17, 0.40, 0.16), vec3(0.42, 0.60, 0.20), SS(1.2, 3.2, top)); if (tr < 0.25 && top < 1.75) c = vec3(0.42, 0.25, 0.14); sub = 0.22; }
    else if (id < 5.5) { c = mix(vec3(0.50, 0.49, 0.50), vec3(0.66, 0.63, 0.59), SS(0.3, 0.7, fb(p.xz * 2.3 + p.y))); c = mix(c, vec3(0.34, 0.46, 0.18), SS(0.72, 0.95, n.y) * SS(0.48, 0.62, fb(p.xz * 1.9 + 4.0)) * 0.8); c *= mix(0.5, 1.0, SS(WL, WL + 0.14, p.y)); }
    else { float k; tuft(p, ground(p.xz), k); float hh = p.y - ground(p.xz); c = mix(vec3(0.22, 0.42, 0.12), vec3(0.56, 0.70, 0.24), SS(0.0, 0.3, hh)); if (k > 0.86 && hh > 0.145) c = k > 0.95 ? vec3(0.98, 0.80, 0.25) : k > 0.90 ? vec3(0.96, 0.95, 0.90) : vec3(0.93, 0.44, 0.40); sub = 0.3; }
    c *= 1.0 + 0.14 * clay;
    float nl = dot(n, SUN), sh = nl > -0.2 ? shadow(p + n * 0.012, SUN) : 0.0, oc = full ? ao(p, n) : 0.8;
    float wrap = clamp((nl + sub) / (1.0 + sub), 0.0, 1.0); vec3 sunc = mix(vec3(1.0, 0.95, 0.84), vec3(1.0, 0.78, 0.52), uGold) * 2.75;
    vec3 l = sunc * wrap * sh + (0.5 + 0.5 * n.y) * mix(vec3(0.50, 0.66, 0.86), vec3(0.62, 0.62, 0.74), uGold) * 0.86 * oc + clamp(0.5 - 0.5 * n.y, 0.0, 1.0) * vec3(0.34, 0.34, 0.16) * 0.7 * oc;
    vec3 hv = normalize(SUN - rd); c = c * l + spec * sunc * pow(max(dot(n, hv), 0.0), rough) * sh + 0.10 * oc * pow(1.0 + min(dot(n, rd), 0.0), 3.0) * sky(reflect(rd, n), false);
    float fog = 1.0 - exp(-pow(t * 0.0155, 1.7)); return mix(c, sky(normalize(vec3(rd.x, max(rd.y, 0.02), rd.z)), false) * 0.97, fog);
  }
  void main(){
    vec2 q = (gl_FragCoord.xy + uJit - 0.5 * uRes) / uRes.y; vec3 f = normalize(uAt - uCam), r = normalize(cross(f, vec3(0, 1, 0))), u = cross(r, f), rd = normalize(f * uLens + r * q.x + u * q.y);
    vec2 h = march(uCam, rd, 0.1, 95.0, 190); vec3 col = h.x > 0.0 ? shade(uCam, rd, h.x, h.y, true) : sky(rd, true);
    float tw = (WL - uCam.y) / rd.y;
    if (tw > 0.0 && tw < 80.0 && (h.x < 0.0 || tw < h.x)) {                // through the river's surface
      vec3 p = uCam + rd * tw; float d = abs(p.x - riverX(p.z));
      if (d < 3.2) {
        vec2 w = vec2(p.x * 2.1, p.z * 1.1 - uT * 1.9); float e = 0.05, a = fb(w) + 0.45 * fb(w * 2.7 + uT * 0.3), fade = 1.0 / (1.0 + 0.0055 * tw * tw);
        vec2 g = vec2(fb(w + vec2(e, 0)) + 0.45 * fb((w + vec2(e, 0)) * 2.7 + uT * 0.3) - a, fb(w + vec2(0, e)) + 0.45 * fb((w + vec2(0, e)) * 2.7 + uT * 0.3) - a) / e; vec3 n = normalize(vec3(-g.x * 0.055 * fade, 1.0, -g.y * 0.055 * fade));
        float depth = h.x > 0.0 ? h.x - tw : 3.0, fr = 0.03 + 0.97 * pow(1.0 - max(dot(-rd, n), 0.0), 5.0); vec3 rr = reflect(rd, n); rr.y = abs(rr.y); vec2 m = march(p + vec3(0, 0.02, 0), rr, 0.05, 30.0, 60);
        vec3 re = m.x > 0.0 ? shade(p, rr, m.x, m.y, false) : sky(rr, true), body = col * exp(-depth * vec3(1.55, 0.62, 0.50)) + vec3(0.05, 0.27, 0.31) * (1.0 - exp(-depth * 1.15)) * 1.15;
        float near = map(p).x, ring = SS(0.30, 0.0, near + 0.16 * (fb(vec2(p.x * 3.0, p.z * 3.0 - uT * 1.4)) - 0.5) * 2.0), lines = SS(0.60, 0.72, fb(vec2(p.x * 3.4, p.z * 0.9 - uT * 1.5))) * 0.22;
        vec3 hv = normalize(SUN - rd); col = mix(body, re, clamp(fr * 1.1 + 0.05, 0.0, 1.0)) + vec3(1.0, 0.92, 0.75) * 1.3 * pow(max(dot(n, hv), 0.0), 220.0);
        col = mix(col, vec3(0.93, 0.97, 0.98) * 1.15, clamp(ring * 0.72 + lines * fade, 0.0, 1.0));
      }
    }
    O = vec4(min(col, 6.0), 1.0);
  }`;
  const OUT = `#version 300 es
  precision highp float; out vec4 O; uniform sampler2D t; uniform float k, fade, seed; uniform vec2 uRes;
  float h(vec2 p){ p = fract(p * vec2(123.34, 456.21) + seed); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  void main(){ vec2 uv = gl_FragCoord.xy / uRes; vec3 c = texture(t, uv).rgb * k; vec2 q = (uv - 0.5) * vec2(1.0, 0.8); c *= 1.0 - 0.34 * smoothstep(0.30, 0.85, length(q));
    c *= 0.50; c = clamp((c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14), 0.0, 1.0); float g = dot(c, vec3(0.3, 0.59, 0.11)); c = mix(vec3(g), c, 1.20);
    c = pow(max(c, 0.0), vec3(1.0 / 2.2)) * fade; O = vec4(c + (h(gl_FragCoord.xy) - 0.5) / 255.0, 1.0); }`;

  function start(W, H) {
    const cv = document.createElement("canvas"); cv.width = W; cv.height = H; document.body.appendChild(cv);
    const gl = cv.getContext("webgl2", { preserveDrawingBuffer: true, antialias: false, powerPreference: "high-performance" }); gl.getExtension("EXT_color_buffer_float"); gl.getExtension("EXT_float_blend");
    const prog = (fs) => { const p = gl.createProgram(); [[gl.VERTEX_SHADER, "#version 300 es\nvoid main(){ vec2 p = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 4.0 - 1.0; gl_Position = vec4(p, 0.0, 1.0); }"], [gl.FRAGMENT_SHADER, fs]].forEach(([k, s]) => { const o = gl.createShader(k); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); gl.attachShader(p, o); });
      gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error("link: " + gl.getProgramInfoLog(p)); const cache = {}; return { p, u: (n) => (n in cache ? cache[n] : (cache[n] = gl.getUniformLocation(p, n))) }; };
    const A = prog(FRAG), B = prog(OUT), tex = gl.createTexture(), fbo = gl.createFramebuffer(); gl.bindTexture(gl.TEXTURE_2D, tex); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, W, H);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST); gl.bindFramebuffer(gl.FRAMEBUFFER, fbo); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    /** scenes: one state per moment across the shutter; the picture is their mean. */
    return function draw(scenes, fade, seed) {
      gl.viewport(0, 0, W, H); gl.bindFramebuffer(gl.FRAMEBUFFER, fbo); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.useProgram(A.p); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      const n = scenes.length; gl.uniform2f(A.u("uRes"), W, H); gl.uniform1i(A.u("uZero"), 0);
      scenes.forEach((s, i) => { gl.uniform2f(A.u("uJit"), ((i * 0.754877) % 1) - 0.5, ((i * 0.569840 + 0.3) % 1) - 0.5); gl.uniform1f(A.u("uT"), s.t); gl.uniform1f(A.u("uLens"), s.cam.lens); gl.uniform1f(A.u("uGold"), s.gold);
        gl.uniform3fv(A.u("uCam"), s.cam.pos); gl.uniform3fv(A.u("uAt"), s.cam.at); gl.uniform4fv(A.u("P"), s.points); gl.uniform3fv(A.u("C"), s.colours); gl.uniform4fv(A.u("uTree"), s.trees); gl.uniform4fv(A.u("uRock"), s.rocks);
        gl.enable(gl.SCISSOR_TEST); const TY = 4; for (let y = 0; y < TY; y++) { gl.scissor(0, Math.floor(y * H / TY), W, Math.ceil(H / TY)); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.flush(); } gl.disable(gl.SCISSOR_TEST); });
      gl.disable(gl.BLEND); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.useProgram(B.p); gl.uniform2f(B.u("uRes"), W, H); gl.uniform1f(B.u("k"), 1 / n); gl.uniform1f(B.u("fade"), fade); gl.uniform1f(B.u("seed"), seed); gl.drawArrays(gl.TRIANGLES, 0, 3);
    };
  }
  window.World = { start, ground, riverX, N, ss };
})();
