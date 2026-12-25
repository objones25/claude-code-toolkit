/* <cite-box label="Cite this dataset"> <p data-format="APA">…</p> <pre data-format="BibTeX">…</pre> </cite-box>
   The author writes every citation; the element only adds a name and a copy button to each.
   citeBox.text(entry) -> the string the button copies. */
(function () {
  const COPIED_MS = 2000;
  const el = (tag, cls, text) => Object.assign(document.createElement(tag), { className: cls, textContent: text ?? '' });

  // prose is copied as it reads on screen; <pre> (BibTeX, RIS) keeps its lines
  const text = (entry) => (entry.tagName === 'PRE' ? entry.textContent.replace(/^\n+|\s+$/g, '') : entry.textContent.replace(/[ \t\n\r]+/g, ' ').trim());

  class CiteBox extends HTMLElement {
    connectedCallback() {
      // children are not parsed yet when the script is loaded in <head>
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => this.isConnected && this.connectedCallback(), { once: true });
      else if (!this.status) this.build();
    }

    disconnectedCallback() { clearTimeout(this.timer); }

    build() {
      const entries = [...this.querySelectorAll(':scope > *')];
      if (!entries.length) throw new TypeError('cite-box: needs at least one citation');
      for (const entry of entries) if (!entry.dataset.format || !text(entry)) throw new TypeError('cite-box: every child needs data-format and a citation');
      this.setAttribute('role', 'group');
      this.setAttribute('aria-label', this.getAttribute('label') || 'Cite this');
      this.status = el('div', 'cite-box__status');
      this.status.setAttribute('role', 'status');
      for (const entry of entries) {
        const name = entry.dataset.format;
        const bar = el('div', 'cite-box__bar');
        const button = el('button', 'cite-box__copy', 'Copy');
        button.type = 'button';
        button.setAttribute('aria-label', `Copy ${name} citation`);
        button.addEventListener('click', () => this.copy(entry, button));
        bar.append(el('span', 'cite-box__format', name), button);
        entry.before(bar);
      }
      this.append(this.status);
    }

    async copy(entry, button) {
      clearTimeout(this.timer);
      this.querySelectorAll('.cite-box__copy').forEach((b) => { b.textContent = 'Copy'; });
      try {
        await navigator.clipboard.writeText(text(entry));
        delete this.status.dataset.failed;
        this.status.textContent = `${entry.dataset.format} citation copied`;
        button.textContent = 'Copied';
        this.timer = setTimeout(() => { button.textContent = 'Copy'; this.status.textContent = ''; }, COPIED_MS);
      } catch (error) {
        // no clipboard on plain http, or permission refused: hand the text to the reader instead
        console.warn('cite-box: copy failed:', error.message);
        getSelection().selectAllChildren(entry);
        this.status.dataset.failed = '';
        this.status.textContent = `Could not reach the clipboard. The ${entry.dataset.format} citation is selected: press Ctrl+C or ⌘C.`;
      }
    }
  }
  window.citeBox = { text };
  customElements.define('cite-box', CiteBox);
})();
