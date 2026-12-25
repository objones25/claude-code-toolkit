import { esc, text, flash, pointers, svg, isRef, undrawn, DRAWN_MAX, GRID_SIDE_MAX } from './common.js';

/** Marks that point at an index of this array, grouped by index. */
function indexMarks(state, panel, meta) {
  const at = new Map();
  for (const [name, { value, target }] of state.marks) {
    if (typeof value !== 'number' || (target ?? meta.indexTarget) !== panel.id) continue;
    at.set(value, [...(at.get(value) ?? []), name]);
  }
  return at;
}

/** With marks named lo and hi on an array, cells outside that range are out of play. */
function outside(state, panel, meta, i) {
  const bound = (name) => {
    const m = state.marks.get(name);
    return m && (m.target ?? meta.indexTarget) === panel.id && typeof m.value === 'number' ? m.value : null;
  };
  const lo = bound('lo'), hi = bound('hi');
  return lo !== null && hi !== null && (i < lo || i > hi);
}

function row(state, panel, meta, hi, { step, gap, height, draw }) {
  const items = state.nodes.get(panel.id)?.items ?? [];
  const size = meta.sizes.get(panel.id);
  const marks = indexMarks(state, panel, meta);
  // One spare slot each side so a pointer may step off either end.
  const x = (i) => (i + 1) * step;
  const slots = Math.min(size.length, DRAWN_MAX);
  const width = (slots + 2) * step;
  let out = '';
  items.slice(0, DRAWN_MAX).forEach((v, i) => {
    const cls = `item${flash(hi, panel.id, i)}${outside(state, panel, meta, i) ? ' is-outside' : ''}`;
    out += `<g class="${cls}" data-key="${esc(panel.name)}:${i}" data-x="${x(i)}" data-value="${esc(text(state, v))}" transform="translate(${x(i)} 0)"><g class="move">${draw(v, step - gap, size)}</g></g>`;
    out += `<text class="index" x="${x(i) + (step - gap) / 2}" y="${height + 16}">${i}</text>`;
  });
  if (!items.length) out += `<text class="empty" x="${step}" y="${height / 2 + 5}">empty</text>`;
  let deepest = 0;
  for (const [i, names] of marks) {
    if (i < -1 || i > slots) continue;
    out += pointers(x(i) + (step - gap) / 2, height + 22, names);
    deepest = Math.max(deepest, names.length);
  }
  return svg(width, height + 22 + 14 * meta.markRows + 12, out) + undrawn(items.length);
}

export function bars(state, panel, meta, hi) {
  const height = 150;
  return row(state, panel, meta, hi, {
    step: 40, gap: 8, height,
    draw: (v, w, size) => {
      const lo = Math.min(0, size.min), span = Math.max(size.max, 0) - lo || 1;
      const scale = (height - 22) / span;
      const zero = height - (0 - lo) * scale;
      const h = typeof v === 'number' ? v * scale : 0;
      const top = h >= 0 ? zero - h : zero;
      return `<rect class="mark" x="0" y="${top}" width="${w}" height="${Math.max(2, Math.abs(h))}"/><text class="value" x="${w / 2}" y="${top - 6}">${esc(text(state, v))}</text>`;
    },
  });
}

export function cells(state, panel, meta, hi) {
  return row(state, panel, meta, hi, {
    step: 48, gap: 2, height: 46,
    draw: (v, w) => `<rect class="mark" width="${w}" height="${w}"/><text class="value" x="${w / 2}" y="${w / 2 + 5}">${esc(text(state, v).slice(0, 6))}</text>`,
  });
}

export function grid(state, panel, meta, hi) {
  const side = 38, outer = state.nodes.get(panel.id);
  const size = meta.sizes.get(panel.id);
  const cellMarks = [...state.marks].filter(([, m]) => Array.isArray(m.value) && (m.target ?? meta.gridTarget) === panel.id);
  let out = '';
  (outer?.items ?? []).slice(0, GRID_SIDE_MAX).forEach((ref, r) => {
    const line = isRef(ref) ? state.nodes.get(ref.$ref) : null;
    (line?.items ?? []).slice(0, GRID_SIDE_MAX).forEach((v, c) => {
      const wall = v === '#';
      const read = flash(hi, ref.$ref, c) || (hi?.kind === 'write' ? flash(hi, panel.id, r) : '');
      const filled = !wall && v !== 0 && v !== '.' && v !== '' && v !== null && v !== false;
      out += `<g class="item${wall ? ' is-wall' : ''}${filled ? ' is-filled' : ''}${read}" data-value="${esc(text(state, v))}" transform="translate(${c * side + 1} ${r * side + 1})">`
        + `<rect class="mark" width="${side - 2}" height="${side - 2}"/>`
        + (wall ? '' : `<text class="value" x="${side / 2 - 1}" y="${side / 2 + 4}">${esc(v === 0 || v === '.' || v === null ? '·' : text(state, v))}</text>`)
        + '</g>';
    });
  });
  for (const [name, { value: [r, c] }] of cellMarks) {
    out += `<g class="cellmark" transform="translate(${c * side} ${r * side})"><rect width="${side}" height="${side}"/><rect class="tab" x="${side / 2 - 11}" y="-9" width="22" height="13"/><text x="${side / 2}" y="1">${esc(name)}</text></g>`;
  }
  const [rows, cols] = [size.length, size.cols].map((n) => Math.min(n, GRID_SIDE_MAX));
  return svg(cols * side + 1, rows * side + 1, out) + undrawn(size.length * size.cols, rows * cols);
}
