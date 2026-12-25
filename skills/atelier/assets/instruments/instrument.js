/* Shared by the atelier-instruments pieces. Load before any piece script.
   instrument.reducedMotion()      true when the user asked for reduced motion
   instrument.still(el)            true under reduced motion or a theme with no motion (--dur-2 is 0): jump to values
   instrument.stepped(el)          true when the theme moves in steps (phosphor, eink)
   instrument.twin(host, every_ms) hidden polite live region; .say(text) at most once per every_ms, latest wins,
                                   emptied a second later so it is never read twice or stale
   instrument.upgrade(el, prop)    keeps a property that was set before the element was defined */
(function () {
  if (window.instrument) return;
  window.instrument = {
    reducedMotion: () => matchMedia('(prefers-reduced-motion: reduce)').matches,
    still(el) { return this.reducedMotion() || parseFloat(getComputedStyle(el).getPropertyValue('--dur-2')) === 0; },
    stepped: (el) => getComputedStyle(el).getPropertyValue('--ease-out').trim().startsWith('steps'),
    twin(host, every_ms = 2000) {
      const node = document.createElement('span');
      node.setAttribute('aria-live', 'polite');
      node.setAttribute('aria-atomic', 'true');
      node.style.cssText = 'position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap';
      host.append(node);
      let text = '', last_ms = -Infinity, timer = 0, wipe = 0;
      return {
        node,
        say(next) {
          text = next;
          if (timer) return;
          timer = setTimeout(() => {
            timer = 0;
            last_ms = performance.now();
            node.textContent = text;
            clearTimeout(wipe);
            wipe = setTimeout(() => { node.textContent = ''; }, 1000);
          }, Math.max(0, every_ms - (performance.now() - last_ms)));
        },
      };
    },
    upgrade(el, prop) {
      if (!Object.prototype.hasOwnProperty.call(el, prop)) return;
      const value = el[prop];
      delete el[prop];
      el[prop] = value;
    },
  };
})();
