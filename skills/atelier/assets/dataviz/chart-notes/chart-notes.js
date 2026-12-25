/* chart notes: numbered callouts, shaded ranges and threshold lines on a line-chart, fan-chart or slope-chart.
   atelierViz.chartNotes(figure, notes, {collapse_px?}) -> figure
   notes: {at, series, text} | {from, to, text} | {y, text} | {band: [lo, hi], text} */
(function (g) {
  const v = g.atelierViz;

  v.noteKind = (n) => {
    const kinds = [n.at !== undefined && n.series !== undefined && 'point', n.from !== undefined && n.to !== undefined && 'range', n.y !== undefined && 'line', n.band !== undefined && 'band'].filter(Boolean);
    if (kinds.length !== 1 || !String(n.text ?? '').trim()) throw new TypeError(`chartNotes: a note needs text and exactly one of {at, series}, {from, to}, {y}, {band}: ${JSON.stringify(n)}`);
    return kinds[0];
  };

  /* move each [x, y] marker up until it is `gap` away from those placed before it */
  v.noteMarkers = (points, gap) => {
    const placed = [];
    for (let [x, y] of points) {
      for (let tries = 0; tries < points.length && placed.some(([px, py]) => Math.abs(px - x) < gap && Math.abs(py - y) < gap); tries++) y -= gap;
      placed.push([x, y]);
    }
    return placed;
  };

  v.chartNotes = (fig, notes, { collapse_px = 640 } = {}) => {
    if (!notes?.length || notes.length > 20) throw new RangeError('chartNotes: 1 to 20 notes');
    const frame = fig.chartFrame;
    if (!frame) throw new TypeError('chartNotes: the figure must come from lineChart, fanChart or slopeChart');
    if (fig.classList.contains('chart-notes')) throw new Error('chartNotes: this figure already has notes; pass them all in one call');
    const { svg } = frame;
    const height = Number(svg.getAttribute('height'));
    const marks = v.svg('g', { class: 'chart-notes__marks', 'aria-hidden': 'true' });
    svg.prepend(marks);
    const inside = (y) => {
      if (!(y >= -0.5 && y <= height + 0.5)) throw new RangeError('chartNotes: a note lies outside the chart scale');
      return y;
    };

    const placed = notes.map((note) => {
      const kind = v.noteKind(note);
      if (kind === 'point') {
        const value = frame.value(note.series, note.at);
        return { note, point: true, x: frame.x(note.at), y: frame.y(value), where: `${note.series}, ${note.at}: ${frame.format(value)}` };
      }
      if (kind === 'range') {
        const a = frame.x(note.from), b = frame.x(note.to);
        v.svg('rect', { class: 'chart-notes__range', x: `${Math.min(a, b)}%`, width: `${Math.abs(b - a)}%`, y: 0, height }, marks);
        return { note, x: (a + b) / 2, y: 10, where: `${note.from} to ${note.to}` };
      }
      if (kind === 'line') {
        const y = inside(frame.y(note.y));
        v.svg('line', { class: 'chart-notes__line', x1: 0, x2: '100%', y1: y, y2: y }, marks);
        return { note, x: 97, y, where: `line at ${frame.format(note.y)}` };
      }
      // a band may run past the data ("under 250 ms"); it is cut at the plot edge, but must show
      const [top, bottom] = [...note.band].sort((a, b) => b - a).map((val) => Math.max(0, Math.min(height, frame.y(val))));
      if (!(bottom > top)) throw new RangeError('chartNotes: a band lies wholly outside the chart scale');
      v.svg('rect', { class: 'chart-notes__range', x: 0, width: '100%', y: top, height: bottom - top }, marks);
      return { note, x: 30, y: (top + bottom) / 2, where: `${frame.format(Math.min(...note.band))} to ${frame.format(Math.max(...note.band))}` };
    }).sort((a, b) => a.x - b.x); // numbered left to right

    fig.classList.add('chart-notes');
    const list = v.html('ol', { class: 'chart-notes__list' });
    placed.forEach((p, i) => {
      p.li = v.html('li', {}, list);
      v.html('span', { class: 'chart-notes__num', 'aria-hidden': 'true' }, p.li, String(i + 1));
      const text = v.html('span', {}, p.li, p.note.text);
      v.html('span', { class: 'viz__sr' }, text, ` (${p.where})`);
    });
    const over = v.html('div', { class: 'chart-notes__over', 'aria-hidden': 'true' }, fig);
    const leaders = v.svg('svg', { width: '100%', height: '100%' }, over);
    for (const [i, p] of placed.entries()) {
      p.leader = v.svg('line', { class: 'chart-notes__leader' }, leaders);
      p.marker = v.html('span', { class: 'chart-notes__num chart-notes__marker' }, over, String(i + 1));
    }
    const body = svg.parentElement;
    fig.insertBefore(list, body);

    const layout = () => {
      const wide = fig.clientWidth >= collapse_px && placed.length <= 4;
      fig.classList.toggle('chart-notes--wide', wide);
      const home = wide ? body : fig.querySelector(':scope > .viz__data');
      if (wide ? list.nextElementSibling !== body : list.previousElementSibling === null || list.nextElementSibling !== home) fig.insertBefore(list, home);
      const f = fig.getBoundingClientRect(), s = svg.getBoundingClientRect();
      // a callout sits up and toward the middle of its point, clear of the point and of end labels
      const spots = v.noteMarkers(placed.map((p) => [
        s.left - f.left + (p.x / 100) * s.width + (p.point ? (p.x < 50 ? 10 : -10) : 0),
        s.top - f.top + p.y - (p.point ? 13 : 0),
      ]), 20);
      placed.forEach((p, i) => {
        const [x, y] = spots[i];
        Object.assign(p.marker.style, { left: `${x}px`, top: `${y}px` });
        p.leader.style.display = wide ? '' : 'none';
        if (!wide) return;
        const box = p.li.getBoundingClientRect();
        for (const [k, val] of Object.entries({ x1: box.left - f.left + box.width / 2, y1: box.bottom - f.top + 2, x2: x, y2: y - 10 })) p.leader.setAttribute(k, val);
      });
    };
    // layout moves the list, which resizes the figure: run it outside the observer callback to avoid a resize loop error
    let timer = 0;
    const observer = new ResizeObserver(() => { clearTimeout(timer); timer = setTimeout(layout); });
    observer.observe(fig);
    observer.observe(svg);
    fig.destroy = () => { observer.disconnect(); clearTimeout(timer); };
    return fig;
  };
})(globalThis);
