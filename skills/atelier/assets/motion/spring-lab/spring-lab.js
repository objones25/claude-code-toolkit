/* spring-lab: damped springs as CSS linear() easings that take on the theme's motion character.
   springLab.apply(el) writes --spring-<name> and --spring-<name>-dur on el and rewrites them on theme change.
   Under a steps() theme the spring is re-drawn as a staircase with the theme's frame count. */
(function () {
  const PRESETS = {
    gentle: { stiffness: 170, damping: 26, mass: 1 },
    snappy: { stiffness: 420, damping: 32, mass: 1 },
    bouncy: { stiffness: 260, damping: 14, mass: 1 },
  };
  const SETTLE_MAX_S = 10;

  /* position(t) of a spring released at 0 with target 1 */
  function position({ stiffness, damping, mass = 1 }) {
    if (!(stiffness > 0 && damping > 0 && mass > 0)) throw new RangeError('stiffness, damping and mass must be > 0');
    const w = Math.sqrt(stiffness / mass), z = damping / (2 * Math.sqrt(stiffness * mass));
    if (Math.abs(z - 1) < 1e-4) return (t) => 1 - Math.exp(-w * t) * (1 + w * t);
    if (z < 1) {
      const wd = w * Math.sqrt(1 - z * z);
      return (t) => 1 - Math.exp(-z * w * t) * (Math.cos(wd * t) + (z * w / wd) * Math.sin(wd * t));
    }
    const s = Math.sqrt(z * z - 1), r1 = -w * (z - s), r2 = -w * (z + s);
    return (t) => 1 - (r2 * Math.exp(r1 * t) - r1 * Math.exp(r2 * t)) / (r2 - r1);
  }

  /* seconds until the spring stays within 0.2% of the target */
  function settle(x) {
    let last = 0;
    for (let t = 0; t <= SETTLE_MAX_S; t += 0.005) if (Math.abs(x(t) - 1) > 0.002) last = t;
    return last + 0.005;
  }

  /* Ramer-Douglas-Peucker: keep only the stops needed to stay within `tolerance` of the curve */
  function simplify(pts, tolerance) {
    const [a, b] = [pts[0], pts[pts.length - 1]];
    let worst = 0, at = 0;
    for (let i = 1; i < pts.length - 1; i++) {
      const lerp = a[1] + (b[1] - a[1]) * (pts[i][0] - a[0]) / (b[0] - a[0]);
      const d = Math.abs(pts[i][1] - lerp);
      if (d > worst) { worst = d; at = i; }
    }
    if (worst <= tolerance) return [a, b];
    return simplify(pts.slice(0, at + 1), tolerance).concat(simplify(pts.slice(at), tolerance).slice(1));
  }

  const num = (v) => +v.toFixed(3);

  function easing(x, settle_s, frames = 0, tolerance = 0.004) {
    if (frames) {
      const stairs = Array.from({ length: frames }, (_, i) =>
        `${num(x((i / frames) * settle_s))} ${num(i / frames * 100)}% ${num((i + 1) / frames * 100)}%`);
      return `linear(${stairs.join(', ')}, 1 100%)`;
    }
    const pts = Array.from({ length: 301 }, (_, i) => [i / 300, i === 300 ? 1 : x((i / 300) * settle_s)]);
    const stops = simplify(pts, tolerance);
    return `linear(${stops.map(([p, v], i) => (i === 0 || i === stops.length - 1 ? num(v) : `${num(v)} ${+(p * 100).toFixed(2)}%`)).join(', ')})`;
  }

  /* frame count of a steps() theme curve, 0 for smooth themes */
  const frames = (el) => +(getComputedStyle(el).getPropertyValue('--ease-spring').match(/^\s*steps\(\s*(\d+)/)?.[1] ?? 0);

  function solve(el, params) {
    const x = position(params), settle_s = settle(x), n = frames(el);
    return { x, settle_s, frames: n, easing: easing(x, settle_s, n), duration_ms: Math.round(settle_s * 1000) };
  }

  function apply(el = document.documentElement, presets = PRESETS) {
    const write = () => {
      for (const [name, params] of Object.entries(presets)) {
        const s = solve(el, params);
        el.style.setProperty(`--spring-${name}`, s.easing);
        /* the page's own --dur-3 is 0ms under reduced motion (and in still themes), which zeroes this too */
        el.style.setProperty(`--spring-${name}-dur`, `min(${s.duration_ms}ms, var(--dur-3, 1s) * 1000)`);
      }
    };
    write();
    const mo = new MutationObserver(write);
    mo.observe(document.documentElement, { attributes: true, subtree: true, attributeFilter: ['data-theme'] });
    return () => mo.disconnect();
  }

  window.springLab = { PRESETS, position, settle, easing, solve, apply };
})();
