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

    connectedCallback() {
      this.render();
      /* the container, the glyphs or the web font can all change the room or the need */
      this.refit = () => { cancelAnimationFrame(this.frame); this.frame = requestAnimationFrame(() => this.fit()); };
      this.watch = new ResizeObserver(this.refit);
      this.watch.observe(this);
      if (this.parentElement) this.watch.observe(this.parentElement);
      if (this.face) this.watch.observe(this.face);
      document.fonts.addEventListener('loadingdone', this.refit);
    }

    disconnectedCallback() {
      this.watch.disconnect();
      cancelAnimationFrame(this.frame);
      document.fonts.removeEventListener('loadingdone', this.refit);
    }

    /* shrink the digits until the number fits its container; more than one pass because
       optically sized faces get relatively wider as they get smaller */
    fit() {
      if (!this.face) return;
      this.face.style.removeProperty('--digit-roll-fit');
      for (let pass = 0, scale = 1; pass < 3; pass++) {
        const need = this.face.getBoundingClientRect().width, room = this.getBoundingClientRect().width;
        if (need <= room + 0.5) return;
        scale *= room / need;
        this.face.style.setProperty('--digit-roll-fit', scale);
      }
    }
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
        this.watch?.observe(this.face); /* value set after connecting */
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
      this.fit(); /* measuring also lays new columns out at 0 before they roll */
      for (const c of cells) if (c.pending !== undefined) c.lastElementChild.style.setProperty('--digit-roll-d', c.pending);
    }
  });
})();
