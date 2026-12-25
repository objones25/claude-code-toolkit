/* themeWipe(theme, { origin, target }) sets target.dataset.theme and reveals it as a circle growing from origin.
   origin: a click event or an element (keyboard activation uses the element's centre). target: defaults to <html>.
   Duration and easing come from the theme being revealed. Returns a promise that settles once the theme is set.
   Without View Transitions or under reduced motion the theme just swaps. */
(function () {
  let serial = 0;

  function center(origin) {
    if (origin?.clientX || origin?.clientY) return [origin.clientX, origin.clientY];
    const el = origin instanceof Element ? origin : origin?.currentTarget ?? origin?.target;
    if (!el?.getBoundingClientRect) return [innerWidth / 2, innerHeight / 2];
    const r = el.getBoundingClientRect();
    return [r.left + r.width / 2, r.top + r.height / 2];
  }

  window.themeWipe = function themeWipe(theme, { origin, target = document.documentElement } = {}) {
    const swap = () => { target.dataset.theme = theme; };
    if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) return new Promise((done) => done(swap()));

    const [x, y] = center(origin); /* read now: currentTarget is gone once the event handler returns */
    const root = document.documentElement, id = ++serial;
    root.dataset.themeWipe = '';
    const transition = document.startViewTransition(swap);
    transition.ready.then(() => {
      const style = getComputedStyle(target);
      const dur = style.getPropertyValue('--theme-wipe-dur').trim() || style.getPropertyValue('--dur-4').trim() || '900ms';
      const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
      root.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
        {
          pseudoElement: '::view-transition-new(root)',
          duration: parseFloat(dur) * (dur.endsWith('ms') ? 1 : 1000),
          easing: style.getPropertyValue('--theme-wipe-ease').trim() || style.getPropertyValue('--ease-in-out').trim() || 'ease-in-out',
          fill: 'both',
        },
      );
    }).catch((e) => { if (e.name !== 'AbortError' && e.name !== 'InvalidStateError') throw e; }); /* skipped: theme is already set */
    transition.finished.finally(() => { if (id === serial) delete root.dataset.themeWipe; }).catch(() => {});
    return transition.updateCallbackDone;
  };
})();
