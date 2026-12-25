/* <inline-spark values="240 231 262 219" label="p95 latency" unit="ms">: a word-sized sparkline for running text.
   Needs viz-core.js. Values are separated by spaces or commas; "-" is a gap. The last value is dotted. */
(function (g) {
  const v = g.atelierViz;

  v.inlineValues = (text) => {
    const values = String(text ?? '').trim().split(/[\s,]+/).map((s) => {
      if (s === '-') return null;
      if (s === '' || !Number.isFinite(Number(s))) throw new TypeError(`inline-spark: "${s}" is not a number`);
      return Number(s);
    });
    // at 4em wide, more points than this are not separable
    if (values.length > 60) throw new RangeError('inline-spark: 60 values at most');
    return v.series(values, 'inline-spark');
  };

  v.inlineText = (values, { label, unit } = {}) => {
    if (!label) throw new TypeError('inline-spark: `label` says what the line shows');
    const present = v.present(values), fmt = v.formatter({ unit });
    const gaps = values.length - present.length;
    return `${label} sparkline, ${present.length} values: first ${fmt(present[0])}, last ${fmt(present.at(-1))}, lowest ${fmt(Math.min(...present))}, highest ${fmt(Math.max(...present))}.${gaps ? ` ${gaps} missing.` : ''}`;
  };

  if (!g.customElements) return;
  customElements.define('inline-spark', class extends HTMLElement {
    static observedAttributes = ['values', 'label', 'unit'];
    connectedCallback() { this.render(); }
    attributeChangedCallback() { if (this.isConnected) this.render(); }

    render() {
      const values = v.inlineValues(this.getAttribute('values'));
      const text = v.inlineText(values, { label: this.getAttribute('label'), unit: this.getAttribute('unit') ?? undefined });
      const present = v.present(values), min = Math.min(...present), max = Math.max(...present);
      const at = (i) => (values.length === 1 ? 50 : (i / (values.length - 1)) * 100);
      const y = (x) => (x === null ? null : max === min ? 10 : 18 - ((x - min) / (max - min)) * 16);
      this.classList.add('inline-spark');
      this.replaceChildren();
      // the role sits on the svg: a role on a custom element host is ignored by some checkers
      const svg = v.svg('svg', { viewBox: '0 0 100 20', preserveAspectRatio: 'none', role: 'img', 'aria-label': text }, this);
      v.svg('path', { class: 'inline-spark__line', d: v.path(values.map((x, i) => [at(i), y(x)])) }, svg);
      const last = values.findLastIndex((x) => x !== null);
      // a zero-length line with a round cap stays a circle however the box is stretched
      v.svg('path', { class: 'inline-spark__last', d: `M${at(last)} ${y(values[last])}h0` }, svg);
    }
  });
})(globalThis);
