/* rankShift(container, update, { key, hold_ms }) re-sorts rows or cards and slides each from its old place (FLIP),
   then marks how far it moved. The page stays clickable and a new sort can interrupt a running one.
     update   function that reorders, adds or removes container's children (synchronous)
     key      (child) => identity; default child.dataset.key, else the node itself
     hold_ms  how long the up/down marks stay (default 4000) */
(function () {
  const ANIMATED_MAX = 200;
  const timers = new WeakMap();

  /* places moved for each key present before and after; positive means up */
  function moves(before, after) {
    const was = new Map(before.map((k, i) => [k, i]));
    return new Map(after.filter((k) => was.has(k)).map((k) => [k, was.get(k) - after.indexOf(k)]));
  }

  function rankShift(container, update, { key = (el) => el.dataset.key ?? el, hold_ms = 4000 } = {}) {
    const old = [...container.children];
    const top = new Map(old.map((el) => [key(el), el.getBoundingClientRect().top - container.getBoundingClientRect().top]));
    const focused = container.contains(document.activeElement) ? document.activeElement : null;
    old.forEach((el) => el.getAnimations().forEach((a) => a.id === 'rank-shift' && a.cancel()));

    update();
    if (focused?.isConnected && document.activeElement !== focused) focused.focus({ preventScroll: true });

    const rows = [...container.children];
    const moved = moves(old.map(key), rows.map(key));
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const origin = container.getBoundingClientRect().top;
    rows.forEach((el, i) => {
      const k = key(el), places = moved.get(k) ?? 0;
      el.removeAttribute('data-rank-shift');
      if (places) {
        el.dataset.rankShift = places > 0 ? 'up' : 'down';
        el.dataset.rankPlaces = Math.abs(places);
      }
      if (still || i >= ANIMATED_MAX) return;
      const style = getComputedStyle(el);
      const dur = style.getPropertyValue('--rank-shift-dur').trim() || style.getPropertyValue('--dur-3').trim() || '480ms';
      const timing = {
        id: 'rank-shift',
        duration: parseFloat(dur) * (dur.endsWith('ms') ? 1 : 1000),
        easing: style.getPropertyValue('--rank-shift-ease').trim() || style.getPropertyValue('--ease-in-out').trim() || 'ease-in-out',
      };
      if (!top.has(k)) el.animate({ opacity: [0, 1] }, timing);
      else {
        const dy = top.get(k) - (el.getBoundingClientRect().top - origin);
        if (dy) el.animate({ translate: [`0 ${dy}px`, '0 0'] }, timing);
      }
    });
    clearTimeout(timers.get(container));
    timers.set(container, setTimeout(() => {
      for (const el of container.children) el.removeAttribute('data-rank-shift');
    }, hold_ms));
  }
  rankShift.moves = moves;
  window.rankShift = rankShift;
})();
