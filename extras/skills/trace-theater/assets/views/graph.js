// Contents: edgesOf(); layoutGraph (list, tree, circle); graph() drawing; planGraph().
// Linked structures as node-link drawings: lists in a row, trees tidily, anything else on a circle.
import { token, walk } from '../trace.js';
import { esc, text, isRef, labelKey, flash, pointers, svg, undrawn, DRAWN_MAX } from './common.js';

const LINKABLE = new Set(['object', 'map']);
const R = 21, LIST_STEP = 92, LIST_Y = 62, BOX_W = 62, BOX_H = 38, TREE_X = 46, TREE_Y = 70;

/** Object-to-object links leaving a node, including links held in an array such as children. */
export function edgesOf(state, id) {
  const out = [];
  const node = state.nodes.get(id);
  if (!node || !LINKABLE.has(node.type)) return out;
  const add = (owner, slot, key, v) => {
    const to = isRef(v) ? state.nodes.get(v.$ref)?.type : undefined;
    // A Map of Maps is a table of neighbours and weights; its boxes say more than unlabelled arrows would.
    if (LINKABLE.has(to) && !(node.type === 'map' && to === 'map')) out.push({ from: id, to: v.$ref, key, owner, slot });
  };
  for (const [k, v] of node.items.values()) {
    const target = isRef(v) ? state.nodes.get(v.$ref) : null;
    if (target?.type === 'array') target.items.forEach((x, i) => add(target.id, i, `${k}[${i}]`, x));
    else add(id, k, k, v);
  }
  return out;
}

export function layoutGraph(state, graph) {
  const ids = graph.ids.filter((id) => state.nodes.has(id)).slice(0, DRAWN_MAX);
  const edges = ids.flatMap((id) => edgesOf(state, id));
  const pos = new Map();
  if (graph.shape === 'list') {
    for (const id of ids) pos.set(id, { x: 40 + graph.ids.indexOf(id) * LIST_STEP, y: LIST_Y });
  } else if (graph.shape === 'tree') {
    const children = new Map(ids.map((id) => [id, edges.filter((e) => e.from === id)]));
    const hasParent = new Set(edges.map((e) => e.to));
    const seen = new Set();
    let column = 0;
    // In-order for left/right so a lone child still leans the right way; otherwise centre over children.
    const place = (id, depth) => {
      if (seen.has(id) || depth > 200) return pos.get(id)?.x;
      seen.add(id);
      const kids = children.get(id);
      const binary = kids.some((e) => e.key === 'left' || e.key === 'right');
      let x;
      if (binary) {
        const side = (name) => kids.find((e) => e.key === name);
        if (side('left')) place(side('left').to, depth + 1);
        x = column++;
        if (side('right')) place(side('right').to, depth + 1);
      } else if (kids.length) {
        const xs = kids.map((e) => place(e.to, depth + 1)).filter((v) => v !== undefined);
        x = xs.length ? (xs[0] + xs.at(-1)) / 2 : column++;
      } else x = column++;
      pos.set(id, { x, y: depth });
      return x;
    };
    ids.filter((id) => !hasParent.has(id)).forEach((id) => place(id, 0));
    ids.filter((id) => !seen.has(id)).forEach((id) => place(id, 0));
    for (const p of pos.values()) { p.x = 40 + p.x * TREE_X; p.y = 34 + p.y * TREE_Y; }
  } else {
    const radius = Math.max(70, ids.length * 16);
    ids.forEach((id, i) => {
      const a = (i / ids.length) * 2 * Math.PI - Math.PI / 2;
      pos.set(id, { x: radius + 50 + radius * Math.cos(a), y: radius + 40 + radius * Math.sin(a) });
    });
  }
  return { pos, edges };
}

function edgePath(shape, a, b) {
  if (shape === 'list') {
    const dot = a.x + BOX_W / 2 - 12;
    if (b.x - a.x === LIST_STEP) return `M${dot} ${a.y}L${b.x - BOX_W / 2 - 2} ${b.y}`;
    // Backwards and skipping links arc over the row; pointer labels own the space below.
    return `M${dot} ${a.y}C${dot} ${a.y - 55} ${b.x} ${a.y - 55} ${b.x} ${a.y - BOX_H / 2 - 2}`;
  }
  const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy) || 1;
  if (a === b) return `M${a.x + R} ${a.y}c30 -10 10 -40 -8 -22`;
  return `M${a.x + (dx / len) * R} ${a.y + (dy / len) * R}L${b.x - (dx / len) * (R + 2)} ${b.y - (dy / len) * (R + 2)}`;
}

export function graph(state, panel, meta, hi) {
  const g = meta.graph, list = g.shape === 'list';
  const { pos, edges } = layoutGraph(state, g);
  let out = '<defs><marker id="arrow" viewBox="0 0 8 8" refX="6.5" refY="4" markerUnits="userSpaceOnUse" markerWidth="10" markerHeight="10" orient="auto"><path class="head" d="M0 0L8 4L0 8z"/></marker></defs>';
  for (const e of edges) {
    const a = pos.get(e.from), b = pos.get(e.to);
    if (!a || !b) continue;
    out += `<path class="edge${flash(hi, e.owner, e.slot)}" data-edge="${esc(e.from)}-${esc(e.to)}" data-from="${esc(text(state, { $ref: e.from }))}" data-to="${esc(text(state, { $ref: e.to }))}" pathLength="1" marker-end="url(#arrow)" d="${edgePath(g.shape, a, b)}"/>`;
  }
  const named = new Map();
  const point = (name, v) => { if (isRef(v)) named.set(v.$ref, [...(named.get(v.$ref) ?? []), name]); };
  for (const r of state.roots) point(r.name, r.value);
  for (const [name, m] of state.marks) point(name, m.value);
  for (const [id, p] of pos) {
    const node = state.nodes.get(id);
    const main = node.type === 'object' ? labelKey(node) : undefined;
    const extras = [...node.items.values()].filter(([k, v]) => k !== main && !isRef(v) && v !== null).slice(0, 3);
    const touched = hi?.id === id ? ` is-${hi.kind}` : '';
    let body;
    if (list) {
      const linked = edges.some((e) => e.from === id);
      body = `<rect class="mark" x="${-BOX_W / 2}" y="${-BOX_H / 2}" width="${BOX_W}" height="${BOX_H}"/>`
        + `<line class="rule" x1="10" y1="${-BOX_H / 2}" x2="10" y2="${BOX_H / 2}"/>`
        + (linked ? `<circle class="dot" cx="${BOX_W / 2 - 12}" r="3"/>` : `<line class="rule" x1="10" y1="${BOX_H / 2}" x2="${BOX_W / 2}" y2="${-BOX_H / 2}"/>`)
        + `<text class="value" x="-12" y="5">${esc(main === undefined ? `#${id}` : text(state, node.items.get(token(main))[1]))}</text>`;
    } else {
      body = `<circle class="mark" r="${R}"/><text class="value" y="5">${esc(main === undefined ? `#${id}` : text(state, node.items.get(token(main))[1]))}</text>`;
    }
    body += extras.map(([k, v], i) => `<text class="index" x="${R + 4}" y="${-12 + i * 12}">${esc(text(state, k))} ${esc(text(state, v))}</text>`).join('');
    const names = named.get(id) ?? [];
    body += pointers(list ? -12 : 0, (list ? BOX_H / 2 : R) + 3, names);
    out += `<g class="item node${touched}" data-key="node${esc(id)}" data-x="${p.x}" data-y="${p.y}" data-value="${esc(text(state, { $ref: id }))}" transform="translate(${p.x} ${p.y})"><g class="move">${body}</g></g>`;
  }
  return svg(g.width, g.height, out) + undrawn(g.ids.filter((id) => state.nodes.has(id)).length);
}

const SAMPLES_MAX = 200; // states laid out to find how much room the drawing needs

/** Every object that is linked to another at any moment of the run, and the steps where that changed. */
function linksOverTime(initial, steps, first) {
  const linked = new Set(), moments = [], holders = new Map(); // child array -> the object holding it
  let branching = false;
  const look = (state, id) => {
    const node = state.nodes.get(id);
    if (node?.type === 'array') id = holders.get(id);
    else if (node && LINKABLE.has(node.type)) {
      for (const [, v] of node.items.values()) if (isRef(v) && state.nodes.get(v.$ref)?.type === 'array') holders.set(v.$ref, id);
    }
    const edges = id === undefined ? [] : edgesOf(state, id);
    if (edges.length > 1 || edges.some((e) => e.key === 'left' || e.key === 'right' || String(e.key).startsWith('children'))) branching = true;
    for (const e of edges) linked.add(e.from).add(e.to);
    return edges.length > 0;
  };
  for (const id of first.nodes.keys()) look(first, id);
  let k = 0;
  walk(initial, steps, (state, step) => {
    k++;
    if (!step.born && step.op !== 'set' && step.op !== 'call') return;
    const dirty = [...(step.born ?? []).map((b) => b.id), ...(step.id === undefined ? [] : [step.id])];
    if (dirty.map((id) => look(state, id)).includes(true)) moments.push(k);
  });
  return { linked, moments, branching };
}

/** Decides which objects are drawn, in what shape, and how much room they ever need. */
export function planGraph({ initial, steps }, at, markRows) {
  const first = at(0);
  const { linked, moments, branching } = linksOverTime(initial, steps, first);
  if (!linked.size) return null;
  const every = Math.ceil(moments.length / SAMPLES_MAX) || 1;
  const states = [first, ...moments.filter((_, i) => i % every === 0).map(at), at(steps.length)];
  const shared = states.some((state) => {
    const targets = [...state.nodes.keys()].flatMap((id) => edgesOf(state, id)).map((e) => e.to);
    return new Set(targets).size < targets.length;
  });
  const ids = [...linked].sort((a, b) => a - b);
  const shape = !branching ? 'list' : shared ? 'net' : 'tree';
  const graphPlan = { ids, shape, width: 0, height: 0 };
  for (const state of states) {
    for (const p of layoutGraph(state, graphPlan).pos.values()) {
      graphPlan.width = Math.max(graphPlan.width, p.x + 56);
      graphPlan.height = Math.max(graphPlan.height, p.y + (shape === 'list' ? 34 : 30) + 14 * markRows + 12);
    }
  }
  return graphPlan;
}
