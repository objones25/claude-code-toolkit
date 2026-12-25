/* atelier-networks core: load before any piece. Classic script; fills window.atelierGraph. No DOM.
   graph({nodes: [{id, name, group?, size?, date?}], links: [{from, to, value?}]}) */
(function (g_) {
  const G = (g_.atelierGraph = g_.atelierGraph || {});
  const NODES_MAX = 20000, LINKS_MAX = 100000;
  const K_MAX = 20, SPUR_STEPS_MAX = 100; // Yen reruns a search per step of a path, so long paths get the shortest only

  G.graph = ({ nodes, links } = {}) => {
    if (!Array.isArray(nodes) || !Array.isArray(links)) throw new TypeError('graph: expected {nodes: [], links: []}');
    if (nodes.length > NODES_MAX || links.length > LINKS_MAX) throw new RangeError(`graph: ${nodes.length} nodes and ${links.length} links; the limit is ${NODES_MAX} and ${LINKS_MAX}`);
    const byId = new Map(), out = new Map(), into = new Map(), names = new Map();
    for (const n of nodes) {
      if (typeof n.id !== 'string' || !n.id) throw new TypeError('graph: every node needs a string id');
      if (typeof n.name !== 'string' || !n.name) throw new TypeError(`graph: node "${n.id}" needs a name`);
      if (byId.has(n.id)) throw new TypeError(`graph: duplicate node id "${n.id}"`);
      byId.set(n.id, n); out.set(n.id, []); into.set(n.id, []);
      names.set(n.name, (names.get(n.name) || 0) + 1);
    }
    const seen = new Set();
    for (const l of links) {
      for (const end of [l.from, l.to]) if (!byId.has(end)) throw new TypeError(`graph: link to missing node "${end}"`);
      if (l.value !== undefined && !(Number.isFinite(l.value) && l.value > 0)) throw new TypeError(`graph: link ${l.from} to ${l.to}: value must be a positive number`);
      const key = JSON.stringify([l.from, l.to]);
      if (seen.has(key)) throw new TypeError(`graph: duplicate link ${l.from} to ${l.to}; add their values first`);
      seen.add(key);
      out.get(l.from).push(l); into.get(l.to).push(l);
    }
    const node = (id) => {
      if (!byId.has(id)) throw new RangeError(`graph: no node "${id}"`);
      return byId.get(id);
    };
    const label = (id) => {
      const { name } = node(id);
      return names.get(name) > 1 ? `${name} (${id})` : name;
    };
    const lookup = new Map(nodes.flatMap((n) => [[label(n.id).toLowerCase(), n.id]]));
    return {
      nodes, links, node, label,
      has: (id) => byId.has(id),
      out: (id) => (node(id), out.get(id)),
      in: (id) => (node(id), into.get(id)),
      /* what a person typed: a label in any case, or an id */
      find: (text) => (byId.has(text) ? text : lookup.get(String(text).trim().toLowerCase()) ?? null),
    };
  };

  /* neighbour ids going 'out' (what it depends on), 'in' (what depends on it) or 'both' */
  G.step = (g, id, dir = 'out') => {
    if (dir === 'out') return g.out(id).map((l) => l.to);
    if (dir === 'in') return g.in(id).map((l) => l.from);
    if (dir === 'both') return [...new Set([...g.out(id).map((l) => l.to), ...g.in(id).map((l) => l.from)])];
    throw new RangeError(`unknown direction "${dir}"`);
  };

  G.distances = (g, from, dir = 'out') => {
    const dist = new Map([[g.node(from).id, 0]]), queue = [from];
    for (let i = 0; i < queue.length; i++) {
      for (const next of G.step(g, queue[i], dir)) {
        if (!dist.has(next)) { dist.set(next, dist.get(queue[i]) + 1); queue.push(next); }
      }
    }
    return dist;
  };

  /* breadth first, skipping banned nodes and banned first steps */
  function shortest(g, from, to, dir, banned, bannedNext) {
    const prev = new Map([[from, null]]), queue = [from];
    for (let i = 0; i < queue.length && !prev.has(to); i++) {
      for (const next of G.step(g, queue[i], dir)) {
        if (prev.has(next) || banned.has(next) || (i === 0 && bannedNext.has(next))) continue;
        prev.set(next, queue[i]); queue.push(next);
      }
    }
    if (!prev.has(to)) return null;
    const path = [];
    for (let at = to; at !== null; at = prev.get(at)) path.push(at);
    return path.reverse();
  }

  /* the k shortest simple paths (Yen), shortest first */
  G.paths = (g, from, to, { k = 5, dir = 'out' } = {}) => {
    g.node(from); g.node(to);
    if (!Number.isInteger(k) || k < 1 || k > K_MAX) throw new RangeError(`paths: k must be 1 to ${K_MAX}`);
    const first = shortest(g, from, to, dir, new Set(), new Set());
    if (!first) return { paths: [], longOnly: false };
    if (first.length - 1 > SPUR_STEPS_MAX) return { paths: [first], longOnly: true };
    const paths = [first], candidates = new Map();
    while (paths.length < k) {
      const last = paths.at(-1);
      for (let i = 0; i < last.length - 1; i++) {
        const root = last.slice(0, i + 1);
        const bannedNext = new Set(paths.filter((p) => root.every((id, j) => p[j] === id)).map((p) => p[i + 1]));
        const spur = shortest(g, last[i], to, dir, new Set(root.slice(0, i)), bannedNext);
        if (!spur) continue;
        const path = [...root.slice(0, i), ...spur];
        const key = JSON.stringify(path);
        if (!paths.some((p) => JSON.stringify(p) === key)) candidates.set(key, path);
      }
      let best = null;
      for (const [key, p] of candidates) if (!best || p.length < best[1].length) best = [key, p];
      if (!best) break;
      candidates.delete(best[0]);
      paths.push(best[1]);
    }
    return { paths, longOnly: false };
  };

  /* strongly connected components (Tarjan, with its own stack); each comes before anything that reaches it */
  G.components = (g) => {
    const index = new Map(), low = new Map(), stack = [], on = new Set(), comps = [];
    const enter = (id) => {
      index.set(id, index.size); low.set(id, index.get(id));
      stack.push(id); on.add(id);
      return { id, next: g.out(id), i: 0 };
    };
    for (const { id: start } of g.nodes) {
      if (index.has(start)) continue;
      const work = [enter(start)];
      while (work.length) {
        const f = work.at(-1);
        if (f.i < f.next.length) {
          const to = f.next[f.i++].to;
          if (!index.has(to)) work.push(enter(to));
          else if (on.has(to)) low.set(f.id, Math.min(low.get(f.id), index.get(to)));
          continue;
        }
        work.pop();
        if (work.length) low.set(work.at(-1).id, Math.min(low.get(work.at(-1).id), low.get(f.id)));
        if (low.get(f.id) !== index.get(f.id)) continue;
        const comp = stack.splice(stack.lastIndexOf(f.id));
        for (const id of comp) on.delete(id);
        comps.push(comp);
      }
    }
    return comps;
  };

  /* components that are cycles: two or more items, or one that links to itself */
  G.cycles = (g) => G.components(g).filter((c) => c.length > 1 || g.out(c[0]).some((l) => l.to === c[0]));

  /* an order for one cycle that leaves few links pointing backwards (Eades, Lin and Smyth, 1993) */
  function unknot(g, comp) {
    const left = new Set(comp), head = [], tail = [];
    const live = (id, dir) => G.step(g, id, dir).filter((n) => n !== id && left.has(n)).length;
    const take = (list, id) => { list.push(id); left.delete(id); };
    while (left.size) {
      const sink = [...left].find((id) => !live(id, 'out'));
      if (sink !== undefined) { take(tail, sink); continue; }
      let best, score = -Infinity;
      for (const id of left) {
        const into = live(id, 'in'), s = into ? live(id, 'out') - into : Infinity;
        if (s > score) { best = id; score = s; }
      }
      take(head, best);
    }
    return [...head, ...tail.reverse()];
  }

  /* top-down layers where dependencies point downward. `up` holds the links that cannot:
     the ones this heuristic picks to open each cycle (few, not provably fewest). */
  G.layers = (g) => {
    const comps = G.components(g);
    const rank = new Map(), cycles = [];
    for (const c of comps) {
      const cycle = c.length > 1 || g.out(c[0]).some((l) => l.to === c[0]);
      if (cycle) cycles.push(c);
      (c.length > 1 ? unknot(g, c) : c).forEach((id) => rank.set(id, rank.size));
    }
    const comp = new Map(comps.flatMap((c, i) => c.map((id) => [id, i])));
    const up = g.links.filter((l) => comp.get(l.from) === comp.get(l.to) && rank.get(l.to) <= rank.get(l.from));
    const skip = new Set(up), height = new Map();
    /* rank order is dependency order once `up` is set aside: walk it from the bottom */
    const sorted = [...rank.keys()].sort((a, b) => comp.get(a) - comp.get(b) || rank.get(b) - rank.get(a));
    let top = 0;
    for (const id of sorted) {
      let h = 0;
      for (const l of g.out(id)) if (!skip.has(l)) h = Math.max(h, height.get(l.to) + 1);
      height.set(id, h);
      top = Math.max(top, h);
    }
    const layers = Array.from({ length: g.nodes.length ? top + 1 : 0 }, () => []);
    for (const { id } of g.nodes) layers[top - height.get(id)].push(id);
    return { layers, up, cycles };
  };

  /* barycentre ordering, a fixed number of sweeps down then up */
  G.untangle = (g, layers, sweeps = 4) => {
    const rows = layers.map((l) => [...l]);
    const where = new Map();
    const place = (row) => row.forEach((id, i) => where.set(id, (i + 0.5) / row.length));
    rows.forEach(place);
    for (let s = 0; s < sweeps; s++) {
      for (let i = 0; i < rows.length; i++) {
        const row = rows[s % 2 ? rows.length - 1 - i : i];
        const dir = s % 2 ? 'out' : 'in';
        const mean = new Map(row.map((id) => {
          const near = G.step(g, id, dir);
          return [id, near.length ? near.reduce((t, n) => t + where.get(n), 0) / near.length : where.get(id)];
        }));
        row.sort((a, b) => mean.get(a) - mean.get(b));
        place(row);
      }
    }
    return rows;
  };

  const degree = (g, id) => g.in(id).length + g.out(id).length;

  /* reverse Cuthill-McKee over the links taken both ways: keeps linked items near the diagonal */
  function rcm(g) {
    const byDegree = (a, b) => degree(g, a) - degree(g, b);
    const seen = new Set(), order = [];
    for (const start of g.nodes.map((n) => n.id).sort(byDegree)) {
      if (seen.has(start)) continue;
      seen.add(start);
      order.push(start);
      for (let i = order.length - 1; i < order.length; i++) {
        for (const next of G.step(g, order[i], 'both').filter((n) => !seen.has(n)).sort(byDegree)) { seen.add(next); order.push(next); }
      }
    }
    return order.reverse();
  }

  G.order = (g, by) => {
    const ids = g.nodes.map((n) => n.id);
    const name = (a, b) => g.node(a).name.localeCompare(g.node(b).name, 'en');
    if (by === 'name') return ids.sort(name);
    if (by === 'degree') return ids.sort((a, b) => degree(g, b) - degree(g, a) || name(a, b));
    if (by === 'cluster') return rcm(g);
    if (by === 'group') {
      const groups = [...new Set(g.nodes.map((n) => n.group))];
      const at = (id) => groups.indexOf(g.node(id).group);
      return ids.sort((a, b) => at(a) - at(b) || degree(g, b) - degree(g, a) || name(a, b));
    }
    throw new RangeError(`unknown order "${by}"`);
  };

  /* one node per group, for data over a piece's ceiling; link values add up */
  G.collapse = ({ nodes, links }) => {
    const groups = new Map(), of = new Map(), sums = new Map();
    for (const n of nodes) {
      if (!n.group) throw new TypeError(`collapse: node "${n.id}" has no group`);
      of.set(n.id, n.group);
      groups.set(n.group, (groups.get(n.group) || 0) + 1);
    }
    for (const l of links) {
      const from = of.get(l.from), to = of.get(l.to);
      if (from === undefined || to === undefined) throw new TypeError(`collapse: link to missing node "${from === undefined ? l.from : l.to}"`);
      if (from === to) continue;
      const key = JSON.stringify([from, to]);
      sums.set(key, { from, to, value: (sums.get(key)?.value || 0) + (l.value || 1) });
    }
    return { nodes: [...groups].map(([name, size]) => ({ id: name, name, group: name, size })), links: [...sums.values()] };
  };
})(globalThis);
