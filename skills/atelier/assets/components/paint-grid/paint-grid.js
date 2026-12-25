/* <paint-grid label="Quiet hours" rows="Mon,Tue" columns="00:00,01:00,…" end="24:00" tick="3">
     el.value = { Mon: ['00:00'] } (sets the rows you name); 'change' fires once per key press or drag.
     With `end` the columns are start times and the summary reads "09:00 to 17:00"; without it they are items.
     tick="3" prints every third column heading. paintGrid.* are the pure parts. */
(function (g) {
  function runs(on) {
    const out = [];
    on.forEach((v, i) => { if (v) { if (i && on[i - 1]) out[out.length - 1][1] = i; else out.push([i, i]); } });
    return out;
  }
  function summary(rows, columns, cells, end) {
    const text = ([a, b]) => (end ? `${columns[a]} to ${columns[b + 1] ?? end}` : a === b ? columns[a] : `${columns[a]} to ${columns[b]}`);
    return rows.flatMap((row, r) => (cells[r].some(Boolean) ? [`${row} ${runs(cells[r]).map(text).join(', ')}`] : []));
  }
  // the cells on the straight way from one cell to another, both included
  function line([r0, c0], [r1, c1]) {
    const n = Math.max(Math.abs(r1 - r0), Math.abs(c1 - c0));
    return Array.from({ length: n + 1 }, (_, i) => (n ? [Math.round(r0 + ((r1 - r0) * i) / n), Math.round(c0 + ((c1 - c0) * i) / n)] : [r0, c0]));
  }
  g.paintGrid = { runs, summary, line };
  if (!g.customElements) return;

  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const list = (s) => (s || '').split(',').map((x) => x.trim()).filter(Boolean);

  customElements.define('paint-grid', class extends HTMLElement {
    connectedCallback() {
      if (this.cells) return;
      this.rows = list(this.getAttribute('rows'));
      this.columns = list(this.getAttribute('columns'));
      const label = this.getAttribute('label');
      if (!label || !this.rows.length || !this.columns.length) throw new TypeError('paint-grid: label, rows and columns are required');
      const tick = Number(this.getAttribute('tick') || 1);
      const scroll = el('div', 'paint-grid__scroll');
      const table = el('table', 'paint-grid__table');
      table.setAttribute('role', 'grid');
      table.setAttribute('aria-label', label);
      table.setAttribute('aria-multiselectable', 'true');
      const head = el('tr');
      head.append(el('td'));
      this.columns.forEach((column, c) => {
        const th = el('th');
        th.scope = 'col';
        const text = el('span', c % tick ? 'paint-grid__sr' : 'paint-grid__tick', column);
        // a ticked heading runs on over the unlabelled columns after it
        if (tick > 1 && !(c % tick)) th.dataset.qaOverflow = '';
        th.append(text);
        head.append(th);
      });
      const thead = el('thead'), body = el('tbody');
      thead.append(head);
      this.cells = this.rows.map((row, r) => {
        const tr = el('tr');
        const th = el('th', '', row);
        th.scope = 'row';
        tr.append(th);
        const cells = this.columns.map((column, c) => {
          const td = el('td', 'paint-grid__cell');
          td.setAttribute('role', 'gridcell');
          td.setAttribute('aria-label', `${row}, ${column}`);
          td.setAttribute('aria-selected', 'false');
          td.tabIndex = r || c ? -1 : 0;
          tr.append(td);
          return td;
        });
        body.append(tr);
        return cells;
      });
      table.append(thead, body);
      scroll.append(table);
      this.summaryList = el('p', 'paint-grid__summary');
      this.replaceChildren(scroll, this.summaryList);
      this.stop = [0, 0];
      table.addEventListener('keydown', (e) => this.#key(e));
      table.addEventListener('pointerdown', (e) => this.#drag(e, table));
      // a click with no press before it comes from assistive tech
      table.addEventListener('click', (e) => {
        const at = this.#at(e.target);
        if (at && !this.pressed) this.#commit(this.#paint(at, !this.#on(at)));
        this.pressed = false;
      });
      table.addEventListener('focusin', (e) => { const at = this.#at(e.target); if (at) this.#stopAt(at); });
      this.#say();
    }
    get value() {
      return Object.fromEntries(this.rows.map((row, r) => [row, this.columns.filter((_, c) => this.#on([r, c]))]));
    }
    set value(next) {
      const todo = Object.entries(next).map(([row, on]) => {
        const r = this.rows.indexOf(row);
        if (r < 0) throw new RangeError(`paint-grid: no row "${row}"`);
        const unknown = on.find((column) => !this.columns.includes(column));
        if (unknown !== undefined) throw new RangeError(`paint-grid: no column "${unknown}"`);
        return [r, on];
      });
      for (const [r, on] of todo) this.columns.forEach((column, c) => this.#paint([r, c], on.includes(column)));
      this.#say();
    }

    #at(target) {
      const td = target.closest?.('.paint-grid__cell');
      return td && this.contains(td) ? [td.parentElement.sectionRowIndex, td.cellIndex - 1] : null;
    }
    #on([r, c]) { return this.cells[r][c].getAttribute('aria-selected') === 'true'; }
    #paint(at, on) {
      if (this.#on(at) === on) return false;
      this.cells[at[0]][at[1]].setAttribute('aria-selected', String(on));
      return true;
    }
    #say() {
      const lines = summary(this.rows, this.columns, this.rows.map((_, r) => this.columns.map((__, c) => this.#on([r, c]))), this.getAttribute('end'));
      this.summaryList.replaceChildren(...(lines.length ? lines : ['Nothing selected']).map((text) => el('span', '', text)));
    }
    #commit(changed) {
      if (!changed) return;
      this.#say();
      this.dispatchEvent(new CustomEvent('change', { bubbles: true }));
    }
    #stopAt([r, c]) {
      this.cells[this.stop[0]][this.stop[1]].tabIndex = -1;
      this.stop = [r, c];
      this.cells[r][c].tabIndex = 0;
    }
    #key(e) {
      const at = this.#at(e.target);
      if (!at) return;
      const [r, c] = at, lastR = this.rows.length - 1, lastC = this.columns.length - 1, corner = e.ctrlKey || e.metaKey;
      if (e.key === ' ') { e.preventDefault(); return this.#commit(this.#paint(at, !this.#on(at))); }
      // columns run right to left in an rtl table, so the arrows follow the screen
      const right = getComputedStyle(this).direction === 'rtl' ? -1 : 1;
      const to = {
        ArrowUp: [r - 1, c], ArrowDown: [r + 1, c], ArrowLeft: [r, c - right], ArrowRight: [r, c + right],
        Home: [corner ? 0 : r, 0], End: [corner ? lastR : r, lastC],
      }[e.key];
      if (!to) return;
      e.preventDefault();
      const next = [Math.max(0, Math.min(lastR, to[0])), Math.max(0, Math.min(lastC, to[1]))];
      // Shift carries this cell's state to wherever the key goes
      if (e.shiftKey) {
        const on = this.#on(at);
        this.#commit(line(at, next).map((cell) => this.#paint(cell, on)).includes(true));
      }
      this.cells[next[0]][next[1]].focus();
    }
    #drag(e, table) {
      let last = this.#at(e.target);
      if (!last || e.button !== 0) return;
      e.preventDefault();
      this.pressed = true;
      e.target.closest('.paint-grid__cell').focus();
      const brush = !this.#on(last);
      let changed = this.#paint(last, brush);
      table.setPointerCapture(e.pointerId);
      const move = (ev) => {
        const next = this.#at(this.getRootNode().elementFromPoint(ev.clientX, ev.clientY) || table);
        if (!next) return;
        for (const cell of line(last, next)) changed = this.#paint(cell, brush) || changed;
        last = next;
      };
      const stop = (ev) => {
        if (ev.type === 'pointercancel') this.pressed = false; // no click will follow to clear it
        table.removeEventListener('pointermove', move);
        for (const t of ['pointerup', 'pointercancel']) table.removeEventListener(t, stop);
        this.#commit(changed);
      };
      table.addEventListener('pointermove', move);
      table.addEventListener('pointerup', stop);
      table.addEventListener('pointercancel', stop);
    }
  });
})(globalThis);
