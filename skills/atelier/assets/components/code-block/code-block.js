/* <code-block filename="deploy.sh" tabs-key="os"> <pre data-lang="macOS" data-prompt="$"><code>$ fly deploy</code></pre> ... </code-block>
   Adds the filename header, language tabs and a copy button. Blocks with the same tabs-key switch together
   and remember the choice. Put command output in <samp>: it is shown but not copied.
   codeBlock.copyText(pre, prompt) -> the string the button copies. */
(function () {
  const EVENT = 'code-block:lang';
  const COPIED_MS = 2000;
  let serial = 0;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

  function copyText(pre, prompt) {
    const copy = pre.cloneNode(true);
    for (const out of copy.querySelectorAll('samp')) out.remove();
    let text = copy.textContent;
    if (prompt) text = text.replace(new RegExp(`^[ \\t]*${escape(prompt)} `, 'gm'), '');
    return text.replace(/\n+$/, '');
  }

  // Wraps each leading prompt so it can be dimmed and left out of a hand selection too.
  function markPrompts(pre, prompt) {
    const walk = document.createTreeWalker(pre, NodeFilter.SHOW_TEXT);
    const nodes = [];
    for (let node; (node = walk.nextNode());) nodes.push(node);
    let lineStart = true;
    for (const node of nodes) {
      const text = node.data;
      if (!node.parentElement.closest('samp')) {
        const parts = text.split(new RegExp(`(${escape(prompt)} )`));
        let before = '';
        const out = parts.map((part, i) => {
          const atStart = before === '' ? lineStart : /\n[ \t]*$/.test(before) || (lineStart && /^[ \t]*$/.test(before));
          before += part;
          return i % 2 && atStart ? el('span', 'code-block__prompt', part) : part;
        });
        if (out.some((p) => typeof p !== 'string')) node.replaceWith(...out);
      }
      if (text) lineStart = text.endsWith('\n');
    }
  }

  // The choice is a convenience: a browser with storage blocked still switches tabs.
  const stored = (key) => { try { return localStorage.getItem(`code-block:${key}`); } catch (e) { console.warn('code-block:', e.message); return null; } };
  const store = (key, lang) => { try { localStorage.setItem(`code-block:${key}`, lang); } catch (e) { console.warn('code-block:', e.message); } };

  class CodeBlock extends HTMLElement {
    connectedCallback() {
      // children are not parsed yet when the script is loaded in <head>
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => this.isConnected && this.connectedCallback(), { once: true });
      else {
        if (!this.pres) this.build();
        document.addEventListener(EVENT, this.follow);
        if (this.key && this.tabs) this.show(stored(this.key));
      }
    }

    disconnectedCallback() { document.removeEventListener(EVENT, this.follow); clearTimeout(this.timer); }

    build() {
      this.pres = [...this.querySelectorAll(':scope > pre')];
      if (!this.pres.length) throw new TypeError('code-block: needs at least one <pre>');
      const id = `code-block-${++serial}`;
      const name = this.getAttribute('filename');
      this.key = this.getAttribute('tabs-key');
      this.follow = (e) => { if (e.detail.key === this.key && this.tabs) this.show(e.detail.lang); };
      this.setAttribute('role', 'group');
      this.setAttribute('aria-label', name || 'Code');

      const bar = el('div', 'code-block__bar');
      bar.append(el('span', 'code-block__name', name || ''));
      if (this.pres.length > 1) {
        if (this.pres.some((p) => !p.dataset.lang)) throw new TypeError('code-block: every <pre> needs data-lang when there are several');
        this.tabs = el('div', 'code-block__tabs');
        this.tabs.setAttribute('role', 'tablist');
        this.tabs.setAttribute('aria-label', 'Language');
        this.pres.forEach((pre, i) => {
          const tab = el('button', 'code-block__tab', pre.dataset.lang);
          tab.type = 'button';
          tab.id = `${id}-tab-${i}`;
          tab.setAttribute('role', 'tab');
          tab.setAttribute('aria-controls', `${id}-panel-${i}`);
          tab.addEventListener('click', () => this.choose(pre.dataset.lang));
          this.tabs.append(tab);
          pre.id = `${id}-panel-${i}`;
          pre.setAttribute('role', 'tabpanel');
          pre.setAttribute('aria-labelledby', tab.id);
        });
        this.tabs.addEventListener('keydown', (e) => {
          const all = [...this.tabs.children], at = all.indexOf(e.target);
          const to = { ArrowLeft: at - 1, ArrowRight: at + 1, Home: 0, End: all.length - 1 }[e.key];
          if (to === undefined) return;
          e.preventDefault();
          const tab = all[(to + all.length) % all.length];
          tab.focus();
          this.choose(tab.textContent);
        });
        bar.append(this.tabs);
      } else {
        this.pres[0].setAttribute('role', 'region');
        this.pres[0].setAttribute('aria-label', name || 'Code');
      }
      this.button = el('button', 'code-block__copy', 'Copy');
      this.button.type = 'button';
      this.button.addEventListener('click', () => this.copy());
      bar.append(this.button);
      this.status = el('div', 'code-block__status');
      this.status.setAttribute('role', 'status');
      for (const pre of this.pres) {
        pre.tabIndex = 0; // long lines scroll sideways
        if (pre.dataset.prompt) markPrompts(pre, pre.dataset.prompt);
      }
      this.prepend(bar);
      this.append(this.status);
      if (this.tabs) this.show(this.pres[0].dataset.lang);
    }

    show(lang) {
      if (!this.pres.some((p) => p.dataset.lang === lang)) return;
      this.pres.forEach((pre, i) => {
        const on = pre.dataset.lang === lang;
        pre.hidden = !on;
        this.tabs.children[i].setAttribute('aria-selected', String(on));
        this.tabs.children[i].tabIndex = on ? 0 : -1;
      });
    }

    choose(lang) {
      const top = this.getBoundingClientRect().top;
      this.show(lang);
      if (!this.key) return;
      store(this.key, lang);
      document.dispatchEvent(new CustomEvent(EVENT, { detail: { key: this.key, lang } }));
      // blocks above may have changed height; keep the one being used where it was
      scrollBy({ top: this.getBoundingClientRect().top - top, behavior: 'instant' });
    }

    async copy() {
      const pre = this.pres.find((p) => !p.hidden);
      clearTimeout(this.timer);
      try {
        await navigator.clipboard.writeText(copyText(pre, pre.dataset.prompt));
        delete this.status.dataset.failed;
        this.status.textContent = 'Copied to clipboard';
        this.button.textContent = 'Copied';
        this.timer = setTimeout(() => { this.button.textContent = 'Copy'; this.status.textContent = ''; }, COPIED_MS);
      } catch (error) {
        // no clipboard on plain http, or permission refused: hand the text to the reader instead
        console.warn('code-block: copy failed:', error.message);
        getSelection().selectAllChildren(pre);
        this.button.textContent = 'Copy';
        this.status.dataset.failed = '';
        this.status.textContent = 'Could not reach the clipboard. The code is selected: press Ctrl+C or ⌘C.';
      }
    }
  }
  window.codeBlock = { copyText };
  customElements.define('code-block', CodeBlock);
})();
