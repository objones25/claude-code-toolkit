/* undoActions(toasts) -> { run({ act, title, trigger? }), undo(), destroy() }
     act() does the thing now and returns the function that reverses it.
     title(n) names what happened: (n) => `${n} builds removed`. toasts is a toastStack().
   holdAction(button, run, { hold_ms }) -> { destroy() }
     For what cannot be reversed: run() fires only after the button is held. */
(function () {
  const UNDO_MAX = 50;

  function undoActions(toasts) {
    if (!toasts?.push) throw new TypeError('undoActions: pass a toastStack()');
    let pending = [], toast = null;

    function undo() {
      const batch = pending;
      pending = [];
      toast?.dismiss();
      toast = null;
      let focus;
      for (let i = batch.length - 1; i >= 0; i--) focus = batch[i]() || focus;
      focus?.focus();
    }
    function run({ act, title, trigger }) {
      const reverse = act();
      if (typeof reverse !== 'function') throw new TypeError('undoActions: act() must return the function that reverses it');
      pending.push(reverse);
      if (pending.length > UNDO_MAX) pending.shift();
      // One toast for the whole run of deletions, so ten clicks do not stack ten toasts.
      const old = toast;
      toast = null;
      old?.dismiss();
      const mine = toasts.push({
        title: title(pending.length),
        action: { label: pending.length > 1 ? 'Undo all' : 'Undo', run: undo },
        onClose: () => { if (toast === mine && toast) { toast = null; pending = []; } },
      });
      toast = mine;
      // If the pressed button left with its row, keyboard users land on Undo instead of <body>.
      if (trigger && !trigger.isConnected) mine.node.querySelector('.toast-stack__action').focus();
    }
    const onKey = (e) => {
      if (e.defaultPrevented || !pending.length || !(e.metaKey || e.ctrlKey) || e.shiftKey || e.key.toLowerCase() !== 'z') return;
      if (e.target.closest?.('input, textarea, select, [contenteditable]')) return;
      e.preventDefault();
      undo();
    };
    addEventListener('keydown', onKey);
    return { run, undo, destroy() { removeEventListener('keydown', onKey); pending = []; } };
  }

  function holdAction(button, run, { hold_ms = 1200 } = {}) {
    const label = button.textContent.trim();
    const span = (text) => { const s = document.createElement('span'); s.textContent = text; return s; };
    const labels = document.createElement('span');
    labels.className = 'undo-action__labels';
    const [rest, holding, armed] = [span(label), span('Keep holding'), span('Press again')];
    labels.append(rest, holding, armed);
    const hint = document.createElement('span');
    hint.className = 'undo-action__sr';
    hint.id = `undo-action-hint-${Math.random().toString(36).slice(2, 8)}`;
    hint.textContent = `Hold for ${(hold_ms / 1000).toFixed(1)} seconds to confirm, or activate twice with a screen reader.`;
    button.replaceChildren(labels);
    button.after(hint);
    button.setAttribute('aria-describedby', hint.id);
    button.classList.add('undo-action', 'undo-action--hold');
    button.style.setProperty('--undo-action-hold', `${hold_ms}ms`);

    let timer = 0, disarm = 0, physical = false;
    const show = (which) => [rest, holding, armed].forEach((s) => s.toggleAttribute('data-on', s === which));
    const reset = () => {
      clearTimeout(timer);
      clearTimeout(disarm);
      timer = 0;
      button.removeAttribute('data-holding');
      button.removeAttribute('data-armed');
      show(rest);
    };
    const start = () => {
      if (timer) return;
      reset();
      // A theme with zero motion gets no sweeping fill; the label still says to keep holding.
      button.toggleAttribute('data-still', parseFloat(getComputedStyle(button).getPropertyValue('--dur-1')) === 0);
      button.setAttribute('data-holding', '');
      show(holding);
      timer = setTimeout(() => { reset(); run(); }, hold_ms);
    };
    const isKey = (e) => e.key === ' ' || e.key === 'Enter';
    const on = {
      pointerdown: (e) => { if (e.button === 0) { physical = true; start(); } },
      pointerup: () => { if (timer) reset(); },
      pointerleave: () => { if (timer) reset(); },
      pointercancel: reset,
      keydown: (e) => {
        if (e.key === 'Escape') return reset();
        if (!isKey(e)) return;
        e.preventDefault();
        physical = true;
        if (!e.repeat) start();
      },
      keyup: (e) => { if (isKey(e)) { e.preventDefault(); if (timer) reset(); } },
      blur: reset,
      // A click with no press before it comes from assistive tech, which cannot hold: confirm in two steps.
      click: () => {
        if (physical) { physical = false; return; }
        if (button.hasAttribute('data-armed')) { reset(); run(); return; }
        button.setAttribute('data-armed', '');
        show(armed);
        disarm = setTimeout(reset, 5000);
      },
    };
    for (const [type, fn] of Object.entries(on)) button.addEventListener(type, fn);
    show(rest);
    return {
      destroy() {
        reset();
        for (const [type, fn] of Object.entries(on)) button.removeEventListener(type, fn);
        button.textContent = label;
        hint.remove();
      },
    };
  }
  window.undoActions = undoActions;
  window.holdAction = holdAction;
})();
