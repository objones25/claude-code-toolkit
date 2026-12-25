/* <split-flap cols="24" label="Deploys"> : a departure board. el.value = ['row', 'row'] or 'row\nrow'.
   Needs ../../assets/instrument.js and split-flap.css. */
(function () {
  const WHEEL = ' ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.:-/+#';
  const FONT_MIN_PX = 8.5;
  const STEPS_MAX = 7; // flips per change; a full wheel is too slow to read
  const el = (cls, parent) => { const n = document.createElement('span'); n.className = cls; parent.append(n); return n; };

  // words packed into lines of at most `cols`; continuation lines are indented to mark the same entry
  function wrap(row, cols) {
    if (row.length <= cols) return [row];
    const lines = [''];
    for (let word of row.trim().split(/\s+/)) {
      const line = lines[lines.length - 1];
      if (line.trim() && line.length + 1 + word.length <= cols) { lines[lines.length - 1] = `${line} ${word}`; continue; }
      if (!line.trim() && line.length + word.length <= cols) { lines[lines.length - 1] = line + word; continue; }
      while (word) {
        const indent = cols > 4 ? '  ' : '';
        if (lines[lines.length - 1].trim()) lines.push(indent);
        const at = lines.length - 1, room = cols - lines[at].length;
        lines[at] += word.slice(0, room);
        word = word.slice(room);
      }
    }
    return lines;
  }

  class SplitFlap extends HTMLElement {
    static observedAttributes = ['value'];
    connectedCallback() {
      if (this.board) return;
      const initial = this.getAttribute('value') ?? this.textContent.trim();
      this.textContent = '';
      this.classList.add('split-flap');
      this.setAttribute('role', 'group');
      this.setAttribute('aria-label', this.getAttribute('label') || 'Status board');
      this.board = el('split-flap__board', this);
      this.board.setAttribute('aria-hidden', 'true');
      this.text = el('split-flap__text', this); // the real, readable rows
      this.twin = instrument.twin(this, 3000);
      this.rows = [];
      this.cells = [];
      this.seen = true;
      this.observer = new IntersectionObserver(([e]) => { this.seen = e.isIntersecting; });
      this.observer.observe(this);
      instrument.upgrade(this, 'value');
      if (!this.rows.length) this.value = initial.split('|');
      this.resizer = new ResizeObserver(() => { const { cols, px } = this.fit(this.full); if (cols !== this.cols || px !== this.px) this.paint(true); });
      this.resizer.observe(this.parentElement);
    }
    disconnectedCallback() { clearInterval(this.timer); this.timer = 0; this.observer?.disconnect(); this.resizer?.disconnect(); }
    attributeChangedCallback(_, __, v) { if (this.board) this.value = v.split('|'); }
    get value() { return [...this.rows]; }
    set value(next) {
      const rows = (Array.isArray(next) ? next : String(next).split('\n')).map(String);
      const changed = rows.filter((r, i) => r !== this.rows[i]);
      const first = !this.rows.length;
      this.rows = rows;
      this.full = Number(this.getAttribute('cols')) || Math.max(1, ...rows.map((r) => r.length));
      this.text.textContent = '';
      rows.forEach((r) => { el('', this.text).textContent = r + '. '; });
      if (!first && changed.length) this.twin.say(changed.join('. '));
      this.paint(first);
    }
    // shrink the tiles to the parent's width first; below a readable size, wrap instead
    fit(full) {
      const css = getComputedStyle(this), num = (p) => parseFloat(css[p]) || 0;
      const room = (this.parentElement?.clientWidth || 0) - num('paddingLeft') - num('paddingRight') - num('borderLeftWidth') - num('borderRightWidth');
      const before = this.board.style.fontSize;
      this.board.style.fontSize = '';
      const size = parseFloat(getComputedStyle(this.board).fontSize);
      this.board.style.fontSize = before;
      if (!(room > 0)) return { cols: full, px: '' };
      const exact = ((room + 2) / full - 2) / 1.05; // a cell is 1.05em wide with a 2px gap
      if (exact >= size) return { cols: full, px: '' };
      const small = Math.max(FONT_MIN_PX, Math.floor(exact * 10) / 10);
      return { cols: Math.min(full, Math.max(6, Math.floor((room + 2) / (small * 1.05 + 2)))), px: `${small}px` };
    }
    paint(jump) {
      const { cols, px } = this.fit(this.full);
      this.px = px;
      this.board.style.fontSize = px;
      const lines = this.rows.flatMap((r) => wrap(r, cols));
      this.style.setProperty('--split-flap-cols', cols);
      this.build(lines.length, cols);
      const instant = jump || instrument.still(this) || !this.seen;
      this.cells.forEach((cell, i) => {
        const want = (lines[Math.floor(i / cols)][i % cols] || ' ').toUpperCase();
        if (instant) { cell.queue = []; this.show(cell, want); return; }
        const from = WHEEL.indexOf(cell.char), to = WHEEL.indexOf(want);
        cell.queue = [];
        if (cell.char === want) return;
        if (to < 0) { cell.queue = [want]; return; } // not on the wheel: one flip
        const gap = (to - Math.max(from, 0) + WHEEL.length) % WHEEL.length || WHEEL.length;
        for (let k = Math.min(gap, STEPS_MAX) - 1; k >= 0; k--) cell.queue.push(WHEEL[(to - k + WHEEL.length) % WHEEL.length]);
      });
      if (!instant && !this.timer) this.timer = setInterval(() => this.tick(), this.flip_ms());
    }
    flip_ms() { return parseFloat(getComputedStyle(this).getPropertyValue('--split-flap-speed')) || 90; }
    build(n_rows, cols) {
      if (this.cells.length === n_rows * cols && this.cols === cols) return;
      this.cols = cols;
      this.board.textContent = '';
      this.cells = Array.from({ length: n_rows * cols }, () => {
        const root = el('split-flap__cell', this.board);
        const parts = ['top', 'bottom', 'top split-flap__flap', 'bottom split-flap__flap'].map((p) => el(`split-flap__half split-flap__${p}`, root));
        parts.forEach((p) => { p.dataset.qaClip = ''; }); // each half shows half a glyph
        return { root, parts: parts.map((p) => el('split-flap__glyph', p)).map((g) => { g.textContent = ' '; return g; }), flaps: parts.slice(2), char: ' ', queue: [] };
      });
    }
    show(cell, char) { cell.char = char; cell.parts.forEach((p) => { p.textContent = char; }); }
    tick() {
      const ms = this.flip_ms(), easing = getComputedStyle(this).getPropertyValue('--ease-in-out').trim() || 'ease-in';
      let busy = false;
      for (const cell of this.cells) {
        const next = cell.queue.shift();
        if (next === undefined) continue;
        busy = true;
        const [top, bottom, flapTop, flapBottom] = cell.parts;
        const old = cell.char;
        cell.char = next;
        top.textContent = flapBottom.textContent = next;
        bottom.textContent = flapTop.textContent = old;
        const [a, b] = cell.flaps;
        a.animate([{ transform: 'rotateX(0deg)', visibility: 'visible' }, { transform: 'rotateX(-90deg)', visibility: 'visible' }], { duration: ms / 2, easing });
        const fall = b.animate([{ transform: 'rotateX(90deg)', visibility: 'visible' }, { transform: 'rotateX(0deg)', visibility: 'visible' }], { duration: ms / 2, delay: ms / 2, easing });
        fall.onfinish = () => { bottom.textContent = next; };
      }
      if (!busy) { clearInterval(this.timer); this.timer = 0; }
    }
  }
  customElements.define('split-flap', SplitFlap);
})();
