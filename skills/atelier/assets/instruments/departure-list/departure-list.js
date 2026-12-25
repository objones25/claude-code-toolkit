/* <departure-list now?="ISO"> <table> thead, and one <tbody> row per departure:
     <tr data-id="…" data-delay="4">  <- whole minutes; 0 = on time; no attribute = no live data
       <td><time datetime="2026-12-25T18:12:00">18:12</time></td> <td data-col="expected"></td> … <td data-col="due"></td>
   el.update(id, {delay_min, platform, status}) changes a row and announces it. delay_min: null = unknown.
   The countdown is never announced. Rows leave one minute after their expected time.
   Needs ../../assets/instrument.js and departure-list.css. */
(function () {
  const TICK_MS = 10_000, GONE_MS = 60_000;

  class DepartureList extends HTMLElement {
    connectedCallback() {
      if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', () => this.isConnected && this.connectedCallback(), { once: true }); return; }
      if (!this.table) this.build();
      document.addEventListener('visibilitychange', this.watch);
      this.watch();
    }

    disconnectedCallback() {
      clearInterval(this.timer);
      document.removeEventListener('visibilitychange', this.watch);
    }

    build() {
      this.table = this.querySelector(':scope > table');
      if (!this.table?.tBodies[0]) throw new TypeError('departure-list: needs a <table> with a <tbody>');
      const start = this.getAttribute('now');
      // a fixed `now` still runs forward in real time, which is what a demo or a replay needs
      const offset = start ? Date.parse(start) - Date.now() : 0;
      if (Number.isNaN(offset)) throw new RangeError(`departure-list: now="${start}" is not a date`);
      this.now = () => Date.now() + offset;
      // the narrow layout sets display on table parts, which can drop their roles
      const role = (nodes, name) => nodes.forEach((n) => n.setAttribute('role', name));
      role([this.table], 'table');
      role([...this.table.querySelectorAll('thead, tbody')], 'rowgroup');
      role([...this.table.querySelectorAll('tr')], 'row');
      role([...this.table.querySelectorAll('thead th')], 'columnheader');
      role([...this.table.querySelectorAll('tbody th')], 'rowheader');
      role([...this.table.querySelectorAll('tbody td')], 'cell');
      // the narrow layout hides the header, so the platform cell carries its column's name
      for (const row of this.table.tBodies[0].rows) {
        const cell = row.querySelector('[data-col="platform"]');
        if (cell) cell.dataset.label = this.table.tHead?.rows[0].cells[cell.cellIndex]?.textContent.trim() ?? '';
        this.expected(row);
      }
      this.none = Object.assign(document.createElement('p'), { className: 'departure-list__none', textContent: 'No more departures listed', hidden: true });
      this.append(this.none);
      this.twin = instrument.twin(this, 4000);
      // the twin speaks at most every 4 s: rows that changed in between are read together, then forgotten
      this.pending = [];
      new MutationObserver(() => { if (this.twin.node.textContent) this.pending = []; }).observe(this.twin.node, { childList: true });
      this.watch = () => {
        clearInterval(this.timer);
        if (document.visibilityState === 'hidden') return;
        this.tick();
        this.timer = setInterval(() => this.tick(), TICK_MS);
      };
    }

    // reads the row's time and delay, writes the Expected cell, returns when it now leaves (ms)
    expected(row) {
      const stamp = row.querySelector('time')?.getAttribute('datetime') ?? '';
      const clock = /T(\d\d):(\d\d)/.exec(stamp);
      const at = Date.parse(stamp);
      if (!clock || Number.isNaN(at)) throw new RangeError(`departure-list: <time datetime="${stamp}"> needs a date and a time`);
      const raw = row.dataset.delay;
      const delay = raw === undefined ? null : Number(raw);
      if (delay !== null && (!Number.isInteger(delay) || raw.trim() === '')) throw new RangeError(`departure-list: data-delay="${raw}" must be a whole number of minutes`);
      // wall-clock arithmetic, so the shown time matches the timetable in any viewer's time zone
      const total = (((Number(clock[1]) * 60 + Number(clock[2]) + (delay ?? 0)) % 1440) + 1440) % 1440;
      const shown = `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
      const cell = row.querySelector('[data-col="expected"]');
      if (cell) cell.textContent = delay === null ? 'no live data' : delay === 0 ? 'on time' : `${shown} ${delay > 0 ? '+' : '−'}${Math.abs(delay)}`;
      row.dataset.state = delay === null ? 'unknown' : delay > 0 ? 'late' : delay < 0 ? 'early' : 'on-time';
      return { at: at + (delay ?? 0) * 60_000, shown, delay };
    }

    tick() {
      const now = this.now();
      let left = 0;
      for (const row of this.table.tBodies[0].rows) {
        const { at } = this.expected(row);
        const minutes = Math.ceil((at - now) / 60_000);
        const due = row.querySelector('[data-col="due"]');
        if (due) due.textContent = minutes <= 0 ? 'now' : minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
        // never pull a row out from under the keyboard
        row.hidden = now > at + GONE_MS && !row.contains(document.activeElement);
        if (!row.hidden) left++;
      }
      this.table.hidden = !left;
      this.none.hidden = !!left;
    }

    update(id, { delay_min, platform, status } = {}) {
      // an inline script may get here before DOMContentLoaded has built the list
      if (!this.table) this.build();
      const row = [...this.table.tBodies[0].rows].find((r) => r.dataset.id === String(id));
      if (!row) throw new RangeError(`departure-list: no departure "${id}"`);
      if (delay_min !== undefined && delay_min !== null && !Number.isInteger(delay_min)) throw new RangeError(`departure-list: delay_min must be a whole number or null, got "${delay_min}"`);
      if (delay_min === null) delete row.dataset.delay;
      else if (delay_min !== undefined) row.dataset.delay = delay_min;
      const set = (col, value) => { const cell = row.querySelector(`[data-col="${col}"]`); if (value !== undefined && cell) cell.textContent = value; };
      set('platform', platform);
      set('status', status);
      const { shown, delay } = this.expected(row);
      const parts = [row.querySelector('th')?.textContent.trim() || row.dataset.id];
      if (delay_min !== undefined) parts.push(delay === null ? 'no live data' : delay ? `expected ${shown}` : 'on time');
      if (platform !== undefined) parts.push(`platform ${platform}`);
      if (status !== undefined) parts.push(status);
      this.pending = [...this.pending, parts.join(', ')].slice(-5);
      this.twin.say(this.pending.join('. '));
      this.tick();
    }
  }
  customElements.define('departure-list', DepartureList);
})();
