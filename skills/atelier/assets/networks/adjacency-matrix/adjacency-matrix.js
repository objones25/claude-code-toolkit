/* adjacency-matrix: rows and columns are the items, a filled cell is a link. No lines to cross.
   Needs graph-core.js, net-ui.js and atelier.js.
   atelierGraph.adjacencyMatrix(data, {order = 'group', verbs?, unit?, title?}) -> <section> with destroy() */
(function (g_) {
  const G = g_.atelierGraph;
  const ITEMS_MAX = 500, LABELLED_MAX = 200;
  const CELL_MIN = 13, CELL_MAX = 24, BACKING_MAX = 4096; // px; canvases past this fail on phones
  const ORDERS = [['group', 'group, then links'], ['cluster', 'cluster (reverse Cuthill-McKee)'], ['degree', 'number of links'], ['name', 'name']];

  /* the grid as data: who is where, and what sits in a cell */
  G.matrix = (graph, by = 'group') => {
    G.ui.ceiling('adjacency-matrix', graph.nodes.length, ITEMS_MAX, 'items', 'Pass atelierGraph.collapse(data) to show one row per group.');
    const ids = G.order(graph, by);
    const index = new Map(ids.map((id, i) => [id, i]));
    const knot = new Map(G.cycles(graph).flatMap((c, i) => c.map((id) => [id, i])));
    const cells = graph.links.map((l) => ({ row: index.get(l.from), col: index.get(l.to), value: l.value || 1, link: l, cycle: knot.has(l.from) && knot.get(l.from) === knot.get(l.to) }));
    const at = new Map(cells.map((c) => [c.row * ids.length + c.col, c]));
    return { ids, cells, cell: (row, col) => at.get(row * ids.length + col) || null, max: cells.reduce((m, c) => Math.max(m, c.value), 1) };
  };

  /* where a key takes the crosshair in an n by n grid, or null if the key is not ours */
  G.matrixMove = ({ row, col }, key, n, ctrl) => {
    const clamp = (x) => Math.max(0, Math.min(n - 1, x));
    const to = {
      ArrowUp: [row - 1, col], ArrowDown: [row + 1, col], ArrowLeft: [row, col - 1], ArrowRight: [row, col + 1],
      PageUp: [row - 10, col], PageDown: [row + 10, col],
      Home: [ctrl ? 0 : row, 0], End: [ctrl ? n - 1 : row, n - 1],
    }[key];
    return to ? { row: clamp(to[0]), col: clamp(to[1]) } : null;
  };

  G.adjacencyMatrix = (data, { order = 'group', verbs, unit, title } = {}) => {
    const { el, uid, cap, table } = G.ui;
    const graph = G.ui.graph(data), words = G.ui.verbs(verbs);
    const n = graph.nodes.length;
    if (!n) throw new RangeError('adjacency-matrix: the graph has no nodes');
    let m = G.matrix(graph, order), at = m.cells.length ? { row: m.cells[0].row, col: m.cells[0].col } : { row: 0, col: 0 };
    const labelled = n <= LABELLED_MAX;
    let size = CELL_MIN;

    const root = el('section', { class: 'net adjacency-matrix', 'aria-label': title || `Adjacency matrix of ${words.noun}s` });
    const bar = el('div', { class: 'adjacency-matrix__bar' }, root);
    const id = uid('adjacency-matrix-order');
    el('label', { for: id }, bar, 'Order by');
    const select = el('select', { id }, bar);
    for (const [value, text] of ORDERS) el('option', { value }, select, text);
    select.value = order;
    el('p', { class: 'net-quiet' }, root, `A row ${words.out} a column. A stronger cell is a heavier link. A ringed cell is part of a cycle. Arrow keys move the crosshair.`);
    const readout = el('p', { class: 'adjacency-matrix__readout', role: 'status' }, root);
    const scroll = el('div', { class: 'adjacency-matrix__scroll', tabindex: 0, role: 'region', 'aria-label': 'Matrix, scrollable' }, root);
    const sheet = el('div', { class: `adjacency-matrix__sheet${labelled ? '' : ' adjacency-matrix__sheet--bare'}` }, scroll);
    el('div', { class: 'adjacency-matrix__corner' }, sheet);
    // data-qa-overlap/overflow: in vertical text the font box is wider than the column, the ink is not; the harness trims font boxes only in height
    const colNames = el('div', { class: 'adjacency-matrix__cols', 'aria-hidden': 'true', 'data-qa-overlap': '', 'data-qa-overflow': '' }, sheet);
    const rowNames = el('div', { class: 'adjacency-matrix__rows', 'aria-hidden': 'true' }, sheet);
    const field = el('div', { class: 'adjacency-matrix__field' }, sheet);
    const canvas = el('canvas', { 'aria-hidden': 'true' }, field);
    const bandRow = el('div', { class: 'adjacency-matrix__band adjacency-matrix__band--row', 'aria-hidden': 'true' }, field);
    const bandCol = el('div', { class: 'adjacency-matrix__band adjacency-matrix__band--col', 'aria-hidden': 'true' }, field);
    // one real cell, moved about: the ARIA grid pattern with everything else virtual
    const grid = el('div', { role: 'grid', 'aria-label': `${words.noun} by ${words.noun}`, 'aria-rowcount': n, 'aria-colcount': n }, field);
    const gridRow = el('div', { role: 'row' }, grid);
    const cursor = el('div', { class: 'adjacency-matrix__cursor', role: 'gridcell', tabindex: 0 }, gridRow);

    const degrees = () => graph.nodes.map((x) => [graph.label(x.id), graph.out(x.id).length, graph.in(x.id).length]).sort((a, b) => b[2] - a[2] || b[1] - a[1]);
    table(root, `All ${graph.links.length} links, heaviest first`, [cap(words.noun), cap(words.out), unit ? cap(unit) : 'Weight'],
      [...graph.links].sort((a, b) => (b.value || 1) - (a.value || 1)).map((l) => [graph.label(l.from), graph.label(l.to), l.value || 1]));
    table(root, `Links per ${words.noun}`, [cap(words.noun), cap(words.out), cap(words.in)], degrees());

    const describe = () => {
      const c = m.cell(at.row, at.col), a = graph.label(m.ids[at.row]), b = graph.label(m.ids[at.col]);
      if (!c) return at.row === at.col ? `${a}, the diagonal.` : `${a}, ${b}: no ${words.link}.`;
      const weight = unit ? `, ${G.ui.amount(c.value, unit)}` : c.link.value ? `, weight ${c.value}` : '';
      return `${a} ${words.out} ${b}${weight}${c.cycle ? ', part of a cycle' : ''}.`;
    };

    function place(follow) {
      const text = describe();
      readout.textContent = text;
      cursor.setAttribute('aria-label', text);
      cursor.setAttribute('aria-colindex', at.col + 1);
      gridRow.setAttribute('aria-rowindex', at.row + 1);
      cursor.style.cssText = `left:${at.col * size}px;top:${at.row * size}px;width:${size}px;height:${size}px`;
      bandRow.style.cssText = `top:${at.row * size}px;height:${size}px`;
      bandCol.style.cssText = `left:${at.col * size}px;width:${size}px`;
      for (const [names, i] of [[rowNames, at.row], [colNames, at.col]]) {
        names.querySelector('.is-on')?.classList.remove('is-on');
        names.children[i]?.classList.add('is-on');
      }
      if (!follow) return;
      // scroll the matrix box only, never the page; the sticky names cover its top and left
      const left = at.col * size, top = at.row * size;
      const seeW = scroll.clientWidth - rowNames.offsetWidth, seeH = scroll.clientHeight - colNames.offsetHeight;
      scroll.scrollLeft = Math.min(left, Math.max(scroll.scrollLeft, left + size - seeW));
      scroll.scrollTop = Math.min(top, Math.max(scroll.scrollTop, top + size - seeH));
    }

    function paint() {
      const side = size * n;
      const dpr = Math.min(g_.devicePixelRatio || 1, BACKING_MAX / side);
      canvas.width = canvas.height = Math.round(side * dpr);
      canvas.style.width = canvas.style.height = `${side}px`;
      const ctx = canvas.getContext('2d');
      ctx.scale(dpr, dpr);
      const forced = matchMedia('(forced-colors: active)').matches;
      const colour = (name, system) => {
        if (forced) return system;
        const [r, g, b, a] = atelier.rgb(root, name);
        return `rgb(${r} ${g} ${b} / ${a / 255})`;
      };
      const ink = colour(atelier.token(root, '--adjacency-matrix-ink') ? '--adjacency-matrix-ink' : '--ink', 'CanvasText');
      const line = colour('--line', 'GrayText'), edge = colour('--line-strong', 'CanvasText');
      ctx.fillStyle = line;
      if (size >= 6) for (let i = 0; i <= n; i++) { ctx.fillRect(i * size, 0, 0.5, side); ctx.fillRect(0, i * size, side, 0.5); }
      for (let i = 0; i < n; i++) ctx.fillRect(i * size + size * 0.4, i * size + size * 0.4, size * 0.2 || 1, size * 0.2 || 1);
      // group borders, where the order keeps groups together
      if (select.value === 'group') {
        ctx.fillStyle = edge;
        m.ids.forEach((x, i) => { if (i && graph.node(x).group !== graph.node(m.ids[i - 1]).group) { ctx.fillRect(i * size, 0, 1, side); ctx.fillRect(0, i * size, side, 1); } });
      }
      const pad = size > 4 ? 1 : 0;
      for (const c of m.cells) {
        const x = c.col * size + pad, y = c.row * size + pad, w = size - 2 * pad;
        ctx.fillStyle = ctx.strokeStyle = ink;
        ctx.globalAlpha = 0.4 + 0.6 * (c.value / m.max);
        if (c.cycle && w >= 7) {
          // ring and dot: a shape, so it reads without colour or weight
          ctx.globalAlpha = 1;
          ctx.lineWidth = 2;
          ctx.strokeRect(x + 1, y + 1, w - 2, w - 2);
          ctx.fillRect(x + w / 2 - 1.5, y + w / 2 - 1.5, 3, 3);
        } else ctx.fillRect(x, y, w, w);
        ctx.globalAlpha = 1;
      }
    }

    function layout() {
      if (!root.isConnected || !scroll.clientWidth) return;
      colNames.textContent = rowNames.textContent = '';
      if (labelled) for (const x of m.ids) { el('span', {}, colNames, graph.label(x)); el('span', {}, rowNames, graph.label(x)); }
      const room = scroll.clientWidth - rowNames.offsetWidth;
      size = labelled ? Math.max(CELL_MIN, Math.min(CELL_MAX, Math.floor(room / n))) : Math.max(3, Math.floor(800 / n));
      sheet.style.setProperty('--_cell', `${size}px`);
      sheet.style.setProperty('--_side', `${size * n}px`);
      paint();
      place(false);
    }

    function go(to, follow) { at = to; place(follow); }
    const pick = () => {
      const c = m.cell(at.row, at.col);
      if (c) root.dispatchEvent(new CustomEvent('adjacency-matrix:select', { bubbles: true, detail: { from: c.link.from, to: c.link.to } }));
    };
    cursor.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); return pick(); }
      if (e.altKey || e.metaKey) return;
      const to = G.matrixMove(at, e.key, n, e.ctrlKey);
      if (to) { e.preventDefault(); go(to, true); }
    });
    field.addEventListener('click', (e) => {
      const box = field.getBoundingClientRect(), clamp = (x) => Math.max(0, Math.min(n - 1, Math.floor(x / size)));
      go({ row: clamp(e.clientY - box.top), col: clamp(e.clientX - box.left) }, false);
      cursor.focus({ preventScroll: true });
      pick();
    });
    select.addEventListener('change', () => {
      const from = m.ids[at.row], to = m.ids[at.col];
      m = G.matrix(graph, select.value);
      at = { row: m.ids.indexOf(from), col: m.ids.indexOf(to) };
      layout();
      place(true);
    });

    let width = 0;
    const watch = new ResizeObserver(([entry]) => { if (entry.contentRect.width !== width) { width = entry.contentRect.width; layout(); } });
    watch.observe(root);
    document.fonts.ready.then(layout);
    const unsubscribe = atelier.onTheme(layout);
    root.destroy = () => { watch.disconnect(); unsubscribe(); };
    return root;
  };
})(globalThis);
