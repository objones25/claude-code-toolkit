/* <field-tide>: a card or divider whose backdrop is its own history. The series fills from the bottom as ruled
   water; `threshold` is a dashed line, and stretches above it are hatched as well as recolored.
   <field-tide values="[61,64,70,83]" max="100" threshold="80" label="Disk used" unit="%"> */
(function () {
  const POINTS_MAX = 2000;
  const RULE_PX = 5;

  class FieldTide extends AtelierField {
    static observedAttributes = [...AtelierField.observedAttributes, 'values', 'min', 'max', 'threshold', 'label', 'unit'];

    get values() { return this.series ?? null; }

    set values(value) {
      if (value !== null && !(Array.isArray(value) && value.length >= 2 && value.length <= POINTS_MAX && value.every(Number.isFinite))) {
        throw new TypeError(`<field-tide> values needs 2 to ${POINTS_MAX} finite numbers`);
      }
      this.series = value;
      this.describe();
      this.refresh();
    }

    setup() {
      this.twin = document.createElement('span');
      this.twin.className = 'field__sr';
      this.canvas.after(this.twin);
      // a page script may have set the property before the element was defined
      if (Object.hasOwn(this, 'values')) {
        const early = this.values;
        delete this.values;
        this.values = early;
      } else this.describe();
    }

    attributeChangedCallback(name) {
      if (name === 'values') this.values = JSON.parse(this.getAttribute(name));
      else this.describe();
      super.attributeChangedCallback(name);
    }

    describe() {
      if (!this.twin) return;
      const s = this.series;
      if (!s) { this.twin.textContent = ''; return; }
      const unit = this.getAttribute('unit');
      const say = (v) => `${v.toLocaleString('en-US')}${unit ? ` ${unit}` : ''}`;
      const threshold = this.num('threshold', Infinity);
      const over = Number.isFinite(threshold)
        ? ` ${s.filter((v) => v > threshold).length} of ${s.length} readings above the ${say(threshold)} threshold.` : '';
      this.twin.textContent = `${this.getAttribute('label') || 'History'}: now ${say(s.at(-1))}, range `
        + `${say(Math.min(...s))} to ${say(Math.max(...s))} over ${s.length} readings.${over}`;
    }

    colors() {
      this.water = atelier.token(this, '--_field-tide-water');
      this.over = atelier.token(this, '--_field-tide-over');
    }

    draw(t) {
      const g = this.canvas.getContext('2d');
      g.setTransform(this.px, 0, 0, this.px, 0, 0);
      g.clearRect(0, 0, this.w, this.h);
      const s = this.series;
      if (!s) return;
      const min = this.num('min', 0);
      const max = this.num('max', Math.max(...s));
      const y = (v) => this.h - Math.min(1, Math.max(0, (v - min) / (max - min || 1))) * this.h * 0.92;
      const step = this.w / (s.length - 1);
      const shore = new Path2D();
      s.forEach((v, i) => shore[i ? 'lineTo' : 'moveTo'](i * step, y(v)));
      const water = new Path2D(shore);
      water.lineTo(this.w, this.h);
      water.lineTo(0, this.h);
      water.closePath();

      g.save();
      g.clip(water);
      // ruled lines that ripple under the surface; the surface itself is data and never moves
      g.strokeStyle = this.water;
      g.lineWidth = 1;
      for (let row = this.h - 2, k = 0; row > 0; row -= RULE_PX, k++) {
        g.beginPath();
        for (let x = 0; x <= this.w + 8; x += 8) g.lineTo(x, row + Math.sin(x / 38 + k * 0.9 + t * 0.7) * 1.6);
        g.stroke();
      }
      const threshold = this.num('threshold', Infinity);
      if (Number.isFinite(threshold)) {
        g.beginPath();
        g.rect(0, 0, this.w, y(threshold));
        g.clip();
        g.strokeStyle = this.over;
        g.lineWidth = 2;
        g.beginPath();
        for (let x = -this.h; x < this.w; x += 7) { g.moveTo(x, this.h); g.lineTo(x + this.h, 0); }
        g.stroke();
      }
      g.restore();

      g.strokeStyle = this.water;
      g.lineWidth = 2;
      g.stroke(shore);
      if (Number.isFinite(threshold)) {
        g.strokeStyle = this.over;
        g.lineWidth = 1.2;
        g.setLineDash([6, 5]);
        g.beginPath();
        g.moveTo(0, y(threshold));
        g.lineTo(this.w, y(threshold));
        g.stroke();
        g.setLineDash([]);
      }
    }
    get fps() { return 15; }
  }
  AtelierField.define('field-tide', FieldTide, `    --_field-intensity: var(--field-intensity, 0.75);
    --_field-tide-water: var(--field-tide-water, var(--ink-3));
    --_field-tide-over: var(--field-tide-over, var(--bad));
    & > :where(:not([class^='field__'])) { width: fit-content; background: var(--field-tide-backing, var(--bg)); }`);
})();
