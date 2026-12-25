/* viewTabs(tablist) wires role="tablist" buttons (aria-controls -> panel ids): arrows, Home, End.
   Emits "view-switch" (detail: the panel id). The segmented control is plain radios and needs no script.
   Returns { destroy() }. */
(function () {
  function viewTabs(list) {
    const tabs = [...list.querySelectorAll('[role="tab"]')];
    if (!tabs.length) throw new Error('viewTabs: no [role="tab"] inside the list');
    const panels = tabs.map((t) => {
      const p = document.getElementById(t.getAttribute('aria-controls'));
      if (!p) throw new Error(`viewTabs: no panel "${t.getAttribute('aria-controls')}"`);
      return p;
    });
    const pick = (i, focus) => {
      tabs.forEach((t, k) => {
        t.setAttribute('aria-selected', String(k === i));
        t.tabIndex = k === i ? 0 : -1;
        panels[k].hidden = k !== i;
      });
      if (focus) tabs[i].focus();
      list.dispatchEvent(new CustomEvent('view-switch', { bubbles: true, detail: panels[i].id }));
    };
    const onClick = (e) => { const i = tabs.indexOf(e.target.closest('[role="tab"]')); if (i !== -1) pick(i); };
    const onKey = (e) => {
      const i = tabs.indexOf(document.activeElement);
      const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (i === -1 || to === undefined) return;
      e.preventDefault();
      pick((to + tabs.length) % tabs.length, true);
    };
    list.addEventListener('click', onClick);
    list.addEventListener('keydown', onKey);
    pick(Math.max(0, tabs.findIndex((t) => t.getAttribute('aria-selected') === 'true')));
    return { destroy() { list.removeEventListener('click', onClick); list.removeEventListener('keydown', onKey); } };
  }
  window.viewTabs = viewTabs;
})();
