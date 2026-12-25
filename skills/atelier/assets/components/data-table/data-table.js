/* dataTable(el, { label, columns, rows, rowKey, empty, onSelect, onEdit }) -> { selected(), clear(), setRows(rows), destroy() }
   columns: [{ key, label, numeric?, editable?, validate?(string) -> error message or '' }]
   onSelect(keys), onEdit({ key, column, value, previous }). Set data-density="compact" on el for tight rows.
   One tab stop. Arrows move between cells; see README for the keys. */
(function () {
  const PAGE = 10;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function dataTable(root, { label, columns, rows, rowKey = 'id', empty = 'No rows.', onSelect, onEdit }) {
    if (!label || !Array.isArray(columns) || !Array.isArray(rows)) throw new TypeError('dataTable: label, columns and rows are required');
    root.classList.add('data-table');
    const scroll = el('div', 'data-table__scroll');
    const table = el('table', 'data-table__grid');
    table.setAttribute('role', 'grid');
    table.setAttribute('aria-label', label);
    table.setAttribute('aria-multiselectable', 'true');
    const foot = el('div', 'data-table__foot');
    const count = el('span');
    const status = el('span');
    status.setAttribute('role', 'status');
    foot.append(count, status);
    const none = el('p', 'data-table__empty', empty);
    scroll.append(table, none);
    root.replaceChildren(scroll, foot);

    // shortcut: every row is in the DOM, fine to a few thousand; window the rows beyond that
    let data = [...rows];
    const picked = new Set();
    let sort = null, at = { r: 1, c: 0 }, anchor = null, editing = false;
    const keyOf = (tr) => data[tr.sectionRowIndex][rowKey];

    const cellAt = (r, c) => table.rows[r]?.cells[c];
    function move(r, c, focus = true) {
      const cell = cellAt(at.r, at.c);
      if (cell) cell.tabIndex = -1;
      at = { r: Math.max(0, Math.min(r, table.rows.length - 1)), c: Math.max(0, Math.min(c, columns.length)) };
      const next = cellAt(at.r, at.c);
      next.tabIndex = 0;
      if (focus) next.focus();
    }

    function paint() {
      for (const tr of table.tBodies[0].rows) {
        const on = picked.has(keyOf(tr));
        tr.setAttribute('aria-selected', String(on));
        tr.cells[0].firstChild.checked = on;
      }
      const all = table.tHead.rows[0].cells[0].firstChild;
      all.checked = data.length > 0 && picked.size === data.length;
      all.indeterminate = picked.size > 0 && picked.size < data.length;
      none.hidden = data.length > 0;
      count.textContent = `${picked.size} of ${data.length} selected`;
    }
    const changed = () => { paint(); onSelect?.([...picked]); };
    function select(index, { range = false } = {}) {
      if (index < 0) { // header checkbox
        const all = picked.size !== data.length;
        picked.clear();
        if (all) data.forEach((row) => picked.add(row[rowKey]));
      } else if (range && anchor !== null) {
        const from = Math.max(0, data.findIndex((row) => row[rowKey] === anchor));
        picked.clear();
        data.slice(Math.min(from, index), Math.max(from, index) + 1).forEach((row) => picked.add(row[rowKey]));
      } else {
        const key = data[index][rowKey];
        picked[picked.has(key) ? 'delete' : 'add'](key);
        anchor = key;
      }
      changed();
    }

    function box(name) {
      const input = el('input');
      input.type = 'checkbox';
      input.tabIndex = -1;
      input.setAttribute('aria-label', name);
      return input;
    }
    const order = () => {
      const col = columns.find((c) => c.key === sort?.key);
      if (col) data.sort((a, b) => sort.dir * (col.numeric ? a[col.key] - b[col.key] : String(a[col.key]).localeCompare(String(b[col.key]), undefined, { numeric: true })));
    };
    function render() {
      const head = el('thead'), hr = el('tr'), body = el('tbody');
      const pickHead = el('th');
      pickHead.dataset.pick = '';
      pickHead.append(box('Select all rows'));
      hr.append(pickHead);
      for (const col of columns) {
        const th = el('th', '', col.label);
        if (col.numeric) th.dataset.num = '';
        if (sort?.key === col.key) th.setAttribute('aria-sort', sort.dir > 0 ? 'ascending' : 'descending');
        if (sort?.key === col.key) th.append(el('span', '', sort.dir > 0 ? ' ↑' : ' ↓'));
        if (th.lastElementChild) th.lastElementChild.setAttribute('aria-hidden', 'true');
        hr.append(th);
      }
      head.append(hr);
      for (const row of data) {
        const tr = el('tr');
        const pick = el('td');
        pick.dataset.pick = '';
        pick.append(box(`Select ${row[columns[0].key]}`));
        tr.append(pick);
        for (const col of columns) {
          const td = el('td', '', row[col.key]);
          if (col.numeric) td.dataset.num = '';
          if (col.editable) td.dataset.edit = '';
          else td.setAttribute('aria-readonly', 'true');
          tr.append(td);
        }
        body.append(tr);
      }
      table.replaceChildren(head, body);
      for (const cell of table.querySelectorAll('th, td')) cell.tabIndex = -1;
      move(at.r, at.c, false);
      paint();
    }

    function sortBy(c) {
      const col = columns[c - 1];
      sort = { key: col.key, dir: sort?.key === col.key ? -sort.dir : 1 };
      order();
      render();
      move(0, c);
      status.textContent = `Sorted by ${col.label}, ${sort.dir > 0 ? 'ascending' : 'descending'}`;
    }

    function edit(cell) {
      const col = columns[cell.cellIndex - 1];
      if (editing || !col?.editable || cell.tagName !== 'TD') return;
      editing = true;
      const row = data[cell.parentElement.sectionRowIndex];
      const input = el('input', 'data-table__input');
      input.value = row[col.key];
      input.setAttribute('aria-label', `${col.label} for ${row[columns[0].key]}`);
      if (col.numeric) input.inputMode = 'decimal';
      const done = (save, refocus) => {
        if (!editing) return;
        const raw = input.value.trim();
        if (save) {
          const error = col.numeric && (raw === '' || !Number.isFinite(Number(raw))) ? 'Enter a number' : col.validate?.(raw) || '';
          if (error) {
            status.textContent = `${col.label}: ${error}`;
            if (refocus) { input.setAttribute('aria-invalid', 'true'); return; }
            save = false; // focus left with a bad value: keep the old one and say why
          }
        }
        editing = false;
        const previous = row[col.key];
        const value = col.numeric ? Number(raw) : raw;
        if (save && value !== previous) {
          row[col.key] = value;
          status.textContent = `${col.label} saved: ${value}`;
          onEdit?.({ key: row[rowKey], column: col.key, value, previous });
        }
        cell.textContent = row[col.key];
        if (refocus) cell.focus();
      };
      input.addEventListener('keydown', (e) => {
        e.stopPropagation();
        if (e.isComposing) return;
        if (e.key === 'Enter') { e.preventDefault(); done(true, true); }
        else if (e.key === 'Escape') { e.preventDefault(); done(false, true); }
      });
      input.addEventListener('blur', () => done(true, false));
      cell.replaceChildren(input);
      input.focus();
      input.select();
    }

    function onKey(e) {
      const cell = e.target.closest('th, td');
      if (!cell || editing) return;
      const r = cell.parentElement.rowIndex, c = cell.cellIndex, mod = e.ctrlKey || e.metaKey;
      const step = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1], PageUp: [-PAGE, 0], PageDown: [PAGE, 0] }[e.key];
      if (step) {
        move(r + step[0], c + step[1]);
        if (e.shiftKey && step[0] && at.r > 0) {
          if (r > 0 && (anchor === null || !picked.has(anchor))) { anchor = data[r - 1][rowKey]; }
          select(at.r - 1, { range: true });
        }
      } else if (e.key === 'Home') move(mod ? 1 : r, mod ? c : 0);
      else if (e.key === 'End') move(mod ? table.rows.length - 1 : r, mod ? c : columns.length);
      else if (e.key === ' ') select(r - 1, { range: e.shiftKey });
      else if (mod && e.key.toLowerCase() === 'a') { data.forEach((row) => picked.add(row[rowKey])); changed(); }
      else if (e.key === 'Escape' && picked.size) { picked.clear(); changed(); }
      else if ((e.key === 'Enter' || e.key === 'F2') && r === 0) { if (c) sortBy(c); else select(-1); }
      else if (e.key === 'Enter' || e.key === 'F2') edit(cell);
      else return;
      e.preventDefault();
    }
    function onClick(e) {
      const cell = e.target.closest('th, td');
      if (!cell || e.target.closest('.data-table__input')) return;
      const r = cell.parentElement.rowIndex, c = cell.cellIndex;
      if (r === 0 && c) return sortBy(c);
      move(r, c);
      if (c === 0 || e.shiftKey || e.metaKey || e.ctrlKey) select(r - 1, { range: e.shiftKey });
    }
    const onDouble = (e) => { const cell = e.target.closest('td'); if (cell) edit(cell); };
    const noTextSelect = (e) => { if (e.shiftKey) e.preventDefault(); };
    table.addEventListener('keydown', onKey);
    table.addEventListener('click', onClick);
    table.addEventListener('dblclick', onDouble);
    table.addEventListener('mousedown', noTextSelect);
    render();

    return {
      selected: () => [...picked],
      clear() {
        if (!picked.size) return;
        picked.clear();
        changed();
      },
      setRows(next) {
        editing = false;
        data = [...next];
        order();
        const keys = new Set(data.map((row) => row[rowKey]));
        const was = picked.size;
        for (const key of picked) if (!keys.has(key)) picked.delete(key);
        if (!keys.has(anchor)) anchor = null;
        const had = table.contains(document.activeElement);
        render();
        if (had) move(at.r, at.c);
        if (picked.size !== was) onSelect?.([...picked]);
      },
      destroy() { root.replaceChildren(); },
    };
  }
  window.dataTable = dataTable;
})();
