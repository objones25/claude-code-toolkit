/* <fit-headline>: sets the font size so its one line fills the host's width exactly.
   Width is not linear in size when the font has an optical-size axis, so it corrects in a bounded loop.
   Attributes: max (px, default 240), min (px, default 24; below it the text wraps instead). */
(function () {
  const PASSES_MAX = 8;
  customElements.define('fit-headline', class extends HTMLElement {
    connectedCallback() {
      if (!this.span) {
        this.span = document.createElement('span');
        this.span.className = 'fit-headline__text';
        this.span.append(...this.childNodes);
        this.append(this.span);
      }
      this.seen = '';
      // the span changes size when fonts arrive or the theme swaps the face, so watching both covers it
      this.ro = new ResizeObserver(() => this.fit());
      this.ro.observe(this);
      this.ro.observe(this.span);
    }

    disconnectedCallback() { this.ro.disconnect(); }

    key() {
      const s = getComputedStyle(this);
      return [this.clientWidth, this.span.getBoundingClientRect().width, s.fontFamily, s.fontWeight].join('|');
    }

    fit() {
      const box = this.clientWidth;
      if (!box || this.key() === this.seen) return;
      const max = Number(this.getAttribute('max') || 240);
      const min = Number(this.getAttribute('min') || 24);
      this.removeAttribute('data-wrapped');
      this.removeAttribute('data-capped');
      let size = 100, fits = 0;
      for (let i = 0; i < PASSES_MAX; i++) {
        this.style.fontSize = `${size}px`;
        const width = this.span.getBoundingClientRect().width;
        if (width <= box) {
          fits = Math.max(fits, size);
          if (box - width < 1 || size === max) break;
        }
        // aim half a pixel short so rounding never overflows
        size = Math.min(max, size * (box - 0.5) / width);
      }
      if (this.span.getBoundingClientRect().width > box && fits) this.style.fontSize = `${size = fits}px`;
      if (size >= max) this.setAttribute('data-capped', '');
      if (size < min) { this.setAttribute('data-wrapped', ''); this.style.fontSize = `${min}px`; }
      this.seen = this.key();
    }
  });
})();
