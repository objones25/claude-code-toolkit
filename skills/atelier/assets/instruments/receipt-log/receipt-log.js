/* <receipt-log heading="Nightly eval, run 214">. el.push('text') or el.push({text, right, kind}), kind = item|note|rule|total|warn|bad.
   Needs ../../assets/instrument.js and receipt-log.css. */
(function () {
  const KINDS = ['item', 'note', 'rule', 'total', 'warn', 'bad'];
  const add = (tag, cls, parent) => { const n = document.createElement(tag); n.className = cls; parent.append(n); return n; };

  class ReceiptLog extends HTMLElement {
    connectedCallback() {
      if (this.list) return;
      this.classList.add('receipt-log');
      const window_ = add('div', 'receipt-log__window', this);
      this.scroller = window_;
      window_.tabIndex = 0;
      window_.setAttribute('role', 'group');
      const heading = this.getAttribute('heading') || 'Run log';
      window_.setAttribute('aria-label', heading);
      const paper = add('div', 'receipt-log__paper', window_);
      add('p', 'receipt-log__heading', paper).textContent = heading;
      this.list = add('ol', 'receipt-log__lines', paper);
      add('div', 'receipt-log__slot', this).setAttribute('aria-hidden', 'true');
      this.twin = instrument.twin(this, 3000);
      this.unsaid = 0;
    }
    get lines_max() { return Number(this.getAttribute('max')) || 200; }
    push(line) {
      if (!this.list) throw new Error('receipt-log: push() before the element is in the document');
      const { text = '', right = '', kind = 'item' } = typeof line === 'string' ? { text: line } : line;
      if (!KINDS.includes(kind)) throw new RangeError(`receipt-log: unknown kind "${kind}"`);
      const follow = this.scroller.scrollHeight - this.scroller.scrollTop - this.scroller.clientHeight < 40;
      const li = add('li', `receipt-log__line receipt-log__line--${kind}`, this.list);
      if (kind !== 'rule') {
        add('span', 'receipt-log__text', li).textContent = text;
        if (right) add('span', 'receipt-log__right', li).textContent = right;
      }
      while (this.list.children.length > this.lines_max) this.list.firstElementChild.remove();
      if (follow) this.scroller.scrollTop = this.scroller.scrollHeight;
      if (kind === 'rule') return;
      // announce once per window: the newest line, and how many it stands for
      this.unsaid++;
      const said = `${kind === 'bad' ? 'Failed: ' : kind === 'warn' ? 'Warning: ' : ''}${text} ${right}`;
      this.twin.say(this.unsaid > 1 ? `${this.unsaid} new lines, latest: ${said}` : said);
      if (!this.reset) this.reset = setTimeout(() => { this.unsaid = 0; this.reset = 0; }, 3000);
    }
    clear() { this.list.textContent = ''; }
  }
  customElements.define('receipt-log', ReceiptLog);
})();
