/* fan chart: observed history, then a central forecast inside probability bands, with optional scenarios.
   Needs viz-core.js and line-chart.js.
   atelierViz.fanChart({history: [{t, value}], forecast: [{t, mid, bands: [[lo, hi], ...]}], scenarios?: [{name, values}]},
     {method, levels, title?, unit?, digits?, format?, height?}) -> <figure>
   `method` says how the bands were built; `levels` is each band's coverage in percent, innermost first. */
(function (g) {
  const v = g.atelierViz;

  v.fanData = ({ history, forecast, scenarios = [] }, { method, levels } = {}) => {
    if (typeof method !== 'string' || !method.trim()) throw new TypeError('fanChart: `method` is required: say how the bands were built');
    if (!Array.isArray(levels) || !levels.length || levels.length > 4 || !levels.every((p, i) => p > (levels[i - 1] ?? 0) && p < 100))
      throw new TypeError('fanChart: `levels` names 1 to 4 bands in percent, increasing, e.g. [50, 80, 95]');
    if (!history?.length || !forecast?.length || history.length + forecast.length > 500) throw new RangeError('fanChart: needs history and forecast, 500 points at most');
    const all = history.map((h) => v.num(h.value, `${h.t} value`));
    for (const f of forecast) {
      v.num(f.mid, `${f.t} mid`);
      if (f.bands?.length !== levels.length) throw new TypeError(`fanChart: ${f.t} needs one band per level`);
      let inner = [f.mid, f.mid];
      for (const [lo, hi] of f.bands) {
        v.num(lo, `${f.t} low`); v.num(hi, `${f.t} high`);
        if (lo > inner[0] || hi < inner[1]) throw new RangeError(`fanChart: ${f.t}: bands must contain the central value and each other`);
        inner = [lo, hi];
      }
      all.push(...inner);
    }
    if (scenarios.length > 3) throw new RangeError('fanChart: 3 scenarios at most');
    for (const s of scenarios) {
      if (s.values?.length !== forecast.length) throw new TypeError(`fanChart: scenario ${s.name} needs one value per forecast time`);
      all.push(...s.values.map((x) => v.num(x, s.name)));
    }
    return { min: Math.min(...all), max: Math.max(...all), method: method.trim() };
  };

  v.fanChart = (data, { method, levels, title, unit, digits, format, height: asked = 280 } = {}) => {
    const { min, max, method: how } = v.fanData(data, { method, levels });
    const { history, forecast, scenarios = [] } = data;
    const fmt = v.formatter({ unit, digits, format });
    const times = [...history, ...forecast].map((d) => d.t);
    const now = history.length - 1;
    // as lineLayout does: tall enough for every end label (3 bounds and the scenarios, 16px apart)
    const height = Math.max(asked, (2 + scenarios.length) * 16 + 16);
    const scale = v.scaleY(min, max, height);
    const outer = levels.length - 1;
    const fig = v.figure('line-chart fan-chart', `${title || 'Forecast'}: observed to ${times[now]}, forecast to ${times.at(-1)}`, title);
    const head = v.html('div', { class: 'fan-chart__head viz__sub', 'aria-hidden': 'true' }, fig);
    v.html('span', {}, head, `Observed to ${times[now]}`);
    v.html('span', {}, head, 'Forecast to the right of the rule');
    const frame = v.timeFrame(fig, { times, scale, height, fmt });
    const paint = v.stretch(v.svg('svg', { width: '100%', height }, frame.svg), 1000, height);
    const at = (i, val) => [frame.x(i) * 10, scale.y(val)];
    const last = history[now].value;

    // outer band first; the same translucent fill stacks into darker steps toward the centre
    for (let b = outer; b >= 0; b--) {
      const edge = (side) => [at(now, last), ...forecast.map((f, i) => at(now + 1 + i, f.bands[b][side]))];
      v.svg('path', { class: 'fan-chart__band', d: `${v.path(edge(1))}L${edge(0).reverse().map((p) => p.join(' ')).join('L')}Z` }, paint);
    }
    v.svg('path', { class: 'fan-chart__history', d: v.path(history.map((h, i) => at(i, h.value))) }, paint);
    const ahead = (values) => v.path([at(now, last), ...values.map((val, i) => at(now + 1 + i, val))]);
    v.svg('path', { class: 'fan-chart__mid', d: ahead(forecast.map((f) => f.mid)) }, paint);
    scenarios.forEach((s, i) => v.svg('path', { class: `fan-chart__scenario fan-chart__scenario--${i}`, d: ahead(s.values) }, paint));
    v.svg('line', { class: 'fan-chart__now', x1: `${frame.x(now)}%`, x2: `${frame.x(now)}%`, y1: 0, y2: height }, frame.svg);

    const end = forecast.at(-1);
    const list = [
      { name: `Central ${fmt(end.mid)}`, val: end.mid, on: true },
      { name: `${levels[outer]}% high ${fmt(end.bands[outer][1])}`, val: end.bands[outer][1] },
      { name: `${levels[outer]}% low ${fmt(end.bands[outer][0])}`, val: end.bands[outer][0] },
      ...scenarios.map((s) => ({ name: `${s.name} ${fmt(s.values.at(-1))}`, val: s.values.at(-1) })),
    ];
    const placed = v.spread(list.map((d) => scale.y(d.val)), 16, 8, height - 8);
    frame.ends(list.map((d, i) => ({ name: d.name, y: scale.y(d.val), label: placed[i], on: d.on })));

    const key = v.html('ul', { class: 'viz__key fan-chart__key' }, fig);
    const item = (cls, text) => v.html('span', { class: `fan-chart__swatch ${cls}`, 'aria-hidden': 'true' }, v.html('li', {}, key, text));
    item('fan-chart__swatch--history', 'Observed');
    item('fan-chart__swatch--mid', 'Central forecast');
    levels.forEach((p, i) => item(`fan-chart__swatch--band${i}`, `${p}% band`));
    scenarios.forEach((s, i) => item(`fan-chart__swatch--scenario${i}`, `Scenario: ${s.name}`));
    for (const span of key.querySelectorAll('span')) span.parentElement.prepend(span);
    v.html('p', { class: 'fan-chart__method' }, fig, `How the bands were built: ${how}`);

    const bands = (f) => levels.map((p, i) => `${p}%: ${fmt(f.bands[i][0])} to ${fmt(f.bands[i][1])}`);
    const text = (i) => {
      if (i <= now) return `${times[i]}\nObserved: ${fmt(history[i].value)}`;
      const f = forecast[i - now - 1];
      return [times[i], `Central forecast: ${fmt(f.mid)}`, ...bands(f), ...scenarios.map((s) => `${s.name}: ${fmt(s.values[i - now - 1])}`)].join('\n');
    };
    v.scrub(fig, [{ node: frame.svg, label: `${title || 'Forecast'} over time`, text }], times.length, frame.x);
    v.table(fig, ['Time', 'Observed', 'Central', ...levels.flatMap((p) => [`${p}% low`, `${p}% high`]), ...scenarios.map((s) => s.name)], times.map((t, i) => {
      const f = forecast[i - now - 1];
      return [t, f ? '' : fmt(history[i].value), f ? fmt(f.mid) : '', ...levels.flatMap((_, b) => (f ? f.bands[b].map(fmt) : ['', ''])), ...scenarios.map((s) => (f ? fmt(s.values[i - now - 1]) : ''))];
    }));

    fig.chartFrame = {
      svg: frame.svg,
      x: (t) => {
        if (!times.includes(t)) throw new RangeError(`fanChart: no time called ${t}`);
        return frame.x(times.indexOf(t));
      },
      y: scale.y,
      value: (series, t) => {
        const i = times.indexOf(t);
        const val = series === 'observed' ? history[i]?.value : series === 'central' ? forecast[i - now - 1]?.mid : undefined;
        if (val === undefined) throw new RangeError(`fanChart: no ${series} value at ${t}; series is 'observed' or 'central'`);
        return val;
      },
      format: fmt,
    };
    return fig;
  };
})(globalThis);
