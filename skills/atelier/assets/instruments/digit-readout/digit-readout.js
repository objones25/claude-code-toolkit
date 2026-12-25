/* <digit-readout digits="4" value="128" unit="ms" label="p95" kind="segment|nixie">. el.value = 42 or '03:12'.
   Needs ../../assets/instrument.js and digit-readout.css. */
(function () {
  // segments a..g, in a 10 x 18 box
  const SHAPES = ['1.6,0 8.4,0 7,2 3,2', '10,.6 10,8.4 9,9 8,8 8,2.6', '10,9.6 10,17.4 8,15.4 8,10 9,9', '1.6,18 8.4,18 7,16 3,16',
    '0,9.6 0,17.4 2,15.4 2,10 1,9', '0,.6 0,8.4 1,9 2,8 2,2.6', '1.4,9 2.6,8 7.4,8 8.6,9 7.4,10 2.6,10'];
  const LIT = { 0: 'abcdef', 1: 'bc', 2: 'abged', 3: 'abgcd', 4: 'fgbc', 5: 'afgcd', 6: 'afgedc', 7: 'abc', 8: 'abcdefg', 9: 'abcdfg', '-': 'g', ' ': '' };
  const add = (tag, cls, parent) => { const n = document.createElement(tag); n.className = cls; parent.append(n); return n; };

  class DigitReadout extends HTMLElement {
    static observedAttributes = ['value', 'digits', 'kind'];
    connectedCallback() {
      if (this.tubes) return;
      this.classList.add('digit-readout');
      const label = this.getAttribute('label');
      if (label) add('span', 'digit-readout__label', this).textContent = label;
      this.tubes = add('span', 'digit-readout__tubes', this);
      this.tubes.setAttribute('aria-hidden', 'true');
      const unit = this.getAttribute('unit');
      if (unit) add('span', 'digit-readout__unit', this).textContent = unit;
      this.real = add('span', 'digit-readout__text', this);
      this.twin = instrument.twin(this, Number(this.getAttribute('announce-ms')) || 5000);
      instrument.upgrade(this, 'value');
      if (this.current === undefined) this.current = this.getAttribute('value') ?? '';
      this.render();
    }
    attributeChangedCallback(name, old, v) {
      if (name === 'value') this.value = v;
      else if (this.tubes) { this.drawn = ''; this.render(); }
    }
    get value() { return this.current; }
    set value(v) {
      if (typeof v === 'number' && !Number.isFinite(v)) throw new RangeError(`digit-readout: value ${v} is not finite`);
      const changed = String(v) !== String(this.current);
      this.current = v;
      if (!this.tubes) return;
      this.render();
      if (changed) this.twin.say(this.real.textContent);
    }
    render() {
      const text = String(this.current);
      if (!/^[0-9 .:-]*$/.test(text)) throw new RangeError(`digit-readout: cannot show "${text}"`);
      // one cell per glyph; a point rides on the digit before it
      const cells = text.match(/:|[0-9 -]\.?|\./g) || [];
      const n = Number(this.getAttribute('digits')) || cells.filter((c) => c !== ':').length || 1;
      const over = cells.filter((c) => c !== ':').length > n;
      let shown = over ? Array(n).fill('-') : cells;
      while (shown.filter((c) => c !== ':').length < n) shown = [' ', ...shown];
      this.real.textContent = [this.getAttribute('label'), text, this.getAttribute('unit'), over ? '(over range)' : ''].filter(Boolean).join(' ');
      const nixie = this.getAttribute('kind') === 'nixie';
      const layout = nixie + shown.map((c) => (c === ':' ? ':' : 'd')).join('');
      if (layout !== this.drawn) {
        this.drawn = layout;
        this.tubes.textContent = '';
        this.dataset.kind = nixie ? 'nixie' : 'segment';
        shown.forEach((c) => this.cell(c === ':', nixie));
      }
      shown.forEach((c, i) => {
        const node = this.tubes.children[i];
        if (c === ':') return;
        node.dataset.point = c.endsWith('.');
        const ch = c === '.' ? ' ' : c[0];
        if (nixie) [...node.children].forEach((g) => g.toggleAttribute('data-lit', g.textContent === ch));
        else [...node.querySelectorAll('polygon')].forEach((p, k) => p.toggleAttribute('data-lit', LIT[ch].includes('abcdefg'[k])));
      });
    }
    cell(colon, nixie) {
      const node = add('span', colon ? 'digit-readout__colon' : 'digit-readout__digit', this.tubes);
      if (colon) node.textContent = ':';
      else if (nixie) {
        node.dataset.qaOverlap = ''; // every cathode sits on the others, as in a real tube
        for (const g of '-0123456789') add('span', 'digit-readout__glyph', node).textContent = g;
      }
      else {
        node.dataset.qaOverflow = ''; // the segments lean, so their box pokes a pixel past the digit
        const svg = node.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'svg'));
        svg.setAttribute('viewBox', '-1 -1 12 20');
        for (const points of SHAPES) svg.appendChild(document.createElementNS(svg.namespaceURI, 'polygon')).setAttribute('points', points);
      }
    }
  }
  customElements.define('digit-readout', DigitReadout);
})();
