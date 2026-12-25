/* <figure-words>: words in the prose and marks in a figure share a data-part value. Each part gets one of four
   keys (colour plus line style); pointing at or focusing either side highlights both.
   Inside the element, anything with data-part inside an <svg> or [data-figure] is a mark; the rest are words.
   A mark's data-label is its spoken description. */
(function (g) {
  const STYLES = ['solid', 'dashed', 'dotted', 'double'];
  const SHAPE = ['solid', 'dashed', 'dotted', 'dash-dot'];

  /* part -> 1..4 in order of first appearance */
  const keys = (parts) => {
    const out = new Map();
    for (const p of parts) if (!out.has(p)) out.set(p, out.size + 1);
    if (out.size > STYLES.length) throw new RangeError(`figure-words: ${out.size} parts; ${STYLES.length} at most per figure`);
    return out;
  };
  g.figureWords = { keys };
  if (!g.customElements) return;

  let ids = 0;
  customElements.define('figure-words', class extends HTMLElement {
    connectedCallback() {
      // children are not parsed yet when a classic script sits above the markup
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => this.setUp(), { once: true });
      else this.setUp();
    }

    setUp() {
      if (this.ready) return;
      this.ready = true;
      this.classList.add('figure-words');
      const all = [...this.querySelectorAll('[data-part]')];
      const isMark = (el) => Boolean(el.closest('svg, [data-figure]'));
      const map = keys(all.map((el) => el.dataset.part));
      const marks = all.filter(isMark), words = all.filter((el) => !isMark(el));
      for (const [part] of map) {
        if (!marks.some((m) => m.dataset.part === part) || !words.some((w) => w.dataset.part === part))
          throw new Error(`figure-words: part "${part}" needs both a word and a mark`);
      }
      for (const el of all) {
        el.dataset.key = map.get(el.dataset.part);
        el.setAttribute('tabindex', '0');
      }
      for (const [part, key] of map) {
        const mark = marks.find((m) => m.dataset.part === part);
        const label = mark.dataset.label || `the ${SHAPE[key - 1]} line in the figure`;
        const note = document.createElement('span');
        note.id = `figure-words-${++ids}`;
        note.className = 'figure-words__sr';
        note.hidden = true; // still read through aria-describedby
        note.textContent = label;
        this.append(note);
        for (const w of words.filter((x) => x.dataset.part === part)) w.setAttribute('aria-describedby', note.id);
        for (const m of marks.filter((x) => x.dataset.part === part)) {
          if (!m.hasAttribute('role')) m.setAttribute('role', 'img');
          if (!m.hasAttribute('aria-label')) m.setAttribute('aria-label', label);
        }
      }

      const light = (part) => {
        this.toggleAttribute('data-engaged', part !== null);
        for (const el of all) el.toggleAttribute('data-active', el.dataset.part === part);
      };
      const partOf = (node) => node?.closest?.('[data-part]')?.dataset.part ?? null;
      const focused = () => (this.contains(document.activeElement) ? partOf(document.activeElement) : null);
      this.addEventListener('pointerover', (e) => light(partOf(e.target) ?? focused()));
      this.addEventListener('pointerleave', () => light(focused()));
      this.addEventListener('focusin', (e) => light(partOf(e.target)));
      this.addEventListener('focusout', (e) => { if (!this.contains(e.relatedTarget)) light(null); });
      this.addEventListener('keydown', (e) => { if (e.key === 'Escape') light(null); });
    }
  });
})(globalThis);
