/* compareWipe(figure, { label, start = 50 }) puts [data-compare="before"] and [data-compare="after"] on top of each
   other with a divider. The divider is a native range input, so it is a slider with arrow, Home, End and Page keys.
   A "Side by side" button shows both in full. Without script they are side by side already. */
(function () {
  const PAGE = 10;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function compareWipe(root, { label, start = 50 } = {}) {
    const stage = root.querySelector('.compare-wipe__stage');
    if (!stage?.querySelector(':scope > [data-compare="before"]') || !stage.querySelector(':scope > [data-compare="after"]')) throw new TypeError('compare-wipe: the stage needs a before and an after layer');
    if (!label) throw new TypeError('compare-wipe: label is required');
    if (!(start >= 0 && start <= 100)) throw new RangeError('compare-wipe: start must be 0 to 100');
    const range = el('input', 'compare-wipe__range');
    range.type = 'range';
    range.min = 0;
    range.max = 100;
    range.step = 1;
    range.value = start;
    range.setAttribute('aria-label', `${label}: divider`);
    const handle = el('span', 'compare-wipe__handle');
    handle.setAttribute('aria-hidden', 'true');
    handle.append(el('span', '', '◂▸'));
    const toggle = el('button', 'compare-wipe__toggle', 'Side by side');
    toggle.type = 'button';
    toggle.setAttribute('aria-pressed', 'false');

    const set = () => {
      const at = Number(range.value);
      root.style.setProperty('--compare-wipe-at', `${at}%`);
      range.setAttribute('aria-valuetext', `${at}% before, ${100 - at}% after`);
    };
    range.addEventListener('input', set);
    // native Page keys step differently in each browser
    range.addEventListener('keydown', (e) => {
      const step = { PageUp: PAGE, PageDown: -PAGE }[e.key];
      if (!step) return;
      e.preventDefault();
      range.value = Number(range.value) + step;
      set();
    });
    toggle.addEventListener('click', () => {
      const side = toggle.getAttribute('aria-pressed') !== 'true';
      toggle.setAttribute('aria-pressed', String(side));
      root.classList.toggle('compare-wipe--stacked', !side);
      range.hidden = handle.hidden = side;
    });
    stage.append(handle, range);
    root.insertBefore(toggle, stage);
    root.classList.add('compare-wipe--stacked');
    set();
    return { destroy() { range.remove(); handle.remove(); toggle.remove(); root.classList.remove('compare-wipe--stacked'); } };
  }
  window.compareWipe = compareWipe;
})();
