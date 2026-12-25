/* <type-tester label="Headline">Starting text</type-tester>: try the theme's faces on your own words.
   The sibling of <type-specimen>, which shows; this one is for setting. Controls come from what the loaded
   face offers: weight and width from its declared ranges, features only if they change the sample.
   Attributes: label, face (display | body | mono), size (px), axes ("opsz 9 144, GRAD -50 100"), features ("zero ss01"). */
(function (g) {
  const range = (text) => String(text).split(' ').map((w) => ({ normal: 400, bold: 700 }[w] ?? parseFloat(w)));

  /* what the FontFace entries of one family declare */
  const axes = (faces) => {
    const weights = new Set();
    let wght = null, wdth = null;
    for (const f of faces) {
      if (f.style !== 'normal') continue;
      const [lo, hi] = range(f.weight);
      if (hi > lo) wght = [Math.min(lo, wght?.[0] ?? lo), Math.max(hi, wght?.[1] ?? hi)];
      else weights.add(lo);
      const [a, b] = range(f.stretch === 'normal' ? '100%' : f.stretch);
      if (b > a) wdth = [Math.min(a, wdth?.[0] ?? a), Math.max(b, wdth?.[1] ?? b)];
    }
    return { weights: wght ? [] : [...weights].sort((a, b) => a - b), wght, wdth };
  };

  const settings = (on) => Object.entries(on).map(([tag, value]) => `"${tag}" ${Number(value)}`).join(', ') || 'normal';

  /* axes a FontFace cannot report, stated by whoever chose the font */
  const declaredAxes = (text) => (text ? text.split(',').map((part) => {
    const [tag, min, max, ...rest] = part.trim().split(/\s+/);
    if (tag?.length !== 4 || rest.length || !(Number(max) > Number(min))) throw new TypeError(`type-tester: axes is "tag min max", got "${part.trim()}"`);
    return [tag, Number(min), Number(max)];
  }) : []);

  g.typeTester = { axes, settings, declaredAxes };
  if (!g.customElements) return;

  const FACES = { display: 'Display', body: 'Body', mono: 'Mono' };
  /* tag: label, on unless switched off, and a string it would change */
  const FEATURES = {
    liga: ['Ligatures', true, 'ffi fl fi ft Th'],
    dlig: ['Rare ligatures', false, 'ct st sp Th Qu'],
    kern: ['Kerning', true, 'AVATAR Type Wave.'],
    tnum: ['Tabular figures', false, '1111111 4747'],
    onum: ['Oldstyle figures', false, '0123456789 1111'],
    zero: ['Slashed zero', false, '000000'],
    frac: ['Fractions', false, '1/2 3/4 11/16'],
    case: ['Case-sensitive forms', false, '(H-I) [H] {H} @H'],
    ss01: ['Stylistic set 1', false, 'aagtyRQ 1679'],
  };
  const FEATURE_TAGS = Object.keys(FEATURES);
  let ids = 0;

  const el = (tag, cls, text, parent) => {
    const n = document.createElement(tag);
    if (cls) n.className = `type-tester__${cls}`;
    if (text != null) n.textContent = text;
    parent?.append(n);
    return n;
  };

  customElements.define('type-tester', class extends HTMLElement {
    connectedCallback() {
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => this.setUp(), { once: true });
      else this.setUp();
    }

    setUp() {
      if (!this.isConnected) return;
      if (!this.text) this.build();
      this.again = () => { clearTimeout(this.queued); this.queued = setTimeout(() => this.sync()); };
      this.themes = new MutationObserver(this.again);
      this.themes.observe(document.documentElement, { attributes: true, subtree: true, attributeFilter: ['data-theme'] });
      this.sizes = new ResizeObserver(() => { if (this.width !== this.clientWidth) this.grow(); });
      this.sizes.observe(this);
      document.fonts.addEventListener('loadingdone', this.again);
      document.fonts.ready.then(this.again);
      this.again();
    }

    disconnectedCallback() {
      this.themes?.disconnect();
      this.sizes?.disconnect();
      document.fonts.removeEventListener('loadingdone', this.again);
    }

    build() {
      const id = `type-tester-${++ids}`;
      const start = this.textContent.trim().replace(/\s+/g, ' ') || 'Night shift log';
      const label = this.getAttribute('label') || 'Sample text';
      this.on = {};
      this.values = {};
      this.classList.add('type-tester');
      this.replaceChildren();
      const head = el('label', 'label', label, this);
      head.htmlFor = id;
      this.text = el('textarea', 'sample', null, this);
      this.text.id = id;
      this.text.rows = 1;
      this.text.value = start;
      this.text.spellcheck = false;
      this.text.addEventListener('input', () => this.apply());

      this.controls = el('div', 'controls', null, this);
      const faceRow = el('label', 'control', null, this.controls);
      el('span', 'name', 'Face', faceRow);
      this.face = el('select', 'select', null, faceRow);
      for (const [value, name] of Object.entries(FACES)) this.face.add(new Option(name, value));
      this.face.value = this.getAttribute('face') || 'display';
      if (!this.face.value) throw new TypeError('type-tester: face is display, body or mono');
      this.face.addEventListener('change', () => this.sync());

      // a narrow host starts smaller, so a headline does not arrive as one word a line
      this.slider('size', 'Size', 12, 160, 1, Math.min(Number(this.getAttribute('size') ?? 56), this.clientWidth > 0 ? Math.max(24, Math.round(this.clientWidth / 7)) : Infinity), (v) => `${v} px`);
      this.slider('leading', 'Leading', 0.8, 2, 0.05, 1.15, (v) => v.toFixed(2));
      this.slider('tracking', 'Tracking', -0.08, 0.2, 0.005, 0, (v) => `${v.toFixed(3)} em`);
      this.variable = el('div', 'group', null, this.controls);
      this.features = el('fieldset', 'features', null, this);
      this.status = el('p', 'status', null, this);
      this.probe = el('span', 'probe', null, this);
      this.probe.setAttribute('aria-hidden', 'true');
    }

    slider(key, name, min, max, step, start, format, parent = this.controls) {
      const row = el('label', 'control', null, parent);
      const head = el('span', 'name', name, row);
      const out = el('output', 'value', null, head);
      const input = el('input', 'range', null, row);
      Object.assign(input, { type: 'range', min, max, step });
      input.value = this.values[key] ?? start;
      const show = () => {
        this.values[key] = Number(input.value);
        out.textContent = format(this.values[key]);
        input.setAttribute('aria-valuetext', out.textContent);
      };
      input.addEventListener('input', () => { show(); this.apply(); });
      show();
      return input;
    }

    /* rebuild what depends on the face; the text and the slider positions stay */
    sync() {
      const style = getComputedStyle(this);
      const role = this.face.value;
      const stack = style.getPropertyValue(`--font-${role}`);
      this.family = stack.split(',')[0].replace(/["']/g, '').trim();
      const faces = [...document.fonts].filter((f) => f.family.replace(/["']/g, '') === this.family);
      const found = axes(faces);
      this.text.style.fontFamily = this.probe.style.fontFamily = `var(--font-${role})`;
      const weight = parseFloat(style.getPropertyValue(role === 'display' ? '--weight-display' : '--weight-body')) || 400;

      // rebuild only when what is on offer changes, so a focused slider is not replaced under the reader
      const extra = declaredAxes(this.getAttribute('axes'));
      // optical size changes widths, so like a feature it is offered only when this face answers it
      const answers = extra.filter(([tag, min, max]) => tag !== 'opsz' || this.changes('fontVariationSettings', `"opsz" ${min}`, `"opsz" ${max}`, 'Hamburgefonstiv 0123'));
      const offer = JSON.stringify([this.family, found, answers]);
      if (offer !== this.offer) {
        this.offer = offer;
        this.variable.replaceChildren();
        this.weight = null;
        if (found.wght) this.weight = this.slider('wght', 'Weight', ...found.wght, 1, weight, String, this.variable);
        else if (found.weights.length > 1) {
          const row = el('label', 'control', null, this.variable);
          el('span', 'name', 'Weight', row);
          this.weight = el('select', 'select', null, row);
          for (const w of found.weights) this.weight.add(new Option(String(w), String(w)));
          this.weight.value = String(found.weights.reduce((a, b) => (Math.abs(b - weight) < Math.abs(a - weight) ? b : a)));
          this.weight.addEventListener('change', () => this.apply());
        }
        this.width_ = found.wdth ? this.slider('wdth', 'Width', ...found.wdth, 1, 100, (v) => `${v}%`, this.variable) : null;
        this.extra = answers.map(([tag, min, max]) => [tag, this.slider(tag, tag === 'opsz' ? 'Optical size' : tag, min, max, 1, Math.min(max, Math.max(min, tag === 'opsz' ? this.values.size : 0)), String, this.variable)]);
      }
      this.syncFeatures();
      const has = [found.wght && `weight ${found.wght.join(' to ')}`, found.wdth && `width ${found.wdth.join(' to ')}%`].filter(Boolean);
      const cuts = found.weights.length ? `weights ${found.weights.join(', ')}` : 'system font';
      this.status.textContent = `${this.family}: ${has.length ? has.join(', ') : cuts}. ${this.features.childElementCount > 1 ? '' : 'No switchable features found in this face.'}`.trim();
      this.apply();
    }

    /* does switching one CSS property between two values change the width of the sample? */
    changes(property, a, b, sample) {
      const widthAt = (value) => { this.probe.style[property] = value; return this.probe.getBoundingClientRect().width; };
      this.probe.textContent = sample;
      const differs = Math.abs(widthAt(a) - widthAt(b)) > 0.5;
      this.probe.style[property] = '';
      this.probe.textContent = '';
      return differs;
    }

    /* shortcut: a feature shows if it changes the advance width of its test string, so one that only redraws
       glyphs (many slashed zeros) is missed; list it in the `features` attribute. */
    syncFeatures() {
      const forced = (this.getAttribute('features') || '').split(/\s+/).filter(Boolean);
      const unknown = forced.find((tag) => !FEATURE_TAGS.includes(tag));
      if (unknown) throw new TypeError(`type-tester: no toggle for feature "${unknown}"`);
      const shown = FEATURE_TAGS.filter((tag) => forced.includes(tag) || this.changes('fontFeatureSettings', `"${tag}" 1`, `"${tag}" 0`, FEATURES[tag][2]));
      if (shown.join() === this.shown) return;
      this.shown = shown.join();
      this.features.replaceChildren();
      this.features.hidden = !shown.length;
      el('legend', 'name', 'OpenType features', this.features);
      for (const tag of shown) {
        const [name, on] = FEATURES[tag];
        const row = el('label', 'feature', null, this.features);
        const box = el('input', null, null, row);
        box.type = 'checkbox';
        box.value = tag;
        box.checked = this.on[tag] ?? on;
        row.append(` ${name} `);
        el('code', 'tag', tag, row);
        box.addEventListener('change', () => { this.on[tag] = box.checked; this.apply(); });
      }
    }

    apply() {
      const s = this.text.style, { size, leading, tracking, wght, wdth } = this.values;
      s.fontSize = `${size}px`;
      s.lineHeight = leading;
      s.letterSpacing = `${tracking}em`;
      s.fontWeight = this.weight ? (this.weight.tagName === 'SELECT' ? this.weight.value : wght) : '';
      s.fontStretch = this.width_ ? `${wdth}%` : '';
      s.fontVariationSettings = this.extra?.length ? this.extra.map(([tag]) => `"${tag}" ${this.values[tag]}`).join(', ') : '';
      s.fontFeatureSettings = settings(Object.fromEntries([...this.features.querySelectorAll('input')].map((b) => [b.value, b.checked])));
      this.grow();
    }

    /* the box is as tall as its text: nothing is typed out of sight */
    grow() {
      this.width = this.clientWidth;
      this.text.style.height = 'auto';
      this.text.style.height = `${this.text.scrollHeight}px`;
    }
  });
})(globalThis);
