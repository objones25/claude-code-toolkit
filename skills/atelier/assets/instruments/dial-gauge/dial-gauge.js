/* <dial-gauge min="0" max="100" value="62" unit="°C" label="Incubator" zones="0:good:ok,39:warn:warm,42:bad:over">
   Each zone is from:tone:word, ascending. el.value = 40.2 swings a damped needle.
   Needs ../../assets/instrument.js and dial-gauge.css. */
(function () {
  const SVG = 'http://www.w3.org/2000/svg';
  const SWEEP_DEG = 240, R = 78;
  const node = (tag, attrs, parent) => {
    const n = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    parent.append(n);
    return n;
  };
  const point = (deg, r) => [100 + r * Math.sin(deg * Math.PI / 180), 100 - r * Math.cos(deg * Math.PI / 180)];
  const arc = (a, b, r) => `M${point(a, r)} A${r} ${r} 0 ${b - a > 180 ? 1 : 0} 1 ${point(b, r)}`;

  class DialGauge extends HTMLElement {
    static observedAttributes = ['value', 'min', 'max', 'zones'];
    connectedCallback() {
      if (this.svg) return;
      this.classList.add('dial-gauge');
      this.setAttribute('role', 'meter');
      this.svg = node('svg', { viewBox: '0 0 200 200', 'aria-hidden': 'true' }, this);
      this.readout = this.appendChild(document.createElement('span'));
      this.readout.className = 'dial-gauge__readout';
      this.twin = instrument.twin(this, 5000);
      this.angle = -SWEEP_DEG / 2; // the needle starts resting on the low stop
      this.speed = 0;
      this.scale();
      instrument.upgrade(this, 'value');
      if (this.current === undefined) this.value = this.getAttribute('value') ?? this.min;
      else this.paint();
    }
    disconnectedCallback() { cancelAnimationFrame(this.frame); this.frame = 0; }
    attributeChangedCallback(name, _, v) {
      if (!this.svg) return;
      if (name === 'value') this.value = v;
      else { this.scale(); this.paint(); }
    }
    get value() { return this.current; }
    set value(v) {
      const next = Number(v);
      if (!Number.isFinite(next)) throw new RangeError(`dial-gauge: value ${v} is not a number`);
      this.current = next;
      if (this.svg) this.paint();
    }
    scale() {
      this.min = Number(this.getAttribute('min') ?? 0);
      this.max = Number(this.getAttribute('max') ?? 100);
      if (!(this.max > this.min)) throw new RangeError('dial-gauge: max must exceed min');
      this.zones = (this.getAttribute('zones') || '').split(',').filter(Boolean).map((z) => {
        const [from, tone, word = tone] = z.split(':');
        if (!['good', 'warn', 'bad'].includes(tone) || !Number.isFinite(Number(from))) throw new RangeError(`dial-gauge: bad zone "${z}"`);
        return { from: Number(from), tone, word };
      });
      this.svg.textContent = '';
      node('circle', { cx: 100, cy: 100, r: 89, class: 'dial-gauge__face' }, this.svg);
      this.zones.forEach((z, i) => node('path', { d: arc(this.deg(z.from), this.deg(this.zones[i + 1]?.from ?? this.max), R), class: `dial-gauge__zone dial-gauge__zone--${z.tone}` }, this.svg));
      this.needle = node('g', { class: 'dial-gauge__needle' }, this.svg);
      node('path', { d: 'M98.2 100 L99.6 28 L100.4 28 L101.8 100 L103 118 L97 118 Z' }, this.needle);
      for (let i = 0; i <= 50; i++) {
        const deg = -SWEEP_DEG / 2 + SWEEP_DEG * i / 50, major = i % 10 === 0;
        const [x1, y1] = point(deg, major ? 68 : 71), [x2, y2] = point(deg, 74);
        node('line', { x1, y1, x2, y2, class: major ? 'dial-gauge__tick dial-gauge__tick--major' : 'dial-gauge__tick' }, this.svg);
        if (!major) continue;
        const [x, y] = point(deg, 56);
        node('text', { x, y: y + 3, class: 'dial-gauge__number' }, this.svg).textContent = +(this.min + (this.max - this.min) * i / 50).toFixed(2);
      }
      node('text', { x: 100, y: 138, class: 'dial-gauge__unit' }, this.svg).textContent = this.getAttribute('unit') || '';
      node('circle', { cx: 100, cy: 100, r: 7, class: 'dial-gauge__hub' }, this.svg);
      node('path', { d: 'M22 82 A80 80 0 0 1 132 26 A108 108 0 0 0 22 82 Z', class: 'dial-gauge__glass' }, this.svg);
      this.turn();
    }
    deg(value) { return -SWEEP_DEG / 2 + SWEEP_DEG * Math.min(1, Math.max(0, (value - this.min) / (this.max - this.min))); }
    paint() {
      const zone = this.zones.filter((z) => this.current >= z.from).pop();
      const unit = this.getAttribute('unit') || '', label = this.getAttribute('label') || 'Gauge';
      const over = this.current > this.max ? 'off scale high' : this.current < this.min ? 'off scale low' : '';
      const words = [zone?.word, over].filter(Boolean).join(', ');
      const spoken = `${this.current} ${unit}${words ? `, ${words}` : ''}`;
      this.readout.textContent = '';
      for (const [cls, text] of [['label', label], ['value', `${this.current} ${unit}`], ['state', words]]) {
        const s = this.readout.appendChild(document.createElement('span'));
        s.className = `dial-gauge__${cls}`;
        s.textContent = text;
      }
      this.dataset.tone = over ? 'bad' : zone?.tone || '';
      Object.entries({ 'aria-label': label, 'aria-valuemin': this.min, 'aria-valuemax': this.max, 'aria-valuenow': this.current, 'aria-valuetext': spoken })
        .forEach(([k, v]) => this.setAttribute(k, v));
      // only a change of zone is news; the value stays readable on the meter
      if (this.words !== undefined && words !== this.words) this.twin.say(`${label}: ${spoken}`);
      this.words = words;
      this.swing();
    }
    swing() {
      if (instrument.still(this)) { this.angle = this.deg(this.current); this.speed = 0; this.turn(); return; }
      if (this.frame) return;
      let last = performance.now();
      const step = (now) => {
        const dt = Math.min(0.032, Math.max(0, (now - last) / 1000)); // cap: a hidden tab must not fling the needle
        last = now;
        const target = this.deg(this.current), stop = SWEEP_DEG / 2 + 4;
        this.speed += (110 * (target - this.angle) - 11 * this.speed) * dt;
        this.angle += this.speed * dt;
        if (Math.abs(this.angle) > stop) { this.angle = Math.sign(this.angle) * stop; this.speed *= -0.35; } // the stop pin
        const settled = Math.abs(target - this.angle) < 0.05 && Math.abs(this.speed) < 0.5;
        if (settled) this.angle = target;
        this.turn();
        this.frame = settled ? 0 : requestAnimationFrame(step);
      };
      this.frame = requestAnimationFrame(step);
    }
    turn() {
      const shown = instrument.stepped(this) ? Math.round(this.angle / 3) * 3 : this.angle;
      this.needle?.setAttribute('transform', `rotate(${shown} 100 100)`);
    }
  }
  customElements.define('dial-gauge', DialGauge);
})();
