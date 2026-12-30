/* atelier runtime helper for JS kits (canvas, SVG builders). Classic script; exposes window.atelier.
   token(el, name)      -> the resolved value of a token where el sits, e.g. token(canvas, '--accent')
   onTheme(cb)          -> calls cb() whenever any data-theme attribute changes; returns an unsubscribe fn
   reducedMotion()      -> true when the user asked for reduced motion
   rgb(el, name)        -> [r,g,b,a] 0..255 for a color token, for pixel work (canvas ImageData, WebGL) */
(function () {
  if (window.atelier) return;
  const probe = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const listeners = new Set();
  new MutationObserver(() => listeners.forEach((cb) => cb()))
    .observe(document.documentElement, { attributes: true, subtree: true, attributeFilter: ['data-theme'] });
  window.atelier = {
    token(el, name) { return getComputedStyle(el).getPropertyValue(name).trim(); },
    onTheme(cb) { listeners.add(cb); return () => listeners.delete(cb); },
    reducedMotion() { return matchMedia('(prefers-reduced-motion: reduce)').matches; },
    rgb(el, name) {
      probe.clearRect(0, 0, 1, 1);
      probe.fillStyle = this.token(el, name);
      probe.fillRect(0, 0, 1, 1);
      return Array.from(probe.getImageData(0, 0, 1, 1).data);
    },
  };
})();
