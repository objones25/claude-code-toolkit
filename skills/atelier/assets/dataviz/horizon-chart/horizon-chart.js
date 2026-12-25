/* horizon chart: many series in 28px rows. Each band up is one shade stronger and restarts from the floor.
   atelierViz.horizonChart([{name, values}], {times?, max?, bands?, rowHeight?, title?, unit?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;

  v.bandFill = (value, max, bands) => Array.from({ length: bands }, (_, k) => Math.max(0, Math.min(1, value / (max / bands) - k)));

  v.horizonChart = (series, { times, max, bands = 4, rowHeight = 28, title, unit, digits, format } = {}) => {
    if (!series?.length || series.length > 200) throw new RangeError('horizonChart: 1 to 200 series');
    if (!Number.isInteger(bands) || bands < 2 || bands > 6) throw new RangeError('horizonChart: bands must be 2 to 6');
    const fmt = v.formatter({ unit, digits, format });
    const count = series[0].values.length;
    for (const s of series) {
      v.series(s.values, s.name);
      if (s.values.length !== count) throw new RangeError(`${s.name}: every series needs ${count} values`);
      if (v.present(s.values).some((x) => x < 0)) throw new RangeError(`${s.name}: horizon rows start at zero; negative values are not supported`);
    }
    // one shared scale, so rows compare honestly
    const top = max ?? Math.max(...series.flatMap((s) => v.present(s.values)));
    if (!(top > 0)) throw new RangeError('horizonChart: max must be above 0');
    if (series.some((s) => v.present(s.values).some((x) => x > top))) throw new RangeError(`horizonChart: a value exceeds max ${top}`);
    const when = (i) => times?.[i] ?? `point ${i + 1}`;
    const shade = (k) => `color-mix(in oklab, var(--horizon-hi, var(--viz-seq-hi)) ${Math.round(((k + 1) / bands) * 100)}%, var(--horizon-lo, var(--viz-seq-lo)))`;

    const fig = v.figure('horizon', title || `${series.length} series over time`, title);
    const list = v.html('div', { class: 'horizon__rows' }, fig);
    const plots = [], reads = [];
    for (const s of series) {
      v.html('div', { class: 'horizon__name' }, list, s.name);
      const plot = v.plot(list, rowHeight);
      const inner = v.stretch(plot, count, 1);
      for (let k = 0; k < bands; k++) {
        // step columns, so a band threshold is never crossed by interpolation
        let d = 'M0 1';
        s.values.forEach((x, i) => { const y = 1 - (x === null ? 0 : v.bandFill(x, top, bands)[k]); d += `V${+y.toFixed(4)}H${i + 1}`; });
        v.svg('path', { d: `${d}V1Z`, style: `fill:${shade(k)}` }, inner);
      }
      s.values.forEach((x, i) => { if (x === null) v.svg('line', { class: 'horizon__gap', x1: i, x2: i + 1, y1: 0.5, y2: 0.5 }, inner); });
      reads.push(v.html('div', { class: 'horizon__read viz__num' }, list));
      plots.push({ node: plot, label: s.name, text: (i) => `${s.name}, ${when(i)}: ${fmt(s.values[i])}` });
    }
    v.html('div', {}, list);
    const axis = v.html('div', { class: 'horizon__axis viz__num' }, list);
    v.html('span', {}, axis, when(0));
    const cursorLabel = v.html('b', {}, axis);
    v.html('span', {}, axis, when(count - 1));
    v.html('div', {}, list);

    const key = v.html('ul', { class: 'viz__key viz__num' }, fig);
    for (let k = 0; k < bands; k++) {
      const li = v.html('li', {}, key);
      v.html('span', { class: 'horizon__swatch', style: `background:${shade(k)}`, 'aria-hidden': 'true' }, li);
      v.html('span', {}, li, `${fmt((top / bands) * k)} to ${fmt((top / bands) * (k + 1))}`);
    }
    v.html('li', {}, key, '┄ no data');

    const readAt = (i) => {
      series.forEach((s, n) => { reads[n].textContent = fmt(s.values[i ?? count - 1]); });
      cursorLabel.textContent = i === null ? `values at ${when(count - 1)}` : `values at ${when(i)}`;
    };
    readAt(null);
    v.scrub(fig, plots, count, (i) => ((i + 0.5) / count) * 100, readAt);
    v.table(fig, ['Time', ...series.map((s) => s.name)], Array.from({ length: count }, (_, i) => [when(i), ...series.map((s) => fmt(s.values[i]))]));
    return fig;
  };
})(globalThis);
