/* <scrub-number name value min max step label [unit] [prefix]>: a number in a sentence that you drag or arrow.
   scrubNumber.bind(root, compute) keeps [data-out] elements in root in step with the numbers. */
(function (g) {
  const places = (x) => (String(x).split('.')[1] || '').length;
  const api = {
    PX_PER_STEP: 4,
    snap(value, { min, max, step }) {
      if (![min, max, step, value].every(Number.isFinite) || !(max > min) || !(step > 0)) throw new RangeError(`scrub-number: bad range min=${min} max=${max} step=${step} value=${value}`);
      const top = Math.floor((max - min) / step + 1e-9);
      const n = Math.max(0, Math.min(top, Math.round((value - min) / step)));
      return Number((min + n * step).toFixed(Math.max(places(step), places(min))));
    },
    key(value, key, r) {
      const steps = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1, PageUp: 10, PageDown: -10 }[key];
      if (steps) return api.snap(value + steps * r.step, r);
      return key === 'Home' ? api.snap(r.min, r) : key === 'End' ? api.snap(r.max, r) : null;
    },
    text(x, { step, min, prefix = '', unit = '' }) {
      const digits = Math.max(places(step), places(min)); // as many as snap() keeps
      const n = new Intl.NumberFormat('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(x);
      return `${prefix}${n}${unit === '%' || !unit ? unit : ` ${unit}`}`;
    },
    /* Shift is coarse (ten steps a tick), Alt is fine (four times the travel per tick) */
    drag(start, dx_px, pxPerStep, r, { shiftKey = false, altKey = false } = {}) {
      return api.snap(start + Math.trunc(dx_px / (pxPerStep * (altKey ? 4 : 1))) * (shiftKey ? 10 : 1) * r.step, r);
    },
    bind(root, compute) {
      const inputs = [...root.querySelectorAll('scrub-number')];
      const outputs = [...root.querySelectorAll('[data-out]')];
      const live = document.createElement('p');
      live.className = 'scrub-number__sr';
      live.setAttribute('role', 'status');
      root.append(live);
      let timer;
      const run = () => {
        const out = compute(Object.fromEntries(inputs.map((i) => [i.getAttribute('name'), i.value])));
        const changed = new Set();
        for (const node of outputs) {
          if (!(node.dataset.out in out)) throw new RangeError(`scrubNumber.bind: compute() gave nothing for "${node.dataset.out}"`);
          if (node.textContent === String(out[node.dataset.out])) continue;
          node.textContent = out[node.dataset.out];
          changed.add(node.closest('p, li, td') || node);
        }
        return changed;
      };
      const onInput = () => {
        const changed = run();
        // one announcement after the drag or key repeat settles, not one per step
        clearTimeout(timer);
        if (changed.size) timer = setTimeout(() => { live.textContent = [...changed].map((n) => n.textContent.replace(/\s+/g, ' ').trim()).join(' '); }, 600);
      };
      root.addEventListener('input', onInput);
      run();
      return { destroy() { root.removeEventListener('input', onInput); clearTimeout(timer); live.remove(); } };
    },
  };
  g.scrubNumber = api;
  if (!g.customElements) return;

  customElements.define('scrub-number', class extends HTMLElement {
    connectedCallback() {
      if (this.range) return;
      const num = (name) => (this.hasAttribute(name) ? Number(this.getAttribute(name)) : NaN);
      this.range = { min: num('min'), max: num('max'), step: num('step') };
      this.current = api.snap(num('value'), this.range);
      if (!this.getAttribute('label')) throw new TypeError('scrub-number: `label` names the number for screen readers');
      this.setAttribute('role', 'spinbutton');
      this.setAttribute('tabindex', '0');
      this.setAttribute('aria-label', this.getAttribute('label'));
      this.setAttribute('aria-valuemin', this.range.min);
      this.setAttribute('aria-valuemax', this.range.max);
      this.setAttribute('aria-keyshortcuts', 'Enter');
      this.title = 'Drag (Shift coarse, Alt fine, Escape cancels), use arrow keys, or press Enter to type';
      // the widest value reserves the room, so the sentence does not reflow while scrubbing
      this.style.minWidth = `${Math.max(this.#text(this.range.min).length, this.#text(this.range.max).length)}ch`;
      this.#paint();
      // a script in <head> runs this before the authored text is parsed, which then lands after ours
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => this.#paint(), { once: true });
      this.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') { e.preventDefault(); return this.#type(); }
        if (e.key === 'Escape' && this.cancelDrag) { e.preventDefault(); e.stopPropagation(); return this.cancelDrag(); }
        if (e.altKey || e.ctrlKey || e.metaKey) return; // browser and OS shortcuts
        if (e.key === 'Backspace') { e.preventDefault(); return this.#commit(api.snap(num('value'), this.range)); }
        const to = api.key(this.current, e.key, this.range);
        if (to === null) return;
        e.preventDefault();
        this.#commit(to);
      });
      this.addEventListener('dblclick', () => this.#type());
      this.addEventListener('pointerdown', (e) => {
        if (e.button !== 0) return;
        e.preventDefault(); // no text selection while dragging
        this.focus();
        this.setPointerCapture(e.pointerId);
        const start = this.current, id = e.pointerId;
        const px = parseFloat(getComputedStyle(this).getPropertyValue('--scrub-number-px-per-step')) || api.PX_PER_STEP;
        // measured from where the modifiers last changed, so pressing one mid-drag does not jump
        let from = { x: e.clientX, value: start }, keys = { shiftKey: e.shiftKey, altKey: e.altKey }, last_x = e.clientX;
        const move = (ev) => {
          if (ev.shiftKey !== keys.shiftKey || ev.altKey !== keys.altKey) {
            from = { x: last_x, value: this.current };
            keys = { shiftKey: ev.shiftKey, altKey: ev.altKey };
          }
          last_x = ev.clientX;
          this.#commit(api.drag(from.value, ev.clientX - from.x, px, this.range, keys));
        };
        const stop = () => {
          this.cancelDrag = null;
          this.removeEventListener('pointermove', move);
          for (const t of ['pointerup', 'pointercancel']) this.removeEventListener(t, stop);
        };
        this.cancelDrag = () => { stop(); this.releasePointerCapture(id); this.#commit(start); };
        this.addEventListener('pointermove', move);
        this.addEventListener('pointerup', stop);
        this.addEventListener('pointercancel', stop);
      });
    }
    get value() { return this.current; }
    set value(x) { this.current = api.snap(Number(x), this.range); this.#paint(); }

    #text(x) { return api.text(x, { ...this.range, prefix: this.getAttribute('prefix') ?? '', unit: this.getAttribute('unit') ?? '' }); }
    #paint() {
      this.textContent = this.#text(this.current);
      this.setAttribute('aria-valuenow', this.current);
      this.setAttribute('aria-valuetext', this.textContent);
    }
    #commit(to) {
      if (to === this.current) return;
      this.current = to;
      this.#paint();
      this.dispatchEvent(new Event('input', { bubbles: true }));
    }
    #type() {
      const input = document.createElement('input');
      input.type = 'text';
      input.inputMode = 'decimal';
      input.className = 'scrub-number__input';
      input.value = this.current;
      input.size = Math.max(4, String(this.range.max).length + 1);
      input.setAttribute('aria-label', `${this.getAttribute('label')}, ${this.range.min} to ${this.range.max}`);
      this.hidden = true;
      this.after(input);
      input.focus();
      input.select();
      let done = false;
      const close = (save, refocus) => {
        if (done) return;
        const raw = input.value.trim();
        // commas only as thousands separators: "2,5" is not 25
        const typed = Number(/^-?\d{1,3}(,\d{3})+(\.\d*)?$/.test(raw) ? raw.replace(/,/g, '') : raw);
        const ok = raw !== '' && Number.isFinite(typed);
        // Enter on something that is not a number stays in the box and says so
        if (save && !ok && refocus) return input.setAttribute('aria-invalid', 'true');
        done = true;
        input.remove();
        this.hidden = false;
        if (refocus) this.focus();
        if (save && ok) this.#commit(api.snap(typed, this.range));
      };
      input.addEventListener('input', (e) => { e.stopPropagation(); input.removeAttribute('aria-invalid'); });
      input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(e.key === 'Enter', true); }
      });
      input.addEventListener('blur', () => close(true, false));
    }
  });
})(globalThis);
