import { token } from '../trace.js';

export const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
export const isRef = (v) => v !== null && typeof v === 'object' && '$ref' in v;

const LABEL_KEYS = ['val', 'value', 'key', 'data', 'name'];
export function labelKey(node) {
  const fields = [...node.items.values()];
  return (fields.find(([k]) => LABEL_KEYS.includes(k)) ?? fields.find(([, v]) => !isRef(v) && v !== null))?.[0];
}

/** Short text for any stored value. */
export function text(state, v, depth = 0) {
  if (v === null) return 'null';
  if (v === undefined) return '';
  if (typeof v === 'string') return v;
  if (typeof v !== 'object') return String(v);
  if ('$opaque' in v) return v.$opaque;
  const node = state.nodes.get(v.$ref);
  if (!node || depth > 1) return '…';
  if (node.type === 'array') return `(${node.items.map((x) => text(state, x, depth + 1)).join(',')})`;
  if (node.type === 'set') return `{${[...node.items.values()].map(([x]) => text(state, x, depth + 1)).join(',')}}`;
  if (node.type === 'map' && [...node.items.values()].every(([, v]) => !isRef(v))) {
    const fields = [...node.items.values()].slice(0, 12).map(([k, v]) => `${text(state, k, depth + 1)}: ${text(state, v, depth + 1)}`);
    return fields.join(', ') + (node.items.size > 12 ? ', …' : '') || '{}';
  }
  const k = node.type === 'object' ? labelKey(node) : undefined;
  return k === undefined ? '{…}' : text(state, node.items.get(token(k))[1], depth + 1);
}

/** What the step just taken touched, or null for notes and marks. */
export function highlight(step) {
  if (!step || !['get', 'set', 'delete', 'call'].includes(step.op)) return null;
  // shift and unshift move every slot; flashing all of them says nothing, so the slide carries it.
  const keys = step.op !== 'call' ? [step.key] : /shift/.test(step.method) ? [] : (step.changes ?? []).map((c) => c[0]);
  return { id: step.id, keys: new Set(keys.map(token)), kind: step.op === 'get' ? 'read' : 'write' };
}

export const DRAWN_MAX = 200; // items per panel; a longer one would freeze the page on every step
export const GRID_SIDE_MAX = 40;
export const undrawn = (total, drawn = DRAWN_MAX) => (total > drawn ? `<p class="empty">${total - drawn} more not drawn</p>` : '');

export const flash = (hi, id, key) => hi && hi.id === id && hi.keys.has(token(key)) ? ` is-${hi.kind}` : '';

/** Pointer labels stacked under position x. */
export const pointers = (x, y, names) => names.length
  ? `<g class="pointer"><path d="M${x} ${y}l5 8h-10z"/>${names.map((n, i) => `<text x="${x}" y="${y + 21 + i * 14}">${esc(n)}</text>`).join('')}</g>`
  : '';

const SCALE = 1.25;
// min-width: never below one pixel per unit, so the 11-unit labels stay 11px; the panel scrolls instead.
export const svg = (w, h, body) => `<svg width="${w * SCALE}" height="${h * SCALE}" style="min-width:${w}px" viewBox="0 0 ${w} ${h}" aria-hidden="true">${body}</svg>`;
