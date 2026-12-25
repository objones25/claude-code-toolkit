/* toastStack({ parent, history, max, duration_ms }) -> { push(toast) -> { node, dismiss() }, destroy() }
   toast: { title, body?, kind?: 'info'|'good'|'warn'|'bad', action?: { label, run() }, duration_ms?, onClose?() }
   Toasts of kind 'bad' or with an action stay until dismissed. history: a <ul> that keeps every message. */
(function () {
  const ICON = {
    info: 'M12 3a9 9 0 1 0 .01 0M12 11v6M12 7v.5', good: 'M5 12.5l4.5 4.5L19 7.5', warn: 'M12 4 2.5 20h19zM12 10v4M12 17v.5', bad: 'M6 6l12 12M18 6 6 18',
  };
  const WORD = { info: 'Note', good: 'Done', warn: 'Warning', bad: 'Failed' };
  const HISTORY_MAX = 100;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function toastStack({ parent = document.body, history = null, max = 4, duration_ms = 6000 } = {}) {
    const root = el('div', 'toast-stack');
    root.popover = 'manual';
    root.setAttribute('role', 'region');
    root.setAttribute('aria-label', 'Notifications');
    const list = el('ol', 'toast-stack__list');
    root.append(list);
    // The live region exists before any message and sits outside the popover, so it is never display:none.
    const live = el('div', 'toast-stack__sr');
    live.setAttribute('role', 'status');
    parent.append(root, live);
    const timers = new Map();
    const closers = new WeakMap();
    let paused = false, hovered = false, focused = false;
    let origin = null; // where keyboard focus was before it came into the stack

    const arm = (node) => {
      const t = timers.get(node);
      if (!t || paused) return;
      t.since = Date.now();
      t.id = setTimeout(() => dismiss(node), t.left_ms);
    };
    /* any one reason holds every timer: pointer on the stack, focus in it, or nobody able to see it */
    const sync = () => {
      const on = document.hidden || hovered || focused;
      if (on === paused) return;
      paused = on;
      for (const [node, t] of timers) {
        if (!on) { arm(node); continue; }
        clearTimeout(t.id);
        t.left_ms = Math.max(1000, t.left_ms - (Date.now() - t.since));
      }
    };
    root.addEventListener('pointerenter', () => { hovered = true; sync(); });
    root.addEventListener('pointerleave', () => { hovered = false; sync(); });
    document.addEventListener('visibilitychange', sync);
    sync();
    root.addEventListener('focusin', (e) => {
      if (e.relatedTarget && !root.contains(e.relatedTarget)) origin = e.relatedTarget;
      focused = true;
      sync();
    });
    root.addEventListener('focusout', (e) => { if (!root.contains(e.relatedTarget)) { focused = false; sync(); } });

    function remove(node) {
      node.remove();
      if (!list.children.length) { if (root.matches(':popover-open')) root.hidePopover(); hovered = focused = false; sync(); }
    }
    function dismiss(node) {
      if (node.hasAttribute('data-leaving')) return;
      clearTimeout(timers.get(node)?.id);
      timers.delete(node);
      if (node.contains(document.activeElement)) {
        const other = [...list.children].find((n) => n !== node && !n.hasAttribute('data-leaving'));
        if (other) other.querySelector('button').focus();
        else if (origin?.isConnected) origin.focus();
      }
      node.setAttribute('data-leaving', '');
      closers.get(node)?.();
      const ms = parseFloat(getComputedStyle(node).transitionDuration) * 1000;
      setTimeout(() => remove(node), ms || 0);
    }

    function push({ title, body, kind = 'info', action, duration_ms: own, onClose }) {
      if (!title) throw new TypeError('toastStack.push: title is required');
      if (!ICON[kind]) throw new RangeError(`toastStack.push: unknown kind "${kind}"`);
      const node = el('li', 'toast-stack__toast');
      node.dataset.kind = kind;
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      svg.setAttribute('viewBox', '0 0 24 24');
      svg.setAttribute('class', 'toast-stack__icon');
      svg.setAttribute('aria-hidden', 'true');
      const path = document.createElementNS(svg.namespaceURI, 'path');
      path.setAttribute('d', ICON[kind]);
      svg.append(path);
      const close = el('button', 'toast-stack__close', '×');
      close.type = 'button';
      close.setAttribute('aria-label', `Dismiss: ${title}`);
      close.addEventListener('click', () => dismiss(node));
      node.append(svg, el('span', 'toast-stack__title', title), close);
      if (body) node.append(el('span', 'toast-stack__body', body));
      if (action) {
        const b = el('button', 'toast-stack__action', action.label);
        b.type = 'button';
        b.addEventListener('click', () => { action.run(); dismiss(node); });
        node.append(b);
      }
      list.append(node);
      if (onClose) closers.set(node, onClose);
      // Only when closed: re-showing an open popover would replay every toast's entry and drop focus.
      if (!root.matches(':popover-open')) root.showPopover();
      live.textContent = `${WORD[kind]}: ${title}. ${body || ''}`;

      if (history) {
        const row = el('li');
        const time = el('time', '', new Date().toTimeString().slice(0, 8));
        row.append(time, el('b', '', WORD[kind]), el('span', '', body ? `${title}. ${body}` : title));
        history.prepend(row);
        while (history.children.length > HISTORY_MAX) history.lastElementChild.remove();
      }
      if (kind !== 'bad' && !action) { timers.set(node, { left_ms: own || duration_ms }); arm(node); }
      const standing = [...list.children].filter((n) => !n.hasAttribute('data-leaving'));
      // Over the limit, drop the oldest that would have left on its own; errors and actions stay.
      for (const extra of standing.filter((n) => timers.has(n)).slice(0, Math.max(0, standing.length - max))) dismiss(extra);
      return { node, dismiss: () => dismiss(node) };
    }
    return {
      push,
      destroy() { document.removeEventListener('visibilitychange', sync); timers.forEach((t) => clearTimeout(t.id)); root.remove(); live.remove(); },
    };
  }
  window.toastStack = toastStack;
})();
