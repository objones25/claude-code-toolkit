/* <field-flow>: arrows drawn from a real vector field (wind, current, drift), interpolated over the element.
   Set `vectors`: rows (north first) of [east, north] pairs, as a property or JSON attribute. 1x1 is one station.
   Longer and heavier is faster; at or above `strong` an arrow gets a second barb and the accent. */
(function () {
  const ARROWS_MAX = 1500;
  const DATA_MAX = 10000;
  const TABLE_CELLS_MAX = 300;
  const COMPASS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];

  class FieldFlow extends AtelierField {
    static observedAttributes = [...AtelierField.observedAttributes, 'vectors', 'max', 'strong', 'unit', 'spacing'];

    get vectors() { return this.grid ?? null; }

    set vectors(value) {
      if (value !== null) {
        const width = value?.[0]?.length;
        const ok = Array.isArray(value) && width >= 1 && value.length * width <= DATA_MAX
          && value.every((row) => Array.isArray(row) && row.length === width
            && row.every((v) => Array.isArray(v) && v.length === 2 && v.every(Number.isFinite)));
        if (!ok) throw new TypeError(`<field-flow> vectors needs a rectangle of [east, north] pairs, up to ${DATA_MAX}`);
      }
      this.grid = value;
      this.describe();
      this.refresh();
    }

    setup() {
      this.twin = document.createElement('div');
      this.twin.className = 'field__sr';
      this.canvas.after(this.twin);
      // a page script may have set the property before the element was defined
      if (Object.hasOwn(this, 'vectors')) {
        const early = this.vectors;
        delete this.vectors;
        this.vectors = early;
      } else this.describe();
    }

    attributeChangedCallback(name) {
      if (name === 'vectors') this.vectors = JSON.parse(this.getAttribute(name));
      else if (name === 'unit') this.describe();
      super.attributeChangedCallback(name);
    }

    speed(v) {
      const unit = this.getAttribute('unit');
      return `${v.toLocaleString('en-US', { maximumFractionDigits: 1 })}${unit ? ` ${unit}` : ''}`;
    }

    /* "14 kn toward ENE" */
    reading([u, v]) {
      const bearing = (Math.atan2(u, v) * 180 / Math.PI + 360) % 360;
      return `${this.speed(Math.hypot(u, v))} toward ${COMPASS[Math.round(bearing / 22.5) % 16]}`;
    }

    describe() {
      if (!this.twin) return;
      this.twin.textContent = '';
      if (!this.grid) return;
      const all = this.grid.flat();
      const fastest = all.reduce((a, b) => (Math.hypot(...b) > Math.hypot(...a) ? b : a));
      const summary = document.createElement('p');
      summary.textContent = all.length === 1 ? `Flow ${this.reading(fastest)}.`
        : `Vector field of ${this.grid.length} by ${this.grid[0].length} readings. Fastest: ${this.reading(fastest)}.`;
      this.twin.append(summary);
      if (all.length === 1 || all.length > TABLE_CELLS_MAX) return;
      const table = document.createElement('table');
      for (const row of this.grid) {
        const tr = table.insertRow();
        for (const v of row) tr.insertCell().textContent = this.reading(v);
      }
      this.twin.append(table);
    }

    colors() {
      this.stroke = atelier.token(this, '--_field-flow-stroke');
      this.fast = atelier.token(this, '--_field-flow-strong');
    }

    draw(t) {
      const g = this.canvas.getContext('2d');
      g.setTransform(this.px, 0, 0, this.px, 0, 0);
      g.clearRect(0, 0, this.w, this.h);
      const grid = this.grid;
      if (!grid) return;
      const height = grid.length, width = grid[0].length;
      const gap = Math.max(16, this.num('spacing', 34), Math.sqrt((this.w * this.h) / ARROWS_MAX));
      const max = this.num('max', Math.max(...grid.flat().map((v) => Math.hypot(...v)))) || 1;
      const strong = this.num('strong', Infinity);
      const at = (x, y, k) => {
        const fx = (x / this.w) * (width - 1), fy = (y / this.h) * (height - 1);
        const i = Math.min(width - 1, Math.floor(fx)), j = Math.min(height - 1, Math.floor(fy));
        const i1 = Math.min(width - 1, i + 1), j1 = Math.min(height - 1, j + 1);
        const top = grid[j][i][k] + (grid[j][i1][k] - grid[j][i][k]) * (fx - i);
        const low = grid[j1][i][k] + (grid[j1][i1][k] - grid[j1][i][k]) * (fx - i);
        return top + (low - top) * (fy - j);
      };
      g.lineCap = 'round';
      g.lineJoin = 'round';
      for (let row = 0, y = gap / 2; y < this.h; y += gap, row++) {
        for (let x = gap / 2; x < this.w; x += gap) {
          const u = at(x, y, 0), v = at(x, y, 1);
          const speed = Math.hypot(u, v);
          const share = Math.min(1, speed / max);
          if (!share) continue;
          const dx = u / speed, dy = -v / speed; // canvas y points down
          const length = gap * (0.3 + 0.55 * share);
          // each arrow slides along its own heading; faster ones cycle sooner
          const slide = this.still ? 0 : (((t * share * 0.6 + (row % 3) / 3 + x / this.w) % 1) - 0.5) * gap * 0.25;
          const tipX = x + dx * (length / 2 + slide), tipY = y + dy * (length / 2 + slide);
          const head = 3 + 3 * share;
          const barb = (back) => {
            const bx = tipX - dx * back, by = tipY - dy * back;
            g.moveTo(bx - dx * head - dy * head * 0.7, by - dy * head + dx * head * 0.7);
            g.lineTo(bx, by);
            g.lineTo(bx - dx * head + dy * head * 0.7, by - dy * head - dx * head * 0.7);
          };
          const fast = speed >= strong;
          g.strokeStyle = fast ? this.fast : this.stroke;
          g.lineWidth = 1.2 + 1.3 * share;
          g.beginPath();
          g.moveTo(tipX - dx * length, tipY - dy * length);
          g.lineTo(tipX, tipY);
          barb(0);
          if (fast) barb(5);
          g.stroke();
        }
      }
    }
    get fps() { return 20; }
  }
  AtelierField.define('field-flow', FieldFlow, `    --_field-intensity: var(--field-intensity, 0.8);
    --_field-flow-stroke: var(--field-flow-stroke, var(--ink-3));
    --_field-flow-strong: var(--field-flow-strong, var(--accent));`);
})();
