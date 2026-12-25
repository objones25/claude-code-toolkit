/* sparkline table: a plain, sortable table whose trend column can be read point by point.
   atelierViz.sparklineTable([{name, values, unit?, digits?, format?}], {times?, shared?, nameLabel?, title?, unit?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;

  /* first, last, min and max of a series with gaps, and where they are */
  v.summary = (values) => {
    const first = values.find((x) => x !== null);
    const iLast = values.findLastIndex((x) => x !== null);
    const present = v.present(values);
    const min = Math.min(...present), max = Math.max(...present);
    return { first, last: values[iLast], iLast, min, iMin: values.indexOf(min), max, iMax: values.indexOf(max) };
  };

  v.sparklineTable = (rows, { times, shared = false, nameLabel = 'Name', title, unit, digits, format, height = 28 } = {}) => {
    if (!rows?.length || rows.length > 200) throw new RangeError('sparklineTable: 1 to 200 rows');
    const count = rows[0].values.length;
    for (const r of rows) {
      v.series(r.values, r.name);
      if (r.values.length !== count) throw new RangeError(`${r.name}: every row needs ${count} values`);
    }
    const when = (i) => times?.[i] ?? `point ${i + 1}`;
    const at = (i) => (count === 1 ? 50 : (i / (count - 1)) * 100);
    const data = rows.map((r) => {
      const opts = { unit: r.unit ?? unit, digits: r.digits ?? digits, format: r.format ?? format };
      return { ...r, opts, s: v.summary(r.values), fmt: v.formatter(opts) };
    });
    const lo = Math.min(...data.map((d) => d.s.min)), hi = Math.max(...data.map((d) => d.s.max));
    const change = (d) => +(d.s.last - d.s.first).toPrecision(12);

    const scale = shared ? 'All rows share one scale.' : 'Each row has its own scale, so compare shapes, not heights.';
    const fig = v.figure('sparktable', title || `Trends for ${rows.length} rows`, title);
    const wrap = v.html('div', { class: 'sparktable__wrap' }, fig);
    const table = v.html('table', { class: 'sparktable__table' }, wrap);
    v.html('caption', { class: 'viz__sub' }, table, `${when(0)} to ${when(count - 1)}. ${scale} ○ low and high, ● last.`);
    const head = v.html('tr', {}, v.html('thead', {}, table));
    const body = v.html('tbody', {}, table);

    const built = data.map((d) => {
      const tr = v.html('tr', {}, body);
      v.html('th', { scope: 'row' }, tr, d.name);
      const cell = v.html('td', { class: 'sparktable__trend' }, tr);
      const plot = v.plot(cell, height);
      const [bottom, top] = shared ? [lo, hi] : [d.s.min, d.s.max];
      const y = (x) => (x === null ? null : 4 + (height - 8) * (top === bottom ? 0.5 : 1 - (x - bottom) / (top - bottom)));
      v.svg('path', { class: 'sparktable__line', d: v.path(d.values.map((x, i) => [at(i), y(x)])) }, v.stretch(plot, 100, height));
      const dot = (i, cls) => v.svg('circle', { class: cls, cx: `${at(i)}%`, cy: y(d.values[i]), r: 3 }, plot);
      dot(d.s.iMin, 'sparktable__extreme');
      dot(d.s.iMax, 'sparktable__extreme');
      dot(d.s.iLast, 'sparktable__last');
      v.html('td', { class: 'sparktable__minor' }, tr, d.fmt(d.s.min));
      v.html('td', { class: 'sparktable__minor' }, tr, d.fmt(d.s.max));
      v.html('td', { class: 'sparktable__now' }, tr, d.fmt(d.s.last));
      const diff = change(d);
      v.html('td', { class: 'sparktable__change' }, tr, `${diff > 0 ? '▲ +' : diff < 0 ? '▼ −' : '■ ±'}${v.changeText(diff, d.opts)}`);
      return { d, tr, node: plot, label: `${d.name} trend`, text: (i) => `${d.name}, ${when(i)}: ${d.fmt(d.values[i])}` };
    });
    v.scrub(fig, built, count, at);

    const columns = [
      [nameLabel, (d) => d.name], ['Trend'], ['Low', (d) => d.s.min, 'sparktable__minor'], ['High', (d) => d.s.max, 'sparktable__minor'],
      ['Last', (d) => d.s.last], ['Change', change, 'sparktable__change'],
    ];
    let sorted = null;
    for (const [label, key, cls] of columns) {
      const th = v.html('th', { scope: 'col', class: cls }, head);
      if (!key) { th.textContent = label; th.className = 'sparktable__trend'; continue; }
      const button = v.html('button', { type: 'button' }, th, label);
      button.addEventListener('click', () => {
        // numbers start largest first, names A to Z; a second press reverses
        const dir = sorted?.th === th ? -sorted.dir : 1;
        sorted?.th.removeAttribute('aria-sort');
        sorted = { th, dir };
        const numeric = typeof key(built[0].d) === 'number';
        const order = [...built].sort((a, b) => dir * (numeric ? key(b.d) - key(a.d) : String(key(a.d)).localeCompare(String(key(b.d)), undefined, { numeric: true })));
        body.append(...order.map((r) => r.tr));
        th.setAttribute('aria-sort', (numeric ? dir > 0 : dir < 0) ? 'descending' : 'ascending');
      });
    }
    v.table(fig, [nameLabel, ...Array.from({ length: count }, (_, i) => when(i))], data.map((d) => [d.name, ...d.values.map(d.fmt)]));
    return fig;
  };
})(globalThis);
