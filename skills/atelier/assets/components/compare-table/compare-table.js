/* compareTable(el) enhances an authored table: the first column names the feature, each other column is a plan.
   Cells carry data-state="yes" | "no" | "limited" and their own words. th[data-highlight] marks one plan.
   Adds an "Only differences" switch and, under 40rem, two selects choosing which plans to show. */
(function () {
  const NARROW_PX = 640;
  let serial = 0;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function compareTable(root) {
    const table = root.querySelector('table');
    const heads = table ? [...table.tHead?.rows[0]?.cells ?? []] : [];
    if (heads.length < 3) throw new TypeError('compare-table: needs a table with a thead and at least two plans');
    const plans = heads.slice(1);
    const rows = [...table.tBodies].flatMap((b) => [...b.rows]);
    const groups = rows.filter((r) => r.cells.length === 1);
    const spans = groups.map((r) => r.cells[0].colSpan);
    const features = rows.filter((r) => r.cells.length > 1);
    for (const r of features) {
      if (r.cells.length !== heads.length) throw new TypeError(`compare-table: row "${r.cells[0].textContent}" has ${r.cells.length} cells, expected ${heads.length}`);
      for (const td of [...r.cells].slice(1)) if (!['yes', 'no', 'limited'].includes(td.dataset.state)) throw new TypeError(`compare-table: row "${r.cells[0].textContent}" needs data-state yes, no or limited`);
      if (new Set([...r.cells].slice(1).map((td) => `${td.dataset.state} ${td.textContent.trim()}`)).size === 1) r.dataset.same = '';
    }
    const marked = heads.findIndex((th) => th.hasAttribute('data-highlight'));
    if (marked > 0) {
      heads[marked].setAttribute('aria-current', 'true');
      for (const r of features) r.cells[marked].dataset.highlight = '';
    }
    const planName = (th) => th.dataset.name || [...th.childNodes].map((n) => n.textContent.trim()).find(Boolean);

    const bar = el('div', 'compare-table__bar');
    const only = el('label', 'compare-table__only');
    const check = el('input');
    check.type = 'checkbox';
    only.append(check, ' Only differences');
    const pick = el('div', 'compare-table__pick');
    const id = `compare-table-${++serial}`;
    // on a phone: the highlighted plan (or the second) beside one other
    const main = marked > 0 ? marked : 2;
    const shown = [main, main === 1 ? 2 : 1].sort((a, b) => a - b);
    const selects = ['First plan', 'Second plan'].map((text, side) => {
      const label = el('label', '', text);
      const select = el('select');
      select.id = `${id}-${side}`;
      label.htmlFor = select.id;
      plans.forEach((th, i) => select.add(new Option(planName(th), String(i))));
      select.value = String(shown[side] - 1);
      select.addEventListener('change', () => {
        const next = Number(select.value) + 1;
        if (next === shown[1 - side]) shown[1 - side] = shown[side]; // picking the other side's plan swaps them
        shown[side] = next;
        selects.forEach((s, k) => { s.value = String(shown[k] - 1); });
        paint();
      });
      const field = el('span', 'compare-table__field');
      field.append(label, select);
      pick.append(field);
      return select;
    });
    const status = el('p', 'compare-table__status');
    status.setAttribute('role', 'status');
    bar.append(only, pick);
    root.prepend(bar);
    root.append(status);

    let narrow = false;
    function paint() {
      const hide = (i) => narrow && i > 0 && !shown.includes(i);
      for (const r of [table.tHead.rows[0], ...features]) [...r.cells].forEach((cell, i) => { cell.hidden = hide(i); });
      for (const r of groups) r.cells[0].colSpan = narrow ? 3 : heads.length;
      pick.hidden = !narrow;
    }
    function filter() {
      for (const r of features) r.hidden = check.checked && 'same' in r.dataset;
      for (const body of table.tBodies) {
        const own = features.filter((r) => r.parentElement === body);
        body.hidden = own.length > 0 && own.every((r) => r.hidden);
      }
      status.textContent = check.checked ? `Showing ${features.filter((r) => !r.hidden).length} of ${features.length} features that differ` : '';
    }
    check.addEventListener('change', filter);
    const observer = new ResizeObserver(([entry]) => {
      const next = plans.length > 2 && entry.contentRect.width < NARROW_PX; // two plans always fit
      if (next !== narrow) { narrow = next; paint(); }
    });
    observer.observe(root);
    narrow = plans.length > 2 && root.clientWidth < NARROW_PX;
    paint();
    function destroy() {
      observer.disconnect();
      bar.remove();
      status.remove();
      for (const node of [...table.tBodies, ...rows, ...rows.flatMap((r) => [...r.cells]), ...heads]) node.hidden = false;
      groups.forEach((r, i) => { r.cells[0].colSpan = spans[i]; });
      if (marked > 0) {
        heads[marked].removeAttribute('aria-current');
        for (const r of features) delete r.cells[marked].dataset.highlight;
      }
      for (const r of features) delete r.dataset.same;
    }
    return { destroy };
  }
  window.compareTable = compareTable;
})();
