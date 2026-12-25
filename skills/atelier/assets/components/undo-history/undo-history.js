/* undoHistory(el, { label, start, max, keys }) -> { push({ label, undo, redo }), go(index), undo(), redo(), index, destroy() }
     push() records something you have already done. index is how many recorded changes are applied, 0 to entries.
     Ctrl/Cmd+Z undoes, Shift+Ctrl/Cmd+Z redoes, except in text fields. undoHistory.stack(max) is the same
     state machine without any DOM. */
(function (g) {
  function stack(max = 100) {
    if (!Number.isInteger(max) || max < 1) throw new RangeError(`undo-history: max must be a positive integer, got ${max}`);
    const entries = [];
    let at = 0, dropped = 0, busy = false;
    return {
      entries,
      get at() { return at; },
      get dropped() { return dropped; },
      push(entry) {
        if (!entry?.label || typeof entry.undo !== 'function' || typeof entry.redo !== 'function') throw new TypeError('undo-history: push needs { label, undo, redo }');
        if (busy) throw new Error('undo-history: push() while undoing or redoing; do not record the replay');
        entries.splice(at); // a new change ends the redo branch
        entries.push(entry);
        if (entries.length > max) { entries.shift(); dropped += 1; }
        at = entries.length;
      },
      go(to) {
        if (!Number.isInteger(to) || to < 0 || to > entries.length) throw new RangeError(`undo-history: no state ${to} of 0 to ${entries.length}`);
        if (busy) throw new Error('undo-history: go() while undoing or redoing');
        busy = true;
        // one step at a time, so a step that throws leaves the marker where the document is
        try {
          while (at > to) { entries[at - 1].undo(); at -= 1; }
          while (at < to) { entries[at].redo(); at += 1; }
        } finally { busy = false; }
      },
    };
  }

  const TEXT_FIELD = 'textarea, select, [contenteditable]:not([contenteditable="false"]), input:not([type="checkbox"], [type="radio"], [type="range"], [type="color"], [type="button"], [type="submit"], [type="reset"])';
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function undoHistory(root, { label, start = 'Start', max = 100, keys = true } = {}) {
    if (!label) throw new TypeError('undoHistory: `label` names the list');
    const history = stack(max);
    root.classList.add('undo-history');
    const list = el('ol', 'undo-history__list');
    list.reversed = true;
    list.setAttribute('aria-label', label);
    const status = el('p', 'undo-history__sr');
    status.setAttribute('role', 'status');
    root.replaceChildren(list, status);

    const button = (index) => list.querySelector(`[data-index="${index}"]`);
    const name = (index) => (index ? history.entries[index - 1].label : history.dropped ? 'Earlier changes' : start);

    function tabStop(node) {
      for (const b of list.querySelectorAll('button')) b.tabIndex = b === node ? 0 : -1;
    }
    function render() {
      const focused = list.contains(document.activeElement) ? Number(document.activeElement.dataset.index) : null;
      const items = [];
      for (let i = history.entries.length; i >= 0; i--) {
        const li = el('li');
        const b = el('button', 'undo-history__entry');
        b.type = 'button';
        b.dataset.index = i;
        b.append(el('span', 'undo-history__label', name(i)));
        if (i === history.at) { b.setAttribute('aria-current', 'step'); b.append(el('span', 'undo-history__state', 'now')); }
        if (i > history.at) { li.dataset.undone = ''; b.append(el('span', 'undo-history__state', 'undone')); }
        li.append(b);
        items.push(li);
      }
      list.replaceChildren(...items);
      tabStop(button(history.at));
      if (focused !== null) button(Math.min(focused, history.entries.length)).focus({ preventScroll: true });
      // keep the marker in view without scrolling the page
      const now = button(history.at).parentElement;
      if (now.offsetTop < list.scrollTop) list.scrollTop = now.offsetTop;
      else if (now.offsetTop + now.offsetHeight > list.scrollTop + list.clientHeight) list.scrollTop = now.offsetTop + now.offsetHeight - list.clientHeight;
    }

    function go(to) {
      const from = history.at;
      try { history.go(to); } finally { render(); }
      if (to !== from) status.textContent = `${to < from ? 'Back' : 'Forward'} to: ${name(to)}`;
    }
    const undo = () => { if (history.at > 0) go(history.at - 1); };
    const redo = () => { if (history.at < history.entries.length) go(history.at + 1); };

    const onClick = (e) => {
      const b = e.target.closest('button[data-index]');
      if (b) go(Number(b.dataset.index));
    };
    const onListKey = (e) => {
      const all = [...list.querySelectorAll('button')];
      const i = all.indexOf(e.target);
      const to = { ArrowUp: i - 1, ArrowDown: i + 1, Home: 0, End: all.length - 1 }[e.key];
      if (i === -1 || to === undefined) return;
      e.preventDefault();
      const next = all[Math.max(0, Math.min(to, all.length - 1))];
      tabStop(next);
      next.focus();
    };
    const onKey = (e) => {
      // defaultPrevented: somebody else (an undo toast) already took this press
      if (e.defaultPrevented || !(e.metaKey || e.ctrlKey) || e.altKey || e.key.toLowerCase() !== 'z') return;
      if (e.composedPath()[0].closest?.(TEXT_FIELD)) return;
      if (e.shiftKey ? history.at === history.entries.length : history.at === 0) return;
      e.preventDefault();
      if (e.shiftKey) redo(); else undo();
    };
    list.addEventListener('click', onClick);
    list.addEventListener('keydown', onListKey);
    if (keys) addEventListener('keydown', onKey);
    render();

    return {
      push(entry) { history.push(entry); render(); },
      go, undo, redo,
      get index() { return history.at; },
      destroy() { removeEventListener('keydown', onKey); root.replaceChildren(); },
    };
  }

  undoHistory.stack = stack;
  g.undoHistory = undoHistory;
})(globalThis);
