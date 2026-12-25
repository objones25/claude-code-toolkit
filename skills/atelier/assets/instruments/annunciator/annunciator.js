/* <annunciator-panel label="Cold room" lamps="door:Door open:warn,temp:Temperature high:bad">
   el.set('temp', true) reports the condition; a lamp latches until el.acknowledge('temp') or a click.
   'acknowledge' event detail = {ids} (user clicks only). Needs ../../assets/instrument.js and annunciator.css. */
(function () {
  const WORDS = { normal: 'normal', new: 'new', acked: 'acknowledged', cleared: 'cleared, not seen' };
  // the alarm sequence: a condition that came and went still waits to be seen
  const NEXT = {
    trip: { normal: 'new', cleared: 'new', new: 'new', acked: 'acked' },
    clear: { normal: 'normal', new: 'cleared', cleared: 'cleared', acked: 'normal' },
    ack: { normal: 'normal', new: 'acked', cleared: 'normal', acked: 'acked' },
  };
  const add = (tag, cls, parent) => { const n = document.createElement(tag); n.className = cls; parent.append(n); return n; };

  class AnnunciatorPanel extends HTMLElement {
    connectedCallback() {
      if (this.lamps) return;
      this.classList.add('annunciator');
      const label = this.getAttribute('label') || 'Alarms';
      this.setAttribute('role', 'group');
      this.setAttribute('aria-label', label);
      const head = add('div', 'annunciator__head', this);
      add('span', 'annunciator__label', head).textContent = label;
      this.summary = add('span', 'annunciator__summary', head);
      this.all = add('button', 'annunciator__all', head);
      this.all.type = 'button';
      this.all.textContent = 'Acknowledge all';
      this.all.onclick = () => this.seen([...this.lamps.keys()]);
      const grid = add('div', 'annunciator__grid', this);
      this.lamps = new Map();
      for (const spec of (this.getAttribute('lamps') || '').split(',').filter((s) => s.trim())) {
        const [id, name = id, tone = 'bad'] = spec.split(':').map((s) => s.trim());
        if (!['warn', 'bad'].includes(tone) || this.lamps.has(id)) throw new RangeError(`annunciator-panel: bad lamp "${spec}"`);
        const button = add('button', `annunciator__lamp annunciator__lamp--${tone}`, grid);
        button.type = 'button';
        add('span', 'annunciator__name', button).textContent = name;
        const word = add('span', 'annunciator__state', button);
        const hint = add('span', 'annunciator__hint', button);
        button.onclick = () => this.seen([id]);
        this.lamps.set(id, { button, word, hint, name, state: 'normal' });
      }
      if (!this.lamps.size) throw new Error('annunciator-panel: the lamps attribute is required');
      this.twin = instrument.twin(this, 2000);
      this.pending = new Set();
      this.paint();
      window.atelier?.onTheme(() => this.paint());
    }
    lamp(id) {
      const lamp = this.lamps.get(id);
      if (!lamp) throw new RangeError(`annunciator-panel: no lamp "${id}"`);
      return lamp;
    }
    get state() { return Object.fromEntries([...this.lamps].map(([id, l]) => [id, l.state])); }
    set(id, active) {
      const lamp = this.lamp(id), was = lamp.state;
      lamp.state = NEXT[active ? 'trip' : 'clear'][was];
      if (lamp.state === was) return;
      this.pending.add(lamp);
      this.paint();
      this.twin.say([...this.pending].map((l) => `${l.name}: ${WORDS[l.state]}`).join(', '));
      clearTimeout(this.forget);
      this.forget = setTimeout(() => this.pending.clear(), 2500);
    }
    acknowledge(id) {
      const ids = id === undefined ? [...this.lamps.keys()] : [id];
      return ids.filter((key) => {
        const lamp = this.lamp(key), was = lamp.state;
        lamp.state = NEXT.ack[was];
        if (lamp.state !== was) this.paint();
        return lamp.state !== was;
      });
    }
    seen(ids) {
      const done = ids.flatMap((id) => this.acknowledge(id));
      if (done.length) this.dispatchEvent(new CustomEvent('acknowledge', { bubbles: true, detail: { ids: done } }));
    }
    paint() {
      this.toggleAttribute('data-still', instrument.still(this));
      let waiting = 0, active = 0;
      for (const { button, word, hint, state } of this.lamps.values()) {
        button.dataset.state = state;
        word.textContent = WORDS[state];
        hint.textContent = state === 'new' || state === 'cleared' ? 'Press to acknowledge' : '';
        waiting += state === 'new' || state === 'cleared';
        active += state === 'new' || state === 'acked';
      }
      this.summary.textContent = `${active} active, ${waiting} waiting`;
      this.all.setAttribute('aria-disabled', String(!waiting)); // stays focusable after use
    }
  }
  customElements.define('annunciator-panel', AnnunciatorPanel);
})();
