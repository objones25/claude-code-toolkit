/* <live-weight value="62" min="0" max="100" warn="85" suffix="%">: the number's weight tracks its value.
   The digits are the data; weight only reinforces them. CSS knobs --live-weight-min / -max set the range. */
customElements.define('live-weight', class extends HTMLElement {
  static observedAttributes = ['value', 'min', 'max', 'warn', 'suffix', 'digits'];

  connectedCallback() {
    if (!this.ghost) {
      this.ghost = document.createElement('span');
      this.ghost.className = 'live-weight__ghost';
      this.ghost.setAttribute('aria-hidden', 'true');
      this.text = document.createElement('span');
      this.text.className = 'live-weight__value';
      this.replaceChildren(this.ghost, this.text);
    }
    this.render();
  }

  attributeChangedCallback() { if (this.ghost) this.render(); }

  get value() { return Number(this.getAttribute('value')); }
  set value(v) { this.setAttribute('value', v); }

  render() {
    const value = this.value;
    const min = Number(this.getAttribute('min') ?? 0);
    const max = Number(this.getAttribute('max') ?? 100);
    if (!Number.isFinite(value) || !(max > min)) throw new RangeError(`live-weight: bad value/min/max ${value}/${min}/${max}`);
    const style = getComputedStyle(this);
    const light = Number(style.getPropertyValue('--live-weight-min') || 300);
    const heavy = Number(style.getPropertyValue('--live-weight-max') || 800);
    const t = Math.min(1, Math.max(0, (value - min) / (max - min)));
    const digits = Number(this.getAttribute('digits') ?? 0);
    const format = (n) => n.toFixed(digits) + (this.getAttribute('suffix') ?? '');
    const shown = format(value);
    this.text.textContent = shown;
    const longest = [shown, format(max), format(min)].reduce((a, b) => (b.length > a.length ? b : a));
    this.ghost.replaceChildren(...[...'0123456789'].map((d) => {
      const row = document.createElement('span');
      row.textContent = longest.replace(/\d/g, d);
      return row;
    }));
    this.text.style.fontWeight = Math.round(light + t * (heavy - light));
    this.toggleAttribute('data-over', this.hasAttribute('warn') && value >= Number(this.getAttribute('warn')));
  }
});
