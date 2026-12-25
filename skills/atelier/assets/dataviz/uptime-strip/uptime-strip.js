/* uptime strip: one tick per day. Trouble is taller and textured, so it reads without color.
   atelierViz.uptimeStrip([{name, days: [{date, status, downtime_min?, note?}]}], {title?, formatDate?(date) -> axis text}) -> <figure>
   status: 'ok' | 'degraded' | 'down' | 'none' (no data) */
(function (g) {
  const v = g.atelierViz;
  const STATUS = { ok: ['operational', 9], degraded: ['degraded', 17], down: ['outage', 26], none: ['no data', 4] };
  const H = 26;

  v.uptime = (days) => {
    const known = days.filter((d) => d.status !== 'none');
    if (!known.length) return null;
    const lost = known.reduce((a, d) => a + (d.downtime_min || 0), 0);
    return +((1 - lost / (known.length * 1440)) * 100).toPrecision(12);
  };
  // rounds down, so a bad day can never display as 100%
  const pct = (x) => (x === null ? 'no data' : `${(Math.floor(x * 100 + 1e-7) / 100).toFixed(2)}%`);

  const dayMonth = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' });

  v.uptimeStrip = (services, { title, formatDate = (date) => dayMonth.format(new Date(date)) } = {}) => {
    const fig = v.figure('uptime', title || 'Service uptime', title);
    const marks = [], table = [], summary = [];
    for (const s of services) {
      if (!s.days?.length || s.days.length > 400) throw new RangeError(`${s.name}: 1 to 400 days`);
      for (const d of s.days) {
        if (!STATUS[d.status]) throw new TypeError(`${s.name} ${d.date}: unknown status "${d.status}"`);
        if (d.downtime_min !== undefined && !(d.downtime_min >= 0 && d.downtime_min <= 1440)) throw new RangeError(`${s.name} ${d.date}: downtime_min must be 0 to 1440`);
      }
      const count = (k) => s.days.filter((d) => d.status === k).length;
      const up = pct(v.uptime(s.days));
      const trouble = [count('down') && `✕ ${count('down')} outage ${count('down') > 1 ? 'days' : 'day'}`, count('degraded') && `▨ ${count('degraded')} degraded`, count('none') && `${count('none')} without data`].filter(Boolean).join(', ') || '✓ no incidents';

      const block = v.html('div', { class: 'uptime__service' }, fig);
      const head = v.html('div', { class: 'uptime__head' }, block);
      if (!(title && services.length === 1)) v.html('span', { class: 'uptime__name' }, head, s.name);
      v.html('span', { class: 'viz__sub' }, head, trouble);
      v.html('b', { class: 'uptime__pct viz__num' }, head, up);
      const plot = v.plot(block, H, { role: 'group', 'aria-label': `${s.name}: ${up} uptime over ${s.days.length} days, ${trouble}` });
      const hatch = v.texture(plot, 'hatch', 'var(--uptime-degraded, var(--warn))');
      const w = 100 / s.days.length;
      marks.push(s.days.map((d, i) => {
        const [word, h] = STATUS[d.status];
        const node = v.svg('g', {}, plot);
        v.svg('rect', { class: 'uptime__hit', x: `${i * w}%`, width: `${w}%`, height: H }, node);
        const bar = v.svg('rect', { class: `uptime__day uptime__day--${d.status}`, x: `${(i + 0.14) * w}%`, width: `${w * 0.72}%`, y: H - h, height: h }, node);
        if (d.status === 'degraded') bar.style.fill = hatch;
        const down = d.downtime_min ? `, ${d.downtime_min} min down` : '';
        const text = `${d.date}: ${word}${down}${d.note ? `\n${d.note}` : ''}`;
        if (d.status !== 'ok') table.push([s.name, d.date, word, d.downtime_min ? String(d.downtime_min) : '', d.note || '']);
        return { node, text };
      }));
      const axis = v.html('div', { class: 'uptime__axis viz__sub viz__num' }, block);
      v.html('span', {}, axis, formatDate(s.days[0].date));
      v.html('span', {}, axis, formatDate(s.days.at(-1).date));
      summary.push([s.name, `${up} uptime`, `${s.days.length} days`, trouble, '']);
    }
    v.marks(fig, marks);
    v.table(fig, ['Service', 'Day or uptime', 'Status', 'Minutes down', 'Note'], [...summary, ...table]);
    return fig;
  };
})(globalThis);
