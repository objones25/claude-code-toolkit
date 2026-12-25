/* view-morph: animate any DOM change between keyed elements with the View Transitions API.
   viewMorph(update, before, after = before)
     update        function that changes the DOM
     before, after () => [[element, key], ...] for the DOM before and after the change.
                   Equal keys morph into each other. A key must be unique within one side.
   Returns a promise that settles when the DOM is updated; errors from update() reject it.
   Without support or under reduced motion, update() just runs. */
(function () {
  const named = []; // a document runs one transition, so names from an earlier call are stale
  const unname = () => named.splice(0).forEach((el) => { el.style.viewTransitionName = ''; });
  let serial = 0;

  window.viewMorph = function viewMorph(update, before = () => [], after = before) {
    if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) {
      return new Promise((done) => done(update()));
    }
    const id = ++serial;
    const name = (pairs) => pairs.forEach(([el, key]) => {
      el.style.viewTransitionName = 'vm-' + String(key).replace(/[^a-zA-Z0-9-]/g, (c) => `_${c.codePointAt(0)}_`);
      named.push(el);
    });

    const first = before();
    unname();
    name(first);
    /* the pseudo-elements hang off <html>, so copy the motion tokens of the themed element up to it */
    const root = document.documentElement;
    const style = getComputedStyle(first[0]?.[0] ?? document.body);
    root.dataset.viewMorph = '';
    root.style.setProperty('--view-morph-dur-now', style.getPropertyValue('--view-morph-dur').trim() || style.getPropertyValue('--dur-3'));
    root.style.setProperty('--view-morph-ease-now', style.getPropertyValue('--view-morph-ease').trim() || style.getPropertyValue('--ease-in-out'));

    const transition = document.startViewTransition(async () => {
      if (id === serial) unname();
      await update();
      if (id === serial) name(after()); // a newer call has named its own
    });
    transition.ready.catch(() => {}); /* skipped by a newer transition or a hidden tab: the DOM still updates */
    transition.finished.finally(() => { if (id === serial) { unname(); delete root.dataset.viewMorph; } }).catch(() => {});
    return transition.updateCallbackDone;
  };
})();
