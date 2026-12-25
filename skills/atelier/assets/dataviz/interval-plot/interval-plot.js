/* interval plot: a point estimate with its interval, per row, against an optional baseline.
   atelierViz.intervalPlot([{label, value, lo, hi, n?}], {interval, baseline?, baselineLabel?, domain?, sort?, title?, unit?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;
  const WORDS = { above: '▲ above', below: '▼ below', includes: '○ includes' };

  /* where the whole interval sits against the baseline; a point alone cannot say */
  v.intervalVerdict = ({ label, value, lo, hi }, baseline) => {
    for (const [k, x] of Object.entries({ value, lo, hi })) v.num(x, `${label} ${k}`);
    if (!(lo <= value && value <= hi)) throw new RangeError(`${label}: expected lo <= value <= hi, got ${lo}, ${value}, ${hi}`);
    return lo > baseline ? 'above' : hi < baseline ? 'below' : 'includes';
  };

  v.intervalPlot = (rows, { interval, baseline, baselineLabel = 'baseline', domain, sort = false, title, unit, digits, format } = {}) => {
    if (!rows?.length || rows.length > 100) throw new RangeError('intervalPlot: 1 to 100 rows');
    if (!interval) throw new TypeError("intervalPlot: say what the whiskers are, e.g. {interval: '95% CI'}");
    const fmt = v.formatter({ unit, digits, format });
    const verdicts = new Map(rows.map((r) => [r, v.intervalVerdict(r, baseline ?? 0)]));
    const shown = sort ? [...rows].sort((a, b) => b.value - a.value) : rows;
    const ends = [...rows.flatMap((r) => [r.lo, r.hi]), ...(baseline === undefined ? [] : [v.num(baseline, 'baseline')])];
    const min = Math.min(...ends), max = Math.max(...ends);
    // position, not length, carries the value, so the axis need not start at zero
    const step = v.niceStep(((domain ? domain[1] - domain[0] : max - min) || 1) / 4);
    const [a, b] = domain || [Math.floor(min / step) * step, Math.ceil(max / step) * step || step];
    if (!(b > a) || ends.some((x) => x < a || x > b)) throw new RangeError(`intervalPlot: domain ${a} to ${b} does not cover the data`);
    const x = (value) => `${((value - a) / (b - a)) * 100}%`;
    const note = `Dot: estimate. Line: ${interval}.${baseline === undefined ? '' : ` Dashed: ${baselineLabel} ${fmt(baseline)}.`}`;

    const fig = v.figure('interval', `${title || 'Estimates with intervals'}. ${note}`, title);
    v.html('p', { class: 'interval__note viz__sub' }, fig, baseline === undefined ? note : `${note} Hollow dot: the interval includes it.`);
    const list = v.html('div', { class: 'interval__rows' }, fig);
    const table = [];
    const marks = shown.map((r) => {
      const verdict = baseline === undefined ? null : verdicts.get(r);
      v.html('div', { class: 'interval__label' }, list, r.label);
      const plot = v.plot(list, 26);
      if (baseline !== undefined) v.svg('line', { class: 'interval__base', x1: x(baseline), x2: x(baseline), y1: 0, y2: 26 }, plot);
      v.svg('line', { class: 'interval__whisker', x1: x(r.lo), x2: x(r.hi), y1: 13, y2: 13 }, plot);
      for (const end of [r.lo, r.hi]) v.svg('line', { class: 'interval__whisker', x1: x(end), x2: x(end), y1: 9, y2: 17 }, plot);
      v.svg('circle', { class: `interval__dot${verdict === 'includes' ? ' interval__dot--open' : ''}`, cx: x(r.value), cy: 13, r: 4.5 }, plot);
      const read = v.html('div', { class: 'interval__read viz__num' }, list);
      v.html('b', {}, read, fmt(r.value));
      v.html('span', { class: 'viz__sub' }, read, `${fmt(r.lo)} to ${fmt(r.hi)}`);
      const where = verdict ? `${WORDS[verdict]} ${baselineLabel}` : '';
      table.push([r.label, fmt(r.value), fmt(r.lo), fmt(r.hi), r.n === undefined ? '' : String(r.n), where]);
      return [{ node: plot, text: `${r.label}: ${fmt(r.value)}\n${interval} ${fmt(r.lo)} to ${fmt(r.hi)}${r.n === undefined ? '' : `, n=${r.n}`}${where ? `\n${where}` : ''}` }];
    });
    const axis = v.plot(list, 20, { class: 'viz__plot interval__axis', 'aria-hidden': 'true' });
    v.svg('line', { x1: 0, x2: '100%', y1: 0.5, y2: 0.5 }, axis);
    for (let i = Math.ceil(a / step - 1e-9); i * step <= b + step * 1e-9; i++) {
      const t = +(i * step).toPrecision(12);
      const anchor = t - a < step / 2 ? 'start' : b - t < step / 2 ? 'end' : 'middle';
      v.svg('text', { x: x(t), y: 16, 'text-anchor': anchor }, axis, fmt(t));
    }
    v.marks(fig, marks);
    v.table(fig, ['Row', 'Estimate', 'Low', 'High', 'n', 'Against baseline'], table);
    return fig;
  };
})(globalThis);
