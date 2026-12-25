/* <date-phrase><time datetime="2026-12-22T09:14:00Z">22 December 2026</time></date-phrase>
   Shows "3 days ago", with the exact date on focus or hover. The authored text is the no-script view.
   datePhrase.phrase(datetime, now_ms, locale) -> the phrase. Language comes from the nearest lang attribute. */
(function () {
  const MIN = 60e3, HOUR = 3600e3, DAY = 864e5;
  const live = new Set();
  let serial = 0, timer = 0;

  function read(datetime) {
    const day = /^(\d{4})-(\d\d)-(\d\d)$/.exec(datetime);
    // a bare date is a calendar day where the reader is, not UTC midnight
    const date = day ? new Date(+day[1], day[2] - 1, +day[3]) : new Date(datetime);
    const ymd = /^\d{4}-\d\d-\d\d/.exec(datetime)?.[0];
    // Date rolls 30 February over into March, so the written day has to survive a round trip
    const real = (d) => !Number.isNaN(d.getTime()) && d.toISOString().startsWith(ymd);
    if (!ymd || !real(new Date(`${ymd}T00:00Z`)) || Number.isNaN(date.getTime())) throw new TypeError(`date-phrase: not a datetime: "${datetime}"`);
    return { date, dayOnly: Boolean(day) };
  }
  const calendarDay = (ms) => { const d = new Date(ms); return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / DAY; };

  function phrase(datetime, now_ms, locale) {
    const { date, dayOnly } = read(datetime);
    const rtf = new Intl.RelativeTimeFormat(locale, { numeric: 'auto' });
    const diff_ms = date - now_ms;
    const say = (n, unit) => rtf.format(n || 0, unit); // -0 would read as "0 seconds ago"
    if (!dayOnly) {
      if (Math.abs(diff_ms) < MIN) return say(0, 'second');
      if (Math.abs(diff_ms) < HOUR) return say(Math.trunc(diff_ms / MIN), 'minute');
      if (Math.abs(diff_ms) < DAY) return say(Math.trunc(diff_ms / HOUR), 'hour');
    }
    const days = calendarDay(date) - calendarDay(now_ms), span = Math.abs(days);
    if (span < 7) return say(days, 'day');
    if (span < 30) return say(Math.trunc(days / 7), 'week');
    if (span < 365) return say(Math.trunc(days / 30.44) || Math.sign(days), 'month');
    // a day of slack: two calendar years can be 730 days, just under 2 x 365.25
    return say(Math.trunc((days + Math.sign(days)) / 365.25) || Math.sign(days), 'year');
  }

  function paint() {
    clearTimeout(timer);
    if (document.visibilityState === 'hidden' || !live.size) return;
    const now = Date.now();
    let soon = false;
    for (const el of live) {
      el.time.textContent = phrase(el.datetime, now, el.locale);
      if (Math.abs(read(el.datetime).date - now) < HOUR) soon = true;
    }
    // shortcut: older dates refresh every 15 minutes, so "yesterday" can lag midnight by that much
    timer = setTimeout(paint, soon ? MIN - (now % MIN) : 15 * MIN);
  }
  document.addEventListener('visibilitychange', paint);
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') for (const el of live) el.open(false); });

  class DatePhrase extends HTMLElement {
    connectedCallback() {
      // children are not parsed yet when the script is loaded in <head>
      if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', () => this.isConnected && this.connectedCallback(), { once: true }); return; }
      if (!this.time) this.build();
      live.add(this);
      paint();
    }
    disconnectedCallback() { live.delete(this); if (!live.size) clearTimeout(timer); }

    build() {
      const time = this.querySelector('time[datetime]');
      if (!time) throw new TypeError('date-phrase: needs a <time datetime> inside');
      this.datetime = time.getAttribute('datetime');
      const { date, dayOnly } = read(this.datetime);
      this.locale = this.closest('[lang]')?.lang || undefined;
      const exact = new Intl.DateTimeFormat(this.locale, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', ...(dayOnly ? {} : { hour: '2-digit', minute: '2-digit', timeZoneName: 'short' }) }).format(date);
      this.tip = document.createElement('span');
      this.tip.className = 'date-phrase__tip';
      this.tip.id = `date-phrase-${++serial}`;
      this.tip.setAttribute('role', 'tooltip');
      this.tip.textContent = exact;
      this.tip.hidden = true;
      time.tabIndex = 0;
      time.setAttribute('aria-describedby', this.tip.id);
      this.append(this.tip);
      this.time = time;
      this.addEventListener('focusin', () => this.open(true));
      this.addEventListener('focusout', () => this.open(false));
      this.addEventListener('pointerenter', () => this.open(true));
      this.addEventListener('pointerleave', () => { if (document.activeElement !== time) this.open(false); });
    }

    open(on) {
      if (!this.tip) return;
      this.tip.hidden = !on;
      if (!on) return;
      this.tip.style.left = '0px';
      const box = this.tip.getBoundingClientRect(), width = document.documentElement.clientWidth;
      // keep the whole tip inside the window
      this.tip.style.left = `${Math.max(4 - box.left, Math.min(0, width - 4 - box.right))}px`;
    }
  }
  window.datePhrase = { phrase };
  customElements.define('date-phrase', DatePhrase);
})();
