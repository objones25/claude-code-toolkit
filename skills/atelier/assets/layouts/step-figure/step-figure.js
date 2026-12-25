/* <step-figure label="…" [layout="scrolly"]> with children [data-step="short name"], each holding one [data-art] and its text.
   Buttons and a scrubber move through the states; nothing plays by itself.
   scrolly: the figure sticks while the text scrolls; narrow or reduced motion falls back to plain sequential steps. */
(function (g) {
  const api = {
    STICK_MIN_PX: 720,
    go(index, count, to) {
      const next = to === 'next' ? index + 1 : to === 'prev' ? index - 1 : Number(to);
      if (!Number.isInteger(next)) throw new TypeError(`step-figure: cannot go to ${to}`);
      return Math.max(0, Math.min(count - 1, next));
    },
    mode({ layout, width, reducedMotion }) {
      if (layout !== 'scrolly') return 'steps';
      return !reducedMotion && width >= api.STICK_MIN_PX ? 'scrolly' : 'plain';
    },
  };
  g.stepFigure = api;
  if (!g.customElements) return;

  const el = (tag, attrs, parent, text) => {
    const node = document.createElement(tag);
    for (const [k, val] of Object.entries(attrs)) node.setAttribute(k, val);
    if (text !== undefined) node.textContent = text;
    parent?.append(node);
    return node;
  };

  customElements.define('step-figure', class extends HTMLElement {
    #index = 0;
    connectedCallback() {
      // from a script in head the element is upgraded before its steps are parsed
      if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', () => this.isConnected && this.connectedCallback(), { once: true }); return; }
      if (!this.steps) this.#build();
      this.motion = matchMedia('(prefers-reduced-motion: reduce)');
      this.onMotion = () => this.#layout();
      this.motion.addEventListener('change', this.onMotion);
      this.resize = new ResizeObserver(() => { cancelAnimationFrame(this.frame); this.frame = requestAnimationFrame(() => this.#layout()); });
      this.resize.observe(this);
      this.#layout();
    }
    disconnectedCallback() {
      this.motion?.removeEventListener('change', this.onMotion);
      this.resize?.disconnect();
      this.seen?.disconnect();
      cancelAnimationFrame(this.frame);
      this.mode = undefined;
    }
    get index() { return this.#index; }
    set index(to) { this.#show(api.go(this.#index, this.steps.length, to)); }

    #build() {
      this.steps = [...this.querySelectorAll(':scope > [data-step]')];
      if (this.steps.length < 2 || this.steps.length > 30) throw new RangeError('step-figure: 2 to 30 [data-step] children');
      this.arts = this.steps.map((s) => {
        const art = s.querySelector(':scope > [data-art]');
        if (!art) throw new TypeError(`step-figure: step "${s.dataset.step}" has no [data-art] child`);
        return art;
      });
      if (!this.hasAttribute('role')) this.setAttribute('role', 'group');
      this.setAttribute('aria-label', this.getAttribute('label') || 'Steps');
      this.stage = el('div', { class: 'step-figure__stage' });
      this.controls = el('div', { class: 'step-figure__controls' });
      this.prev = el('button', { type: 'button', class: 'step-figure__button' }, this.controls, 'Previous');
      this.range = el('input', { type: 'range', class: 'step-figure__range', min: 0, max: this.steps.length - 1, step: 1, value: 0, 'aria-label': 'Step' }, this.controls);
      this.next = el('button', { type: 'button', class: 'step-figure__button' }, this.controls, 'Next');
      this.count = el('span', { class: 'step-figure__count', 'aria-hidden': 'true' }, this.controls);
      this.status = el('p', { class: 'step-figure__sr', role: 'status' });
      this.append(this.controls, this.status);
      this.prev.addEventListener('click', () => this.#user('prev'));
      this.next.addEventListener('click', () => this.#user('next'));
      this.range.addEventListener('input', () => this.#user(this.range.value));
    }

    #user(to) {
      const next = api.go(this.#index, this.steps.length, to);
      if (next === this.#index) return this.#show(next);
      this.#show(next);
      // scrolly: the step's own text is what gets read, so bring it on screen
      if (this.mode === 'scrolly') this.steps[next].scrollIntoView({ block: 'center', behavior: 'instant' });
      const step = this.steps[next];
      this.status.textContent = `Step ${next + 1} of ${this.steps.length}: ${[...step.children].filter((c) => c !== this.arts[next]).map((c) => c.textContent.trim()).join(' ')}`;
    }

    #layout() {
      const mode = api.mode({ layout: this.getAttribute('layout'), width: this.clientWidth, reducedMotion: this.motion.matches });
      if (mode === this.mode) return;
      this.mode = mode;
      this.seen?.disconnect();
      // put every figure back before rearranging
      this.arts.forEach((art, i) => this.steps[i].prepend(art));
      this.stage.remove();
      this.dataset.mode = mode;
      this.controls.hidden = mode === 'plain';
      if (mode === 'scrolly') {
        this.stage.append(...this.arts, this.controls);
        this.stage.style.gridRow = `1 / span ${this.steps.length}`;
        this.prepend(this.stage);
        this.seen = new IntersectionObserver((entries) => {
          for (const e of entries) if (e.isIntersecting) this.#show(this.steps.indexOf(e.target));
        }, { rootMargin: '-50% 0px -50% 0px' });
        this.steps.forEach((s) => this.seen.observe(s));
      } else this.insertBefore(this.controls, this.status);
      this.#show(this.#index);
    }

    #show(i) {
      const changed = i !== this.#index;
      this.#index = i;
      this.steps.forEach((s, k) => {
        s.toggleAttribute('data-current', k === i);
        this.arts[k].toggleAttribute('data-current', k === i);
      });
      this.range.value = i;
      this.range.setAttribute('aria-valuetext', `${i + 1} of ${this.steps.length}: ${this.steps[i].dataset.step}`);
      this.count.textContent = `${i + 1} / ${this.steps.length}`;
      // aria-disabled, not disabled: a disabled button would drop keyboard focus
      this.prev.setAttribute('aria-disabled', i === 0);
      this.next.setAttribute('aria-disabled', i === this.steps.length - 1);
      if (changed) this.dispatchEvent(new CustomEvent('step', { detail: { index: i }, bubbles: true }));
    }
  });
})(globalThis);
