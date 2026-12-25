/* bullet chart (Few): one measure against a target over qualitative bands, one row per measure.
   atelierViz.bulletChart([{label, value, target, bands: [a, b, max], good?, previous?, unit?}], {title?, bandNames?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;
  const NAMES = ['poor', 'fair', 'good'];

  v.bulletStatus = (value, target, bands, good = 'up', names = NAMES) => {
    const at = value <= bands[0] ? 0 : value <= bands[1] ? 1 : 2;
    return { band: names[good === 'up' ? at : 2 - at], met: good === 'up' ? value >= target : value <= target };
  };

  v.bulletChart = (rows, { title, bandNames = NAMES } = {}) => {
    const fig = v.figure('bullet', title || 'Measures against targets', title);
    const list = v.html('div', { class: 'bullet__rows' }, fig);
    const marks = [], table = [];
    for (const row of rows) {
      const { label, value, target, bands, good = 'up', previous, unit, digits, format } = row;
      const fmt = v.formatter({ unit, digits, format });
      v.num(value, `${label} value`);
      v.num(target, `${label} target`);
      if (bands?.length !== 3 || !(bands[0] > 0 && bands[0] < bands[1] && bands[1] < bands[2]))
        throw new RangeError(`${label}: bands must be three rising numbers above 0, got ${bands}`);
      if (value < 0 || target < 0) throw new RangeError(`${label}: bullet bars start at zero; negative values are not supported`);
      const max = Math.max(bands[2], value, target);
      const pct = (x) => `${(x / max) * 100}%`;
      const s = v.bulletStatus(value, target, bands, good, bandNames);
      const verdict = `${s.met ? '✓ meets' : '✕ misses'} target ${fmt(target)}`;

      v.html('div', { class: 'bullet__label' }, list, label);
      const plot = v.plot(list, 22);
      // darkest band is always the poor end, whichever direction that is
      const edges = [0, bands[0], bands[1], max];
      for (let i = 0; i < 3; i++)
        v.svg('rect', { class: `bullet__band bullet__band--${good === 'up' ? i : 2 - i}`, x: pct(edges[i]), width: pct(edges[i + 1] - edges[i]), height: '100%' }, plot);
      v.svg('rect', { class: 'bullet__bar', x: 0, width: pct(value), y: 7, height: 8 }, plot);
      if (previous !== undefined) v.svg('circle', { class: 'bullet__prev', cx: pct(v.num(previous, `${label} previous`)), cy: 11, r: 3 }, plot);
      v.svg('line', { class: 'bullet__target', x1: pct(target), x2: pct(target), y1: 3, y2: 19 }, plot);
      const read = v.html('div', { class: 'bullet__read viz__num' }, list);
      v.html('b', {}, read, fmt(value));
      v.html('span', { class: `bullet__verdict${s.met ? '' : ' bullet__verdict--miss'}` }, read, verdict);
      // names the hollow dot on the bar
      if (previous !== undefined) v.html('span', { class: 'bullet__verdict' }, read, `○ previous ${fmt(previous)}`);

      const text = `${label}: ${fmt(value)}, ${s.band}\n${verdict}${previous === undefined ? '' : `\n○ previous ${fmt(previous)}`}`;
      marks.push([{ node: plot, text }]);
      table.push([label, fmt(value), fmt(target), previous === undefined ? '' : fmt(previous), s.band, s.met ? 'yes' : 'no']);
    }
    v.marks(fig, marks);
    v.table(fig, ['Measure', 'Value', 'Target', 'Previous', 'Band', 'Met'], table);
    return fig;
  };
})(globalThis);
