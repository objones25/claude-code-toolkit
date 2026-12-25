/* kpi tile: current value, delta against a named period, and a sparkline that says whether it is normal.
   atelierViz.kpiTile({label, values, previous?, period?, good?, range?, times?, unit?, digits?, format?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;

  v.delta = (now, base, good = 'up') => {
    const diff = +(now - base).toPrecision(12);
    return {
      diff,
      pct: base === 0 ? null : +((diff / Math.abs(base)) * 100).toPrecision(12),
      verdict: diff === 0 ? 'flat' : (diff > 0) === (good === 'up') ? 'better' : 'worse',
    };
  };

  /* direction only; better or worse is the word and the color */
  v.arrow = (diff) => (diff > 0 ? '▲' : diff < 0 ? '▼' : '■');

  v.kpiTile = ({ label, values, previous, period, good = 'up', range, times, unit, digits, format }) => {
    v.series(values, label);
    const fmt = v.formatter({ unit, digits, format });
    const last = values.findLastIndex((x) => x !== null);
    const now = values[last];
    const base = previous === undefined ? v.present(values)[0] : v.num(previous, 'previous');
    const span = period || (previous === undefined ? 'start of window' : 'previous period');
    const when = (i) => times?.[i] ?? `point ${i + 1} of ${values.length}`;

    const d = v.delta(now, base, good);
    const sign = d.diff > 0 ? '+' : d.diff < 0 ? '−' : '±';
    const relative = unit === '%' || d.pct === null ? '' : ` (${sign}${Math.abs(d.pct).toFixed(1)}%)`;
    const change = `${sign}${v.changeText(d.diff, { unit, digits, format })}${relative}`;
    const deltaText = `${change}, ${d.verdict === 'flat' ? 'no change' : d.verdict} vs ${span}`;

    let status = '';
    if (range) status = now > v.num(range[1], 'range[1]') ? 'above normal' : now < v.num(range[0], 'range[0]') ? 'below normal' : 'normal';

    const present = v.present(values);
    const min = Math.min(...present), max = Math.max(...present);
    const fig = v.figure('kpi', `${label}: ${fmt(now)}${status ? `, ${status}` : ''}; ${deltaText}`);
    const head = v.html('div', { class: 'kpi__head' }, fig);
    v.html('div', { class: 'kpi__label' }, head, label);
    if (status && status !== 'normal') v.html('div', { class: 'kpi__flag' }, head, `! ${status}`);
    const value = v.html('div', { class: 'kpi__value' }, fig, fmt(now));
    const delta = v.html('div', { class: `kpi__delta kpi__delta--${d.verdict}` }, fig);
    const arrow = v.html('span', { 'aria-hidden': 'true' }, delta, `${v.arrow(d.diff)} `);
    const words = v.html('span', {}, delta, deltaText);

    const H = 44, PAD = 5;
    const lo = Math.min(min, range?.[0] ?? min), hi = Math.max(max, range?.[1] ?? max);
    const yPx = (x) => PAD + (H - 2 * PAD) * (1 - (x - lo) / (hi - lo || 1));
    const at = (i) => (values.length === 1 ? 50 : (i / (values.length - 1)) * 100);
    const plot = v.plot(v.html('div', { class: 'kpi__spark' }, fig), H);
    if (range) v.svg('rect', { class: 'kpi__band', x: 0, width: '100%', y: yPx(range[1]), height: yPx(range[0]) - yPx(range[1]) }, plot);
    const inner = v.stretch(plot, 100, H);
    v.svg('path', { class: 'kpi__line', d: v.path(values.map((y, i) => [at(i), y === null ? null : yPx(y)])) }, inner);
    const dot = (i, cls) => v.svg('circle', { class: cls, cx: `${at(i)}%`, cy: yPx(values[i]), r: 3.5 }, plot);
    dot(values.indexOf(min), 'kpi__extreme');
    dot(values.indexOf(max), 'kpi__extreme');
    dot(last, 'kpi__now');

    const foot = v.html('div', { class: 'kpi__foot viz__num' }, fig);
    v.html('span', {}, foot, `○ low ${fmt(min)}`);
    v.html('span', {}, foot, `○ high ${fmt(max)}`);
    if (range) v.html('span', { class: 'kpi__legend' }, foot, `normal ${fmt(range[0])} to ${fmt(range[1])}`);

    /* scrubbing reads the past value in the headline and its date where the delta was, so no
       floating tip has to cover either; the delta keeps its height so the plot does not move */
    const read = (i) => {
      const past = i !== null;
      delta.style.minHeight = past ? `${delta.getBoundingClientRect().height}px` : '';
      value.textContent = fmt(past ? values[i] : now);
      arrow.hidden = past;
      words.textContent = past ? when(i) : deltaText;
    };
    v.scrub(fig, [{ node: plot, label: `${label} history`, text: (i) => `${when(i)}: ${fmt(values[i])}` }], values.length, at, read);
    v.table(fig, ['When', label], values.map((x, i) => [when(i), fmt(x)]));
    return fig;
  };
})(globalThis);
