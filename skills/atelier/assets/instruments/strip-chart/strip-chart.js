/* <strip-chart label="Fridge 2" unit="°C" min="0" max="10" seconds="60">. el.push(4.2) records, el.mark('door open') annotates.
   Needs ../../assets/instrument.js and strip-chart.css. */
(function () {
  const SAMPLES_MAX = 3000, MARKS_MAX = 40;
  const add = (tag, cls, parent) => { const n = document.createElement(tag); n.className = cls; parent.append(n); return n; };

  class StripChart extends HTMLElement {
    connectedCallback() {
      if (!this.canvas) {
        this.classList.add('strip-chart');
        const head = add('div', 'strip-chart__head', this);
        add('span', 'strip-chart__label', head).textContent = this.getAttribute('label') || 'Signal';
        this.latest = add('output', 'strip-chart__value', head);
        this.latest.setAttribute('aria-live', 'off'); // the rate-limited twin speaks instead
        this.latest.textContent = 'no signal';
        const button = add('button', 'strip-chart__pause', head);
        button.type = 'button';
        button.textContent = 'Pause paper';
        button.setAttribute('aria-pressed', 'false');
        button.setAttribute('aria-label', `Pause paper, ${this.getAttribute('label') || 'Signal'}`);
        button.onclick = () => {
          this.held = this.held === null ? performance.now() : null;
          button.setAttribute('aria-pressed', String(this.held !== null));
          if (this.held === null) this.show();
          this.run();
          this.draw();
        };
        this.canvas = add('canvas', 'strip-chart__paper', this);
        this.canvas.setAttribute('aria-hidden', 'true');
        this.details = add('details', 'strip-chart__data', this);
        add('summary', '', this.details).textContent = `Readings, ${this.getAttribute('label') || 'Signal'}`;
        this.table = add('div', '', this.details);
        this.details.ontoggle = () => this.tabulate();
        this.twin = instrument.twin(this, 10000);
        this.samples = [];
        this.marks = [];
        this.held = null;
      }
      this.visible = true;
      this.observer = new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; this.run(); });
      this.observer.observe(this);
      this.resizer = new ResizeObserver(() => this.draw());
      this.resizer.observe(this.canvas);
      this.onVisibility = () => this.run();
      document.addEventListener('visibilitychange', this.onVisibility);
      this.offTheme = window.atelier?.onTheme(() => { this.run(); this.draw(); });
      this.run();
    }
    disconnectedCallback() {
      this.stop();
      this.observer.disconnect();
      this.resizer.disconnect();
      document.removeEventListener('visibilitychange', this.onVisibility);
      this.offTheme?.();
    }
    span_ms() { return (Number(this.getAttribute('seconds')) || 60) * 1000; }
    push(value, at_ms = performance.now()) {
      if (!Number.isFinite(value)) throw new RangeError(`strip-chart: ${value} is not a number`);
      this.samples.push([at_ms, value]);
      if (this.samples.length > SAMPLES_MAX) this.samples.shift();
      if (this.held !== null) return; // still recording, but the reading stays put
      this.show();
    }
    show() {
      const last = this.samples[this.samples.length - 1];
      if (!last) return;
      const text = `${+last[1].toFixed(2)} ${this.getAttribute('unit') || ''}`;
      if (text !== this.latest.textContent) {
        this.latest.textContent = text;
        this.twin.say(`${this.getAttribute('label') || 'Signal'} ${text}`);
      }
      if (this.details.open && performance.now() - (this.tabled_ms || 0) > 1000) this.tabulate();
    }
    // the visible window in twelve slices, oldest first, with the marks that fall in each
    tabulate() {
      if (!this.details.open) return;
      const now = this.tabled_ms = this.held ?? performance.now(), slice = this.span_ms() / 12;
      const table = document.createElement('table');
      const row = (cells, tag = 'td') => { const tr = add('tr', '', table); cells.forEach((c) => { add(tag, '', tr).textContent = c; }); };
      row(['Seconds ago', 'Low', 'High', 'Marks'], 'th');
      for (let i = 11; i >= 0; i--) {
        const from = now - (i + 1) * slice, to = now - i * slice;
        const inside = ([t]) => t > from && t <= to;
        const values = this.samples.filter(inside).map((s) => s[1]);
        const marks = this.marks.filter(inside).map((m) => m[1]).join(', ');
        if (!values.length && !marks) continue;
        const range = values.length ? [Math.min(...values), Math.max(...values)].map((v) => +v.toFixed(2)) : ['', ''];
        row([`${Math.round((i + 1) * slice / 1000)} to ${Math.round(i * slice / 1000)}`, ...range, marks]);
      }
      this.table.replaceChildren(table);
    }
    mark(text, at_ms = performance.now()) {
      this.marks.push([at_ms, String(text)]);
      if (this.marks.length > MARKS_MAX) this.marks.shift();
      if (this.held !== null) return;
      this.twin.say(`Marked: ${text}`);
    }
    stop() { cancelAnimationFrame(this.frame); clearInterval(this.timer); this.frame = this.timer = 0; }
    run() {
      this.stop();
      if (!this.visible || document.hidden || this.held !== null) return;
      if (instrument.still(this)) { this.draw(); this.timer = setInterval(() => this.draw(), 1000); return; }
      const loop = () => { this.draw(); this.frame = requestAnimationFrame(loop); };
      this.frame = requestAnimationFrame(loop);
    }
    draw() {
      const c = this.canvas, w = c.clientWidth, h = c.clientHeight, dpr = Math.min(devicePixelRatio || 1, 2);
      if (!w || !h) return;
      if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
      const g = c.getContext('2d'), css = getComputedStyle(this), token = (n) => css.getPropertyValue(n).trim();
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, w, h);
      let now = this.held ?? performance.now();
      if (instrument.stepped(this)) now = Math.floor(now / 250) * 250; // the paper ticks forward
      const span = this.span_ms(), margin = 18, nib = w - 14;
      const min = Number(this.getAttribute('min') ?? 0), max = Number(this.getAttribute('max') ?? 100);
      const x = (t) => nib - (now - t) / span * nib;
      const y = (v) => margin + (1 - Math.min(1, Math.max(0, (v - min) / (max - min)))) * (h - margin * 2);
      const line = (x1, y1, x2, y2) => { g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke(); };
      g.font = `11px ${token('--font-mono')}`;
      // printed grid travels with the paper
      g.lineWidth = 1;
      g.strokeStyle = token('--ink-3');
      const step = span / 12;
      for (let t = Math.ceil((now - span) / step) * step; t <= now; t += step) {
        g.globalAlpha = Math.round(t / step) % 4 ? 0.12 : 0.28;
        line(x(t), margin, x(t), h - margin);
      }
      for (let i = 0; i <= 8; i++) { g.globalAlpha = i % 2 ? 0.12 : 0.28; line(0, y(min + (max - min) * i / 8), w, y(min + (max - min) * i / 8)); }
      g.globalAlpha = 1;
      // sprocket holes
      g.fillStyle = token('--bg');
      for (let t = Math.ceil((now - span) / step) * step; t <= now + step; t += step) {
        for (const cy of [margin / 2 - 1, h - margin / 2 + 1]) { g.beginPath(); g.arc(x(t), cy, 3, 0, 7); g.fill(); g.stroke(); }
      }
      g.fillStyle = token('--ink-3');
      g.textAlign = 'left';
      for (const v of [max, (min + max) / 2, min]) g.fillText(+v.toFixed(2), 4, y(v) - 3);
      g.strokeStyle = g.fillStyle = token('--ink-2');
      g.setLineDash([3, 3]);
      for (const [t, text] of this.marks) {
        if (t < now - span || t > now) continue;
        line(x(t), margin, x(t), h - margin);
        const tw = g.measureText(text).width;
        g.fillText(text, Math.max(30, Math.min(x(t) + 4, nib - tw)), margin + 11);
      }
      g.setLineDash([]);
      const seen = this.samples.filter(([t]) => t <= now);
      if (!seen.length) return;
      g.strokeStyle = g.fillStyle = token('--strip-chart-ink') || token('--accent');
      g.lineWidth = 1.8;
      g.lineJoin = 'round';
      g.beginPath();
      seen.forEach(([t, v], i) => (i ? g.lineTo(x(t), y(v)) : g.moveTo(x(t), y(v))));
      const last = y(seen[seen.length - 1][1]);
      g.lineTo(nib, last);
      g.stroke();
      // pen arm and nib
      g.beginPath(); g.moveTo(nib, last); g.lineTo(w, last - 5); g.lineTo(w, last + 5); g.fill();
    }
  }
  customElements.define('strip-chart', StripChart);
})();
