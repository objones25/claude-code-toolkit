/* atelier fields: the lifecycle every field element shares. Needs atelier.js; load it before the field's own file.
   A field is a block that paints a canvas behind its own children.
   Motion started on its own settles after 5 s (WCAG 2.2.2). `pause-button` adds a control and keeps it moving;
   `endless` keeps it moving and leaves the control to the page. Pointer movement wakes it again.
   Subclass hooks: setup() once, colors() on theme change, resize() on size change, draw(seconds). */
(function () {
  if (window.AtelierField) return;

  const PIXELS_MAX = 2e6;
  const FRAME_STEP_MAX_S = 0.1;
  const SETTLE_S = 5;
  const FPS_STEPPED = 4; // themes whose easing is steps() redraw like a terminal or e-ink panel

  const style = document.createElement('style');
  style.textContent = `
    :where(.field-host) { display: block; position: relative; isolation: isolate; }
    :where(.field-host) > .field__canvas {
      position: absolute; inset: 0; width: 100%; height: 100%; z-index: -1; pointer-events: none;
      opacity: var(--_field-intensity, var(--field-intensity, 1));
      -webkit-mask-image: var(--field-mask, none); mask-image: var(--field-mask, none);
    }
    .field__pause {
      position: absolute; right: var(--space-2); bottom: var(--space-2); z-index: 1; min-height: 24px; cursor: pointer;
      font: var(--text-xs) var(--font-body); color: var(--ink); background: var(--surface);
      border: var(--border-w) solid var(--line-strong); border-radius: var(--radius-s); padding: var(--space-1) var(--space-2);
    }
    .field__pause:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
    .field__sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }`;
  document.head.append(style);

  // value noise in 3D, 0..1; z is time
  const hash = (x, y, z) => {
    let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 2147483647);
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  };
  const mix = (a, b, t) => a + (b - a) * t;
  const fade = (t) => t * t * (3 - 2 * t);
  function noise(x, y, z) {
    const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z);
    const u = fade(x - xi), v = fade(y - yi), w = fade(z - zi);
    const plane = (k) => mix(mix(hash(xi, yi, k), hash(xi + 1, yi, k), u), mix(hash(xi, yi + 1, k), hash(xi + 1, yi + 1, k), u), v);
    return mix(plane(zi), plane(zi + 1), w);
  }

  class AtelierField extends HTMLElement {
    static observedAttributes = ['paused', 'speed', 'seed', 'pause-button', 'endless'];
    static noise = noise;

    /* atelier.js may still be loading when this file runs; window load is after every script and stylesheet */
    static define(name, cls, css) {
      style.textContent += `\n:where(${name}) { ${css} }`;
      const go = () => customElements.define(name, cls);
      if (window.atelier) go(); else addEventListener('load', go, { once: true });
    }

    num(name, fallback) {
      const raw = this.getAttribute(name);
      if (raw === null) return fallback;
      const n = Number(raw);
      if (!Number.isFinite(n)) throw new TypeError(`<${this.localName}> ${name}="${raw}" is not a number`);
      return n;
    }

    get paused() { return this.hasAttribute('paused'); }
    set paused(on) { this.toggleAttribute('paused', !!on); }

    connectedCallback() {
      this.classList.add('field-host');
      if (!this.canvas) {
        this.canvas = document.createElement('canvas');
        this.canvas.className = 'field__canvas';
        this.canvas.setAttribute('aria-hidden', 'true');
        this.prepend(this.canvas);
        this.time_s = this.num('seed', 7) * 13;
        this.setup();
      }
      this.abort = new AbortController();
      const signal = this.abort.signal;
      const motion = matchMedia('(prefers-reduced-motion: reduce)');
      motion.addEventListener('change', () => this.sync(), { signal });
      document.addEventListener('visibilitychange', () => this.sync(), { signal });
      if (document.readyState !== 'complete') addEventListener('load', () => this.refresh(), { signal });
      this.offTheme = atelier.onTheme(() => this.refresh());
      this.ran_s = 0;
      for (const type of ['pointerenter', 'pointermove']) {
        this.addEventListener(type, () => { this.ran_s = 0; this.sync(); }, { signal });
      }
      this.visible = false;
      this.io = new IntersectionObserver((entries) => { this.visible = entries.at(-1).isIntersecting; this.sync(); });
      this.io.observe(this);
      this.ro = new ResizeObserver(() => this.fit());
      this.ro.observe(this);
      this.fit();
    }

    disconnectedCallback() {
      this.stop();
      this.abort?.abort();
      this.offTheme?.();
      this.io?.disconnect();
      this.ro?.disconnect();
      this.abort = null;
    }

    attributeChangedCallback(name) {
      if (!this.abort) return;
      if (name === 'paused') this.ran_s = 0;
      if (name === 'seed') this.time_s = this.num('seed', 7) * 13;
      this.refresh();
    }

    /* canvas pixels per CSS pixel; shader fields lower it */
    scale() { return Math.min(devicePixelRatio || 1, 2); }

    fit() {
      this.w = this.clientWidth;
      this.h = this.clientHeight;
      if (!this.w || !this.h) return;
      const k = Math.min(this.scale(), Math.sqrt(PIXELS_MAX / (this.w * this.h)));
      this.px = k;
      this.canvas.width = Math.max(1, Math.round(this.w * k));
      this.canvas.height = Math.max(1, Math.round(this.h * k));
      this.resize();
      this.refresh();
    }

    /* re-read tokens and repaint; call it yourself if you theme by anything other than data-theme */
    refresh() {
      if (!this.abort || !this.w || !this.h) return;
      this.stepped = atelier.token(this, '--ease-out').startsWith('steps');
      this.frozen = parseFloat(atelier.token(this, '--dur-3')) === 0; // a theme with no motion (brutalist)
      this.toggleAttribute('data-dark', getComputedStyle(this).colorScheme.includes('dark'));
      this.colors();
      this.draw(this.time_s);
      this.sync();
    }

    /* nothing to move, so nothing to pause */
    get motionless() { return atelier.reducedMotion() || this.frozen || this.num('speed', 1) === 0; }
    get still() { return this.motionless || this.paused; }
    get endless() { return this.hasAttribute('endless') || this.hasAttribute('pause-button'); }

    control() {
      const wanted = this.abort && this.hasAttribute('pause-button') && !this.motionless;
      if (!wanted) { this.button?.remove(); this.button = null; return; }
      if (!this.button) {
        this.button = document.createElement('button');
        this.button.type = 'button';
        this.button.className = 'field__pause';
        this.button.addEventListener('click', () => { this.paused = !this.paused; });
        this.append(this.button);
      }
      const label = this.paused ? 'Play motion' : 'Pause motion';
      if (this.button.textContent !== label) this.button.textContent = label;
    }

    sync() {
      this.control();
      const run = this.abort && this.visible && !document.hidden && this.w && this.h && !this.still
        && (this.endless || this.ran_s < SETTLE_S);
      if (!run) return this.stop();
      if (this.raf) return;
      let last_ms = performance.now();
      const tick = (now_ms) => {
        this.raf = requestAnimationFrame(tick);
        const fps = this.stepped ? FPS_STEPPED : this.fps;
        const dt_ms = now_ms - last_ms;
        if (dt_ms < 1000 / fps - 2) return;
        last_ms = now_ms;
        // stepped themes advance by their whole (long) frame, so speed matches the smooth ones
        this.time_s += Math.min(dt_ms / 1000, this.stepped ? 1 / FPS_STEPPED : FRAME_STEP_MAX_S) * this.num('speed', 1);
        this.draw(this.time_s);
        this.ran_s += Math.min(dt_ms / 1000, 1 / FPS_STEPPED);
        if (!this.endless && this.ran_s >= SETTLE_S) this.stop();
      };
      this.raf = requestAnimationFrame(tick);
    }

    stop() { cancelAnimationFrame(this.raf); this.raf = 0; }

    setup() {}
    colors() {}
    resize() {}
    draw() {}
    get fps() { return 30; }
  }

  /* one full-screen triangle and a fragment shader; subclasses give `fragment` and set uniforms in paint() */
  class AtelierShaderField extends AtelierField {
    setup() {
      this.gl = this.canvas.getContext('webgl', { antialias: false });
      if (!this.gl) throw new Error(`<${this.localName}> needs WebGL; the content still renders without the backdrop`);
      this.canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); this.program = null; });
      this.canvas.addEventListener('webglcontextrestored', () => { this.build(); this.refresh(); });
      this.build();
    }

    build() {
      const gl = this.gl;
      const program = gl.createProgram();
      const add = (type, src) => {
        const s = gl.createShader(type);
        gl.shaderSource(s, src);
        gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
        gl.attachShader(program, s);
      };
      add(gl.VERTEX_SHADER, 'attribute vec2 p; void main(){ gl_Position = vec4(p, 0.0, 1.0); }');
      add(gl.FRAGMENT_SHADER, `#extension GL_OES_standard_derivatives : enable
        precision highp float;
        uniform vec2 size; uniform float time; uniform float px;
        float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
        float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
          return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
        float fbm(vec2 p){ float v = 0.0, a = 0.5; for (int i = 0; i < 4; i++) { v += a*noise(p); p = p*2.03 + 17.1; a *= 0.5; } return v; }
        ${this.fragment}`);
      gl.getExtension('OES_standard_derivatives');
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
      gl.useProgram(program);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const loc = gl.getAttribLocation(program, 'p');
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
      this.program = program;
    }

    uniform(name, ...values) {
      this.gl[`uniform${values.length}f`](this.gl.getUniformLocation(this.program, name), ...values);
    }

    color(uniform, token) {
      const [r, g, b] = atelier.rgb(this, token);
      this.uniform(uniform, r / 255, g / 255, b / 255);
    }

    colors() { if (this.program) this.paint(); }

    draw(t) {
      if (!this.program) return;
      const gl = this.gl;
      gl.viewport(0, 0, this.canvas.width, this.canvas.height);
      this.uniform('size', this.canvas.width, this.canvas.height);
      this.uniform('px', this.px);
      this.uniform('time', t % 3600); // keep float precision on long-running wall displays
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
  }

  window.AtelierField = AtelierField;
  window.AtelierShaderField = AtelierShaderField;
})();
