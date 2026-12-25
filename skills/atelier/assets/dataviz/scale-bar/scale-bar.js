/* <scale-bar for="plan" per-unit="10" unit="mm"></scale-bar>   for an <svg viewBox> or an <img>
   <scale-bar per-px="0.5" unit="µm"></scale-bar>               for a drawing you measure yourself
   per-unit: real length of one viewBox unit (svg) or one natural pixel (img). per-px: of one CSS pixel.
   The bar is the longest 1, 2 or 5 x 10^n that fits in --scale-bar-max (10rem).
   It follows the drawing's size; call el.update() after a CSS transform, which no observer reports.
   scaleBar.pick(units_per_px, max_px) -> { value, px } */
(function () {
  function pick(units_per_px, max_px) {
    if (!(Number.isFinite(units_per_px) && units_per_px > 0 && Number.isFinite(max_px) && max_px > 0)) throw new RangeError(`scale-bar: scale and length must be positive, got ${units_per_px} and ${max_px}`);
    const room = units_per_px * max_px * (1 + 1e-9);
    const power = 10 ** Math.floor(Math.log10(room));
    const value = Number(([5, 2, 1].find((m) => m * power <= room) * power).toPrecision(12));
    return { value, px: Number((value / units_per_px).toPrecision(12)) };
  }
  const api = { pick };
  globalThis.scaleBar = api;
  if (typeof customElements === 'undefined') return;

  const number = new Intl.NumberFormat('en-US', { maximumSignificantDigits: 6 });

  class ScaleBar extends HTMLElement {
    static observedAttributes = ['for', 'per-unit', 'per-px', 'unit'];

    connectedCallback() {
      if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', () => this.isConnected && this.connectedCallback(), { once: true }); return; }
      if (!this.rule) {
        this.rule = Object.assign(document.createElement('span'), { className: 'scale-bar__rule' });
        this.rule.append(document.createElement('span'), document.createElement('span'));
        this.label = Object.assign(document.createElement('span'), { className: 'scale-bar__label' });
        this.replaceChildren(this.rule, this.label);
        this.setAttribute('role', 'img');
      }
      this.watch();
    }

    disconnectedCallback() { this.release(); }
    attributeChangedCallback() { if (this.rule && this.isConnected) this.watch(); }
    release() {
      this.observer?.disconnect();
      this.target?.removeEventListener('load', this.onLoad);
      clearTimeout(this.deferred);
    }

    watch() {
      this.release();
      if (!this.getAttribute('unit')) throw new TypeError('scale-bar: needs unit');
      const id = this.getAttribute('for');
      this.target = id ? document.getElementById(id) : null;
      if (id && !this.target) throw new TypeError(`scale-bar: no element with id "${id}"`);
      this.per = Number(this.getAttribute(id ? 'per-unit' : 'per-px'));
      if (!(this.per > 0)) throw new RangeError(`scale-bar: needs a positive ${id ? 'per-unit' : 'per-px'}`);
      // deferred: resizing the bar inside the observer callback would report an observer loop
      this.observer = new ResizeObserver(() => { clearTimeout(this.deferred); this.deferred = setTimeout(() => this.update()); });
      this.observer.observe(this);
      if (this.target) {
        this.observer.observe(this.target);
        this.onLoad = () => this.update();
        this.target.addEventListener('load', this.onLoad);
      }
      this.update();
    }

    // CSS pixels per viewBox unit or natural image pixel; 0 while the drawing has no size
    pxPerUnit() {
      const t = this.target;
      if (t instanceof SVGSVGElement) {
        const m = t.getScreenCTM();
        if (!m || !t.getBoundingClientRect().width) return 0;
        const x = Math.hypot(m.a, m.b), y = Math.hypot(m.c, m.d);
        if (Math.abs(x - y) > x * 0.01) throw new RangeError('scale-bar: the drawing is stretched unevenly, so one bar cannot be true both ways');
        return x;
      }
      if (t instanceof HTMLImageElement) {
        const style = getComputedStyle(t);
        // the picture fills the content box; clientWidth counts the padding too
        const w = t.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
        const h = t.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom);
        if (!t.naturalWidth || !(w > 0)) return 0;
        const x = w / t.naturalWidth, y = h / t.naturalHeight;
        const fit = style.objectFit;
        if (fit === 'none') return 1;
        if (fit === 'scale-down') return Math.min(1, x, y);
        if (fit === 'contain') return Math.min(x, y);
        if (fit === 'cover') return Math.max(x, y);
        if (Math.abs(x - y) > x * 0.01) throw new RangeError('scale-bar: the image is stretched unevenly');
        return x;
      }
      throw new TypeError('scale-bar: "for" must name an <svg> or an <img>');
    }

    update() {
      const scale = this.target ? this.pxPerUnit() : 1;
      const width = this.clientWidth;
      // a hidden drawing has no scale: show nothing and do not keep a stale length
      this.rule.hidden = this.label.hidden = !(scale > 0 && width > 0);
      if (this.rule.hidden) return this.removeAttribute('aria-label');
      // --scale-bar-max is read through a probe width, so any CSS length works
      const max = parseFloat(getComputedStyle(this.rule).maxWidth) || width;
      const { value, px } = pick(this.per / scale, Math.min(max, width));
      this.rule.style.width = `${px}px`;
      const text = `${number.format(value)} ${this.getAttribute('unit')}`;
      this.label.textContent = text;
      this.setAttribute('aria-label', `Scale: this bar is ${text}`);
    }
  }
  api.ScaleBar = ScaleBar;
  customElements.define('scale-bar', ScaleBar);
})();
