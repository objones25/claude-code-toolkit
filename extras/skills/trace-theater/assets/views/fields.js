// Sets as chips, unlinked objects and Maps as boxes of fields.
import { esc, text, flash, undrawn, DRAWN_MAX } from './common.js';

export function chips(state, panel, meta, hi) {
  const items = [...(state.nodes.get(panel.id)?.items.values() ?? [])];
  const list = items.slice(0, DRAWN_MAX).map(([v]) => `<li class="chip item${flash(hi, panel.id, v)}" data-value="${esc(text(state, v))}">${esc(text(state, v))}</li>`).join('');
  return `<ul class="chips">${list || '<li class="empty">empty</li>'}</ul>${undrawn(items.length)}`;
}

export function boxes(state, panel, meta, hi) {
  const items = [...(state.nodes.get(panel.id)?.items.values() ?? [])];
  const rows = items.slice(0, DRAWN_MAX).map(([k, v]) => `<div class="field item${flash(hi, panel.id, k)}" data-value="${esc(text(state, v))}"><dt>${esc(text(state, k))}</dt><dd>${esc(text(state, v))}</dd></div>`).join('');
  return `<dl class="box">${rows || '<div class="empty">empty</div>'}</dl>${undrawn(items.length)}`;
}
