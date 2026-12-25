/* dependency-tree: a foldable outline of what a root depends on (or who depends on it).
   A repeat is named "shown above" and not expanded; a link back to an ancestor is named "cycle".
   Needs graph-core.js and net-ui.js.
   atelierGraph.dependencyTree(data, {root, dir = 'out', open = 1, verbs?}) -> <section> with reveal(id) */
(function (g_) {
  const G = g_.atelierGraph;
  const NODES_MAX = 5000, TYPEAHEAD_MS = 500;

  /* a depth-first spanning tree: each item is opened in one place, and every other appearance
     of it comes later in the outline. home maps an item to the parent it is opened under. */
  G.outline = (graph, root, dir = 'out') => {
    const kids = (id) => G.step(graph, id, dir).sort((a, b) => graph.label(a).localeCompare(graph.label(b), 'en'));
    const home = new Map([[graph.node(root).id, null]]), seen = new Map([[root, kids(root)]]);
    const work = [{ id: root, i: 0 }];
    while (work.length) {
      const f = work.at(-1), next = seen.get(f.id)[f.i++];
      if (next === undefined) work.pop();
      else if (!home.has(next)) {
        home.set(next, f.id); seen.set(next, kids(next)); work.push({ id: next, i: 0 });
      }
    }
    const above = (id, of) => { for (let at = of; at !== null; at = home.get(at)) if (at === id) return true; return false; };
    return {
      home, size: home.size,
      rows: (id) => seen.get(id).map((child) => ({ id: child, kind: home.get(child) === id && child !== root ? 'here' : above(child, id) ? 'cycle' : 'repeat', count: seen.get(child).length })),
    };
  };

  G.dependencyTree = (data, { root: rootId, dir = 'out', open = 1, verbs } = {}) => {
    const { el, uid, cap } = G.ui;
    const graph = G.ui.graph(data), words = G.ui.verbs(verbs);
    graph.node(rootId);
    let tree, current, homes;
    const build = (d) => {
      const next = G.outline(graph, rootId, d);
      G.ui.ceiling('dependency-tree', next.size, NODES_MAX, `${words.noun}s under ${graph.label(rootId)}`, 'Start from a narrower root.');
      return next;
    };

    const box = el('section', { class: 'net dependency-tree', 'aria-label': `Dependency tree of ${graph.label(rootId)}` });
    const bar = el('div', { class: 'dependency-tree__bar' }, box);
    const flip = el('button', { type: 'button', class: 'net-button', 'aria-pressed': String(dir === 'in') }, bar, `Inverted: ${words.in}`);
    const count = el('p', { class: 'net-quiet', role: 'status' }, bar);
    const list = el('ul', { role: 'tree' }, box);

    const rowOf = (li) => li.firstElementChild;
    function item(id, kind, n, level, at, of) {
      const li = el('li', { role: 'none' });
      const row = el('span', { class: 'dependency-tree__row', role: 'treeitem', tabindex: -1, 'aria-level': level, 'aria-posinset': at, 'aria-setsize': of }, li);
      el('span', { class: 'net-name' }, row, graph.label(id));
      li.dataset.id = id;
      li.dataset.kind = kind;
      if (kind === 'here') {
        homes.set(id, li);
        if (n) {
          row.setAttribute('aria-expanded', 'false');
          el('span', { class: 'dependency-tree__note net-quiet' }, row, ` ${n}`).setAttribute('aria-label', `, ${dir === 'out' ? words.out : words.in} ${n}`);
        }
      } else {
        row.setAttribute('aria-selected', 'false');
        el('span', { class: 'dependency-tree__note' }, row, kind === 'cycle' ? ' cycle, shown above ↑' : ' shown above ↑');
      }
      return li;
    }

    function expand(li, on) {
      const row = rowOf(li);
      if (!row.hasAttribute('aria-expanded')) return;
      if (on && !li.querySelector(':scope > ul')) {
        const group = el('ul', { role: 'group', id: uid('dependency-tree-group') }, li);
        const rows = tree.rows(li.dataset.id), level = Number(row.getAttribute('aria-level')) + 1;
        rows.forEach((r, i) => group.append(item(r.id, r.kind, r.count, level, i + 1, rows.length)));
        row.setAttribute('aria-owns', group.id);
      }
      row.setAttribute('aria-expanded', String(on));
    }

    function focus(li) {
      if (!li) return;
      if (current) rowOf(current).tabIndex = -1;
      current = li;
      rowOf(li).tabIndex = 0;
      rowOf(li).focus();
    }

    /* open the way down to where an item lives, then go there */
    function reveal(id) {
      if (!tree.home.has(id)) throw new RangeError(`dependency-tree: "${id}" is not in this tree`);
      const chain = [];
      for (let at = id; at !== null; at = tree.home.get(at)) chain.unshift(at);
      for (const step of chain.slice(0, -1)) expand(homes.get(step), true);
      focus(homes.get(id));
    }

    function render() {
      tree = build(dir);
      homes = new Map();
      current = null;
      list.textContent = '';
      list.setAttribute('aria-label', `${graph.label(rootId)}, ${dir === 'out' ? words.out : words.in}`);
      const top = item(rootId, 'here', tree.rows(rootId).length, 1, 1, 1);
      list.append(top);
      current = top;
      rowOf(top).tabIndex = 0;
      let edge = [top];
      for (let d = 0; d < open && edge.length; d++) {
        edge.forEach((li) => expand(li, true));
        edge = edge.flatMap((li) => [...li.querySelectorAll(':scope > ul > li')]);
      }
      const under = tree.size - 1;
      count.textContent = under ? `${under} ${words.noun}${under > 1 ? 's' : ''} in all` : `${dir === 'out' ? `Imports nothing` : `Nothing imports it`}.`;
    }

    const activate = (li) => {
      if (li.dataset.kind !== 'here') return reveal(li.dataset.id);
      expand(li, rowOf(li).getAttribute('aria-expanded') !== 'true');
    };
    const visible = () => [...list.querySelectorAll('li')].filter((li) => {
      for (let p = li.parentElement.closest('li'); p; p = p.parentElement.closest('li')) if (rowOf(p).getAttribute('aria-expanded') !== 'true') return false;
      return true;
    });
    let typed = '', typedAt = 0;
    list.addEventListener('keydown', (e) => {
      const li = e.target.closest('[role="treeitem"]')?.parentElement;
      if (!li || e.ctrlKey || e.metaKey || e.altKey) return;
      const seen = visible(), at = seen.indexOf(li), expanded = rowOf(li).getAttribute('aria-expanded');
      if (e.key === 'ArrowDown') focus(seen[at + 1]);
      else if (e.key === 'ArrowUp') focus(seen[at - 1]);
      else if (e.key === 'Home') focus(seen[0]);
      else if (e.key === 'End') focus(seen.at(-1));
      else if (e.key === 'ArrowRight') {
        if (expanded === 'false') expand(li, true);
        else if (expanded === 'true') focus(li.querySelector('li'));
      } else if (e.key === 'ArrowLeft') {
        if (expanded === 'true') expand(li, false);
        else focus(li.parentElement.closest('li'));
      } else if (e.key === 'Enter' || e.key === ' ') activate(li);
      else if (e.key === '*') { for (const s of li.parentElement.children) expand(s, true); }
      else if (e.key.length === 1) {
        const now = Date.now();
        typed = now - typedAt < TYPEAHEAD_MS ? typed + e.key.toLowerCase() : e.key.toLowerCase();
        typedAt = now;
        const from = typed.length === 1 ? at + 1 : at;
        focus(seen.map((_, i) => seen[(from + i) % seen.length]).find((s) => graph.label(s.dataset.id).toLowerCase().startsWith(typed)));
      } else return;
      e.preventDefault();
    });
    list.addEventListener('click', (e) => {
      const li = e.target.closest('.dependency-tree__row')?.parentElement;
      if (!li) return;
      focus(li);
      activate(li);
    });
    flip.addEventListener('click', () => {
      const next = dir === 'out' ? 'in' : 'out';
      try { build(next); } catch (err) { if (!(err instanceof RangeError)) throw err; count.textContent = err.message; return; }
      dir = next;
      flip.setAttribute('aria-pressed', String(dir === 'in'));
      render();
    });
    render();
    box.reveal = reveal;
    return box;
  };
})(globalThis);
