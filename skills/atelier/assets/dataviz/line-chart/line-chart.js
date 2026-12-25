/* line chart: several series over the same times, each named at the end of its line.
   Needs viz-core.js.
   atelierViz.lineChart([{name, values}], {times, highlight?, title?, unit?, digits?, format?, height?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;
  const GAP = 16, PAD = 8; // px between label centres; px above and below the data

  /* vertical scale over [min, max] rounded out to whole ticks; y is in px from the top */
  v.scaleY = (min, max, height) => {
    const step = v.niceStep((max - min || Math.abs(max) || 1) / 4);
    const lo = Math.floor(min / step) * step;
    const hi = Math.max(Math.ceil(max / step) * step, lo + step);
    const ticks = [];
    for (let i = 0; i <= 20 && lo + i * step <= hi + step / 2; i++) ticks.push(+(lo + i * step).toPrecision(12));
    return { ticks, y: (x) => PAD + (height - 2 * PAD) * (1 - (x - lo) / (hi - lo)) };
  };

  /* where each series ends (y) and where its name goes (label), names never closer than GAP */
  v.lineLayout = (series, height) => {
    for (const s of series) {
      v.series(s.values, s.name);
      if (s.values.at(-1) === null) throw new TypeError(`${s.name}: needs a value at the last time, where its name sits`);
    }
    const H = Math.max(height, (series.length - 1) * GAP + 2 * PAD);
    const all = series.flatMap((s) => v.present(s.values));
    const scale = v.scaleY(Math.min(...all), Math.max(...all), H);
    const want = series.map((s) => scale.y(s.values.at(-1)));
    const at = v.spread(want, GAP, PAD, H - PAD);
    return { ...scale, height: H, ends: want.map((y, i) => ({ y, label: at[i] })) };
  };

  /* the frame shared with fan-chart: y ticks, plot, leader column, end labels, time axis */
  v.timeFrame = (fig, { times, scale, height, fmt }) => {
    const body = v.html('div', { class: 'line-chart__body' }, fig);
    const axis = v.html('div', { class: 'line-chart__y', 'aria-hidden': 'true', style: `height:${height}px` }, body);
    const sizer = v.html('div', { class: 'line-chart__sizer' }, axis);
    for (const t of scale.ticks) {
      v.html('div', {}, sizer, fmt(t));
      v.html('span', { style: `top:${scale.y(t)}px` }, axis, fmt(t));
    }
    const svg = v.plot(body, height, { class: 'viz__plot line-chart__plot' });
    for (const t of scale.ticks) v.svg('line', { class: 'line-chart__grid', x1: 0, x2: '100%', y1: scale.y(t), y2: scale.y(t) }, svg);
    const x = (i) => (times.length === 1 ? 50 : (i / (times.length - 1)) * 100);

    /* ends: [{name, y, label (px), on?, value}] */
    const ends = (list) => {
      const lead = v.svg('svg', { class: 'line-chart__lead', width: '100%', height, 'aria-hidden': 'true' }, body);
      const column = v.html('div', { class: 'line-chart__names', 'aria-hidden': 'true', style: `height:${height}px` }, body);
      const size = v.html('div', { class: 'line-chart__sizer' }, column);
      const key = v.html('ol', { class: 'viz__key line-chart__key', 'aria-hidden': 'true' });
      [...list].sort((a, b) => a.label - b.label).forEach((end, i) => {
        v.svg('path', { class: `line-chart__leader${end.on ? ' line-chart__leader--on' : ''}`, d: `M0 ${end.y}H3L11 ${end.label}H14` }, lead);
        const fill = (row) => {
          v.html('span', { class: 'line-chart__num' }, row, String(i + 1));
          v.html('span', { class: 'line-chart__name' }, row, end.name);
        };
        fill(v.html('div', {}, size));
        fill(v.html('div', { class: `line-chart__end${end.on ? ' line-chart__end--on' : ''}`, style: `top:${end.label}px` }, column));
        v.html('li', {}, key, `${i + 1}. ${end.name}${end.value ? `: ${end.value}` : ''}`);
      });
      const xs = v.html('div', { class: 'line-chart__x', 'aria-hidden': 'true' }, body);
      const n = Math.min(5, times.length);
      for (let k = 0; k < n; k++) {
        const i = n === 1 ? 0 : Math.round((k * (times.length - 1)) / (n - 1));
        v.html('span', { style: `--at:${x(i)}`, class: k === 0 ? 'is-first' : k === n - 1 ? 'is-last' : k === 2 && n === 5 ? '' : 'is-minor' }, xs, times[i]);
      }
      fig.append(key);
    };
    return { svg, x, ends };
  };

  v.lineChart = (series, { times, highlight = [], title, unit, digits, format, height = 260 } = {}) => {
    if (!series?.length || series.length > 12) throw new RangeError('lineChart: 1 to 12 series');
    if (!times?.length || series.some((s) => s.values.length !== times.length)) throw new TypeError('lineChart: `times` needs one label per value in every series');
    for (const name of highlight) if (!series.some((s) => s.name === name)) throw new RangeError(`lineChart: no series called ${name}`);
    const fmt = v.formatter({ unit, digits, format });
    const layout = v.lineLayout(series, height);
    const fig = v.figure('line-chart', `${title || `${series.length} series`}: ${times[0]} to ${times.at(-1)}`, title);
    const frame = v.timeFrame(fig, { times, scale: layout, height: layout.height, fmt });

    const lines = v.stretch(v.svg('svg', { width: '100%', height: layout.height }, frame.svg), 1000, layout.height);
    let neutral = 0;
    // the highlighted series is drawn last, on top
    [...series.keys()].sort((a, b) => highlight.includes(series[a].name) - highlight.includes(series[b].name)).forEach((i) => {
      const s = series[i];
      const on = highlight.includes(s.name);
      v.svg('path', {
        class: `line-chart__line ${on ? 'line-chart__line--on' : `line-chart__line--${neutral++ % 3}`}`,
        d: v.path(s.values.map((val, k) => [frame.x(k) * 10, val === null ? null : layout.y(val)])),
      }, lines);
    });
    frame.ends(series.map((s, i) => ({ name: s.name, ...layout.ends[i], on: highlight.includes(s.name), value: fmt(s.values.at(-1)) })));

    v.scrub(fig, [{ node: frame.svg, label: `${title || 'Values'} over time`, text: (i) => [times[i], ...series.map((s) => `${s.name}: ${fmt(s.values[i])}`)].join('\n') }], times.length, frame.x);
    v.table(fig, ['Time', ...series.map((s) => s.name)], times.map((t, i) => [t, ...series.map((s) => fmt(s.values[i]))]));

    const index = (at) => {
      const i = times.indexOf(at);
      if (i < 0) throw new RangeError(`lineChart: no time called ${at}`);
      return i;
    };
    /* what chart-notes attaches to */
    fig.chartFrame = {
      svg: frame.svg,
      x: (at) => frame.x(index(at)),
      y: layout.y,
      value: (name, at) => {
        const s = series.find((d) => d.name === name);
        if (!s || s.values[index(at)] === null) throw new RangeError(`lineChart: no value for ${name} at ${at}`);
        return s.values[index(at)];
      },
      format: fmt,
    };
    return fig;
  };
})(globalThis);
