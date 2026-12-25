/* <tune-panel label="Chart"> <details open><summary>Lines</summary>
     <div class="tune-panel__row"><label for="g">Grid</label><input id="g" type="checkbox" name="grid" checked></div> …
   Each row holds one named control: <scrub-number>, <input>, <select> or <textarea>.
     el.values -> { name: value } with numbers and booleans typed; set it (partially) to load values.
     Controls fire their own input events, which bubble to the element. Load scrub-number.js first. */
(function () {
  const CONTROL = 'scrub-number, input:not(.scrub-number__input), select, textarea';
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const read = (c) => (c.type === 'checkbox' ? c.checked : c.type === 'number' || c.type === 'range' ? (c.value === '' ? null : Number(c.value)) : c.value);
  const write = (c, v) => { if (c.type === 'checkbox') c.checked = v; else c.value = v; };
  const show = (c) => (c.localName === 'scrub-number' ? c.textContent : c.type === 'checkbox' ? (c.checked ? 'on' : 'off') : c.options ? c.selectedOptions[0].text : c.value);

  customElements.define('tune-panel', class extends HTMLElement {
    connectedCallback() {
      if (this.rows) return;
      if (this.querySelector('scrub-number') && !customElements.get('scrub-number')) throw new Error('tune-panel: load scrub-number.js before tune-panel.js');
      this.rows = new Map();
      this.setAttribute('role', 'group');
      this.setAttribute('aria-label', this.getAttribute('label') || 'Settings');
      for (const row of this.querySelectorAll('.tune-panel__row')) {
        const control = row.querySelector(CONTROL);
        const name = control?.getAttribute('name');
        if (!name || this.rows.has(name)) throw new TypeError(`tune-panel: each row needs one control with a name of its own, got "${name}"`);
        const label = row.querySelector('label, .tune-panel__label')?.textContent.trim() || name;
        const reset = el('button', 'tune-panel__reset', 'Reset');
        reset.type = 'button';
        row.append(reset);
        const entry = { row, control, label, reset, initial: read(control), initialText: show(control) };
        this.rows.set(name, entry);
        reset.addEventListener('click', () => {
          control.focus(); // the button is about to hide
          write(control, entry.initial);
          for (const type of ['input', 'change']) control.dispatchEvent(new Event(type, { bubbles: true }));
        });
        if (control.localName !== 'scrub-number') { this.#mark(entry); continue; }
        // The label drags too: hand the press to scrub-number, which captures the pointer and does the rest.
        const handle = row.querySelector('.tune-panel__label');
        if (handle) {
          handle.dataset.drag = '';
          handle.addEventListener('pointerdown', (e) => {
            if (e.button !== 0) return;
            e.preventDefault();
            control.dispatchEvent(new PointerEvent('pointerdown', e));
          });
        }
        this.#mark(entry);
      }

      const foot = el('div', 'tune-panel__foot');
      const copy = el('button', 'tune-panel__copy', 'Copy values');
      copy.type = 'button';
      this.status = el('p', 'tune-panel__status');
      this.status.setAttribute('role', 'status');
      this.json = el('textarea', 'tune-panel__json');
      this.json.readOnly = true;
      this.json.hidden = true;
      this.json.rows = 8;
      this.json.setAttribute('aria-label', 'Values as JSON');
      copy.addEventListener('click', () => this.#copy());
      foot.append(copy, this.status, this.json);
      this.append(foot);

      for (const type of ['input', 'change']) {
        this.addEventListener(type, (e) => {
          for (const entry of this.rows.values()) if (entry.row.contains(e.target)) this.#mark(entry);
        });
      }
    }
    get values() { return Object.fromEntries([...this.rows].map(([name, { control }]) => [name, read(control)])); }
    set values(next) {
      for (const [name, v] of Object.entries(next)) {
        const entry = this.rows.get(name);
        if (!entry) throw new RangeError(`tune-panel: no row "${name}"`);
        if (entry.control.options && ![...entry.control.options].some((o) => o.value === v)) throw new RangeError(`tune-panel: "${v}" is not an option of "${name}"`);
      }
      for (const [name, v] of Object.entries(next)) {
        write(this.rows.get(name).control, v);
        this.#mark(this.rows.get(name));
      }
    }
    #mark({ control, label, reset, initial, initialText }) {
      reset.hidden = read(control) === initial;
      reset.setAttribute('aria-label', `Reset ${label} to ${initialText}`);
    }
    async #copy() {
      const text = JSON.stringify(this.values, null, 2);
      try {
        await navigator.clipboard.writeText(text);
        this.json.hidden = true;
        this.status.textContent = 'Values copied';
      } catch {
        // no clipboard (plain http, or refused): show the JSON, selected, and say what to press
        this.json.value = text;
        this.json.hidden = false;
        this.json.select();
        this.status.textContent = 'Could not copy. Press Ctrl+C or ⌘C.';
      }
    }
  });
})();
