/* <field-dots>: a dot matrix that swells under the pointer. With `word`, the matrix spells it in the accent.
   Narrower than 40rem, an element with content moves the word into a band of its own below that content. */
(function () {
  const DOTS_MAX = 6000;
  const NARROW_PX = 640;
  const BAND_PX = 128;

  class FieldDots extends AtelierField {
    static observedAttributes = [...AtelierField.observedAttributes, 'word', 'gap', 'word-align'];

    setup() {
      this.target = null;
      this.at = [0, 0];
      this.lens = 0;
      this.addEventListener('pointermove', (e) => {
        const r = this.getBoundingClientRect();
        this.target = [e.clientX - r.left, e.clientY - r.top];
      });
      this.addEventListener('pointerleave', () => { this.target = null; });
      this.twin = document.createElement('span');
      this.twin.className = 'field__sr';
      this.canvas.after(this.twin);
    }

    fit() {
      // the band changes the height, never the width, so this settles in one pass
      const content = [...this.children].some((el) => !el.matches('[class^=field__]'));
      this.toggleAttribute('data-stacked', this.clientWidth < NARROW_PX && content && this.hasAttribute('word'));
      super.fit();
    }

    attributeChangedCallback(name) {
      if (name === 'word' && this.abort) this.fit();
      super.attributeChangedCallback(name);
    }

    colors() {
      this.dot = atelier.token(this, '--_field-dots-dot');
      this.hot = atelier.token(this, '--_field-dots-hot');
      this.rasterize();
    }

    /* which grid points fall inside the word: draw it at one canvas pixel per dot and read the alpha */
    rasterize() {
      // the narrow band is short, so it needs a finer matrix to stay legible
      const asked = this.hasAttribute('data-stacked') ? Math.min(6, this.num('gap', 14)) : this.num('gap', 14);
      this.gap = Math.max(6, asked, Math.sqrt((this.w * this.h) / DOTS_MAX));
      this.cols = Math.ceil(this.w / this.gap);
      this.rows = Math.ceil(this.h / this.gap);
      const word = this.getAttribute('word') || '';
      this.twin.textContent = word;
      this.mask = null;
      if (!word || !this.cols || !this.rows) return;
      const c = document.createElement('canvas');
      c.width = this.cols;
      c.height = this.rows;
      const g = c.getContext('2d', { willReadFrequently: true });
      // whole dots only, so the last column never hangs off the edge
      const cols = Math.floor(this.w / this.gap);
      const stacked = this.hasAttribute('data-stacked');
      const top = stacked ? Math.ceil((this.h - BAND_PX) / this.gap) : 0;
      const rows = Math.floor(this.h / this.gap) - top;
      // measure and draw at 100px and scale down: hinting at a few px would change the widths
      g.font = `800 100px ${atelier.token(this, '--font-display')}`;
      const m = g.measureText(word);
      const width = m.actualBoundingBoxLeft + m.actualBoundingBoxRight;
      const height = m.actualBoundingBoxAscent + m.actualBoundingBoxDescent;
      const k = Math.min((cols - 2) / width, (rows * 0.75) / height);
      const align = stacked ? 'center' : this.getAttribute('word-align') || 'center';
      const x = align === 'left' ? 1 : align === 'right' ? cols - 1 - width * k : (cols - width * k) / 2;
      g.translate(x + m.actualBoundingBoxLeft * k, top + (rows - height * k) / 2 + m.actualBoundingBoxAscent * k);
      g.scale(k, k);
      g.fillText(word, 0, 0);
      this.mask = g.getImageData(0, 0, this.cols, this.rows).data;
      // the display face may arrive after the first paint
      /* once per face and word, not while fonts.check() says no: with the CJK faces' overlapping
         slices it can say no forever, and each reload repaints and asks again */
      const face = `${g.font} ${word}`;
      if (this.face !== face) {
        this.face = face;
        document.fonts.load(g.font, word).then(() => this.refresh());
      }
    }

    draw(t) {
      const noise = AtelierField.noise;
      const live = !this.still;
      if (live && this.target) {
        if (this.lens < 0.01) this.at = [...this.target];
        this.at = this.at.map((v, i) => v + (this.target[i] - v) * (this.stepped ? 1 : 0.25));
      }
      this.lens = live ? this.lens + ((this.target ? 1 : 0) - this.lens) * (this.stepped ? 1 : 0.15) : 0;
      const { gap, cols, rows, mask } = this;
      const g = this.canvas.getContext('2d');
      g.setTransform(this.px, 0, 0, this.px, 0, 0);
      g.clearRect(0, 0, this.w, this.h);
      const plain = new Path2D(), hot = new Path2D();
      for (let j = 0; j < rows; j++) {
        for (let i = 0; i < cols; i++) {
          let x = (i + 0.5) * gap, y = (j + 0.5) * gap;
          const inWord = mask && mask[(j * cols + i) * 4 + 3] > 90;
          const near = this.lens * Math.exp(-((x - this.at[0]) ** 2 + (y - this.at[1]) ** 2) / 5000);
          const swell = noise(x / 190 - t * 0.09, y / 190, t * 0.07);
          const radius = gap * (inWord ? 0.34 + swell * 0.08 : 0.05 + swell * swell * 0.14) + near * gap * 0.22;
          x += (x - this.at[0]) * near * 0.18;
          y += (y - this.at[1]) * near * 0.18;
          const path = inWord || near > 0.35 ? hot : plain;
          path.moveTo(x + radius, y);
          path.arc(x, y, radius, 0, Math.PI * 2);
        }
      }
      g.fillStyle = this.dot;
      g.fill(plain);
      g.fillStyle = this.hot;
      g.fill(hot);
    }
  }
  AtelierField.define('field-dots', FieldDots, `    --_field-intensity: var(--field-intensity, 0.7);
    --_field-dots-dot: var(--field-dots-dot, var(--line-strong));
    --_field-dots-hot: var(--field-dots-hot, var(--accent));
    &:where([data-stacked])::after { content: ''; display: block; height: ${BAND_PX}px; }`);
})();
