/* <field-rain>: rain whose density and pace follow a live number. Failed requests fall as crosses, not drops.
   <field-rain value="1240" max="3000" errors="0.02" label="Requests" unit="req/s"> */
(function () {
  const DROPS_MAX = 500;
  const FLOOR_AT = 0.9; // the share of each fall before the splash

  class FieldRain extends AtelierField {
    static observedAttributes = [...AtelierField.observedAttributes, 'value', 'max', 'errors', 'label', 'unit'];

    setup() {
      this.fall = 0;
      this.last_s = this.time_s;
      this.twin = document.createElement('span');
      this.twin.className = 'field__sr';
      this.canvas.after(this.twin);
      this.describe();
    }

    get share() { return Math.min(1, Math.max(0, this.num('value', 0) / Math.max(1e-9, this.num('max', 1000)))); }
    get errorShare() { return Math.min(1, Math.max(0, this.num('errors', 0))); }

    /* one drop per 900 square px at `max`, so density reads the same in a card and in a hero */
    get drops() {
      if (!this.share) return 0;
      return Math.max(1, Math.round(this.share * Math.min(DROPS_MAX, (this.w * this.h) / 900)));
    }

    describe() {
      if (!this.twin) return;
      const unit = this.getAttribute('unit');
      const errors = this.hasAttribute('errors')
        ? `, ${(this.errorShare * 100).toLocaleString('en-US', { maximumFractionDigits: 1 })}% errors` : '';
      this.twin.textContent = `${this.getAttribute('label') || 'Current rate'}: ${this.num('value', 0).toLocaleString('en-US')}${unit ? ` ${unit}` : ''}${errors}`;
    }

    attributeChangedCallback(name) {
      this.describe();
      super.attributeChangedCallback(name);
    }

    colors() {
      this.drop = atelier.token(this, '--_field-rain-drop');
      this.error = atelier.token(this, '--_field-rain-error');
    }

    draw(t) {
      const hash = (i, k) => AtelierField.noise(i, k, 0); // noise at a lattice point is that point's hash
      // integrate, so a new value changes the pace without teleporting the drops
      this.fall += Math.max(0, t - this.last_s) * (0.18 + 0.5 * this.share);
      this.last_s = t;
      const g = this.canvas.getContext('2d');
      g.setTransform(this.px, 0, 0, this.px, 0, 0);
      g.clearRect(0, 0, this.w, this.h);
      const rain = new Path2D(), failed = new Path2D();
      const floor = this.h - 6;
      const errorShare = this.errorShare;
      for (let i = 0, n = this.drops; i < n; i++) {
        const pace = 0.7 + hash(i, 2) * 0.6;
        const p = (hash(i, 3) + this.fall * pace) % 1;
        const x = hash(i, 1) * this.w;
        const fails = hash(i, 4) < errorShare;
        const path = fails ? failed : rain;
        if (p < FLOOR_AT) {
          const y = (p / FLOOR_AT) * floor;
          if (fails) {
            path.moveTo(x - 3.5, y - 3.5); path.lineTo(x + 3.5, y + 3.5);
            path.moveTo(x + 3.5, y - 3.5); path.lineTo(x - 3.5, y + 3.5);
          } else {
            path.moveTo(x, y);
            path.lineTo(x, y - 8 - 12 * pace * this.share);
          }
        } else {
          const r = 2 + (p - FLOOR_AT) / (1 - FLOOR_AT) * 9;
          path.moveTo(x - r, floor);
          path.quadraticCurveTo(x, floor - r * 0.7, x + r, floor);
        }
      }
      g.lineCap = 'round';
      g.lineWidth = 1.5;
      g.strokeStyle = this.drop;
      g.stroke(rain);
      g.lineWidth = 1.8;
      g.strokeStyle = this.error;
      g.stroke(failed);
    }
  }
  AtelierField.define('field-rain', FieldRain, `    --_field-intensity: var(--field-intensity, 0.85);
    --_field-rain-drop: var(--field-rain-drop, var(--ink-3));
    --_field-rain-error: var(--field-rain-error, var(--bad));`);
})();
