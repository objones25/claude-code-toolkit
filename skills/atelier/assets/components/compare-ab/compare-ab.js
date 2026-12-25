/* <compare-ab label="Alert rule"><form>…</form></compare-ab>: two states, A and B, of one form.
     el.active ('a' | 'b'), el.use(side), el.copy() (active onto the other), el.reset() (active to the form's defaults),
     el.get(side) -> values, el.set(side, { name: value }), el.differences -> [{ name, a, b }].
     Switching fires input and change on each control that changes; the element fires "compare-ab" (detail: { active, differences }).
   compareAb.diff(a, b) is the pure comparison. Needs view-switch.css for the A/B control. */
(function (g) {
  const same = (x, y) => JSON.stringify(x) === JSON.stringify(y);
  const diff = (a, b) => Object.keys(a).filter((name) => !same(a[name], b[name])).map((name) => ({ name, a: a[name], b: b[name] }));
  g.compareAb = { diff };
  if (!g.customElements) return;

  const SKIP = /^(submit|button|reset|image|file|password|hidden|fieldset|output)$/;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const LETTER = { a: 'A', b: 'B' };
  const check = (side) => { if (!(side in LETTER)) throw new RangeError(`compare-ab: side is "a" or "b", got "${side}"`); };
  const labelText = (control) => {
    const label = control.labels?.[0]?.cloneNode(true);
    label?.querySelectorAll('input, select, textarea').forEach((n) => n.remove());
    return label?.textContent.trim() || control.getAttribute('aria-label') || control.name;
  };
  let count = 0;

  customElements.define('compare-ab', class extends HTMLElement {
    connectedCallback() {
      if (this.form) return;
      const form = this.querySelector('form');
      if (!form) throw new TypeError('compare-ab: put a <form> inside');
      this.form = form;
      this.side = 'a';
      this.saved = this.#read(); // the side not on screen
      this.setAttribute('role', 'group');
      this.setAttribute('aria-label', this.getAttribute('label') || 'A and B');

      const bar = el('div', 'compare-ab__bar');
      const pick = el('fieldset', 'view-switch view-switch--segmented');
      pick.append(el('legend', 'view-switch__legend', 'Editing'));
      const group = `compare-ab-${++count}`;
      this.radios = {};
      for (const side of ['a', 'b']) {
        const option = el('label', 'view-switch__option');
        const radio = el('input');
        Object.assign(radio, { type: 'radio', name: group, value: side, checked: side === 'a' });
        radio.addEventListener('change', () => this.use(side));
        option.append(radio, LETTER[side]);
        pick.append(option);
        this.radios[side] = radio;
      }
      const button = (fn) => { const b = el('button', 'compare-ab__button'); b.type = 'button'; b.addEventListener('click', fn); return b; };
      this.copyButton = button(() => this.copy());
      this.resetButton = button(() => this.reset());
      bar.append(pick, this.copyButton, this.resetButton);
      this.prepend(bar);

      const out = el('section', 'compare-ab__out');
      this.summary = el('p', 'compare-ab__summary');
      this.list = el('dl', 'compare-ab__diff');
      this.status = el('p', 'compare-ab__sr');
      this.status.setAttribute('role', 'status');
      out.append(this.summary, this.list, this.status);
      this.append(out);

      for (const type of ['input', 'change']) form.addEventListener(type, () => this.#render());
      // the form's own reset restores the values after this event
      form.addEventListener('reset', () => setTimeout(() => this.#render()));
      this.#render();
    }

    get active() { return this.side; }
    get differences() { return diff(this.get('a'), this.get('b')); }
    get(side) { check(side); return structuredClone(side === this.side ? this.#read() : this.saved); }

    set(side, values) {
      const next = { ...this.get(side), ...values };
      const fields = this.#fields();
      for (const name of Object.keys(values)) if (!fields.has(name)) throw new RangeError(`compare-ab: no field "${name}"`);
      // fields read back as strings, so 250 must be stored as "250"; checkboxes stay booleans
      for (const [name, v] of Object.entries(values)) if (typeof v === 'number' && fields.get(name)[0].type !== 'checkbox') next[name] = String(v);
      if (side === this.side) this.#write(next); else this.saved = next;
      this.#render();
    }
    use(side) {
      check(side);
      this.radios[side].checked = true;
      if (side === this.side) return;
      const next = this.saved;
      this.saved = this.#read();
      this.side = side;
      this.#write(next);
      this.#render(`Showing ${LETTER[side]}.`);
    }
    copy() {
      this.saved = this.#read();
      this.#render(`Copied ${LETTER[this.side]} to ${LETTER[this.side === 'a' ? 'b' : 'a']}.`);
    }
    reset() {
      const before = this.#read();
      const passwords = [...this.form.elements].filter((c) => c.type === 'password').map((c) => [c, c.value]);
      this.form.reset();
      for (const [c, value] of passwords) c.value = value;
      this.#notify(Object.keys(before).filter((name) => !same(before[name], this.#read()[name])));
      this.#render(`${LETTER[this.side]} reset to default.`);
    }

    /* name -> its controls, in form order */
    #fields() {
      const map = new Map();
      for (const c of this.form.elements) if (c.name && !SKIP.test(c.type)) map.set(c.name, [...(map.get(c.name) || []), c]);
      return map;
    }
    #read() {
      const values = {};
      for (const [name, controls] of this.#fields()) {
        const [c] = controls;
        if (c.type === 'radio') values[name] = controls.find((r) => r.checked)?.value ?? '';
        else if (c.type === 'checkbox') values[name] = controls.length > 1 ? controls.filter((b) => b.checked).map((b) => b.value) : c.checked;
        else if (c.type === 'select-multiple') values[name] = [...c.selectedOptions].map((o) => o.value);
        else values[name] = c.value;
      }
      return values;
    }
    #write(values) {
      const now = this.#read(), fields = this.#fields(), changed = [];
      for (const [name, value] of Object.entries(values)) {
        if (same(now[name], value)) continue;
        const controls = fields.get(name), [c] = controls;
        if (c.type === 'radio') for (const r of controls) r.checked = r.value === value;
        else if (c.type === 'checkbox') for (const b of controls) b.checked = controls.length > 1 ? value.includes(b.value) : Boolean(value);
        else if (c.type === 'select-multiple') for (const o of c.options) o.selected = value.includes(o.value);
        else c.value = value;
        changed.push(name);
      }
      this.#notify(changed);
    }
    #notify(names) {
      const fields = this.#fields();
      for (const name of names) {
        const controls = fields.get(name);
        const target = controls.find((c) => c.type === 'radio' && c.checked) || controls[0];
        for (const type of ['input', 'change']) target.dispatchEvent(new Event(type, { bubbles: true }));
      }
    }
    #name(controls) {
      const [c] = controls;
      return (controls.length > 1 || c.type === 'radio') ? c.closest('fieldset')?.querySelector('legend')?.textContent.trim() || c.name : labelText(c);
    }
    #show(controls, value) {
      const [c] = controls;
      if (typeof value === 'boolean') return value ? 'on' : 'off';
      const one = (v) => {
        if (c.options) return [...c.options].find((o) => o.value === v)?.text ?? v;
        if (c.type === 'radio' || c.type === 'checkbox') { const hit = controls.find((x) => x.value === v); return hit ? labelText(hit) : v; }
        return v;
      };
      const text = Array.isArray(value) ? value.map(one).join(', ') : String(one(value));
      if (!text) return 'empty';
      return c.dataset.unit ? `${text} ${c.dataset.unit}` : text;
    }
    #render(said) {
      const changes = this.differences, fields = this.#fields();
      const other = this.side === 'a' ? 'B' : 'A';
      this.copyButton.textContent = `Copy ${LETTER[this.side]} to ${other}`;
      this.resetButton.textContent = `Reset ${LETTER[this.side]}`;
      this.summary.textContent = changes.length ? `${changes.length} ${changes.length === 1 ? 'difference' : 'differences'} between A and B` : 'A and B are the same';
      this.list.replaceChildren(...changes.map(({ name, a, b }) => {
        const row = el('div'), dd = el('dd');
        dd.append(el('span', '', `A ${this.#show(fields.get(name), a)}`), el('span', '', `B ${this.#show(fields.get(name), b)}`));
        row.append(el('dt', '', this.#name(fields.get(name))), dd);
        return row;
      }));
      if (said) this.status.textContent = `${said} ${this.summary.textContent}.`;
      this.dispatchEvent(new CustomEvent('compare-ab', { bubbles: true, detail: { active: this.side, differences: changes } }));
    }
  });
})(globalThis);
