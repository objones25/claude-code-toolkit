/* slope chart: many items at two points in time. Labels are moved apart, never dropped or overlapped;
   a short leader leads back to the true value.
   atelierViz.slopeChart([{name, before, after}], {labels: [a, b], highlight?, title?, unit?, height?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;
  const GAP = 16; // px between label centres

  /* positions at least `gap` apart inside [lo, hi], keeping order and staying as close to `want` as possible */
  v.spread = (want, gap, lo, hi) => {
    if (gap * (want.length - 1) > hi - lo) throw new RangeError(`spread: ${want.length} labels need more than ${hi - lo}px`);
    const order = want.map((_, i) => i).sort((a, b) => want[a] - want[b]);
    const blocks = [];
    for (const i of order) {
      let block = { items: [i], sum: want[i] };
      const start = (b) => Math.max(lo, Math.min(hi - gap * (b.items.length - 1), b.sum / b.items.length));
      // a block that runs into the one before it merges with it and re-centres
      while (blocks.length && start(blocks.at(-1)) + gap * blocks.at(-1).items.length > start(block)) {
        const prev = blocks.pop();
        block = { items: [...prev.items, ...block.items], sum: prev.sum + block.sum - gap * prev.items.length * block.items.length };
      }
      block.start = start;
      blocks.push(block);
    }
    const out = [];
    for (const b of blocks) b.items.forEach((i, k) => { out[i] = b.start(b) + k * gap; });
    return out;
  };

  v.slopeChart = (items, { labels, highlight = [], title, unit, digits, format, height = 320 } = {}) => {
    if (labels?.length !== 2) throw new TypeError('slopeChart: `labels` names the two time points');
    if (!items?.length || items.length > 60) throw new RangeError('slopeChart: 1 to 60 items');
    for (const d of items) { v.num(d.before, `${d.name} before`); v.num(d.after, `${d.name} after`); }
    const fmt = v.formatter({ unit, digits, format });
    const all = items.flatMap((d) => [d.before, d.after]);
    const min = Math.min(...all), max = Math.max(...all);
    const PAD = 10;
    const H = Math.max(height, (items.length - 1) * GAP + 2 * PAD);
    const y = (x) => (max === min ? H / 2 : PAD + (H - 2 * PAD) * (1 - (x - min) / (max - min)));
    const change = (d) => {
      const diff = +(d.after - d.before).toPrecision(12);
      return `${diff > 0 ? '▲ +' : diff < 0 ? '▼ −' : '■ ±'}${fmt(Math.abs(diff))}`;
    };

    const fig = v.figure('slope', `${title || `${items.length} items`}: ${labels[0]} to ${labels[1]}`, title);
    const body = v.html('div', { class: 'slope__body' }, fig);
    v.html('div', { class: 'slope__head viz__num' }, body, labels[0]);
    v.html('div', {}, body);
    v.html('div', { class: 'slope__head slope__head--after viz__num' }, body, labels[1]);
    const side = (key) => {
      const column = v.html('div', { class: `slope__side slope__side--${key}`, 'aria-hidden': 'true', style: `height:${H}px` }, body);
      const at = v.spread(items.map((d) => y(d[key])), GAP, PAD, H - PAD);
      // the labels are positioned, so an invisible copy gives the column its width
      const sizer = v.html('div', { class: 'slope__sizer' }, column);
      // name and value are separate so a narrow column cuts the name, never the number
      const fill = (row, d) => {
        const parts = [['slope__name', d.name], ['slope__value', fmt(d[key])]];
        for (const [cls, content] of key === 'before' ? parts : parts.reverse()) v.html('span', { class: cls }, row, content);
      };
      items.forEach((d, i) => {
        fill(v.html('div', { class: 'slope__row' }, sizer), d);
        fill(v.html('div', { class: `slope__label slope__row${highlight.includes(d.name) ? ' slope__label--on' : ''}`, style: `top:${at[i]}px` }, column), d);
      });
      return at;
    };
    const left = side('before');
    const plot = v.plot(body, H, { role: 'group', 'aria-label': `${labels[0]} to ${labels[1]}` });
    const right = side('after');

    const marks = items.map((d, i) => {
      const node = v.svg('g', { class: `slope__item${highlight.includes(d.name) ? ' slope__item--on' : ''}` }, plot);
      const a = y(d.before), b = y(d.after);
      // leader from the label to the value, then the slope itself
      v.svg('line', { class: 'slope__leader', x1: 0, x2: '6%', y1: left[i], y2: a }, node);
      v.svg('line', { class: 'slope__leader', x1: '94%', x2: '100%', y1: b, y2: right[i] }, node);
      v.svg('line', { class: 'slope__hit', x1: '6%', x2: '94%', y1: a, y2: b }, node);
      v.svg('line', { class: 'slope__line', x1: '6%', x2: '94%', y1: a, y2: b }, node);
      v.svg('circle', { class: 'slope__dot', cx: '6%', cy: a, r: 3 }, node);
      v.svg('circle', { class: 'slope__dot', cx: '94%', cy: b, r: 3 }, node);
      return { node, text: `${d.name}: ${fmt(d.before)} to ${fmt(d.after)}\n${change(d)}` };
    });
    v.html('p', { class: 'viz__sub slope__note' }, fig, `Height is the value, from ${fmt(min)} to ${fmt(max)}.`);
    // arrow keys walk the items from the top of the later column
    v.marks(fig, [[...marks.keys()].sort((a, b) => right[a] - right[b]).map((i) => marks[i])]);
    v.table(fig, ['Item', labels[0], labels[1], 'Change'], items.map((d) => [d.name, fmt(d.before), fmt(d.after), change(d)]));
    return fig;
  };
})(globalThis);
