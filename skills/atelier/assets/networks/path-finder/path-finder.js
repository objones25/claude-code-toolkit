/* path-finder: the shortest chains between two items, as lists of named steps.
   Needs graph-core.js and net-ui.js.
   atelierGraph.pathFinder(data, {from?, to?, k = 5, verbs?}) -> <section> */
(function (g_) {
  const G = g_.atelierGraph;
  const LINKS_MAX = 50000;

  /* what the piece says, worked out apart from the page */
  G.chains = (graph, from, to, { k = 5, dir = 'out', verbs } = {}) => {
    const words = G.ui.verbs(verbs), name = graph.label;
    const { paths, longOnly } = G.paths(graph, from, to, { k, dir });
    const chains = paths.map((p) => p.map((id, i) => ({ id, how: i && (graph.out(p[i - 1]).some((l) => l.to === id) ? words.out : words.in) || null })));
    const steps = (p) => `${p.length - 1} ${p.length === 2 ? 'step' : 'steps'}`;
    let summary, reverse = null;
    if (!paths.length) {
      summary = dir === 'out' ? `No chain of ${words.link}s leads from ${name(from)} to ${name(to)}.` : `Nothing connects ${name(from)} and ${name(to)}.`;
      if (dir === 'out') reverse = G.paths(graph, to, from, { k: 1 }).paths[0] || null;
      if (reverse) summary += ` The other way there is one, ${steps(reverse)} from ${name(to)}.`;
    } else if (longOnly) summary = `One path shown: the shortest has ${steps(paths[0])}, too long to search for others.`;
    else if (paths.length < k) summary = `${paths.length === 1 ? 'There is one path' : `All ${paths.length} paths without a repeat`}${paths.length === 1 ? ',' : ', the shortest'} ${steps(paths[0])}.`;
    else summary = `The ${k} shortest paths. The shortest has ${steps(paths[0])}.`;
    return { chains, summary, reverse, steps: paths.map(steps) };
  };

  G.pathFinder = (data, { from, to, k = 5, verbs } = {}) => {
    const { el, uid, cap, picker } = G.ui;
    const graph = G.ui.graph(data), words = G.ui.verbs(verbs);
    G.ui.ceiling('path-finder', graph.links.length, LINKS_MAX, 'links', 'Search a part of the graph at a time.');
    let a = from === undefined ? null : graph.node(from).id, b = to === undefined ? null : graph.node(to).id, dir = 'out';

    const root = el('section', { class: 'net path-finder', 'aria-label': `Paths between ${words.noun}s` });
    const form = el('div', { class: 'path-finder__form' }, root);
    const pick = (label, value, set) => picker(graph, { label, value, parent: form, onPick: (id, typed) => { set(id); render(id ? null : typed); } });
    const inputA = pick('From', a, (id) => { a = id; });
    const swap = el('button', { type: 'button', class: 'net-button' }, form, 'Swap');
    const inputB = pick('To', b, (id) => { b = id; });
    const modes = el('fieldset', { class: 'path-finder__modes' }, root);
    el('legend', { class: 'net-sr' }, modes, 'Direction');
    const group = uid('path-finder-dir');
    for (const [value, text] of [['out', `Follow ${words.link}s from A to B`], ['both', 'Either direction']]) {
      const label = el('label', {}, modes);
      const radio = el('input', { type: 'radio', name: group, value }, label);
      radio.checked = value === dir;
      radio.addEventListener('change', () => { dir = value; render(); });
      label.append(` ${text}`);
    }
    const status = el('p', { class: 'path-finder__summary', role: 'status' }, root);
    const results = el('div', { class: 'path-finder__results' }, root);
    const flip = () => {
      [a, b] = [b, a];
      [inputA.value, inputB.value] = [inputB.value, inputA.value];
      render();
    };
    swap.addEventListener('click', flip);

    function render(unknown) {
      results.textContent = '';
      if (unknown) { status.textContent = `No ${words.noun} called “${unknown}”.`; return; }
      if (!a || !b) { status.textContent = `Pick two ${words.noun}s.`; return; }
      if (a === b) { status.textContent = `From and To are the same ${words.noun}.`; return; }
      const { chains, summary, reverse, steps } = G.chains(graph, a, b, { k, dir, verbs });
      status.textContent = summary;
      if (reverse) el('button', { type: 'button', class: 'net-button' }, results, 'Show that way').addEventListener('click', flip);
      chains.forEach((chain, i) => {
        const box = el('div', { class: 'path-finder__path' }, results);
        const h = el('h4', { id: uid('path-finder-path') }, box, `${cap(steps[i])}`);
        const list = el('ol', { 'aria-labelledby': h.id }, box);
        for (const step of chain) {
          const li = el('li', {}, list);
          if (step.how) el('span', { class: 'path-finder__how net-quiet' }, li, `${step.how} `);
          el('span', { class: 'net-name' }, li, graph.label(step.id));
        }
      });
    }
    render();
    return root;
  };
})(globalThis);
