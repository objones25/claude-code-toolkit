/* filterBar(el, { label, facets, onChange, hotkey }) -> { state(), set(state), setCount(shown, total), destroy() }
   facets: [{ key, label, options: ['Failed', ...] }]. state: { query: '', facets: { key: ['value'] } }.
   filterBar.match(item, state, searchKeys) -> whether a plain object passes: every query word somewhere in
   searchKeys (default all keys), and for each active facet, item[key] is one of the chosen values. */
(function () {
  let serial = 0;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function match(item, { query = '', facets = {} }, searchKeys = Object.keys(item)) {
    const hay = searchKeys.map((k) => String(item[k] ?? '')).join(' ').toLowerCase();
    return query.toLowerCase().split(/\s+/).every((word) => hay.includes(word))
      && Object.entries(facets).every(([key, values]) => !values.length || values.includes(String(item[key])));
  }

  function filterBar(root, { label, facets = [], onChange, hotkey = '/' }) {
    if (!label || !Array.isArray(facets)) throw new TypeError('filterBar: label and a facets array are required');
    const id = `filter-bar-${++serial}`;
    const abort = new AbortController(), { signal } = abort;
    root.classList.add('filter-bar');
    root.setAttribute('role', 'search');
    root.setAttribute('aria-label', label);

    const search = el('input', 'filter-bar__search');
    search.type = 'search';
    search.placeholder = hotkey ? `Search (press ${hotkey})` : 'Search';
    search.setAttribute('aria-label', `Search ${label}`);
    if (hotkey) search.setAttribute('aria-keyshortcuts', hotkey);
    const reset = el('button', 'filter-bar__reset', 'Clear all');
    reset.type = 'button';
    const count = el('span', 'filter-bar__count');
    count.setAttribute('role', 'status');

    const parts = new Map(facets.map((facet, n) => {
      const wrap = el('span', 'filter-bar__facet');
      wrap.dataset.facet = facet.key;
      const chip = el('button', 'filter-bar__chip');
      chip.type = 'button';
      const menu = el('div', 'filter-bar__menu');
      menu.id = `${id}-${n}`;
      menu.popover = 'auto';
      menu.tabIndex = -1; // a click on its padding must not count as leaving
      chip.setAttribute('popovertarget', menu.id);
      const set = el('fieldset');
      set.append(el('legend', '', facet.label));
      const boxes = facet.options.map((value) => {
        const row = el('label', 'filter-bar__option');
        const box = el('input');
        box.type = 'checkbox';
        box.value = value;
        box.addEventListener('change', () => changed());
        row.append(box, el('span', '', value));
        set.append(row);
        return box;
      });
      menu.append(set);
      const remove = el('button', 'filter-bar__remove', '×');
      remove.type = 'button';
      remove.setAttribute('aria-label', `Clear ${facet.label} filter`);
      remove.addEventListener('click', () => { boxes.forEach((b) => { b.checked = false; }); changed(); chip.focus(); });

      // the menu is in the top layer, so it is placed under its chip by hand
      const place = () => {
        const at = chip.getBoundingClientRect();
        menu.style.top = `${at.bottom + 4}px`;
        menu.style.left = `${Math.max(8, Math.min(at.left, document.documentElement.clientWidth - menu.offsetWidth - 8))}px`;
        menu.style.maxHeight = `${Math.max(120, innerHeight - at.bottom - 12)}px`;
      };
      const enter = () => {
        place();
        if (!menu.contains(document.activeElement)) (boxes.find((b) => b.checked) || boxes[0])?.focus();
      };
      menu.addEventListener('toggle', (e) => { if (e.newState === 'open') enter(); });
      for (const type of ['scroll', 'resize']) addEventListener(type, () => { if (menu.matches(':popover-open')) place(); }, { capture: true, signal });
      chip.addEventListener('keydown', (e) => {
        if (e.key !== 'ArrowDown') return;
        e.preventDefault();
        menu.showPopover();
        enter(); // the toggle event arrives later than the next key press can
      });
      menu.addEventListener('keydown', (e) => {
        const at = boxes.indexOf(e.target);
        const to = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: boxes.length - 1 }[e.key];
        if (to !== undefined) boxes.at(to % boxes.length).focus();
        else if (e.key === 'Escape') { menu.hidePopover(); chip.focus(); }
        else return;
        e.preventDefault();
      });
      wrap.addEventListener('focusout', (e) => { if (!wrap.contains(e.relatedTarget) && menu.matches(':popover-open')) menu.hidePopover(); });
      wrap.append(chip, remove, menu);
      return [facet.key, { facet, wrap, chip, remove, boxes }];
    }));
    root.replaceChildren(search, ...[...parts.values()].map((p) => p.wrap), reset, count);

    const state = () => ({
      query: search.value,
      facets: Object.fromEntries([...parts].map(([key, p]) => [key, p.boxes.filter((b) => b.checked).map((b) => b.value)]).filter(([, v]) => v.length)),
    });
    function paint() {
      const now = state();
      for (const [key, { facet, wrap, chip, remove }] of parts) {
        const values = now.facets[key];
        const joined = values?.join(', ');
        const shown = !values ? 'any' : joined.length > 18 ? `${values.length} chosen` : joined;
        chip.replaceChildren(el('span', 'filter-bar__key', `${facet.label}: `), el('b', '', shown));
        wrap.toggleAttribute('data-active', !!values);
        remove.hidden = !values;
      }
      reset.hidden = !now.query && !Object.keys(now.facets).length;
    }
    function changed() { paint(); onChange?.(state()); }
    function set({ query = '', facets: chosen = {} }) {
      for (const key of Object.keys(chosen)) if (!parts.has(key)) throw new RangeError(`filterBar: unknown facet "${key}"`);
      search.value = query;
      for (const [key, p] of parts) for (const box of p.boxes) box.checked = !!chosen[key]?.includes(box.value);
      changed();
    }

    search.addEventListener('input', changed);
    search.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && search.value) { e.preventDefault(); search.value = ''; changed(); }
      else if (e.key === 'Backspace' && !search.value && !e.repeat) {
        const last = [...parts.values()].reverse().find((p) => p.boxes.some((b) => b.checked));
        if (!last) return;
        e.preventDefault();
        last.boxes.forEach((b) => { b.checked = false; });
        changed();
      }
    });
    reset.addEventListener('click', () => { set({}); search.focus(); });
    if (hotkey) {
      document.addEventListener('keydown', (e) => {
        if (e.key !== hotkey || e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented) return;
        if (e.target.closest?.('input, textarea, select, [contenteditable]') || document.querySelector('dialog:modal')) return;
        e.preventDefault();
        search.focus();
      }, { signal });
    }
    paint();
    return {
      state,
      set,
      setCount(shown, total) { count.textContent = `${shown} of ${total} shown`; },
      destroy() { abort.abort(); root.replaceChildren(); },
    };
  }
  filterBar.match = match;
  window.filterBar = filterBar;
})();
