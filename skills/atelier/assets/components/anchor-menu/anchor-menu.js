/* anchorMenu(menu, { fallback })  menu: [popover] with role="menu", opened by <button popovertarget="id">.
   anchorTip(trigger, text, { fallback, delay_ms })  tooltip on resting hover (400 ms) and, at once, on focus.
   Both return { destroy() }. fallback: true forces the script positioning path (to test it). */
(function () {
  const ANCHORS = CSS.supports('anchor-name: --a') && CSS.supports('position-area: block-end');
  let uid = 0;

  // Ties `floating` to `trigger`: CSS anchors where the browser has them, measured coordinates where not.
  function tie(trigger, floating, { fallback, above }) {
    if (ANCHORS && !fallback) {
      const name = `--anchor-menu-${++uid}`;
      trigger.style.anchorName = name;
      floating.style.positionAnchor = name;
      return { place() {}, stop() {} };
    }
    floating.dataset.fallback = '';
    const place = () => {
      if (!floating.matches(':popover-open')) return;
      const t = trigger.getBoundingClientRect(), f = floating.getBoundingClientRect(), gap = 8;
      let top = above ? t.top - f.height - gap : t.bottom + gap;
      if (above && top < gap) top = t.bottom + gap;
      if (!above && top + f.height > innerHeight - gap) top = Math.max(gap, t.top - f.height - gap);
      const left = above ? t.left + (t.width - f.width) / 2 : t.left;
      floating.style.top = `${top}px`;
      floating.style.left = `${Math.max(gap, Math.min(left, innerWidth - f.width - gap))}px`;
    };
    addEventListener('scroll', place, true);
    addEventListener('resize', place);
    return { place, stop() { removeEventListener('scroll', place, true); removeEventListener('resize', place); } };
  }

  function anchorMenu(menu, { fallback = false } = {}) {
    const trigger = document.querySelector(`[popovertarget="${menu.id}"]`);
    if (!trigger) throw new Error(`anchorMenu: no button with popovertarget="${menu.id}"`);
    menu.classList.add('anchor-menu');
    const tied = tie(trigger, menu, { fallback });
    const items = () => [...menu.querySelectorAll('[role^="menuitem"]')];
    const focus = (i) => { const all = items(); all[(i + all.length) % all.length]?.focus(); };
    items().forEach((item) => { item.tabIndex = -1; });
    trigger.setAttribute('aria-haspopup', 'menu');
    trigger.setAttribute('aria-expanded', 'false');

    let from_end = false;
    const onTrigger = (e) => {
      if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
      e.preventDefault();
      from_end = e.key === 'ArrowUp';
      menu.showPopover({ source: trigger });
    };
    const onToggle = (e) => {
      const open = e.newState === 'open';
      trigger.setAttribute('aria-expanded', String(open));
      if (!open) return;
      tied.place();
      focus(from_end ? -1 : 0);
      from_end = false;
    };
    const onKey = (e) => {
      const all = items(), i = all.indexOf(document.activeElement);
      if (e.key === 'ArrowDown') focus(i + 1);
      else if (e.key === 'ArrowUp') focus(i - 1);
      else if (e.key === 'Home') focus(0);
      else if (e.key === 'End') focus(-1);
      else if (e.key === 'Escape' || e.key === 'Tab') { menu.hidePopover(); trigger.focus(); if (e.key === 'Tab') return; }
      else if (e.key.length === 1 && e.key !== ' ' && !e.metaKey && !e.ctrlKey) {
        const next = [...all.slice(i + 1), ...all.slice(0, i + 1)].find((n) => n.textContent.trim().toLowerCase().startsWith(e.key.toLowerCase()));
        next?.focus();
      } else return;
      e.preventDefault();
    };
    const onClick = (e) => {
      const item = e.target.closest('[role^="menuitem"]');
      if (!item || item.getAttribute('aria-disabled') === 'true') return;
      menu.hidePopover();
      trigger.focus();
    };
    trigger.addEventListener('keydown', onTrigger);
    menu.addEventListener('toggle', onToggle);
    menu.addEventListener('keydown', onKey);
    menu.addEventListener('click', onClick);
    return {
      destroy() {
        tied.stop();
        trigger.removeEventListener('keydown', onTrigger);
        menu.removeEventListener('toggle', onToggle);
        menu.removeEventListener('keydown', onKey);
        menu.removeEventListener('click', onClick);
      },
    };
  }

  /* shared by all tips: once one has been open, moving to its neighbour should not wait again */
  const TIP_WARM_MS = 300;
  let tip_closed_ms = -Infinity;

  function anchorTip(trigger, text, { fallback = false, delay_ms = 400 } = {}) {
    const tip = document.createElement('div');
    tip.className = 'anchor-menu__tip';
    tip.id = `anchor-menu-tip-${++uid}`;
    tip.popover = 'manual';
    tip.setAttribute('role', 'tooltip');
    tip.textContent = text;
    trigger.after(tip);
    trigger.setAttribute('aria-describedby', tip.id);
    const tied = tie(trigger, tip, { fallback, above: true });
    let timer;
    const show = () => { clearTimeout(timer); if (!tip.matches(':popover-open')) { tip.showPopover(); tied.place(); } };
    const hide = () => { clearTimeout(timer); if (tip.matches(':popover-open')) { tip.hidePopover(); tip_closed_ms = performance.now(); } };
    // A passing pointer opens nothing; keyboard focus is deliberate and opens at once.
    const enter = () => {
      clearTimeout(timer);
      if (performance.now() - tip_closed_ms < TIP_WARM_MS) return show();
      timer = setTimeout(show, delay_ms);
    };
    // A short grace period lets the pointer travel onto the tip (WCAG 1.4.13).
    const leave = () => { clearTimeout(timer); timer = setTimeout(hide, 150); };
    const esc = (e) => { if (e.key === 'Escape') hide(); };
    const pairs = [[trigger, 'pointerenter', enter], [trigger, 'pointerleave', leave], [trigger, 'focus', show], [trigger, 'blur', hide], [tip, 'pointerenter', show], [tip, 'pointerleave', leave], [window, 'keydown', esc]];
    pairs.forEach(([t, type, fn]) => t.addEventListener(type, fn));
    return { destroy() { hide(); tied.stop(); pairs.forEach(([t, type, fn]) => t.removeEventListener(type, fn)); tip.remove(); } };
  }
  window.anchorMenu = anchorMenu;
  window.anchorTip = anchorTip;
})();
