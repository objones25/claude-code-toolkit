/* <mid-truncate>long id, path or URL</mid-truncate>
   Cuts the middle out of one line of text so both ends stay readable. The full string stays in the DOM: it is what
   screen readers get and what a selection copies. Set el.value to change it. */
(function (g) {
  const DOTS = '…', TAIL = 8;

  /* shorten(text, tail, fits) -> text, or head…tail with as many characters as fits(candidate) allows.
     tail = characters kept at the end; when there is less room than twice that, both ends share it. */
  const shorten = (text, tail, fits) => {
    if (!Number.isInteger(tail) || tail < 0) throw new RangeError(`mid-truncate: tail must be a whole number of characters, got ${tail}`);
    if (!text || fits(text)) return text;
    const chars = Array.from(new Intl.Segmenter().segment(text), (s) => s.segment);
    const cut = (kept) => {
      const end = Math.min(tail, Math.ceil(kept / 2));
      return chars.slice(0, kept - end).join('') + DOTS + chars.slice(chars.length - end).join('');
    };
    let lo = 0, hi = chars.length - 1;
    while (lo < hi) {
      const mid = Math.ceil((lo + hi) / 2);
      if (fits(cut(mid))) lo = mid; else hi = mid - 1;
    }
    return cut(lo);
  };
  g.AtelierMidTruncate = { shorten };
  if (!g.customElements) return;

  const span = (cls) => Object.assign(document.createElement('span'), { className: cls });

  class MidTruncate extends HTMLElement {
    #full; #short; #tip; #target; #observer; #listening; #open;

    connectedCallback() {
      // a script in <head> would otherwise see the element before its text is parsed
      if (!this.#full && document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => { if (this.isConnected) this.connectedCallback(); }, { once: true });
        return;
      }
      if (!this.#full) this.#build();
      this.#listening = new AbortController();
      const { signal } = this.#listening;
      // the element's width is the room; the full text's width changes with the font, so a theme switch refits
      this.#observer = new ResizeObserver(() => this.#fit());
      this.#observer.observe(this);
      this.#observer.observe(this.#full);
      // inside a link or button the outer element is the tab stop
      this.#target = this.parentElement?.closest('a[href], button') ?? this;
      this.addEventListener('pointerenter', () => this.#show(true), { signal });
      this.addEventListener('pointerleave', () => this.#show(document.activeElement === this.#target && this.#target.matches(':focus-visible')), { signal });
      this.#target.addEventListener('focus', () => this.#show(true), { signal });
      this.#target.addEventListener('blur', () => this.#show(false), { signal });
      document.addEventListener('keydown', (e) => { if (e.key === 'Escape') this.#show(false); }, { signal });
      addEventListener('scroll', () => this.#show(false), { signal, capture: true, passive: true });
    }

    disconnectedCallback() {
      this.#observer?.disconnect();
      this.#listening?.abort();
    }

    get value() { return this.#full ? this.#full.textContent : this.textContent; }
    set value(v) {
      if (!this.#full) { this.textContent = v; return; }
      this.#full.textContent = this.#tip.textContent = v;
      this.#fit();
    }

    #build() {
      const text = this.textContent.trim();
      this.#full = span('mid-truncate__full');
      this.#short = span('mid-truncate__short');
      this.#tip = span('mid-truncate__tip');
      this.#full.textContent = this.#tip.textContent = text;
      this.#short.setAttribute('aria-hidden', 'true');
      this.#tip.setAttribute('aria-hidden', 'true');
      this.#tip.popover = 'manual';
      this.replaceChildren(this.#full, this.#short, this.#tip);
    }

    #fit() {
      const room = this.getBoundingClientRect().width;
      if (!room) return; // not rendered; the observer calls again when it is
      const own = getComputedStyle(this).getPropertyValue('--mid-truncate-tail').trim();
      const text = this.value;
      const fits = (s) => { this.#short.textContent = s; return this.#short.getBoundingClientRect().width <= room + 0.5; };
      // the full text is measured through the same span as every candidate, so they compare like with like
      const out = shorten(text, own ? Number(own) : TAIL, fits);
      const cut = out !== text;
      this.#short.textContent = cut ? out : '';
      this.toggleAttribute('data-truncated', cut);
      // the harness exceptions: the clipped, see-through full string lies under the short one by design
      this.#full.toggleAttribute('data-qa-clip', cut);
      this.#full.toggleAttribute('data-qa-overlap', cut);
      if (this.#target === this) { if (cut) this.tabIndex = 0; else this.removeAttribute('tabindex'); }
      if (!cut) this.#show(false);
    }

    #show(on) {
      const want = on && this.hasAttribute('data-truncated') && typeof this.#tip.showPopover === 'function';
      if (want === this.#tip.matches(':popover-open')) return;
      if (!want) { this.#tip.hidePopover(); return; }
      this.#tip.showPopover();
      const at = this.getBoundingClientRect(), size = this.#tip.getBoundingClientRect();
      const width = document.documentElement.clientWidth;
      // flush against the text, so the pointer can move onto it
      this.#tip.style.left = `${Math.max(8, Math.min(at.left, width - size.width - 8))}px`;
      this.#tip.style.top = `${at.bottom + size.height <= innerHeight ? at.bottom : Math.max(0, at.top - size.height)}px`;
    }
  }
  customElements.define('mid-truncate', MidTruncate);
})(globalThis);
