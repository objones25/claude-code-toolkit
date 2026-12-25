/* <range-filter label="Response time" unit="ms" noun="requests" min="0" max="1200" step="10" bins="24">
     el.data = [numbers]; el.value = [from, to]; el.count -> rows kept, both ends included.
     Fires input while a thumb moves and change when it lands, detail { from, to, count }.
   min and max default to the data's own limits, step to 1. rangeFilter.* are the pure parts. */
(function (g) {
  const places = (x) => (String(x).split('.')[1] || '').length;
  function snap(v, { min, max, step }) {
    if (v >= max) return max;
    if (v <= min) return min;
    const on = Number((min + Math.round((v - min) / step) * step).toFixed(Math.max(places(step), places(min))));
    return Math.abs(max - v) < Math.abs(on - v) ? max : Math.min(on, max);
  }
  function key(value, thumb, name, r) {
    const page = Math.max(1, Math.round((r.max - r.min) / 10 / r.step)) * r.step;
    const by = { ArrowRight: r.step, ArrowUp: r.step, ArrowLeft: -r.step, ArrowDown: -r.step, PageUp: page, PageDown: -page }[name];
    const to = by !== undefined ? snap(value[thumb] + by, r) : name === 'Home' ? r.min : name === 'End' ? r.max : null;
    return to === null ? null : place(value, thumb, to);
  }
  // thumbs may meet, never cross
  const place = ([lo, hi], thumb, v) => (thumb === 0 ? [Math.min(v, hi), hi] : [lo, Math.max(v, lo)]);
  function bins(values, min, max, n) {
    const width = (max - min) / n;
    const out = Array.from({ length: n }, (_, i) => ({ from: min + i * width, to: i === n - 1 ? max : min + (i + 1) * width, count: 0 }));
    for (const v of values) out[Math.max(0, Math.min(n - 1, Math.floor((v - min) / width)))].count += 1;
    return out;
  }
  // shortcut: a linear pass per move, fine to about 100,000 rows; binary search the sorted data beyond that
  const count = (values, lo, hi) => values.reduce((n, v) => n + (v >= lo && v <= hi), 0);
  g.rangeFilter = { snap, key, bins, count };
  if (!g.customElements) return;

  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const number = new Intl.NumberFormat('en-US', { maximumFractionDigits: 4 });

  customElements.define('range-filter', class extends HTMLElement {
    connectedCallback() {
      if (this.thumbs) return;
      const label = this.getAttribute('label');
      if (!label) throw new TypeError('range-filter: `label` names the filter');
      this.values = [];
      this.setAttribute('role', 'group');
      this.setAttribute('aria-label', label);

      const head = el('div', 'range-filter__head');
      this.countText = el('span', 'range-filter__count');
      head.append(el('span', 'range-filter__label', label), this.countText);
      const plot = el('div', 'range-filter__plot');
      plot.setAttribute('aria-hidden', 'true');
      // two copies of the bars: hatched underneath for what is filtered out, solid on top clipped to the range
      this.layers = [el('div', 'range-filter__bars range-filter__bars--out'), el('div', 'range-filter__bars range-filter__bars--in')];
      plot.append(...this.layers);
      this.track = el('div', 'range-filter__track');
      // a thumb at either end hangs half its width over the track, into the margin kept for it
      this.track.dataset.qaOverflow = '';
      this.thumbs = [0, 1].map((i) => {
        const thumb = el('span', 'range-filter__thumb');
        thumb.setAttribute('role', 'slider');
        thumb.tabIndex = 0;
        thumb.setAttribute('aria-label', `${label}, ${i ? 'highest' : 'lowest'}`);
        return thumb;
      });
      this.track.append(el('span', 'range-filter__fill'), ...this.thumbs);
      const ends = el('div', 'range-filter__ends');
      this.ends = [el('span'), el('span', 'range-filter__readout'), el('span')];
      ends.append(this.ends[0], this.ends[1], this.ends[2]);
      this.table = el('table', 'range-filter__sr');
      this.status = el('p', 'range-filter__sr');
      this.status.setAttribute('role', 'status');
      this.replaceChildren(head, plot, this.track, ends, this.table, this.status);

      this.track.addEventListener('keydown', (e) => {
        const thumb = this.thumbs.indexOf(e.target);
        if (thumb < 0 || !this.range) return;
        const next = key(this.picked, thumb, e.key, this.range);
        if (!next) return;
        e.preventDefault();
        if (this.#move(next)) this.#land();
      });
      this.track.addEventListener('pointerdown', (e) => this.#drag(e));
      if (this.pending) this.data = this.pending;
      // set before the element was defined, these sit on the instance and hide the accessors
      for (const name of ['data', 'value']) if (Object.hasOwn(this, name)) { const v = this[name]; delete this[name]; this[name] = v; }
    }
    set data(values) {
      if (!this.thumbs) { this.pending = values; return; }
      if (!values.every(Number.isFinite)) throw new TypeError('range-filter: every value must be a finite number');
      const attr = (name, fallback) => (this.hasAttribute(name) ? Number(this.getAttribute(name)) : fallback);
      const step = attr('step', 1);
      // limits from the data, on the step grid without float dust (35 * 0.01 is not 0.35)
      const tidy = (x) => Number(x.toFixed(places(step)));
      // dust in the data itself can leave a tidied limit just inside it: then go one step further
      const under = (v) => { const at = tidy(Math.floor(v / step) * step); return at > v ? tidy(at - step) : at; };
      const over = (v) => { const at = tidy(Math.ceil(v / step) * step); return at < v ? tidy(at + step) : at; };
      let min = attr('min', values.length ? under(values.reduce((a, b) => Math.min(a, b))) : 0);
      let max = attr('max', values.length ? over(values.reduce((a, b) => Math.max(a, b))) : step);
      // one distinct value, or none, still needs a range one step wide
      if (max <= min && !this.hasAttribute('max')) max = tidy(min + step);
      else if (max <= min && !this.hasAttribute('min')) min = tidy(max - step);
      const n = attr('bins', 24);
      if (![min, max, step].every(Number.isFinite) || !(max > min) || !(step > 0) || !Number.isInteger(n) || n < 1 || n > 200) throw new RangeError(`range-filter: bad range min=${min} max=${max} step=${step} bins=${n}`);
      const out = values.find((v) => v < min || v > max);
      if (out !== undefined) throw new RangeError(`range-filter: ${out} is outside ${min} to ${max}`);
      const was = this.range, full = !was || (this.picked[0] === was.min && this.picked[1] === was.max);
      this.range = { min, max, step };
      this.values = [...values];
      this.picked = full ? [min, max] : this.picked.map((v) => snap(v, this.range));
      this.#draw(bins(values, min, max, n));
      this.#paint();
    }
    get data() { return [...this.values]; }
    get value() { return [...this.picked]; }
    set value([lo, hi]) {
      if (!this.range) throw new Error('range-filter: set data before value');
      if (!(lo <= hi)) throw new RangeError(`range-filter: from ${lo} is above to ${hi}`);
      this.picked = [snap(lo, this.range), snap(hi, this.range)];
      this.#paint();
    }
    get count() { return count(this.values, ...this.picked); }

    #format(v) { const unit = this.getAttribute('unit'); return unit ? `${number.format(v)}${unit === '%' ? '' : ' '}${unit}` : number.format(v); }
    #draw(all) {
      const tallest = Math.max(1, ...all.map((b) => b.count));
      for (const layer of this.layers) {
        layer.replaceChildren(...all.map((b) => {
          const bar = el('span', 'range-filter__bar');
          bar.style.height = `${(b.count / tallest) * 100}%`;
          if (!b.count) bar.dataset.empty = '';
          return bar;
        }));
      }
      const row = (cells, tag) => { const tr = el('tr'); tr.append(...cells.map((c) => el(tag, '', c))); return tr; };
      const caption = el('caption', '', `${this.getAttribute('label')} by range`);
      const head = el('thead'), body = el('tbody');
      head.append(row(['From', 'To', this.getAttribute('noun') || 'rows'], 'th'));
      body.append(...all.map((b) => row([this.#format(b.from), this.#format(b.to), number.format(b.count)], 'td')));
      this.table.replaceChildren(caption, head, body);
      this.ends[0].textContent = this.#format(this.range.min);
      this.ends[2].textContent = this.#format(this.range.max);
    }
    #paint() {
      const { min, max } = this.range, [lo, hi] = this.picked;
      this.style.setProperty('--_lo', `${((lo - min) / (max - min)) * 100}%`);
      this.style.setProperty('--_hi', `${((hi - min) / (max - min)) * 100}%`);
      this.thumbs.forEach((thumb, i) => {
        thumb.setAttribute('aria-valuemin', i ? lo : min);
        thumb.setAttribute('aria-valuemax', i ? max : hi);
        thumb.setAttribute('aria-valuenow', this.picked[i]);
        thumb.setAttribute('aria-valuetext', this.#format(this.picked[i]));
      });
      this.countText.textContent = `${number.format(this.count)} of ${number.format(this.values.length)} ${this.getAttribute('noun') || 'rows'}`;
      this.ends[1].textContent = `${this.#format(lo)} to ${this.#format(hi)}`;
    }
    #detail() { return { from: this.picked[0], to: this.picked[1], count: this.count }; }
    #move(next) {
      if (next[0] === this.picked[0] && next[1] === this.picked[1]) return false;
      this.picked = next;
      this.#paint();
      this.dispatchEvent(new CustomEvent('input', { bubbles: true, detail: this.#detail() }));
      return true;
    }
    #land() {
      this.status.textContent = `${this.ends[1].textContent}: ${this.countText.textContent}`;
      this.dispatchEvent(new CustomEvent('change', { bubbles: true, detail: this.#detail() }));
    }
    #drag(e) {
      if (e.button !== 0 || !this.range) return;
      e.preventDefault();
      const { min, max } = this.range;
      const at = (ev) => { const b = this.track.getBoundingClientRect(); return snap(min + ((ev.clientX - b.left) / b.width) * (max - min), this.range); };
      const v = at(e), [lo, hi] = this.picked;
      const on = this.thumbs.indexOf(e.target);
      // the pressed thumb, else the nearer one; where they sit on each other, the side pressed decides
      let thumb = Math.abs(v - lo) < Math.abs(v - hi) ? 0 : Math.abs(v - hi) < Math.abs(v - lo) ? 1 : v < lo ? 0 : 1;
      if (on >= 0 && lo !== hi) thumb = on;
      this.thumbs[thumb].focus();
      this.track.setPointerCapture(e.pointerId);
      let moved = on < 0 && this.#move(place(this.picked, thumb, v));
      const move = (ev) => { moved = this.#move(place(this.picked, thumb, at(ev))) || moved; };
      const stop = () => {
        for (const t of ['pointerup', 'pointercancel']) this.track.removeEventListener(t, stop);
        this.track.removeEventListener('pointermove', move);
        if (moved) this.#land();
      };
      this.track.addEventListener('pointermove', move);
      this.track.addEventListener('pointerup', stop);
      this.track.addEventListener('pointercancel', stop);
    }
  });
})(globalThis);
