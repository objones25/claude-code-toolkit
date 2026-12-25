/* <type-specimen>: renders the specimen of the theme it sits in. Everything it states (family, px size,
   loaded weights, whether digits line up, characters per line) is read or measured from the page.
   Attributes: sample (the scale line), paragraph (the text set at the measure), compact (faces only). */
(function () {
  const ROLES = [['display', '--font-display', '--weight-display'], ['body', '--font-body', '--weight-body'], ['mono', '--font-mono', '--weight-body']];
  const STEPS = ['3xl', '2xl', 'xl', 'l', 'm', 's', 'xs'];
  const SAMPLE = 'Night shift log';
  const PARAGRAPH = 'The tide gauge at the north pier read 4.82 metres at 03:10, the highest figure since records moved to the new datum. Harbour staff closed the lower walkway, moved two pilot boats to the inner basin and rang the ferry company before the first sailing. By six the water had fallen back past the marks, leaving weed on the steps and a line of sand along the ticket office door.';
  const JAPANESE = '静かな朝、潮はゆっくり引いていく。桟橋の看板を書き直す。';

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = `type-specimen__${cls}`;
    if (text != null) n.textContent = text;
    return n;
  };
  const face = (n, role) => { n.style.fontFamily = `var(${role[1]})`; n.style.fontWeight = `var(${role[2]})`; return n; };
  const familyName = (stack) => stack.split(',')[0].replace(/["']/g, '').trim();
  const facesOf = (name) => [...document.fonts].filter((f) => f.family.replace(/["']/g, '') === name);
  const loadedWeights = (name) => [...new Set(facesOf(name).map((f) => f.weight.replace(' ', '–')))].sort(); // a variable face declares a range, "400 700"
  // does any declared subset of the family cover hiragana (U+3042)?
  const hasKana = (name) => facesOf(name).some((f) => f.unicodeRange.split(',').some((range) => {
    const [lo, hi = lo] = range.trim().slice(2).split('-');
    return parseInt(lo.replace(/\?/g, '0'), 16) <= 0x3042 && parseInt(hi.replace(/\?/g, 'F'), 16) >= 0x3042 && range.trim() !== 'U+0-10FFFF';
  }));

  customElements.define('type-specimen', class extends HTMLElement {
    connectedCallback() {
      this.classList.add('type-specimen');
      let queued = 0;
      this.again = () => { clearTimeout(queued); queued = setTimeout(() => this.render()); };
      this.themes = new MutationObserver(this.again);
      this.themes.observe(document.documentElement, { attributes: true, subtree: true, attributeFilter: ['data-theme'] });
      this.sizes = new ResizeObserver(() => { if (this.width !== this.clientWidth) this.again(); });
      this.sizes.observe(this);
      document.fonts.addEventListener('loadingdone', this.again);
      this.render();
    }

    disconnectedCallback() {
      this.themes.disconnect();
      this.sizes.disconnect();
      document.fonts.removeEventListener('loadingdone', this.again);
    }

    section(title) {
      const s = el('section', 'section');
      const body = el('div');
      s.append(el('h3', 'heading', title), body);
      this.append(s);
      return body;
    }

    render() {
      this.width = this.clientWidth;
      this.replaceChildren();
      const style = getComputedStyle(this);
      const compact = this.hasAttribute('compact');
      const family = (role) => familyName(style.getPropertyValue(role[1]));

      const faces = el('div', 'faces');
      this.section(compact ? this.getAttribute('label') || 'Faces' : 'Faces').append(faces);
      for (const role of ROLES) {
        const name = family(role);
        const weights = loadedWeights(name);
        const box = el('div');
        box.append(face(el('div', 'glyph', 'Rg&7'), role), face(el('p', 'family', name), role),
          el('div', 'meta', `${role[0]} · ${weights.length ? `weights ${weights.join(', ')}` : 'system font'}`),
          face(el('p', 'alphabet', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz 0123456789'), role));
        faces.append(box);
      }
      if (compact) return;

      const scale = this.section('Scale');
      for (const step of STEPS) {
        const row = el('div', 'step');
        const role = ROLES[['3xl', '2xl', 'xl'].includes(step) ? 0 : 1];
        const sample = face(el('span', 'sample', this.getAttribute('sample') || SAMPLE), role);
        sample.style.fontSize = `var(--text-${step})`;
        const meta = el('span', 'meta');
        row.append(meta, sample);
        scale.append(row);
        meta.textContent = `--text-${step} · ${Math.round(parseFloat(getComputedStyle(sample).fontSize) * 10) / 10}px`;
      }

      const weights = el('div', 'weights');
      this.section('Weights').append(weights);
      for (const [token, label] of [['--weight-body', 'body'], ['--weight-strong', 'strong'], ['--weight-display', 'display']]) {
        const box = el('div');
        const word = face(el('div', '', 'Tidewater'), ROLES[label === 'display' ? 0 : 1]);
        word.style.fontWeight = `var(${token})`;
        box.append(word, el('span', 'meta', `${label} ${style.getPropertyValue(token).trim()}`));
        weights.append(box);
      }

      const numerals = el('div', 'numerals');
      this.section('Numerals').append(numerals);
      for (const role of ROLES) {
        const box = el('div');
        box.dataset.role = role[0];
        const pair = el('div', 'pair');
        const columns = ['tabular-nums', 'proportional-nums'].map((variant) => {
          const col = face(el('div', 'digits'), role);
          col.style.fontVariantNumeric = variant;
          col.append(...['111,111', '808,808', '4,207'].map((t) => el('span', '', t)));
          pair.append(col);
          return col;
        });
        const note = el('div', 'meta');
        box.append(pair, note);
        numerals.append(box);
        const [ones, eights] = columns[0].children;
        const tabular = Math.abs(ones.getBoundingClientRect().width - eights.getBoundingClientRect().width) < 0.5;
        box.dataset.tabular = tabular;
        note.textContent = `${role[0]}: left asks for tabular, right for proportional. ${tabular ? 'Digits line up on the left.' : 'This font cannot line digits up; set data in the mono face.'}`;
      }

      const measure = this.section('Measure');
      const text = face(el('p', 'measure', this.getAttribute('paragraph') || PARAGRAPH), ROLES[1]);
      text.lang = 'en';
      const note = el('div', 'meta');
      note.dataset.cpl = '';
      measure.append(text, note);
      const range = document.createRange();
      range.selectNodeContents(text);
      const lines = new Set([...range.getClientRects()].map((r) => Math.round(r.top))).size;
      // the last line is partial, so count it as half
      const cpl = Math.round(text.textContent.length / Math.max(1, lines - 0.5));
      note.dataset.cpl = cpl;
      note.textContent = `about ${cpl} characters per line · leading ${style.getPropertyValue('--leading').trim()}`;

      const kana = ROLES.slice(0, 2).filter((role) => hasKana(family(role)));
      if (kana.length) {
        const japanese = this.section('Japanese');
        for (const role of kana) {
          const line = face(el('p', 'japanese', JAPANESE), role);
          line.lang = 'ja';
          japanese.append(line, el('div', 'meta', `${family(role)} (${role[0]})`));
        }
      }
    }
  });
})();
