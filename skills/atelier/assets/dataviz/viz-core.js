/* atelier-dataviz core: load before any piece. Classic script; fills window.atelierViz.
   Charts are SVG in percentages plus HTML text, styled with tokens, so they resize and re-theme
   without redrawing: no ResizeObserver, no theme listener, nothing to destroy. */
(function (g) {
  const v = (g.atelierViz = g.atelierViz || {});
  const NS = 'http://www.w3.org/2000/svg';
  let ids = 0;

  v.uid = (prefix) => `${prefix}-${++ids}`;

  /* ---- data checks and arithmetic ---- */
  v.series = (values, name) => {
    if (!Array.isArray(values) || !values.every((x) => x === null || Number.isFinite(x)) || !values.some((x) => x !== null))
      throw new TypeError(`${name}: expected an array of finite numbers or null (gap), with at least one number`);
    if (values.length > 5000) throw new RangeError(`${name}: ${values.length} points; aggregate to 5000 or fewer`);
    return values;
  };
  v.present = (values) => values.filter((x) => x !== null);
  v.num = (x, name) => {
    if (!Number.isFinite(x)) throw new TypeError(`${name}: expected a finite number, got ${x}`);
    return x;
  };
  v.quantile = (values, q) => {
    const s = [...values].sort((a, b) => a - b);
    const at = (s.length - 1) * q;
    const lo = Math.floor(at);
    return s[lo] + ((s[lo + 1] ?? s[lo]) - s[lo]) * (at - lo);
  };
  /* the 1, 2 or 5 times a power of ten at or above x, for axis ticks */
  v.niceStep = (x) => {
    const unit = 10 ** Math.floor(Math.log10(x));
    return [1, 2, 5, 10].find((m) => m * unit >= x * (1 - 1e-9)) * unit;
  };
  /* formatter: unit goes after the number; pass `format` to override everything */
  v.formatter = ({ format, unit = '', digits } = {}) => {
    const nf = new Intl.NumberFormat('en-US', { maximumFractionDigits: digits ?? 2 });
    // unless digits are asked for, small values keep two significant digits so 0.004 does not print as 0
    const small = digits === undefined ? new Intl.NumberFormat('en-US', { maximumSignificantDigits: 2 }) : nf;
    const number = (x) => (Math.abs(x) < 1e-12 ? nf.format(0) : (Math.abs(x) < 1 ? small : nf).format(x)); // 1e-12: float noise
    return format || ((x) => (x === null ? 'no data' : `${number(x)}${unit === '%' || !unit ? unit : ` ${unit}`}`));
  };

  /* the size of a change; between two percentages it is points, not percent */
  v.changeText = (diff, { unit, digits, format } = {}) =>
    unit === '%' ? `${v.formatter({ digits })(Math.abs(diff))} pts` : v.formatter({ unit, digits, format })(Math.abs(diff));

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

  /* ---- DOM ---- */
  const make = (node, attrs, parent, text) => {
    for (const [k, val] of Object.entries(attrs || {})) if (val !== undefined) node.setAttribute(k, val);
    if (text !== undefined) node.textContent = text;
    if (parent) parent.append(node);
    return node;
  };
  v.html = (tag, attrs, parent, text) => make(document.createElement(tag), attrs, parent, text);
  v.svg = (tag, attrs, parent, text) => make(document.createElementNS(NS, tag), attrs, parent, text);

  v.figure = (cls, label, caption) => {
    const fig = v.html('figure', { class: `viz ${cls}`, 'aria-label': label });
    if (caption) v.html('figcaption', { class: 'viz__title' }, fig, caption);
    return fig;
  };
  /* full-width svg of a fixed pixel height; x positions are percentages */
  v.plot = (parent, height, attrs) => v.svg('svg', { width: '100%', height, class: 'viz__plot', ...attrs }, parent);
  /* stretched coordinate space for paths: x in 0..w, y in 0..h, strokes keep their pixel width */
  v.stretch = (parent, w, h, attrs) =>
    v.svg('svg', { viewBox: `0 0 ${w} ${h}`, preserveAspectRatio: 'none', width: '100%', height: '100%', overflow: 'visible', ...attrs }, parent);
  /* path through [x, y] points; null y breaks the line (a gap stays a gap) */
  v.path = (points) => {
    let d = '', pen = 'M';
    for (const [x, y] of points) {
      if (y === null) { pen = 'M'; continue; }
      d += `${pen}${+x.toFixed(3)} ${+y.toFixed(3)}${pen === 'M' ? 'h0' : ''}`; // h0: a lone point between gaps still shows
      pen = 'L';
    }
    return d;
  };

  /* the text twin: a disclosure holding the real values */
  v.table = (fig, head, rows) => {
    const box = v.html('details', { class: 'viz__data' }, fig);
    v.html('summary', {}, box, 'Data');
    const scroll = v.html('div', { class: 'viz__scroll', tabindex: 0, role: 'region', 'aria-label': `${fig.getAttribute('aria-label')}: data` }, box);
    const table = v.html('table', {}, scroll);
    const tr = v.html('tr', {}, v.html('thead', {}, table));
    for (const h of head) v.html('th', { scope: 'col' }, tr, h);
    const body = v.html('tbody', {}, table);
    for (const row of rows) {
      const r = v.html('tr', {}, body);
      row.forEach((cell, i) => v.html(i ? 'td' : 'th', i ? {} : { scope: 'row' }, r, cell));
    }
  };

  /* ---- tooltips ---- */
  const tooltip = (fig) => {
    const tip = v.html('div', { class: 'viz__tip', 'aria-hidden': 'true' }, fig);
    tip.hidden = true;
    return {
      show(node, text, clientX) {
        tip.textContent = text;
        tip.hidden = false;
        const f = fig.getBoundingClientRect(), n = node.getBoundingClientRect();
        const x = (clientX ?? n.left + n.width / 2) - f.left - tip.offsetWidth / 2;
        const above = n.top - f.top - tip.offsetHeight - 6;
        tip.style.left = `${Math.max(0, Math.min(x, f.width - tip.offsetWidth))}px`;
        tip.style.top = `${above < -24 ? n.bottom - f.top + 6 : above}px`;
      },
      hide() { tip.hidden = true; },
    };
  };

  /* Discrete marks. rows: [[{node, text}]]. One tab stop for the chart; arrows move inside it.
     byColumn: rows are columns on screen (calendar weeks), so the arrow axes swap. */
  v.marks = (fig, rows, { byColumn = false } = {}) => {
    const tip = tooltip(fig);
    let current = null;
    // role="img" marks do not tell a screen reader that arrows move between them
    if (rows.reduce((n, row) => n + row.length, 0) > 1) {
      const id = v.uid('viz-keys');
      v.html('p', { id, class: 'viz__sr' }, fig, 'Arrow keys move between points. The data table below has every value.');
      fig.setAttribute('aria-describedby', id);
    }
    rows.forEach((row, r) => row.forEach(({ node, text }, c) => {
      make(node, { tabindex: current ? -1 : 0, role: 'img', 'aria-label': text });
      node.classList.add('viz__mark');
      current = current || node;
      node.addEventListener('pointerenter', () => tip.show(node, text));
      node.addEventListener('pointerleave', tip.hide);
      node.addEventListener('blur', tip.hide);
      node.addEventListener('focus', () => {
        current.setAttribute('tabindex', -1);
        current = node;
        node.setAttribute('tabindex', 0);
        tip.show(node, text);
      });
      node.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') return tip.hide();
        const key = byColumn ? { ArrowUp: 'ArrowLeft', ArrowDown: 'ArrowRight', ArrowLeft: 'ArrowUp', ArrowRight: 'ArrowDown' }[e.key] || e.key : e.key;
        const step = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0], Home: [0, -Infinity], End: [0, Infinity] }[key];
        if (!step) return;
        e.preventDefault();
        const nextRow = rows[Math.max(0, Math.min(rows.length - 1, r + step[0]))];
        nextRow[Math.max(0, Math.min(nextRow.length - 1, c + step[1]))]?.node.focus();
      });
    }));
  };

  /* A shared time cursor over one or more plots. Hover or arrow keys move it; every plot follows.
     Each plot is exposed as a slider so screen readers announce the value under the cursor.
     plots: [{node, text(i)}]; count: samples; at(i): x position in percent; onMove(i | null) */
  v.scrub = (fig, plots, count, at, onMove) => {
    const tip = tooltip(fig);
    let index = count - 1;
    const lines = plots.map(({ node }) => v.svg('line', { class: 'viz__cursor', y1: 0, y2: '100%', visibility: 'hidden' }, node));
    const move = (i, plot, clientX) => {
      index = Math.max(0, Math.min(count - 1, i));
      for (const line of lines) make(line, { x1: `${at(index)}%`, x2: `${at(index)}%`, visibility: 'visible' });
      plots.forEach((p) => make(p.node, { 'aria-valuenow': index, 'aria-valuetext': p.text(index) }));
      tip.show(plot.node, plot.text(index), clientX);
      onMove?.(index);
    };
    const clear = () => {
      for (const line of lines) line.setAttribute('visibility', 'hidden');
      tip.hide();
      onMove?.(null);
    };
    // one tab stop per chart: up and down reach the other plots
    plots.forEach((plot, p) => {
      plot.node.addEventListener('focus', () => plots.forEach((q) => q.node.setAttribute('tabindex', q === plot ? 0 : -1)));
      make(plot.node, { tabindex: p ? -1 : 0, role: 'slider', 'aria-valuemin': 0, 'aria-valuemax': count - 1, 'aria-valuenow': index, 'aria-valuetext': plot.text(index), 'aria-label': plot.label });
      plot.node.classList.add('viz__mark');
      plot.node.addEventListener('pointermove', (e) => {
        const box = plot.node.getBoundingClientRect();
        const pct = ((e.clientX - box.left) / box.width) * 100;
        let best = 0;
        for (let i = 1; i < count; i++) if (Math.abs(at(i) - pct) < Math.abs(at(best) - pct)) best = i;
        move(best, plot, e.clientX);
      });
      plot.node.addEventListener('pointerleave', clear);
      plot.node.addEventListener('blur', clear);
      plot.node.addEventListener('focus', () => move(index, plot));
      plot.node.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') return clear();
        const to = { ArrowLeft: index - 1, ArrowRight: index + 1, PageDown: index - 10, PageUp: index + 10, Home: 0, End: count - 1 }[e.key];
        if (to !== undefined) { e.preventDefault(); return move(to, plot); }
        const step = { ArrowUp: -1, ArrowDown: 1 }[e.key];
        if (step === undefined) return;
        e.preventDefault();
        // with no other plot to reach, up raises the value, as on any slider
        if (plots.length === 1) return move(index - step, plot);
        // screen order, which a sort may have changed
        const order = [...plots].sort((a, b) => (a.node.compareDocumentPosition(b.node) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1));
        order[order.indexOf(plot) + step]?.node.focus();
      });
    });
  };

  /* texture fills, so categories never rest on color alone. returns a url() for fill */
  v.texture = (svg, kind, color) => {
    const id = v.uid('viz-tex');
    const p = v.svg('pattern', { id, width: 4, height: 4, patternUnits: 'userSpaceOnUse' }, v.svg('defs', {}, svg));
    v.svg('rect', { width: 4, height: 4, style: `fill:${color}` }, p);
    const cut = { style: 'fill:none;stroke:var(--viz-surface, var(--surface));stroke-width:1.4' };
    if (kind === 'hatch') v.svg('path', { d: 'M-1 1l2-2M0 4l4-4M3 5l2-2', ...cut }, p);
    if (kind === 'cross') v.svg('path', { d: 'M0 2H4M2 0V4', ...cut }, p);
    if (kind === 'dots') v.svg('circle', { cx: 2, cy: 2, r: 1.1, style: 'fill:var(--viz-surface, var(--surface))' }, p);
    return `url(#${id})`;
  };
})(globalThis);
