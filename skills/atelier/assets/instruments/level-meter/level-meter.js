/* <level-meter label="Studio A" channels="L,R" min="-60" max="0" warn="-18" bad="-6" unit="dB">
   el.value = [-20, -23] (or one number). Bars jump up fast, fall slowly, and hold their peak.
   Needs ../../assets/instrument.js and level-meter.css. */
(function () {
  const add = (tag, cls, parent) => { const n = document.createElement(tag); n.className = cls; parent.append(n); return n; };

  // one channel over dt_s: fast attack, slow release, a peak that holds and then drops
  function ballistics(ch, target, dt_s, now_ms, range) {
    const tau_s = target > ch.level ? 0.02 : 0.3;
    let level = target + (ch.level - target) * Math.exp(-dt_s / tau_s);
    if (Math.abs(level - target) < range / 500) level = target;
    let { peak, held_ms } = ch;
    if (target >= peak) { peak = target; held_ms = now_ms; } // the true peak, even if the bar never got there
    else if (now_ms - held_ms > 1500) peak = Math.max(level, peak - range / 3 * dt_s);
    return { level, peak, held_ms };
  }

  class LevelMeter extends HTMLElement {
    static ballistics = ballistics;
    connectedCallback() {
      if (this.channels) { this.wake(); return; }
      this.classList.add('level-meter');
      const label = this.getAttribute('label') || 'Level';
      this.setAttribute('role', 'group');
      this.setAttribute('aria-label', label);
      add('span', 'level-meter__label', this).textContent = label;
      this.min = Number(this.getAttribute('min') ?? 0);
      this.max = Number(this.getAttribute('max') ?? 100);
      this.warn = Number(this.getAttribute('warn') ?? this.max);
      this.bad = Number(this.getAttribute('bad') ?? this.max);
      if (!(this.max > this.min) || !Number.isFinite(this.warn) || !Number.isFinite(this.bad)) throw new RangeError('level-meter: bad min, max, warn or bad');
      this.channels = (this.getAttribute('channels') || '').split(',').map((name) => {
        const row = add('div', 'level-meter__row', this);
        add('span', 'level-meter__name', row).textContent = name.trim();
        const track = add('div', 'level-meter__track', row);
        track.setAttribute('role', 'meter');
        track.setAttribute('aria-label', [label, name.trim()].filter(Boolean).join(' '));
        track.setAttribute('aria-valuemin', this.min);
        track.setAttribute('aria-valuemax', this.max);
        track.style.setProperty('--level-meter-warn-at', this.fraction(this.warn));
        track.style.setProperty('--level-meter-bad-at', this.fraction(this.bad));
        add('span', 'level-meter__zones', track);
        add('span', 'level-meter__peak', track);
        const text = add('span', 'level-meter__text', row);
        return { name: name.trim(), track, text, target: this.min, level: this.min, peak: this.min, held_ms: 0, hot: false };
      });
      this.twin = instrument.twin(this, 5000);
      instrument.upgrade(this, 'value');
      this.paint();
    }
    disconnectedCallback() { cancelAnimationFrame(this.frame); clearTimeout(this.timer); this.frame = this.timer = 0; }
    fraction(v) { return Math.min(1, Math.max(0, (v - this.min) / (this.max - this.min))); }
    get value() { return this.channels.map((c) => c.target); }
    set value(next) {
      const values = [next].flat().map(Number);
      if (values.length !== this.channels.length || !values.every(Number.isFinite)) throw new RangeError(`level-meter: need ${this.channels.length} number(s), got ${next}`);
      const over = [];
      this.channels.forEach((c, i) => {
        c.target = values[i];
        const hot = values[i] >= this.bad && this.bad < this.max;
        if (hot && !c.hot) over.push(`${c.name} over, ${values[i]} ${this.getAttribute('unit') || ''}`.trim());
        c.hot = hot;
      });
      if (over.length) this.twin.say(`${this.getAttribute('label') || 'Level'}: ${over.join(', ')}`);
      this.wake();
    }
    wake() {
      if (instrument.still(this)) {
        // a static reading: the value as it is, repainted at most twice a second
        if (!this.timer) this.timer = setTimeout(() => {
          this.timer = 0;
          this.channels.forEach((c) => { c.level = c.target; c.peak = Math.max(c.peak, c.target); });
          this.paint();
        }, 500);
        return;
      }
      if (this.frame) return;
      let last = performance.now();
      const step = (now) => {
        const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
        last = now;
        let moving = false;
        for (const c of this.channels) {
          Object.assign(c, ballistics(c, c.target, dt, now, this.max - this.min));
          moving ||= c.level !== c.target || c.peak > c.level;
        }
        this.paint();
        this.frame = moving ? requestAnimationFrame(step) : 0;
      };
      this.frame = requestAnimationFrame(step);
    }
    paint() {
      const unit = this.getAttribute('unit') || '';
      for (const c of this.channels) {
        c.track.style.setProperty('--level-meter-at', this.fraction(c.level));
        c.track.style.setProperty('--level-meter-peak-at', this.fraction(c.peak));
        const zone = c.target >= this.bad && this.bad < this.max ? 'over' : c.target >= this.warn && this.warn < this.max ? 'high' : '';
        const text = `${Math.round(c.target)} ${unit}${zone ? ` ${zone}` : ''}`;
        if (c.text.textContent === text) continue;
        c.text.textContent = text;
        c.track.setAttribute('aria-valuenow', c.target);
        c.track.setAttribute('aria-valuetext', `${text}, peak ${Math.round(c.peak)} ${unit}`);
      }
    }
  }
  customElements.define('level-meter', LevelMeter);
})();
