/* layer-map: modules stacked so that dependencies point downward; the links that cannot are called out.
   Needs graph-core.js and net-ui.js.
   atelierGraph.layerMap(data, {verbs?}) -> <section> with destroy() */
(function (g_) {
  const G = g_.atelierGraph;
  const BOXES_MAX = 150;
  const NS = 'http://www.w3.org/2000/svg';

  /* the whole drawing's content, apart from where it lands on screen */
  G.stack = (graph, verbs) => {
    const words = G.ui.verbs(verbs);
    G.ui.ceiling('layer-map', graph.nodes.length, BOXES_MAX, 'boxes', 'Pass atelierGraph.collapse(data) to draw one box per group.');
    const { layers, up, cycles } = G.layers(graph);
    const n = graph.links.length, m = up.length;
    const finding = m ? `${m} of ${n} ${words.link}s ${m === 1 ? 'points' : 'point'} upward.` : `No ${words.link} points upward, out of ${n}.`;
    return { layers: G.untangle(graph, layers), up, cycles, finding };
  };

  G.layerMap = (data, { verbs } = {}) => {
    const { el, uid, cap } = G.ui;
    const graph = G.ui.graph(data), words = G.ui.verbs(verbs);
    const { layers, up, cycles, finding } = G.stack(graph, verbs);
    const upward = new Set(up);
    const root = el('section', { class: 'net layer-map', 'aria-label': `Layers of ${words.noun}s` });
    el('p', { class: 'layer-map__finding' }, root, finding);
    const boxes = new Map();

    if (up.length) {
      const list = el('ul', { class: 'layer-map__up', 'aria-label': `${cap(words.link)}s that point upward` }, root);
      for (const l of up) {
        const li = el('li', {}, list);
        const b = el('button', { type: 'button', class: 'layer-map__jump' }, li);
        el('span', { class: 'net-name' }, b, graph.label(l.from));
        b.append(` ${words.out} `);
        el('span', { class: 'net-name' }, b, graph.label(l.to));
        b.addEventListener('click', () => { pin(l.from); boxes.get(l.from).focus(); });
      }
    }
    if (cycles.length) {
      el('h4', {}, root, `${cycles.length} ${cycles.length === 1 ? 'cycle' : 'cycles'}`);
      const list = el('ul', { class: 'layer-map__cycles' }, root);
      for (const c of cycles) el('li', { class: 'net-name' }, list, c.map(graph.label).join(', '));
    }

    const map = el('div', { class: 'layer-map__map' }, root);
    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('class', 'layer-map__links');
    svg.setAttribute('aria-hidden', 'true');
    map.append(svg);
    const detailId = uid('layer-map-detail');
    const rows = layers.map((ids, i) => {
      const row = el('div', { class: 'layer-map__row' }, map);
      const h = el('h4', { id: uid('layer-map-layer') }, row, `Layer ${i + 1}`);
      const list = el('ul', { 'aria-labelledby': h.id }, row);
      return ids.map((id) => {
        const b = el('button', { type: 'button', class: 'layer-map__box net-name', tabindex: boxes.size ? -1 : 0, 'aria-pressed': 'false', 'aria-describedby': detailId }, el('li', {}, list), graph.label(id));
        boxes.set(id, b);
        b.dataset.id = id;
        return b;
      });
    });
    const detail = el('p', { class: 'layer-map__detail', id: detailId }, root);
    el('p', { class: 'net-quiet layer-map__help' }, root, `Each ${words.noun} sits above what it ${words.out}. Dashed lines point upward. Arrow keys move between boxes, Enter pins one.`);

    let pinned = null, shown = null, paths = [];
    function light(id) {
      shown = id;
      const on = id ?? pinned;
      map.classList.toggle('layer-map__map--lit', on !== null);
      for (const p of paths) p.node.classList.toggle('layer-map__link--on', p.link.from === on || p.link.to === on);
      for (const [other, b] of boxes) b.classList.toggle('layer-map__box--near', on !== null && other !== on && (G.step(graph, on, 'both').includes(other)));
      if (on === null) { detail.textContent = `Point at or focus a box to trace its ${words.link}s.`; return; }
      const names = (dir) => G.step(graph, on, dir).map(graph.label).sort().join(', ') || 'nothing';
      detail.textContent = `${graph.label(on)} ${words.out}: ${names('out')}. ${cap(words.in)}: ${names('in')}.`;
    }
    function pin(id) {
      pinned = id;
      for (const [other, b] of boxes) b.setAttribute('aria-pressed', String(other === id));
      light(id);
    }

    function draw() {
      const frame = map.getBoundingClientRect();
      if (!frame.width) return;
      svg.textContent = '';
      const head = uid('layer-map-head');
      const marker = svg.appendChild(document.createElementNS(NS, 'marker'));
      Object.entries({ id: head, viewBox: '0 0 8 8', refX: 7, refY: 4, markerWidth: 8, markerHeight: 8, markerUnits: 'userSpaceOnUse', orient: 'auto' }).forEach(([k, v]) => marker.setAttribute(k, v));
      marker.appendChild(document.createElementNS(NS, 'path')).setAttribute('d', 'M0 0L8 4L0 8z');
      marker.setAttribute('class', 'layer-map__head');
      map.style.setProperty('--_head', `url(#${head})`);
      const at = new Map([...boxes].map(([id, b]) => [id, b.getBoundingClientRect()]));
      // upward links last, so they sit on top
      paths = [...graph.links].sort((a, b) => upward.has(a) - upward.has(b)).filter((l) => l.from !== l.to).map((link) => {
        const a = at.get(link.from), b = at.get(link.to), rise = upward.has(link);
        const x1 = a.left + a.width / 2 - frame.left, x2 = b.left + b.width / 2 - frame.left;
        const y1 = (rise ? a.top : a.bottom) - frame.top, y2 = (rise ? b.bottom : b.top) - frame.top;
        const bend = Math.max(16, Math.abs(y2 - y1) / 2) * (rise ? -1 : 1);
        const node = svg.appendChild(document.createElementNS(NS, 'path'));
        node.setAttribute('d', `M${x1} ${y1}C${x1} ${y1 + bend} ${x2} ${y2 - bend} ${x2} ${y2}`);
        node.setAttribute('class', `layer-map__link${rise ? ' layer-map__link--up' : ''}`);
        return { node, link };
      });
      light(shown);
    }

    const order = rows.flat();
    function move(b) {
      for (const o of order) o.tabIndex = -1;
      b.tabIndex = 0;
      b.focus();
    }
    map.addEventListener('keydown', (e) => {
      const b = e.target.closest('.layer-map__box');
      if (!b) return;
      const r = rows.findIndex((row) => row.includes(b)), c = rows[r].indexOf(b);
      const mid = (x) => { const box = x.getBoundingClientRect(); return box.left + box.width / 2; };
      // a layer may wrap onto several lines, so up and down go by place on screen within the next layer
      const nearest = (row) => row && row.reduce((best, x) => (Math.abs(mid(x) - mid(b)) < Math.abs(mid(best) - mid(b)) ? x : best));
      const to = { ArrowLeft: order[order.indexOf(b) - 1], ArrowRight: order[order.indexOf(b) + 1], ArrowUp: nearest(rows[r - 1]), ArrowDown: nearest(rows[r + 1]), Home: rows[r][0], End: rows[r].at(-1) };
      if (e.key === 'Escape') pin(null);
      else if (e.key in to) { if (to[e.key]) move(to[e.key]); } else return;
      e.preventDefault();
    });
    map.addEventListener('click', (e) => {
      const b = e.target.closest('.layer-map__box');
      if (b) { move(b); pin(pinned === b.dataset.id ? null : b.dataset.id); }
    });
    map.addEventListener('focusin', (e) => e.target.dataset.id && light(e.target.dataset.id));
    map.addEventListener('pointerover', (e) => e.target.dataset?.id && light(e.target.dataset.id));
    map.addEventListener('pointerleave', () => light(null));
    map.addEventListener('focusout', (e) => { if (!map.contains(e.relatedTarget)) light(null); });
    light(null);

    const watch = new ResizeObserver(draw);
    watch.observe(map);
    document.fonts.ready.then(draw);
    root.destroy = () => watch.disconnect();
    return root;
  };
})(globalThis);
