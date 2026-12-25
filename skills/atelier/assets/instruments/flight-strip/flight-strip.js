/* <flight-strip label="Render farm" bays="queued,running,held,done">
   el.jobs = [{id, title, owner, eta, bay}], el.move(id, bay, index), el.remove(id).
   'move' event detail = {id, from, to, index} (user moves only).
   Needs ../../assets/instrument.js and flight-strip.css. */
(function () {
  const add = (tag, cls, parent) => { const n = document.createElement(tag); n.className = cls; parent.append(n); return n; };
  let boards = 0;

  class FlightStrip extends HTMLElement {
    connectedCallback() {
      if (this.racks) return;
      this.classList.add('flight-strip');
      this.setAttribute('role', 'group');
      this.setAttribute('aria-label', this.getAttribute('label') || 'Job queue');
      this.uid = ++boards;
      this.serial = 0;
      this.model = [];
      this.nodes = new Map();
      this.bays = (this.getAttribute('bays') || 'queued,running,held,done').split(',').map((b) => b.trim()).filter(Boolean);
      const help = add('p', 'flight-strip__help', this);
      help.id = `flight-strip-help-${this.uid}`;
      help.textContent = 'On a focused strip, Shift with up or down reorders, Shift with left or right changes bay.';
      const racks = add('div', 'flight-strip__bays', this);
      this.racks = new Map(this.bays.map((bay) => {
        const box = add('div', 'flight-strip__bay', racks);
        box.dataset.bay = bay;
        const head = add('h3', 'flight-strip__name', box);
        add('span', '', head).textContent = bay;
        const count = add('span', 'flight-strip__count', head);
        const list = add('ol', 'flight-strip__rack', box);
        list.setAttribute('aria-label', bay);
        box.addEventListener('dragover', (e) => { if (this.dragged !== undefined) e.preventDefault(); });
        box.addEventListener('drop', (e) => {
          if (this.dragged === undefined) return;
          e.preventDefault();
          const others = [...list.children].filter((li) => li.dataset.id !== this.dragged);
          const at = others.findIndex((li) => { const r = li.getBoundingClientRect(); return e.clientY < r.top + r.height / 2; });
          this.request(this.dragged, bay, at < 0 ? others.length : at);
        });
        return [bay, { list, count }];
      }));
      this.twin = instrument.twin(this, 1500);
      instrument.upgrade(this, 'jobs');
    }
    get jobs() { return this.model.map((j) => ({ ...j })); }
    set jobs(next) {
      const seen = new Set();
      const model = next.map((job) => {
        const id = String(job.id ?? '');
        if (!id || seen.has(id)) throw new RangeError(`flight-strip: missing or repeated id "${id}"`);
        if (!this.racks.has(job.bay)) throw new RangeError(`flight-strip: no bay "${job.bay}"`);
        seen.add(id);
        return { ...job, id };
      });
      const before = new Map(this.model.map((j) => [j.id, j.bay]));
      this.model = model;
      const moved = model.filter((j) => before.has(j.id) && before.get(j.id) !== j.bay);
      if (moved.length) this.twin.say(moved.map((j) => `${j.id} now ${j.bay}`).join(', '));
      this.update();
    }
    move(id, bay, index = Infinity) {
      const job = this.model.find((j) => j.id === String(id));
      if (!job) throw new RangeError(`flight-strip: no job "${id}"`);
      if (!this.racks.has(bay)) throw new RangeError(`flight-strip: no bay "${bay}"`);
      const rest = this.model.filter((j) => j !== job);
      const peers = rest.filter((j) => j.bay === bay);
      const at = Math.max(0, Math.min(index, peers.length));
      rest.splice(at < peers.length ? rest.indexOf(peers[at]) : rest.length, 0, { ...job, bay });
      this.model = rest;
      this.twin.say(`${job.id} ${bay}, position ${at + 1} of ${peers.length + 1}`);
      this.update();
      return { id: job.id, from: job.bay, to: bay, index: at };
    }
    remove(id) {
      if (id === undefined) return super.remove();
      this.model = this.model.filter((j) => j.id !== String(id));
      this.update();
    }
    // a move made by the person at the keyboard or mouse, reported to the host
    request(id, bay, index) {
      const detail = this.move(id, bay, index);
      this.dispatchEvent(new CustomEvent('move', { bubbles: true, detail }));
    }
    update() {
      if (!this.isConnected || instrument.still(this) || !document.startViewTransition || !this.nodes.size) { this.render(); return; }
      const name = (on) => this.nodes.forEach((n) => { n.li.style.viewTransitionName = on ? n.name : ''; });
      name(true);
      const transition = document.startViewTransition(() => { this.render(); name(true); });
      // a newer move skips this one; the DOM update still runs, so only the names need clearing
      transition.ready.catch(() => {});
      transition.finished.finally(() => name(false));
    }
    render() {
      const focused = this.contains(document.activeElement) ? document.activeElement : null;
      const live = new Set(this.model.map((j) => j.id));
      this.nodes.forEach((n, id) => { if (!live.has(id)) { n.li.remove(); this.nodes.delete(id); } });
      const position = new Map();
      for (const job of this.model) {
        const n = this.nodes.get(job.id) ?? this.strip(job.id);
        for (const key of ['id', 'title', 'owner', 'eta']) n[key].textContent = job[key] ?? '';
        n.bay.textContent = job.bay;
        n.select.setAttribute('aria-label', `Bay for ${job.id}`);
        n.select.value = job.bay;
        const list = this.racks.get(job.bay).list, at = position.get(job.bay) ?? 0;
        if (list.children[at] !== n.li) list.insertBefore(n.li, list.children[at] ?? null);
        position.set(job.bay, at + 1);
      }
      this.racks.forEach(({ count }, bay) => { count.textContent = position.get(bay) ?? 0; });
      if (focused?.isConnected && document.activeElement !== focused) focused.focus();
    }
    strip(id) {
      const li = document.createElement('li');
      li.className = 'flight-strip__strip';
      li.dataset.id = id;
      li.draggable = true;
      li.addEventListener('dragstart', (e) => { this.dragged = id; e.dataTransfer.setData('text/plain', id); });
      li.addEventListener('dragend', () => { this.dragged = undefined; });
      const grip = add('button', 'flight-strip__grip', li);
      grip.type = 'button';
      const serial = ++this.serial;
      const node = { li, grip, name: `flight-strip-${this.uid}-${serial}` };
      for (const key of ['id', 'eta', 'title', 'owner']) node[key] = add('span', `flight-strip__${key}`, grip);
      node.bay = add('span', 'flight-strip__help', li); // hidden; describes the grip
      node.bay.id = `${node.name}-bay`;
      grip.setAttribute('aria-describedby', `${node.bay.id} flight-strip-help-${this.uid}`);
      node.select = add('select', 'flight-strip__select', li);
      this.bays.forEach((b) => node.select.add(new Option(b, b)));
      node.select.onchange = (e) => { e.stopPropagation(); this.request(id, node.select.value); };
      grip.onkeydown = (e) => {
        const dx = { ArrowLeft: -1, ArrowRight: 1 }[e.key], dy = { ArrowUp: -1, ArrowDown: 1 }[e.key];
        if (!e.shiftKey || (!dx && !dy)) return;
        e.preventDefault();
        const bay = this.model.find((j) => j.id === id).bay;
        const peers = this.model.filter((j) => j.bay === bay);
        const at = peers.findIndex((j) => j.id === id);
        const to = dx ? this.bays[this.bays.indexOf(bay) + dx] : bay;
        if (to === undefined || (dy && (at + dy < 0 || at + dy >= peers.length))) return;
        this.request(id, to, dx ? Infinity : at + dy);
      };
      this.nodes.set(id, node);
      return node;
    }
  }
  customElements.define('flight-strip', FlightStrip);
})();
