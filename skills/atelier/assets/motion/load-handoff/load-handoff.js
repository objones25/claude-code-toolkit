/* loadHandoff(root, commit) turns a skeleton into content without a jump.
   root    holds [data-ghost] elements (atelier ghost-tile markup, or any skeleton marked the same way)
   commit  fills in the real values and leaves the loading state, e.g. tile.set('ready')
   Each bar travels to where its value landed and dissolves; bars whose shape changed a lot only cross-fade;
   the box grows or shrinks to its new height. Returns a promise. Under reduced motion or zero durations only commit runs. */
(function () {
  const BARS_MAX = 60, WAIT_MS_MAX = 2000;

  const box = (el, origin) => {
    const r = el.getBoundingClientRect();
    return { x: r.left - origin.left, y: r.top - origin.top, w: r.width, h: r.height };
  };
  /* morph when the value landed in something like the bar's shape */
  const alike = (a, b) => a.h > 0 && b.h > 0 && Math.max(a.h, b.h) / Math.min(a.h, b.h) < 1.6;

  /* ghost-tile holds a visible skeleton for a moment, so set('ready') may apply later */
  const loaded = (root) => new Promise((done, fail) => {
    if (root.dataset.state !== 'loading') return done();
    const observer = new MutationObserver(() => {
      if (root.dataset.state === 'loading') return;
      observer.disconnect();
      clearTimeout(timer);
      done();
    });
    observer.observe(root, { attributes: true, attributeFilter: ['data-state'] });
    const timer = setTimeout(() => { observer.disconnect(); fail(new Error('loadHandoff: still loading after commit()')); }, WAIT_MS_MAX);
  });

  async function loadHandoff(root, commit) {
    const style = getComputedStyle(root);
    const token = style.getPropertyValue('--load-handoff-dur').trim() || style.getPropertyValue('--dur-3').trim() || '480ms';
    const duration = matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : parseFloat(token) * (token.endsWith('ms') ? 1 : 1000);
    const skeleton = root.dataset.state === 'loading';
    let origin = root.getBoundingClientRect();
    const height = origin.height;
    const before = skeleton ? [...root.querySelectorAll('[data-ghost]')].slice(0, BARS_MAX).map((el) => box(el, origin)) : [];

    await commit();
    await loaded(root);
    /* nothing was on screen (a fast response), so there is nothing to hand off from */
    if (!duration || !skeleton) return;

    const easing = style.getPropertyValue('--load-handoff-ease').trim() || style.getPropertyValue('--ease-in-out').trim() || 'ease-in-out';
    origin = root.getBoundingClientRect();
    const after = [...root.querySelectorAll('[data-ghost]')].slice(0, BARS_MAX);
    const next = after.map((el) => box(el, origin));
    if (Math.abs(origin.height - height) > 1) root.animate({ height: [`${height}px`, `${origin.height}px`], overflow: ['clip', 'clip'] }, { duration, easing });
    after.forEach((el) => el.animate({ opacity: [0, 0, 1] }, { duration, easing }));
    if (getComputedStyle(root).position === 'static') root.style.position = 'relative';
    before.forEach((from, i) => {
      const to = next[i] && alike(from, next[i]) ? next[i] : from;
      const bar = document.createElement('span');
      bar.className = 'load-handoff__bar';
      bar.setAttribute('aria-hidden', 'true');
      root.append(bar);
      const frame = (b, opacity) => ({ translate: `${b.x - root.clientLeft}px ${b.y - root.clientTop}px`, width: `${b.w}px`, height: `${b.h}px`, opacity });
      bar.animate([frame(from, 1), frame(to, 0)], { duration, easing, fill: 'forwards' }).finished
        .catch(() => {}) /* cancelled with its element */
        .then(() => bar.remove());
    });
  }
  window.loadHandoff = loadHandoff;
})();
