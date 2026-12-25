/* marey chart: the train timetable for pipelines. y is the stage, x is time, one line per run.
   A steep line is a fast stage, a shallow one is slow, a flat stretch is waiting.
   atelierViz.mareyChart([{name, queued?, stages: [{start, end, status?}]}], {stages, stallAfter?, now?, tick?, unit?, title?, rowHeight?}) -> <figure> */
(function (g) {
  const v = g.atelierViz;

  /* per stage: how long it waited and how long it ran. end: null means still running, measured to `now` */
  v.mareySegments = ({ name, queued, stages }, now) => {
    if (!stages?.length) throw new TypeError(`${name}: no stages`);
    let previous = queued ?? stages[0].start;
    return stages.map(({ start, end, status }, i) => {
      v.num(start, `${name} stage ${i + 1} start`);
      const open = end === null;
      if (open && (i < stages.length - 1 || !Number.isFinite(now))) throw new RangeError(`${name}: only the last stage may be running, and that needs \`now\``);
      const until = open ? now : v.num(end, `${name} stage ${i + 1} end`);
      if (start < previous || until < start) throw new RangeError(`${name}: stage ${i + 1} times go backwards`);
      const segment = { start, end, wait: start - previous, run: until - start, failed: status === 'failed' };
      previous = until;
      return segment;
    });
  };

  const LANE_PX = 6;
  const LANES_MAX = 5;

  /* a lane for each [from, to] wait, so waits that overlap or touch are not drawn as one */
  v.stallLanes = (waits) => {
    const ends = [];
    const out = [];
    for (const i of waits.map((_, i) => i).sort((a, b) => waits[a][0] - waits[b][0])) {
      const [from, to] = waits[i];
      const free = ends.findIndex((end) => end < from);
      out[i] = free < 0 ? ends.length : free;
      ends[out[i]] = to;
    }
    return out;
  };

  v.mareyChart = (items, { stages, stallAfter, now, tick, unit = 'min', digits = 1, title, rowHeight = 56 } = {}) => {
    if (!stages?.length) throw new TypeError('mareyChart: `stages` must name the stages, in order');
    if (!items?.length || items.length > 200) throw new RangeError('mareyChart: 1 to 200 runs');
    const dur = v.formatter({ unit, digits });
    const at = tick || ((t) => v.formatter({ digits })(t));
    const runs = items.map((item) => {
      if (item.stages?.length > stages.length) throw new RangeError(`${item.name}: more stages than the ${stages.length} named`);
      return { ...item, segments: v.mareySegments(item, now) };
    });
    const t0 = Math.min(...runs.map((r) => r.queued ?? r.stages[0].start));
    const t1 = Math.max(...runs.map((r) => r.segments.at(-1).end ?? now));
    const span = t1 - t0 || 1;
    const H = stages.length * rowHeight;
    const x = (t) => ((t - t0) / span) * 100;
    const y = (i) => 1 + (i / stages.length) * (H - 2);

    let worst = null;
    for (const r of runs) r.segments.forEach((s, i) => { if (s.wait > (worst?.wait ?? 0)) worst = { wait: s.wait, name: r.name, stage: stages[i] }; });
    const summary = worst ? `Longest wait: ${worst.name}, ${dur(worst.wait)} before ${worst.stage}` : 'No waiting between stages';

    const fig = v.figure('marey', `${title || `${runs.length} runs through ${stages.length} stages`}. ${summary}`, title);
    v.html('p', { class: 'marey__summary viz__sub' }, fig, `${summary}. Flat is waiting; a shallow slope is a slow stage.`);
    const body = v.html('div', { class: 'marey__body' }, fig);
    const names = v.html('div', { class: 'marey__stages' }, body);
    for (const stage of stages) v.html('div', { style: `height:${rowHeight * (H - 2) / H}px` }, names, stage);
    const plot = v.plot(body, H, { role: 'group', 'aria-label': summary });
    for (let i = 0; i <= stages.length; i++) v.svg('line', { class: 'marey__grid', x1: 0, x2: '100%', y1: y(i), y2: y(i) }, plot);
    const inner = v.stretch(plot, 100, H);

    // one label per boundary, on its longest stall: more would print over each other
    const labelled = stages.map((_, i) => Math.max(0, ...runs.map((r) => r.segments[i]?.wait ?? 0)));
    const lane = new Map(), depth = [], hidden = [];
    stages.forEach((_, i) => {
      const stalls = runs.map((r) => r.segments[i]).filter((s) => s && stallAfter !== undefined && s.wait >= stallAfter);
      const lanes = v.stallLanes(stalls.map((s) => [s.start - s.wait, s.start]));
      stalls.forEach((s, k) => lane.set(s, lanes[k]));
      depth[i] = Math.min(LANES_MAX, Math.max(0, ...lanes.map((l) => l + 1)));
      const over = stalls.filter((s) => lane.get(s) >= LANES_MAX);
      if (over.length) hidden.push({ i, count: over.length, until: Math.max(...over.map((s) => s.start)) });
    });

    const table = [];
    const marks = runs.map((r) => {
      const node = v.svg('g', { class: 'marey__run' }, inner);
      const points = [];
      if (r.queued !== undefined) points.push([x(r.queued), y(0)]);
      r.segments.forEach((s, i) => {
        points.push([x(s.start), y(i)]);
        if (s.end !== null) points.push([x(s.end), y(i + 1)]);
      });
      const d = v.path(points);
      v.svg('path', { class: 'marey__hit', d }, node);
      v.svg('path', { class: 'marey__line', d }, node);

      const last = r.segments.length - 1;
      const lines = r.segments.map((s, i) => {
        const stalled = stallAfter !== undefined && s.wait >= stallAfter;
        if (stalled) {
          const down = lane.get(s) * LANE_PX;
          if (lane.get(s) < LANES_MAX) v.svg('path', { class: 'marey__stall', d: v.path([[x(s.start - s.wait), y(i) + down], [x(s.start), y(i) + down]]) }, node);
          if (s.wait === labelled[i]) {
            v.svg('text', { class: 'marey__stalltext', x: `${x(s.start - s.wait / 2)}%`, y: y(i) + (i ? -11 : 14 + (depth[0] - 1) * LANE_PX), 'text-anchor': 'middle' }, plot, `wait ${dur(s.wait)}`);
            labelled[i] = -1;
          }
        }
        const state = s.failed ? 'failed' : s.end === null ? 'running' : 'done';
        table.push([r.name, stages[i], at(s.start), dur(s.run), dur(s.wait), state]);
        return `${stages[i]}: ${s.wait ? `waited ${dur(s.wait)}, ` : ''}${s.end === null ? 'running' : 'ran'} ${dur(s.run)}${s.failed ? ', failed' : ''}`;
      });
      const end = r.segments[last];
      if (end.end === null) {
        // dashed to now: not a stall, just not finished
        v.svg('path', { class: 'marey__running', d: v.path([[x(end.start), y(last)], [x(now), y(last)]]) }, node);
        v.svg('circle', { class: 'marey__open', cx: `${x(now)}%`, cy: y(last), r: 3.5 }, plot);
      } else if (end.failed) {
        v.svg('text', { class: 'marey__failed', x: `${x(end.end)}%`, y: y(last + 1) + 4, 'text-anchor': 'middle' }, plot, '✕');
      }
      const total = (end.end ?? now) - (r.queued ?? r.stages[0].start);
      return { node, text: `${r.name}: ${dur(total)} total\n${lines.join('\n')}` };
    });

    for (const h of hidden) v.svg('text', { class: 'marey__stalltext', x: `${x(h.until)}%`, dx: 4, y: y(h.i) + (LANES_MAX - 1) * LANE_PX + 4 }, plot, `+${h.count}`);

    v.html('div', {}, body);
    const axis = v.html('div', { class: 'marey__axis viz__num' }, body);
    for (let q = 0; q <= 4; q++) v.html('span', {}, axis, at(t0 + (span * q) / 4));
    v.marks(fig, [marks]);
    v.table(fig, ['Run', 'Stage', 'Started', 'Ran', 'Waited before', 'State'], table);
    return fig;
  };
})(globalThis);
