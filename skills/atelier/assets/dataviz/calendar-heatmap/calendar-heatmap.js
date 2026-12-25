/* calendar heatmap: one cell per day, weeks as columns, equal-width bins with their ranges in the key.
   atelierViz.calendarHeatmap([{date: 'YYYY-MM-DD', value}], {title?, noun?, steps?, max?, weekStart?, cell?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;
  const DAY = 864e5;

  /* null = no data, 0 = a real zero, 1..steps = equal-width bins over (0, max] */
  v.heatStep = (value, max, steps) => (value === null ? null : value === 0 ? 0 : Math.min(steps, Math.ceil((value / max) * steps)));

  const parse = (s) => {
    const t = Date.parse(`${s}T00:00:00Z`);
    if (!/^\d{4}-\d\d-\d\d$/.test(s) || Number.isNaN(t)) throw new TypeError(`calendarHeatmap: bad date "${s}", expected YYYY-MM-DD`);
    return t;
  };
  const label = (t, opts) => new Date(t).toLocaleDateString('en-US', { timeZone: 'UTC', ...opts });

  v.calendarHeatmap = (days, { title, noun = '', steps = 5, max, weekStart = 1, cell = 12, format, digits } = {}) => {
    if (!days?.length) throw new TypeError('calendarHeatmap: no days');
    const byDay = new Map();
    for (const { date, value } of days) {
      if (value !== null && !(Number.isFinite(value) && value >= 0)) throw new TypeError(`calendarHeatmap: ${date} value must be 0 or more, or null`);
      byDay.set(parse(date), value);
    }
    const first = Math.min(...byDay.keys()), last = Math.max(...byDay.keys());
    if ((last - first) / DAY > 1100) throw new RangeError('calendarHeatmap: span is limited to about three years');
    const fmt = v.formatter({ unit: noun, digits, format });
    const present = [...byDay.values()].filter((x) => x !== null);
    const top = max ?? (Math.max(0, ...present) || 1);
    const total = present.reduce((a, b) => a + b, 0);
    const peak = present.length ? Math.max(...present) : 0;
    const row = (t) => (new Date(t).getUTCDay() - weekStart + 7) % 7;
    const origin = first - row(first) * DAY;
    const weeks = Math.floor((last - origin) / DAY / 7) + 1;
    const gap = 2, pitch = cell + gap, head = 16;
    const fill = (s) => `color-mix(in oklab, var(--calendar-hi, var(--viz-seq-hi)) ${Math.round(((s - 1) / Math.max(1, steps - 1)) * 80 + 20)}%, var(--calendar-lo, var(--viz-seq-lo)))`;

    const summary = `${fmt(total)} across ${present.length} days, peak ${fmt(peak)}`;
    const fig = v.figure('calendar', `${title || 'Daily values'}: ${summary}`, title);
    // weekday names sit outside the scroller, so they stay put when the weeks scroll
    const body = v.html('div', { class: 'calendar__body' }, fig);
    const names = v.svg('svg', { width: 28, height: head + 7 * pitch, 'aria-hidden': 'true' }, body);
    for (let r = 0; r < 7; r += 2) v.svg('text', { x: 0, y: head + r * pitch + cell - 2 }, names, label(origin + r * DAY, { weekday: 'short' }));
    const scroll = v.html('div', { class: 'calendar__scroll' }, body);
    const svg = v.svg('svg', { width: weeks * pitch, height: head + 7 * pitch, class: 'calendar__grid' }, scroll);

    const columns = [];
    let month = -1, lastLabel = -4, labelEnd = 0;
    for (let w = 0; w < weeks; w++) {
      const column = [];
      for (let r = 0; r < 7; r++) {
        const t = origin + (w * 7 + r) * DAY;
        if (t < first || t > last) continue;
        const m = new Date(t).getUTCMonth();
        if (m !== month) {
          if (w - lastLabel > 2) { v.svg('text', { x: w * pitch, y: 10 }, svg, label(t, { month: 'short' })); lastLabel = w; labelEnd = w * pitch + 30; }
          month = m;
        }
        const value = byDay.get(t) ?? null;
        const step = v.heatStep(value, top, steps);
        const node = v.svg('g', {}, svg);
        const x = w * pitch, y = head + r * pitch;
        const box = v.svg('rect', { x, y, width: cell, height: cell, class: `calendar__cell${step === null ? ' calendar__cell--none' : step === 0 ? ' calendar__cell--zero' : ''}` }, node);
        box.style.rx = `min(var(--radius-s), ${cell / 4}px)`;
        if (step) box.style.fill = fill(Math.min(step, steps));
        if (value === peak && peak > 0) v.svg('circle', { class: 'calendar__peak', cx: x + cell / 2, cy: y + cell / 2, r: cell / 6 }, node);
        column.push({ node, text: `${label(t, { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' })}: ${fmt(value)}${value === peak && peak > 0 ? ' (peak)' : ''}` });
      }
      if (column.length) columns.push(column);
    }

    // a month starting in the last column is wider than the column
    if (labelEnd > weeks * pitch) svg.setAttribute('width', labelEnd);

    const key = v.html('ul', { class: 'viz__key viz__num' }, fig);
    const swatch = (cls, style, text) => {
      const li = v.html('li', {}, key);
      v.html('span', { class: `calendar__swatch ${cls}`, style, 'aria-hidden': 'true' }, li);
      v.html('span', {}, li, text);
    };
    swatch('calendar__swatch--zero', undefined, '0');
    const n = v.formatter({ digits: 0 });
    for (let s = 1; s <= steps; s++) swatch('', `background:${fill(s)}`, `≤${n((top / steps) * s)}`);
    swatch('calendar__swatch--none', undefined, 'no data');
    v.html('li', {}, key, `● peak ${fmt(peak)}`);
    v.html('li', { class: 'calendar__total' }, key, summary);

    v.marks(fig, columns, { byColumn: true });
    v.table(fig, ['Date', title || 'Value'], [...byDay].sort((a, b) => a[0] - b[0]).map(([t, x]) => [new Date(t).toISOString().slice(0, 10), fmt(x)]));
    return fig;
  };
})(globalThis);
