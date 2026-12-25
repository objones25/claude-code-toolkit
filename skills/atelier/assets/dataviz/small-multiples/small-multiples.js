/* small multiples: one panel per entity, one shared y scale, the all-panel average ghosted behind each.
   atelierViz.smallMultiples([{name, values}], {times?, title?, unit?, digits?, format?, panelHeight?, sort?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;

  v.smallMultiples = (series, { times, title, unit, digits, format, panelHeight = 56, sort = false } = {}) => {
    if (!series?.length || series.length > 100) throw new RangeError('smallMultiples: 1 to 100 series');
    const fmt = v.formatter({ unit, digits, format });
    const count = series[0].values.length;
    for (const s of series) {
      v.series(s.values, s.name);
      if (s.values.length !== count) throw new RangeError(`${s.name}: every series needs ${count} values`);
    }
    const all = series.flatMap((s) => v.present(s.values));
    const lo = Math.min(0, ...all), hi = Math.max(0, ...all);
    const at = (i) => (count === 1 ? 50 : (i / (count - 1)) * 100);
    const y = (x) => (x === null ? null : 3 + (panelHeight - 6) * (1 - (x - lo) / (hi - lo || 1)));
    const when = (i) => times?.[i] ?? `point ${i + 1}`;
    const mean = Array.from({ length: count }, (_, i) => {
      const here = v.present(series.map((s) => s.values[i]));
      return here.length ? here.reduce((a, b) => a + b, 0) / here.length : null;
    });
    const latest = (s) => s.values.findLast((x) => x !== null);
    const shown = sort ? [...series].sort((a, b) => latest(b) - latest(a)) : series;

    const fig = v.figure('multiples', title || `${series.length} panels on one scale`, title);
    v.html('p', { class: 'multiples__scale viz__sub' }, fig, `All panels ${fmt(lo)} to ${fmt(hi)}, ${when(0)} to ${when(count - 1)}. Dashed line: average of all ${series.length}.`);
    const grid = v.html('div', { class: 'multiples__grid' }, fig);
    const plots = [], reads = [];
    for (const s of shown) {
      const panel = v.html('div', { class: 'multiples__panel' }, grid);
      const head = v.html('div', { class: 'multiples__head' }, panel);
      v.html('h3', { class: 'multiples__name' }, head, s.name);
      reads.push(v.html('b', { class: 'viz__num' }, head));
      const plot = v.plot(panel, panelHeight);
      const zero = y(0);
      v.svg('line', { class: 'multiples__zero', x1: 0, x2: '100%', y1: zero, y2: zero }, plot);
      const inner = v.stretch(plot, 100, panelHeight);
      const line = (values) => v.path(values.map((x, i) => [at(i), y(x)]));
      v.svg('path', { class: 'multiples__mean', d: line(mean) }, inner);
      v.svg('path', { class: 'multiples__line', d: line(s.values) }, inner);
      const end = s.values.findLastIndex((x) => x !== null);
      v.svg('circle', { class: 'multiples__end', cx: `${at(end)}%`, cy: y(s.values[end]), r: 3 }, plot);
      plots.push({ node: plot, label: s.name, text: (i) => `${s.name}, ${when(i)}: ${fmt(s.values[i])}\naverage ${fmt(mean[i])}` });
    }
    const readAt = (i) => shown.forEach((s, n) => { reads[n].textContent = fmt(i === null ? latest(s) : s.values[i]); });
    readAt(null);
    v.scrub(fig, plots, count, at, readAt);
    v.table(fig, ['Time', ...shown.map((s) => s.name), 'Average'], Array.from({ length: count }, (_, i) => [when(i), ...shown.map((s) => fmt(s.values[i])), fmt(mean[i])]));
    return fig;
  };
})(globalThis);
