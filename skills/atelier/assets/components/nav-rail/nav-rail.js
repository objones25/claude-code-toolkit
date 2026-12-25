/* navRail(el, { collapsed, onToggle }) -> { toggle(force?), destroy() }
   el: .nav-rail holding links (.nav-rail__link > .nav-rail__label) and optional <details class="nav-rail__group">.
   The page marks the current link with aria-current="page". data-short on a link overrides its rail label. */
(function () {
  const initials = (text) => {
    const words = text.trim().split(/[\s-]+/);
    return words.length > 1 ? words[0][0] + words[1][0] : words[0].slice(0, 2);
  };

  function navRail(root, { collapsed = false, onToggle } = {}) {
    const links = [...root.querySelectorAll('.nav-rail__link')];
    const groups = [...root.querySelectorAll('.nav-rail__group')];
    if (!links.length) throw new Error('navRail: no .nav-rail__link inside');
    const added = links.map((link) => {
      const label = link.querySelector('.nav-rail__label');
      if (!label) throw new Error('navRail: every link needs a .nav-rail__label');
      const short = document.createElement('span');
      short.className = 'nav-rail__short';
      short.setAttribute('aria-hidden', 'true');
      short.textContent = link.dataset.short || initials(label.textContent);
      link.prepend(short);
      return short;
    });
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'nav-rail__toggle';
    root.prepend(button);
    // The group holding the current page starts open.
    root.querySelector('[aria-current="page"]')?.closest('details')?.setAttribute('open', '');

    let was_open = null;
    function toggle(force = !root.hasAttribute('data-collapsed')) {
      if (force === root.hasAttribute('data-collapsed')) return;
      // A rail has no headings to open a group with, so it shows every link and puts the groups back after.
      if (force) { was_open = groups.map((g) => g.open); groups.forEach((g) => { g.open = true; }); }
      else if (was_open) groups.forEach((g, i) => { g.open = was_open[i]; });
      root.toggleAttribute('data-collapsed', force);
      // Headings are visually hidden in the rail, so they must not be Tab stops there.
      groups.forEach((g) => { g.querySelector('summary').tabIndex = force ? -1 : 0; });
      paint();
      onToggle?.(force);
    }
    function paint() {
      const small = root.hasAttribute('data-collapsed');
      button.textContent = small ? 'Expand' : 'Collapse'; // the accessible name must contain this
      button.setAttribute('aria-label', small ? 'Expand navigation' : 'Collapse navigation');
      button.setAttribute('aria-expanded', String(!small));
      links.forEach((l) => { l.title = small ? l.querySelector('.nav-rail__label').textContent : ''; });
    }

    function onKey(e) {
      const small = root.hasAttribute('data-collapsed');
      const stops = [...root.querySelectorAll('.nav-rail__link, .nav-rail__group > summary')]
        .filter((n) => (n.tagName === 'SUMMARY' ? !small : !n.closest('details:not([open])')));
      const i = stops.indexOf(document.activeElement);
      if (i === -1) return;
      const group = document.activeElement.closest('details');
      const to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: stops.length - 1 }[e.key];
      if (to !== undefined) stops[(to + stops.length) % stops.length].focus();
      else if (e.key === 'ArrowRight' && group && !small) group.open = true;
      else if (e.key === 'ArrowLeft' && group && !small) { group.open = false; group.querySelector('summary').focus(); }
      else return;
      e.preventDefault();
    }
    const onClick = () => toggle();
    button.addEventListener('click', onClick);
    root.addEventListener('keydown', onKey);
    paint();
    if (collapsed) toggle(true);
    return {
      toggle,
      destroy() {
        toggle(false);
        root.removeEventListener('keydown', onKey);
        button.remove();
        added.forEach((n) => n.remove());
      },
    };
  }
  window.navRail = navRail;
})();
