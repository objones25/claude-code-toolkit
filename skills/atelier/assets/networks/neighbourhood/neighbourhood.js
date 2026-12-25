/* neighbourhood: one item, what points to it and what it points to; every name moves the view there.
   Needs graph-core.js and net-ui.js.
   atelierGraph.neighbourhood(data, {id?, key = 'node', verbs?, unit?}) -> <section> with destroy() */
(function (g_) {
  const G = g_.atelierGraph;
  const ROWS_MAX = 100, TRAIL_MAX = 8;

  /* both lists by link value, then name */
  G.neighbours = (graph, id) => {
    const rows = (links, end) => links.map((l) => ({ id: l[end], value: l.value }))
      .sort((a, b) => (b.value || 0) - (a.value || 0) || graph.label(a.id).localeCompare(graph.label(b.id), 'en'));
    return { in: rows(graph.in(id), 'from'), out: rows(graph.out(id), 'to') };
  };
  /* the visited trail: going back to an item drops what came after it */
  G.trail = (trail, id) => {
    const at = trail.indexOf(id);
    return (at < 0 ? [...trail, id] : trail.slice(0, at + 1)).slice(-TRAIL_MAX);
  };

  G.neighbourhood = (data, { id, key = 'node', verbs, unit } = {}) => {
    const { el, uid, cap, picker } = G.ui;
    const graph = G.ui.graph(data), words = G.ui.verbs(verbs);
    if (!graph.nodes.length) throw new RangeError('neighbourhood: the graph has no nodes');
    const start = id === undefined ? graph.nodes[0].id : graph.node(id).id;
    const href = (to) => `#${key}=${encodeURIComponent(to)}`;
    let trail = [], current;

    const root = el('section', { class: 'net neighbourhood', 'aria-label': `${cap(words.noun)} neighbourhood` });
    const input = picker(graph, {
      label: `Go to ${words.noun}`, parent: root,
      onPick: (found, typed) => {
        if (found) { location.hash = href(found); show(found); }
        else status.textContent = `No ${words.noun} called “${typed}”.`;
      },
    });
    const status = el('p', { class: 'neighbourhood__status', role: 'status' }, root);
    const crumbs = el('nav', { class: 'neighbourhood__trail', 'aria-label': 'Visited' }, root);
    const headId = uid('neighbourhood-name');
    const head = el('h3', { class: 'neighbourhood__name net-name', id: headId, tabindex: -1 }, root);
    const meta = el('p', { class: 'neighbourhood__meta net-quiet' }, root);
    const columns = el('div', { class: 'neighbourhood__columns' }, root);

    function column(title, rows) {
      const box = el('div', {}, columns);
      const h = el('h4', { id: uid('neighbourhood-list') }, box, `${title} (${rows.length})`);
      if (!rows.length) return el('p', { class: 'net-quiet' }, box, 'Nothing.');
      const list = el('ul', { 'aria-labelledby': h.id }, box);
      const add = (row) => {
        const li = el('li', {}, list);
        el('a', { href: href(row.id), class: 'net-name' }, li, graph.label(row.id));
        if (row.value !== undefined) el('span', { class: 'net-quiet' }, li, G.ui.amount(row.value, unit));
        return li;
      };
      rows.slice(0, ROWS_MAX).forEach(add);
      if (rows.length > ROWS_MAX) {
        const more = el('button', { type: 'button', class: 'net-button' }, box, `Show all ${rows.length}`);
        more.addEventListener('click', () => {
          const added = rows.slice(ROWS_MAX).map(add);
          more.remove();
          added[0].querySelector('a').focus();
        });
      }
    }

    function show(next) {
      if (next === current) return;
      const held = root.contains(document.activeElement) && document.activeElement !== input;
      current = next;
      trail = G.trail(trail, next);
      status.textContent = '';
      input.value = graph.label(next);
      crumbs.textContent = '';
      crumbs.hidden = trail.length < 2;
      const ol = el('ol', {}, crumbs);
      for (const t of trail) {
        const li = el('li', {}, ol);
        el('a', { href: href(t), class: 'net-name', 'aria-current': t === next ? 'page' : undefined }, li, graph.label(t));
      }
      const { in: into, out } = G.neighbours(graph, next);
      const node = graph.node(next);
      head.textContent = graph.label(next);
      meta.textContent = [node.group, node.date, node.size === undefined ? null : `size ${node.size}`].filter(Boolean).join(' · ');
      columns.textContent = '';
      column(cap(words.in), into);
      column(cap(words.out), out);
      if (held) head.focus({ preventScroll: true });
      root.dispatchEvent(new CustomEvent('neighbourhood:select', { bubbles: true, detail: { id: next } }));
    }

    function fromHash() {
      const hash = location.hash.slice(1);
      if (!hash) return show(start);
      if (!hash.startsWith(`${key}=`)) return; // someone else's address
      let to = null;
      try { to = decodeURIComponent(hash.slice(key.length + 1)); } catch (e) { if (!(e instanceof URIError)) throw e; }
      if (graph.has(to)) return show(to);
      show(current || start);
      status.textContent = `The address names a ${words.noun} that is not here.`;
    }
    g_.addEventListener('hashchange', fromHash);
    show(start);
    if (location.hash) fromHash();
    root.destroy = () => g_.removeEventListener('hashchange', fromHash);
    return root;
  };
})(globalThis);
