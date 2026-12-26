/*
 * What every brush film needs from the graphics card: a camera above the paper, textures that
 * free their memory once uploaded, the paper's tooth, the light of a window, and a frame that is
 * the mean of moments across the shutter, in linear light, then developed.
 */
(function () {
  "use strict";
  const T = window.THREE, P = window.Paint, { smooth, clamp } = P;
  window.Stage = function ({ W, H, HC }) {
    const canvas = document.createElement("canvas"); canvas.width = W; canvas.height = H; document.body.appendChild(canvas);
    const renderer = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true });
    renderer.setPixelRatio(1); renderer.setSize(W, H, false); renderer.toneMapping = T.NoToneMapping; renderer.useLegacyLights = false;
    renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFShadowMap;
    const cam = new T.PerspectiveCamera((2 * Math.atan(H / 2 / HC) * 180) / Math.PI, W / H, 60, 60000), scene = new T.Scene();
    const tex = (data, w, h, fmt, type, mip) => { const x = new T.DataTexture(data, w, h, fmt, type); x.minFilter = mip ? T.LinearMipmapLinearFilter : T.LinearFilter; x.magFilter = T.LinearFilter;
      x.generateMipmaps = !!mip; x.anisotropy = mip ? 8 : 1; x.needsUpdate = true; x.onUpdate = () => { x.image.data = null; x.onUpdate = null; }; return x; };
    const RGBA = [T.RGBAFormat, T.UnsignedByteType];
    const tooth = (() => { const x = new T.DataTexture(P.tooth(1024), 1024, 1024, T.RedFormat, T.UnsignedByteType); x.wrapS = x.wrapT = T.RepeatWrapping; x.minFilter = T.LinearMipmapLinearFilter; x.magFilter = T.LinearFilter; x.generateMipmaps = true; x.anisotropy = 8; x.needsUpdate = true; return x; })();
    const rt = (samples) => new T.WebGLRenderTarget(W, H, { type: T.HalfFloatType, samples, depthBuffer: samples > 0, minFilter: T.LinearFilter, magFilter: T.LinearFilter, generateMipmaps: false });
    const shot = rt(4), sum = rt(0), quadCam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), QV = "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }";
    const add = new T.ShaderMaterial({ vertexShader: QV, fragmentShader: "varying vec2 vUv; uniform sampler2D t; uniform float k; void main(){ gl_FragColor = vec4(min(texture2D(t, vUv).rgb, vec3(8.0)) * k, 1.0); }",
      uniforms: { t: { value: shot.texture }, k: { value: 1 } }, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor, blendEquation: T.AddEquation, depthTest: false, depthWrite: false });
    const out = new T.ShaderMaterial({ vertexShader: QV, depthTest: false, depthWrite: false, uniforms: { t: { value: sum.texture }, fade: { value: 1 }, seed: { value: 0 } }, fragmentShader: `
      varying vec2 vUv; uniform sampler2D t; uniform float fade, seed;
      float h(vec2 p){ p = fract(p * vec2(123.34, 456.21) + seed); p += dot(p, p + 45.32); return fract(p.x * p.y); }
      void main(){
        vec3 c = texture2D(t, vUv).rgb; vec2 q = (vUv - 0.5) * vec2(1.0, 0.86); c *= 1.0 - smoothstep(0.32, 0.78, length(q)) * 0.22;
        c = mix(c, 1.0 - 0.14 * exp(-(c - 0.86) / 0.14), step(0.86, c));
        c = mix(c * 12.92, 1.055 * pow(max(c, vec3(0.0)), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)) * fade;
        gl_FragColor = vec4(c + (h(gl_FragCoord.xy) + h(gl_FragCoord.xy + 17.0) - 1.0) / 255.0, 1.0);
      }` });
    const quad = new T.Mesh(new T.PlaneGeometry(2, 2), add), qs = new T.Scene(); quad.frustumCulled = false; qs.add(quad);
    const time = { value: 0 };
    const NOISE = `
      uniform float uTime;
      float hsh(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
      float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hsh(i), hsh(i + vec2(1,0)), f.x), mix(hsh(i + vec2(0,1)), hsh(i + vec2(1,1)), f.x), f.y); }
      float fb(vec2 p){ return 0.5 * vn(p) + 0.3 * vn(p * 2.1 + 7.0) + 0.2 * vn(p * 4.3 + 19.0); }
      // the light of the room: a window, and leaves outside it that hardly move
      vec3 daylight(vec2 p){ vec2 q = p / 620.0; float a = vn(q + vec2(uTime * 0.045, uTime * 0.02)) * 0.6 + vn(q * 2.3 - vec2(uTime * 0.06, 0.0)) * 0.4;
        return mix(vec3(0.945, 0.952, 0.975), vec3(1.03, 1.015, 0.985), smoothstep(0.28, 0.68, a)); }`;
    return { renderer, scene, cam, tex, RGBA, tooth, time, NOISE,
      blank4: tex(new Uint8Array(4), 1, 1, ...RGBA), blank1: tex(new Float32Array([1e5]), 1, 1, T.RedFormat, T.FloatType),
      aim(c) { cam.position.set(c.x, -c.y, HC / c.z); cam.up.set(0, 1, 0); cam.lookAt(c.x, -c.y, 0); cam.near = Math.max(60, HC / c.z - 2400); cam.far = HC / c.z + 400; cam.updateProjectionMatrix(); cam.updateMatrixWorld(); },
      /** One frame at ``tt``: ``once`` sets the scene for a moment; ``px`` = how far things move while the shutter is open. */
      frame(tt, px, once, fade, END) {
        const S = 1 / 60, n = clamp(Math.ceil(px / 2.5), 1, 24);
        renderer.setRenderTarget(sum); renderer.setClearColor(0, 1); renderer.clear();
        for (let i = 0; i < n; i++) {
          once(clamp(tt + ((i + 0.5) / n - 0.5) * S * (n > 1 ? 1 : 0), 0, END)); renderer.setRenderTarget(shot); renderer.render(scene, cam);
          quad.material = add; add.uniforms.k.value = 1 / n; renderer.autoClear = false; renderer.setRenderTarget(sum); renderer.render(qs, quadCam); renderer.autoClear = true;
        }
        quad.material = out; out.uniforms.fade.value = fade; out.uniforms.seed.value = (tt * 7.31) % 1; renderer.setRenderTarget(null); renderer.render(qs, quadCam);
        return n;
      } };
  };
})();
