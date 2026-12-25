/* ridgeline: the distribution of one measure across many groups, as overlapping histograms (no smoothing).
   atelierViz.ridgeline([{name, samples: number[]}], {domain?, bins?, overlap?, rowHeight?, title?, unit?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;

  /* share of samples per equal-width bin; the last bin includes the upper edge */
  v.histogram = (samples, bins, [lo, hi]) => {
    const out = new Array(bins).fill(0);
    for (const x of samples) {
      if (!(x >= lo && x <= hi)) throw new RangeError(`ridgeline: sample ${x} is outside the domain ${lo} to ${hi}`);
      out[Math.min(bins - 1, Math.floor(((x - lo) / (hi - lo)) * bins))] += 1 / samples.length;
    }
    return out.map((x) => +x.toPrecision(12));
  };

  v.ridgeline = (rows, { domain, bins = 48, overlap = 1.8, rowHeight = 30, title, unit, digits = 0, format } = {}) => {
    if (!rows?.length || rows.length > 60) throw new RangeError('ridgeline: 1 to 60 rows');
    if (!(Number.isInteger(bins) && bins >= 4 && bins <= 200)) throw new RangeError('ridgeline: bins must be 4 to 200');
    for (const r of rows)
      if (!r.samples?.length || !r.samples.every(Number.isFinite)) throw new TypeError(`${r.name}: samples must be a non-empty array of finite numbers`);
    let lo = Infinity, hi = -Infinity;
    for (const r of rows) for (const x of r.samples) { lo = Math.min(lo, x); hi = Math.max(hi, x); }
    const span = domain || [Math.min(0, lo), hi];
    if (!(span[1] > span[0])) throw new RangeError('ridgeline: domain has no width');
    const fmt = v.formatter({ unit, digits, format });
    const stats = rows.map((r) => ({
      name: r.name, n: r.samples.length, hist: v.histogram(r.samples, bins, span),
      p50: v.quantile(r.samples, 0.5), p90: v.quantile(r.samples, 0.9), p95: v.quantile(r.samples, 0.95), max: v.quantile(r.samples, 1),
    }));
    // one height scale for all rows, so a taller ridge really is a sharper distribution
    const peak = Math.max(...stats.flatMap((s) => s.hist));
    const xPct = (x) => ((x - span[0]) / (span[1] - span[0])) * 100;
    const H = rowHeight * overlap;

    const fig = v.figure('ridge', title || `Distributions for ${rows.length} groups`, title);
    const list = v.html('div', { class: 'ridge__rows', style: `--ridge-row:${rowHeight}px; padding-top:${H - rowHeight}px` }, fig);
    const marks = stats.map((s) => {
      v.html('div', { class: 'ridge__name' }, list, s.name);
      const cell = v.html('div', { class: 'ridge__cell' }, list);
      const plot = v.plot(cell, H);
      const inner = v.stretch(plot, bins, H);
      let d = `M0 ${H}`;
      s.hist.forEach((share, i) => { d += `V${+(H - (share / peak) * (H - 2)).toFixed(2)}H${i + 1}`; });
      v.svg('path', { class: 'ridge__area', d: `${d}V${H}` }, inner);
      v.svg('line', { class: 'ridge__median', x1: `${xPct(s.p50)}%`, x2: `${xPct(s.p50)}%`, y1: H - 9, y2: H }, plot);
      v.html('div', { class: 'ridge__read viz__num' }, list, `${fmt(s.p50)} / ${fmt(s.p95)}`);
      return [{ node: plot, text: `${s.name}: n=${s.n}\nmedian ${fmt(s.p50)}, p95 ${fmt(s.p95)}, max ${fmt(s.max)}` }];
    });
    v.html('div', {}, list);
    const axis = v.html('div', { class: 'ridge__axis viz__num' }, list);
    for (const q of [0, 0.25, 0.5, 0.75, 1]) v.html('span', {}, axis, fmt(span[0] + (span[1] - span[0]) * q));
    v.html('div', { class: 'ridge__read viz__sub' }, list, 'p50 / p95');
    v.marks(fig, marks);
    v.table(fig, ['Group', 'Samples', 'p50', 'p90', 'p95', 'Max'], stats.map((s) => [s.name, String(s.n), fmt(s.p50), fmt(s.p90), fmt(s.p95), fmt(s.max)]));
    return fig;
  };
})(globalThis);
