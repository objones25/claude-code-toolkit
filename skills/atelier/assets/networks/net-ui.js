/* atelier-networks DOM helpers shared by the pieces. Load after graph-core.js. */
(function (g_) {
  const G = g_.atelierGraph;
  let ids = 0;
  const el = (tag, attrs, parent, text) => {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v !== undefined) node.setAttribute(k, v);
    if (text !== undefined) node.textContent = text;
    if (parent) parent.append(node);
    return node;
  };
  const uid = (prefix) => `${prefix}-${++ids}`;
  G.ui = {
    el, uid,
    /* pieces take raw data or a graph already built */
    graph: (data) => (data && data.has ? data : G.graph(data)),
    /* the words for a link, read from each end */
    verbs: (v) => ({ out: 'imports', in: 'imported by', noun: 'module', link: 'import', ...v }),
    /* "3 names", "1 name": the unit is given in the plural */
    amount: (value, unit) => (unit ? `${value} ${value === 1 ? unit.replace(/s$/, '') : unit}` : `${value}`),
    cap: (s) => s[0].toUpperCase() + s.slice(1),
    ceiling(piece, count, max, what, advice) {
      if (count > max) throw new RangeError(`${piece}: ${count} ${what}; the limit is ${max}. ${advice}`);
    },
    /* a text input that completes to node names. onPick gets an id, or null and what was typed */
    picker(graph, { label, value, parent, onPick }) {
      const list = uid('net-names'), id = uid('net-pick');
      const box = el('div', { class: 'net-pick' }, parent);
      el('label', { for: id }, box, label);
      const input = el('input', { id, type: 'text', list, autocomplete: 'off', spellcheck: 'false' }, box);
      const options = el('datalist', { id: list }, box);
      for (const n of graph.nodes) el('option', { value: graph.label(n.id) }, options);
      if (value) input.value = graph.label(value);
      input.addEventListener('change', () => { if (input.value.trim()) onPick(graph.find(input.value), input.value); });
      input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); input.dispatchEvent(new Event('change')); } });
      return input;
    },
    /* the text twin: a disclosure holding the real values */
    table(parent, summary, head, rows) {
      const box = el('details', { class: 'net-data' }, parent);
      el('summary', {}, box, summary);
      const scroll = el('div', { class: 'net-data__scroll', tabindex: 0, role: 'region', 'aria-label': summary }, box);
      const table = el('table', {}, scroll);
      const top = el('tr', {}, el('thead', {}, table));
      for (const h of head) el('th', { scope: 'col' }, top, h);
      const body = el('tbody', {}, table);
      for (const row of rows) {
        const tr = el('tr', {}, body);
        row.forEach((cell, i) => el(i ? 'td' : 'th', i ? {} : { scope: 'row' }, tr, String(cell)));
      }
      return box;
    },
  };
})(globalThis);
