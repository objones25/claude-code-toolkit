// Contents: shapeOf(); measure(); analyze() picks the panels; renderPanel().
// Picks a view for every traced value and draws it as markup.
import { replayer } from '../trace.js';
import { isRef, highlight } from './common.js';
import { bars, cells, grid } from './arrays.js';
import { chips, boxes } from './fields.js';
import { graph, planGraph } from './graph.js';

export { highlight, text, esc, DRAWN_MAX } from './common.js';
export { layoutGraph } from './graph.js';

const VIEWS = { bars, cells, grid, chips, boxes, graph };

function shapeOf(state, id) {
  const node = state.nodes.get(id);
  if (node.type === 'set') return 'chips';
  if (node.type !== 'array') return 'boxes';
  const { items } = node;
  if (!items.length) return 'cells';
  if (items.every((v) => Number.isFinite(v))) return 'bars';
  const rows = items.map((v) => (isRef(v) ? state.nodes.get(v.$ref) : null));
  const flat = (r) => r?.type === 'array' && r.items.every((v) => !isRef(v));
  return rows.every((r) => flat(r) && r.items.length === rows[0].items.length) ? 'grid' : 'cells';
}

/** Largest length, column count and value range each array ever reaches, so layouts never jump. */
function measure(initial, steps) {
  const sizes = new Map();
  const of = (id) => sizes.get(id) ?? sizes.set(id, { length: 0, cols: 0, min: 0, max: 0 }).get(id);
  const see = (size, v) => { if (Number.isFinite(v)) { size.min = Math.min(size.min, v); size.max = Math.max(size.max, v); } };
  const born = (list) => {
    for (const b of list ?? []) {
      if (b.type !== 'array') continue;
      const size = of(b.id);
      size.length = Math.max(size.length, b.entries.length);
      for (const [, v] of b.entries) see(size, v);
    }
  };
  born(initial.nodes);
  for (const s of steps) {
    born(s.born);
    if (s.op !== 'set' && s.op !== 'call') continue;
    const size = of(s.id);
    if (s.op === 'call') {
      size.length = Math.max(size.length, s.length);
      for (const c of s.changes) see(size, c[2]);
    } else if (typeof s.key === 'number') {
      size.length = Math.max(size.length, s.key + 1);
      see(size, s.after);
    }
  }
  return sizes;
}

export function analyze({ initial, steps }, views = {}) {
  const at = replayer(initial, steps);
  const first = at(0), last = at(steps.length);
  const roots = new Map(initial.roots.map((r) => [r.name, r.value]));
  const watched = new Map(); // name -> every id it has named
  for (const [name, v] of roots) if (isRef(v)) watched.set(name, new Set([v.$ref]));
  for (const s of steps) {
    if (s.op !== 'watch') continue;
    if (!roots.has(s.name)) roots.set(s.name, { $ref: s.id });
    watched.set(s.name, (watched.get(s.name) ?? new Set()).add(s.id));
  }
  const refs = [...roots].filter(([, v]) => isRef(v));
  const sizes = measure(initial, steps);
  for (const [id, size] of sizes) {
    for (const item of last.nodes.get(id)?.items ?? []) {
      if (isRef(item)) size.cols = Math.max(size.cols, sizes.get(item.$ref)?.length ?? 0);
    }
  }

  // Arrays watched under one name share a scale, so the drawing does not jump between calls.
  for (const ids of watched.values()) {
    const all = [...ids].map((id) => sizes.get(id)).filter(Boolean);
    const widest = (key, pick = Math.max) => pick(...all.map((s) => s[key]));
    if (all.length > 1) {
      const shared = { length: widest('length'), cols: widest('cols'), min: widest('min', Math.min), max: widest('max') };
      for (const id of ids) sizes.set(id, shared);
    }
  }

  const names = new Map();
  for (const s of steps) if (s.op === 'mark') names.set(s.name, true);
  const markRows = Math.min(4, Math.max(1, names.size));
  const graphPlan = planGraph({ initial, steps }, at, markRows);

  const panels = [];
  const shown = new Set();
  let graphPanel = null;
  for (const [name, { $ref: id }] of refs) {
    const wanted = views[name];
    if (wanted !== undefined && wanted !== 'hidden' && !VIEWS[wanted]) throw new Error(`Unknown view "${wanted}" for ${name}.`);
    if (wanted === 'hidden') continue;
    let kind = wanted;
    if (!kind && graphPlan?.ids.includes(id)) kind = 'graph';
    if (kind === 'graph') {
      if (!graphPlan) continue;
      if (graphPanel) graphPanel.name += `, ${name}`;
      else panels.push(graphPanel = { name, kind, id });
      continue;
    }
    if (shown.has(id)) { panels.find((p) => p.id === id).name += `, ${name}`; continue; }
    shown.add(id);
    const filled = (state, i) => { const node = state.nodes.get(i); return node && (node.items.length ?? node.items.size) > 0; };
    const full = [...watched.get(name)].find((i) => filled(first, i) || filled(last, i)) ?? id;
    panels.push({ name, root: name, kind: kind ?? shapeOf(filled(first, full) ? first : last, full), id });
  }
  const scalars = [...roots].filter(([name, v]) => !isRef(v) && views[name] !== 'hidden').map(([name, v]) => ({ name, value: v }));

  return {
    panels, scalars, sizes, graph: graphPlan, markRows,
    indexPanel: panels.find((p) => p.kind === 'bars' || p.kind === 'cells'),
    gridPanel: panels.find((p) => p.kind === 'grid'),
  };
}

const rootOf = (panel, state) => state.roots.find((r) => r.name === panel.root);

/** Every array this panel has stood for up to now, oldest first. */
export const watchedIds = (panel, state) => rootOf(panel, state)?.ids ?? [panel.id];

/** The array the panel shows now: the one most recently watched under its name. */
export const currentId = (panel, state) => rootOf(panel, state)?.value.$ref ?? panel.id;

export function renderPanel(panel, state, meta, hi, id = currentId(panel, state)) {
  if (panel.kind !== 'graph' && !state.nodes.has(id)) return '<p class="empty">not yet created</p>';
  // Pointers without a target belong to the first array panel, whichever array it is showing.
  const target = (p) => p && (p === panel ? id : currentId(p, state));
  return VIEWS[panel.kind](state, { ...panel, id }, { ...meta, indexTarget: target(meta.indexPanel), gridTarget: target(meta.gridPanel) }, hi);
}
