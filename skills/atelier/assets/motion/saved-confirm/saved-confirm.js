/* savedConfirm(control, { text, label, hold_ms }) puts a tick on the control that just saved and says so politely.
   control: a field, toggle, button or table row. Call it after the save succeeded, never before.
   Returns dismiss(). */
(function () {
  const marks = new WeakMap();
  const live = document.createElement('div');
  live.className = 'saved-confirm__live';
  live.setAttribute('role', 'status');
  /* a live region must be in the page before its text changes */
  const mount = () => document.body.append(live);
  document.body ? mount() : addEventListener('DOMContentLoaded', mount);

  const name = (el) => el.getAttribute('aria-label') || el.labels?.[0]?.textContent.trim() || el.dataset.label || '';

  window.savedConfirm = function savedConfirm(control, { text = 'Saved', label = name(control), hold_ms = 1800 } = {}) {
    marks.get(control)?.();
    const row = control.tagName === 'TR';
    const mark = document.createElement('span');
    mark.className = 'saved-confirm';
    mark.setAttribute('aria-hidden', 'true');
    mark.innerHTML = '<svg viewBox="0 0 16 16"><path d="M2.5 8.5l3.5 3.5 7.5-8" pathLength="1"/></svg><span></span>';
    mark.lastChild.textContent = text;
    /* a checkbox's words are in its label: stand beside those, not on top of them */
    const anchor = control.closest('label') ?? control;
    if (row) control.lastElementChild.append(mark);
    else anchor.after(mark);

    if (!row) {
      /* absolute, so nothing moves: inside the trailing edge of a wide text field, beside anything else */
      const inside = control.matches('textarea, input:not([type=checkbox], [type=radio], [type=range])') && control.offsetWidth >= mark.offsetWidth * 2.5;
      const x = anchor.offsetLeft + (inside ? anchor.offsetWidth - mark.offsetWidth - 4 : anchor.offsetWidth + 8);
      mark.style.left = `${x}px`;
      mark.style.top = `${anchor.offsetTop + (anchor.offsetHeight - mark.offsetHeight) / 2}px`;
      /* beside a control at the right edge of a phone the mark would widen the page: pull it back in */
      const past = mark.getBoundingClientRect().right - document.documentElement.clientWidth + 4;
      if (past > 0) mark.style.left = `${x - past}px`;
    }
    control.classList.add('saved-confirm__source');

    live.textContent = '';
    const say = setTimeout(() => { live.textContent = label ? `${text}: ${label}` : text; }, 50);
    const dismiss = () => {
      clearTimeout(say);
      clearTimeout(timer);
      mark.remove();
      control.classList.remove('saved-confirm__source');
      marks.delete(control);
    };
    const timer = setTimeout(dismiss, hold_ms);
    marks.set(control, dismiss);
    return dismiss;
  };
})();
