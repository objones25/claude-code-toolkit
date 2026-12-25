/* quota meter: usage against a limit, with the date it runs out at the average rate so far.
   atelierViz.quotaMeter({ label, used, limit, unit?, periodStart, periodEnd, asOf, warnAt = 0.8, digits? }) -> <figure>
   periodEnd is when usage resets. Dates are ISO strings, read and shown in UTC.
   atelierViz.quotaProjection(same) -> { state: 'ok'|'warning'|'limit', rate_per_day, atReset, runout: 'YYYY-MM-DD' | null } */
(function (g) {
  const v = g.atelierViz;
  const DAY = 864e5;
  const time = (value, name) => {
    // a time without a zone would be read as local; the calendar check stops 30 February rolling into March
    const day = /^(\d{4}-\d\d-\d\d)(T\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d))?$/.exec(value)?.[1];
    const midnight = Date.parse(day);
    const t = !Number.isNaN(midnight) && new Date(midnight).toISOString().startsWith(day) ? Date.parse(value) : NaN;
    if (Number.isNaN(t)) throw new TypeError(`quota-meter: ${name} must be a date (YYYY-MM-DD), or a date and time ending in Z or an offset, got "${value}"`);
    return t;
  };

  v.quotaProjection = ({ used, limit, periodStart, periodEnd, asOf, warnAt = 0.8 }) => {
    if (!(used >= 0 && Number.isFinite(used))) throw new RangeError(`quota-meter: used must be 0 or more, got ${used}`);
    if (!(limit > 0 && Number.isFinite(limit))) throw new RangeError(`quota-meter: limit must be above 0, got ${limit}`);
    const start = time(periodStart, 'periodStart'), end = time(periodEnd, 'periodEnd'), now = time(asOf, 'asOf');
    if (!(start <= now && now <= end && start < end)) throw new RangeError('quota-meter: needs periodStart <= asOf <= periodEnd');
    const days = (now - start) / DAY;
    const rate = days >= 1 ? used / days : null; // less than a day says nothing about the pace
    const atReset = rate === null ? null : used + rate * ((end - now) / DAY);
    let runout = null;
    if (rate > 0 && used < limit) {
      const at = now + ((limit - used) / rate) * DAY;
      if (at < end) runout = new Date(at).toISOString().slice(0, 10);
    }
    const state = used >= limit ? 'limit' : used >= warnAt * limit || runout ? 'warning' : 'ok';
    return { state, rate_per_day: rate, atReset, runout };
  };

  v.quotaMeter = (o) => {
    const { label, used, limit, unit = '', digits = 0 } = o;
    if (!label) throw new TypeError('quota-meter: label is required');
    const p = v.quotaProjection(o);
    const num = v.formatter({ digits }), amount = v.formatter({ unit, digits });
    const shown = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
    const date = (iso) => shown.format(new Date(iso));

    const of = `${num(used)} of ${amount(limit)}`;
    const [glyph, state] = p.state === 'limit' ? ['✕', used > limit ? `Over the limit by ${amount(used - limit)}` : 'Limit reached']
      : p.state === 'warning' ? ['▲', p.runout ? `Warning: runs out about ${date(p.runout)}` : `Warning: ${Math.floor((used / limit) * 100)}% used`]
        : ['✓', 'Within the limit'];
    const outlook = p.state === 'limit' ? `Resets ${date(o.periodEnd)}.`
      : p.rate_per_day === null ? `Too early to project: less than a day since ${date(o.periodStart)}. Resets ${date(o.periodEnd)}.`
        : p.runout ? `Resets ${date(o.periodEnd)}, after that date.`
          : `On pace for ${amount(p.atReset)} by the reset on ${date(o.periodEnd)}.`;
    const method = p.rate_per_day === null || p.state === 'limit' ? ''
      : `Projected in a straight line from the average of ${amount(p.rate_per_day)} a day, ${date(o.periodStart)} to ${date(o.asOf)}.`;

    const fig = v.figure(`quota quota--${p.state}`, `${label} quota`);
    const head = v.html('div', { class: 'quota__head' }, fig);
    v.html('span', { class: 'quota__label' }, head, label);
    v.html('span', { class: 'quota__of viz__num' }, head, of);
    const top = Math.max(limit, used);
    const bar = v.html('div', { class: 'quota__bar', role: 'meter', 'aria-label': label, 'aria-valuemin': 0, 'aria-valuemax': limit, 'aria-valuenow': Math.min(used, limit), 'aria-valuetext': `${of}. ${state}` }, fig);
    v.html('span', { class: 'quota__fill' }, bar).style.width = `${(Math.min(used, limit) / top) * 100}%`;
    const span = (cls, from, to) => {
      const node = v.html('span', { class: cls }, bar);
      node.style.left = `${(from / top) * 100}%`;
      node.style.width = `${((to - from) / top) * 100}%`;
    };
    if (used > limit) span('quota__over', limit, used);
    else if (p.atReset !== null && p.atReset > used) span('quota__ahead', used, Math.min(p.atReset, limit));
    const line = v.html('p', { class: 'quota__state' }, fig);
    v.html('span', { 'aria-hidden': 'true' }, line, glyph);
    line.append(' ');
    v.html('b', {}, line, state);
    line.append(`. ${outlook}`);
    if (method) v.html('p', { class: 'quota__method' }, fig, method);
    return fig;
  };
})(globalThis);
