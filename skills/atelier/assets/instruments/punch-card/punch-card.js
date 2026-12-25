/* <punch-card rows="new-checkout,dark-mode" columns="dev,staging,prod" label="Feature flags">
   el.value = { 'dark-mode': { prod: true } }; 'change' event detail = {row, column, on}. readonly attribute locks it.
   Needs ../../assets/instrument.js and punch-card.css. */
(function () {
  const list = (s) => (s || '').split(',').map((x) => x.trim()).filter(Boolean);
  const add = (tag, parent, cls) => { const n = document.createElement(tag); if (cls) n.className = cls; parent.append(n); return n; };

  class PunchCard extends HTMLElement {
    connectedCallback() {
      if (this.boxes) return;
      this.classList.add('punch-card');
      const rows = list(this.getAttribute('rows')), columns = list(this.getAttribute('columns'));
      if (!rows.length || !columns.length) throw new Error('punch-card: rows and columns are required');
      const scroll = add('div', this, 'punch-card__scroll');
      const table = add('table', add('div', scroll, 'punch-card__card'), 'punch-card__table');
      add('caption', table).textContent = this.getAttribute('label') || 'Flags';
      const head = add('tr', add('thead', table));
      add('td', head);
      columns.forEach((c) => { const th = add('th', head); th.scope = 'col'; th.textContent = c; });
      const body = add('tbody', table);
      this.boxes = new Map();
      rows.forEach((row) => {
        const tr = add('tr', body);
        const th = add('th', tr);
        th.scope = 'row';
        th.textContent = row;
        columns.forEach((column, i) => {
          const box = add('input', add('td', tr), 'punch-card__hole');
          box.type = 'checkbox';
          box.disabled = this.hasAttribute('readonly');
          box.setAttribute('aria-label', `${row} in ${column}`);
          box.dataset.digit = i + 1;
          box.onchange = (e) => {
            e.stopPropagation();
            this.dispatchEvent(new CustomEvent('change', { bubbles: true, detail: { row, column, on: box.checked } }));
          };
          this.boxes.set(JSON.stringify([row, column]), { box, row, column });
        });
      });
      this.twin = instrument.twin(this, 2000);
      instrument.upgrade(this, 'value');
    }
    get value() {
      const out = {};
      for (const { box, row, column } of this.boxes.values()) (out[row] ??= {})[column] = box.checked;
      return out;
    }
    set value(next) {
      const changed = [];
      for (const [row, cols] of Object.entries(next)) {
        for (const [column, on] of Object.entries(cols)) {
          const hit = this.boxes.get(JSON.stringify([row, column]));
          if (!hit) throw new RangeError(`punch-card: no hole for ${row} / ${column}`);
          if (hit.box.checked === Boolean(on)) continue;
          hit.box.checked = Boolean(on);
          changed.push(`${row} in ${column} ${on ? 'on' : 'off'}`);
        }
      }
      if (changed.length && this.filled) this.twin.say(changed.length > 3 ? `${changed.length} flags changed` : changed.join(', '));
      this.filled = true;
    }
  }
  customElements.define('punch-card', PunchCard);
})();
