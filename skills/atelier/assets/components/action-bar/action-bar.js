/* actionBar(el, { target, noun, actions, onClear }) -> { update(keys), clear(), destroy() }
   target: the element holding the selectable items (a data-table root or any list).
   actions: [{ label, run(keys), danger? }]. onClear() must empty the selection in the target.
   Call update(keys) from the list's selection callback, for data-table: onSelect: (keys) => bar.update(keys). */
(function () {
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function actionBar(root, { target, noun = ['row', 'rows'], actions, onClear }) {
    if (!target || !Array.isArray(actions) || typeof onClear !== 'function') throw new TypeError('actionBar: target, actions and onClear are required');
    const abort = new AbortController(), { signal } = abort;
    root.classList.add('action-bar');
    const panel = el('div', 'action-bar__panel');
    panel.setAttribute('role', 'toolbar');
    panel.setAttribute('aria-label', `Actions for selected ${noun[1]}`);
    panel.hidden = true;
    const count = el('span', 'action-bar__count');
    // the live region exists before the first selection and is never hidden
    const live = el('span', 'action-bar__live');
    live.setAttribute('role', 'status');
    let keys = [];

    const button = (text, cls, run) => {
      const node = el('button', cls, text);
      node.type = 'button';
      node.tabIndex = -1;
      node.addEventListener('click', run);
      return node;
    };
    const buttons = actions.map((a) => {
      const node = button(a.label, 'action-bar__action', () => a.run([...keys]));
      if (a.danger) node.dataset.danger = '';
      return node;
    });
    const clearButton = button('Clear', 'action-bar__clear', () => clear());
    clearButton.setAttribute('aria-keyshortcuts', 'Escape');
    clearButton.append(el('kbd', '', 'Esc'));
    buttons.push(clearButton);
    buttons[0].tabIndex = 0;
    panel.append(count, ...buttons);
    root.replaceChildren(panel, live);

    function home() {
      const spot = target.querySelector('[tabindex="0"]') || target.querySelector('input, button, a[href]');
      if (spot) return spot.focus();
      target.tabIndex = -1;
      target.focus();
    }
    function update(next) {
      if (!Array.isArray(next)) throw new TypeError('actionBar.update: keys must be an array');
      const was = keys.length;
      keys = [...next];
      if (keys.length === was) return;
      if (keys.length) {
        const text = `${keys.length} ${noun[keys.length === 1 ? 0 : 1]} selected`;
        count.textContent = text;
        live.textContent = text;
        panel.hidden = false;
      } else {
        const inside = panel.contains(document.activeElement);
        panel.hidden = true;
        live.textContent = 'Selection cleared';
        if (inside) home();
      }
    }
    function clear() {
      onClear();
      update([]); // onClear need not report back: a plain list has no callback to do it
    }

    panel.addEventListener('keydown', (e) => {
      const at = buttons.indexOf(e.target);
      const to = { ArrowLeft: at - 1, ArrowRight: at + 1, Home: 0, End: buttons.length - 1 }[e.key];
      if (to === undefined || at < 0) return;
      e.preventDefault();
      buttons[(to + buttons.length) % buttons.length].focus();
    });
    panel.addEventListener('focusin', (e) => { for (const b of buttons) b.tabIndex = b === e.target ? 0 : -1; });
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape' || e.defaultPrevented || !keys.length) return;
      const at = document.activeElement;
      // Escape belongs to whatever is on top: a dialog or an open menu comes first
      if (document.querySelector('dialog:modal, :popover-open:not([popover="manual"])')) return;
      if (at !== document.body && !root.contains(at) && !target.contains(at)) return;
      e.preventDefault();
      clear();
    }, { signal });

    return { update, clear, destroy() { abort.abort(); root.replaceChildren(); } };
  }
  window.actionBar = actionBar;
})();
