/* waffle chart: a share of 100 squares a reader can count. Fill and texture both identify a part.
   atelierViz.waffleChart({parts: [{label, value}], total?, title?, restLabel?, unit?, size?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;
  const TEXTURES = ['solid', 'hatch', 'dots', 'cross'];

  /* squares per part, by largest remainder, so the grid never gains or loses one to rounding */
  v.apportion = (values, total) => {
    values.forEach((x) => { if (!(Number.isFinite(x) && x >= 0)) throw new TypeError(`waffle: part values must be 0 or more, got ${x}`); });
    const sum = values.reduce((a, b) => a + b, 0);
    if (!(total > 0) || sum > total * (1 + 1e-9)) throw new RangeError(`waffle: parts sum to ${sum}, more than the total ${total}`);
    const exact = values.map((x) => (x / total) * 100);
    const cells = exact.map(Math.floor);
    let spare = Math.round((sum / total) * 100) - cells.reduce((a, b) => a + b, 0);
    for (const i of exact.map((x, i) => i).sort((a, b) => (exact[b] - cells[b]) - (exact[a] - cells[a]) || a - b)) {
      if (spare-- <= 0) break;
      cells[i]++;
    }
    return cells;
  };

  v.waffleChart = ({ parts, total, title, restLabel = 'Rest', unit, digits, format, size = 168 }) => {
    if (!parts?.length || parts.length > 4) throw new RangeError('waffle: 1 to 4 parts; fold the others into one');
    const sum = parts.reduce((a, p) => a + p.value, 0);
    const whole = total ?? sum;
    const cells = v.apportion(parts.map((p) => p.value), whole);
    const fmt = v.formatter({ unit, digits, format });
    const share = (x) => `${v.formatter({ digits: 1 })((x / whole) * 100)}%`;
    const rows = parts.map((p, i) => ({ ...p, cells: cells[i] }));
    const rest = whole - sum;
    if (rest > whole * 1e-9) rows.push({ label: restLabel, value: rest, cells: 100 - cells.reduce((a, b) => a + b, 0), rest: true });

    const fig = v.figure('waffle', `${title || 'Share of total'}: ${rows.map((r) => `${r.label} ${share(r.value)}`).join(', ')}`, title);
    const body = v.html('div', { class: 'waffle__body' }, fig);
    const svg = v.svg('svg', { viewBox: '0 0 100 100', width: size, height: size, class: 'waffle__grid' }, body);
    const key = v.html('ul', { class: 'waffle__key' }, body);
    const marks = [];
    let at = 0;
    rows.forEach((r, i) => {
      const color = `var(--waffle-${i + 1}, var(--viz-${i + 1}))`;
      const fill = r.rest ? null : TEXTURES[i] === 'solid' ? color : v.texture(svg, TEXTURES[i], color);
      const group = v.svg('g', { class: `waffle__part${r.rest ? ' waffle__part--rest' : ''}` }, svg);
      for (let n = 0; n < r.cells; n++, at++) {
        const rect = v.svg('rect', { x: (at % 10) * 10 + 0.8, y: 90 - Math.floor(at / 10) * 10 + 0.8, width: 8.4, height: 8.4 }, group);
        if (fill) rect.style.fill = fill;
      }
      const text = `${r.label}: ${fmt(r.value)} of ${fmt(whole)}, ${share(r.value)}`;
      if (r.cells) marks.push({ node: group, text });

      const li = v.html('li', {}, key);
      const sw = v.svg('svg', { width: 12, height: 12, 'aria-hidden': 'true' }, li);
      const box = v.svg('rect', { x: 0.5, y: 0.5, width: 11, height: 11 }, sw);
      if (fill) box.style.fill = TEXTURES[i] === 'solid' ? color : v.texture(sw, TEXTURES[i], color);
      else box.setAttribute('class', 'waffle__empty');
      v.html('span', {}, li, r.label);
      v.html('b', { class: 'viz__num' }, li, share(r.value));
      v.html('span', { class: 'viz__sub viz__num' }, li, `${fmt(r.value)}${!r.cells && r.value > 0 ? ', under one square' : ''}`);
    });
    v.marks(fig, [marks]);
    v.table(fig, ['Part', 'Value', 'Share', 'Squares'], rows.map((r) => [r.label, fmt(r.value), share(r.value), String(r.cells)]));
    return fig;
  };
})(globalThis);
