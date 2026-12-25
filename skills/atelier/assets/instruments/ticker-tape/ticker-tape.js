/* <ticker-tape label="Deploy events" speed="35">. el.items = [{text, value, tone}], el.push(item); tone = up|down|warn.
   Needs ../../assets/instrument.js and ticker-tape.css. */
(function () {
  const TONES = { up: ['▲', 'up'], down: ['▼', 'down'], warn: ['!', 'warning'] };
  const add = (tag, cls, parent) => { const n = document.createElement(tag); n.className = cls; parent.append(n); return n; };

  class TickerTape extends HTMLElement {
    connectedCallback() {
      if (!this.list) this.build();
      this.visible = true;
      this.observer = new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; this.run(); });
      this.observer.observe(this);
      this.resizer = new ResizeObserver(() => this.fill());
      this.resizer.observe(this.view);
      this.onVisibility = () => this.run();
      document.addEventListener('visibilitychange', this.onVisibility);
      this.offTheme = window.atelier?.onTheme(() => this.fill());
      this.run();
    }
    disconnectedCallback() {
      this.offTheme?.();
      cancelAnimationFrame(this.frame);
      this.frame = 0;
      this.observer.disconnect();
      this.resizer.disconnect();
      document.removeEventListener('visibilitychange', this.onVisibility);
    }
    build() {
      this.classList.add('ticker-tape');
      const label = this.getAttribute('label') || 'Events';
      this.view = add('div', 'ticker-tape__view', this);
      this.view.tabIndex = 0;
      this.view.dataset.qaClip = ''; // the belt runs past both edges by design
      this.view.setAttribute('role', 'group');
      this.view.setAttribute('aria-label', label);
      this.belt = add('div', 'ticker-tape__belt', this.view);
      this.list = add('ul', 'ticker-tape__list', this.belt);
      this.echo = add('ul', 'ticker-tape__list ticker-tape__echo', this.belt); // makes the loop seamless
      this.echo.setAttribute('aria-hidden', 'true');
      const button = add('button', 'ticker-tape__pause', this);
      button.type = 'button';
      button.textContent = 'Pause';
      button.setAttribute('aria-pressed', 'false');
      button.setAttribute('aria-label', `Pause, ${label}`);
      button.onclick = () => { this.held = !this.held; button.setAttribute('aria-pressed', String(this.held)); this.run(); };
      this.view.onpointerenter = () => { this.hover = true; this.run(); };
      this.view.onpointerleave = () => { this.hover = false; this.run(); };
      this.view.onfocus = () => { this.focused = true; this.run(); };
      this.view.onblur = () => { this.focused = false; this.run(); };
      this.twin = instrument.twin(this, 8000);
      this.offset = 0;
      this.model = [];
      instrument.upgrade(this, 'items');
    }
    get max() { return Number(this.getAttribute('max')) || 30; }
    get items() { return this.model.map((i) => ({ ...i })); }
    set items(next) {
      const model = next.slice(-this.max).map((i) => this.check(i));
      this.model = model;
      this.list.textContent = '';
      model.forEach((i) => this.list.append(this.item(i)));
      this.offset = 0;
      this.fill();
    }
    push(raw) {
      const item = this.check(raw);
      this.model.push(item);
      this.list.append(this.item(item));
      while (this.model.length > this.max) {
        this.model.shift();
        const gone = this.list.firstElementChild;
        this.offset = Math.max(0, this.offset - gone.offsetWidth); // keep what is on screen still
        gone.remove();
      }
      this.fill();
      this.twin.say([TONES[item.tone]?.[1], item.text, item.value].filter(Boolean).join(' '));
    }
    check(item) {
      if (!item?.text) throw new RangeError('ticker-tape: an item needs text');
      if (item.tone !== undefined && !TONES[item.tone]) throw new RangeError(`ticker-tape: unknown tone "${item.tone}"`);
      return { ...item };
    }
    item({ text, value, tone }) {
      const li = document.createElement('li');
      li.className = 'ticker-tape__item';
      add('span', '', li).textContent = text;
      if (value === undefined && !tone) return li;
      const v = add('span', 'ticker-tape__value', li);
      if (tone) {
        li.dataset.tone = tone;
        const glyph = add('span', 'ticker-tape__glyph', v);
        glyph.textContent = TONES[tone][0];
        glyph.setAttribute('role', 'img');
        glyph.setAttribute('aria-label', TONES[tone][1]);
      }
      v.append(value === undefined ? '' : String(value));
      return li;
    }
    // loop only when the items are wider than the window
    fill() {
      const still = instrument.still(this);
      this.toggleAttribute('data-still', still);
      const loops = !still && this.list.scrollWidth > this.view.clientWidth;
      this.toggleAttribute('data-loops', loops);
      this.echo.replaceChildren(...(loops ? [...this.list.children].map((n) => n.cloneNode(true)) : []));
      if (!loops) this.offset = 0;
      this.place();
      this.run();
    }
    place() {
      const shown = instrument.stepped(this) ? Math.round(this.offset / 8) * 8 : this.offset;
      this.belt.style.translate = shown ? `${-shown}px` : '';
    }
    run() {
      cancelAnimationFrame(this.frame);
      this.frame = 0;
      if (!this.hasAttribute('data-loops') || this.held || this.hover || this.focused || !this.visible || document.hidden) return;
      const speed = Number(this.getAttribute('speed')) || 35;
      let last = performance.now();
      const step = (now) => {
        const width = this.list.offsetWidth;
        this.offset = (this.offset + speed * Math.min(0.1, Math.max(0, (now - last) / 1000))) % (width || 1);
        last = now;
        this.place();
        this.frame = requestAnimationFrame(step);
      };
      this.frame = requestAnimationFrame(step);
    }
  }
  customElements.define('ticker-tape', TickerTape);
})();
