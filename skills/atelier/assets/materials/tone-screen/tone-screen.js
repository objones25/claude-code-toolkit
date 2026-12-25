/* <tone-screen src alt screen="bayer|dots|lines" cell="3">: redraws an image in two token colors.
   Needs atelier.js loaded first. The image must be same-origin, a data: URL or CORS-enabled. */
(function () {
  if (customElements.get('tone-screen')) return;
  const BAYER = [0, 32, 8, 40, 2, 34, 10, 42, 48, 16, 56, 24, 50, 18, 58, 26, 12, 44, 4, 36, 14, 46, 6, 38, 60, 28, 52, 20, 62, 30, 54, 22,
    3, 35, 11, 43, 1, 33, 9, 41, 51, 19, 59, 27, 49, 17, 57, 25, 15, 47, 7, 39, 13, 45, 5, 37, 63, 31, 55, 23, 61, 29, 53, 21];
  const SCREENS = ['bayer', 'dots', 'lines'];
  const lum = ([r, g, b]) => (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;

  class ToneScreen extends HTMLElement {
    static observedAttributes = ['src', 'alt', 'screen', 'cell'];

    connectedCallback() {
      this.style.display = 'block';
      this.setAttribute('role', 'img');
      this.canvas = this.canvas || this.appendChild(document.createElement('canvas'));
      this.canvas.setAttribute('aria-hidden', 'true');
      this.canvas.style.cssText = 'display:block;width:100%';
      this.draw = this.draw.bind(this);
      this.resize = new ResizeObserver(this.draw);
      this.resize.observe(this);
      this.unTheme = atelier.onTheme(this.draw);
      addEventListener('load', this.draw);
      this.load();
    }

    disconnectedCallback() {
      this.resize.disconnect();
      this.unTheme();
      removeEventListener('load', this.draw);
    }

    attributeChangedCallback(name) {
      if (!this.canvas) return;
      if (name === 'src' || name === 'alt') this.load(); else this.draw();
    }

    load() {
      this.setAttribute('aria-label', this.getAttribute('alt') || '');
      const src = this.getAttribute('src');
      if (!src || this.image?.getAttribute('src') === src) return;
      const image = new Image();
      image.crossOrigin = 'anonymous';
      image.onload = this.draw;
      image.onerror = () => { this.canvas.hidden = true; this.textContent = this.getAttribute('alt') || 'Image failed to load'; console.error(`tone-screen: cannot load ${src}`); };
      image.src = src;
      this.image = image;
    }

    draw() {
      const image = this.image;
      const width = Math.min(this.clientWidth, 1600);
      if (!image?.naturalWidth || !width) return;
      const height = Math.round(width * image.naturalHeight / image.naturalWidth);
      const screen = this.getAttribute('screen') || 'bayer';
      if (!SCREENS.includes(screen)) throw new RangeError(`tone-screen: screen must be one of ${SCREENS.join(', ')}`);
      const cell = Math.min(24, Math.max(1, Number(this.getAttribute('cell')) || { bayer: 2, dots: 7, lines: 6 }[screen]));
      const color = (knob, fallback) => atelier.rgb(this, atelier.token(this, knob) ? knob : fallback);
      const ink = color('--tone-screen-ink', '--ink');
      const paper = color('--tone-screen-paper', '--bg');
      /* Marks cover the shadows when ink is dark, the highlights when ink is light: never a negative. */
      const lightInk = lum(ink) > lum(paper);

      /* one brightness sample per cell (lines sample finer along x) */
      const stepX = screen === 'bayer' ? cell : 2;
      const cols = Math.ceil(width / stepX), rows = Math.ceil(height / (screen === 'bayer' ? cell : 2));
      const sample = document.createElement('canvas');
      sample.width = cols; sample.height = rows;
      const sctx = sample.getContext('2d', { willReadFrequently: true });
      sctx.drawImage(image, 0, 0, cols, rows);
      const data = sctx.getImageData(0, 0, cols, rows);
      const cover = (i, j) => {
        const k = (Math.min(rows - 1, Math.max(0, j | 0)) * cols + Math.min(cols - 1, Math.max(0, i | 0))) * 4;
        const l = lum([data.data[k], data.data[k + 1], data.data[k + 2]]);
        return lightInk ? l : 1 - l;
      };

      const ctx = this.canvas.getContext('2d');
      const ratio = screen === 'bayer' ? 1 : Math.min(2, devicePixelRatio || 1);
      this.canvas.width = width * ratio; this.canvas.height = height * ratio;
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);

      if (screen === 'bayer') {
        for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
          const on = cover(i, j) > (BAYER[(j % 8) * 8 + (i % 8)] + 0.5) / 64;
          data.data.set(on ? ink : paper, (j * cols + i) * 4);
        }
        sctx.putImageData(data, 0, 0);
        ctx.imageSmoothingEnabled = false;
        ctx.drawImage(sample, 0, 0, cols * cell, rows * cell);
        this.canvas.style.imageRendering = 'pixelated';
        return;
      }
      this.canvas.style.imageRendering = 'auto';
      ctx.fillStyle = `rgb(${paper.slice(0, 3)})`;
      ctx.fillRect(0, 0, width, height);
      ctx.fillStyle = `rgb(${ink.slice(0, 3)})`;
      ctx.beginPath();
      if (screen === 'dots') {
        /* offset rows make the 45 degree lattice of a print screen */
        const rowH = cell / 2;
        for (let row = 0; row * rowH <= height + cell; row++) {
          for (let x = (row % 2) * cell / 2; x <= width + cell; x += cell) {
            const y = row * rowH;
            const r = cell * Math.sqrt(cover(x / 2, y / 2) / (2 * Math.PI)) * 1.08;
            if (r < 0.3) continue;
            ctx.moveTo(x + r, y);
            ctx.arc(x, y, r, 0, 2 * Math.PI);
          }
        }
      } else {
        /* engraving: each ruled line swells with tone and lifts over the lighter forms */
        for (let y = cell / 2; y < height + cell; y += cell) {
          const top = [], bottom = [];
          for (let x = 0; x <= width + 2; x += 2) {
            const c = cover(x / 2, y / 2);
            const mid = y - (lightInk ? c : 1 - c) * cell * 0.9;
            const half = Math.max(0.15, c * cell * 0.47);
            top.push([x, mid - half]); bottom.push([x, mid + half]);
          }
          top.concat(bottom.reverse()).forEach(([x, py], n) => (n ? ctx.lineTo(x, py) : ctx.moveTo(x, py)));
          ctx.closePath();
        }
      }
      ctx.fill();
    }
  }
  customElements.define('tone-screen', ToneScreen);
})();
