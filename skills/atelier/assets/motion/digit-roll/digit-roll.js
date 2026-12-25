/* <digit-roll value="48210" locale="en-US" format='{"maximumFractionDigits":0}'></digit-roll>
   An odometer for KPIs. Set the value attribute or property; digits roll to it.
   Screen readers get the formatted number as plain text. */
(function () {
  if (customElements.get('digit-roll')) return;
  const span = (cls, text) => { const s = document.createElement('span'); s.className = cls; if (text !== undefined) s.textContent = text; return s; };

  customElements.define('digit-roll', class extends HTMLElement {
    static observedAttributes = ['value', 'locale', 'format'];
    get value() { return Number(this.getAttribute('value')); }
    set value(v) { this.setAttribute('value', v); }

    connectedCallback() { this.render(); }
    attributeChangedCallback() { if (this.isConnected) this.render(); }

    render() {
      const raw = this.getAttribute('value');
      if (raw === null) return;
      if (raw.trim() === '' || !Number.isFinite(Number(raw))) throw new TypeError(`digit-roll: value "${raw}" is not a number`);
      const text = new Intl.NumberFormat(this.getAttribute('locale') || undefined, JSON.parse(this.getAttribute('format') || '{}')).format(Number(raw));

      if (!this.sr) {
        this.sr = span('digit-roll__sr');
        this.face = span('digit-roll__face');
        this.face.setAttribute('aria-hidden', 'true');
        this.replaceChildren(this.sr, this.face);
      }
      this.sr.textContent = text;

      /* cells are matched from the right, so units stay units when the number grows */
      const old = [...this.face.children].reverse();
      const cells = [...text].reverse().map((ch, i) => {
        const digit = ch >= '0' && ch <= '9';
        let cell = old[i];
        if (!cell || cell.classList.contains('digit-roll__col') !== digit) {
          cell = span(digit ? 'digit-roll__col' : 'digit-roll__mark');
          if (digit) {
            const strip = span('digit-roll__strip');
            for (let d = 0; d < 10; d++) strip.append(span('digit-roll__digit', d));
            cell.append(span('digit-roll__size', '0'), strip);
          }
        }
        if (digit) {
          cell.style.setProperty('--digit-roll-i', i);
          cell.pending = ch;
        } else cell.textContent = ch;
        return cell;
      }).reverse();
      this.face.replaceChildren(...cells);
      this.face.getBoundingClientRect(); /* new columns must lay out at 0 before they roll */
      for (const c of cells) if (c.pending !== undefined) c.lastElementChild.style.setProperty('--digit-roll-d', c.pending);
    }
  });
})();
