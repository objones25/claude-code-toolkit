// Contents: minimap(); step text and screen-reader summary; createPlayer (markup, tween, render, playback, keys).
// Scrubbable player: panels, caption, mini-map and source for one recorded trace.
import { replayer, findSwap, token } from './trace.js';
import { analyze, renderPanel, currentId, watchedIds, highlight, text, esc, layoutGraph, DRAWN_MAX } from './views/index.js';

const STEPS_PER_SECOND = 5;
const COLUMNS_MAX = 480;
const WRITES = new Set(['set', 'delete', 'call', 'watch']);

/** The whole run as a strip: short ticks for reads, tall for writes, a rule for notes. */
export function minimap(steps) {
  const columns = Math.min(COLUMNS_MAX, Math.max(1, steps.length));
  const marks = { read: new Set(), write: new Set(), note: new Set() };
  steps.forEach((s, i) => {
    const kind = s.op === 'get' ? 'read' : s.op === 'note' ? 'note' : WRITES.has(s.op) ? 'write' : null;
    if (kind) marks[kind].add(Math.floor((i * columns) / steps.length));
  });
  const path = (set, y, h) => [...set].map((x) => `M${x} ${y}h.82v${h}h-.82z`).join('');
  return `<svg class="minimap" viewBox="0 0 ${columns} 24" preserveAspectRatio="none" aria-hidden="true">`
    + `<path class="map-read" d="${path(marks.read, 14, 8)}"/><path class="map-write" d="${path(marks.write, 5, 17)}"/>`
    + `<path class="map-note" d="${[...marks.note].map((x) => `M${x} 0h${Math.max(0.6, columns / 300)}v24h-${Math.max(0.6, columns / 300)}z`).join('')}"/></svg>`;
}

function describe(step, state) {
  if (!step) return 'Start';
  const show = (v) => (v === null ? '∅' : v === undefined ? 'undefined' : text(state, v));
  const isSet = state.nodes.get(step.id)?.type === 'set';
  const base = step.path?.replace(/\{\}$/, '');
  switch (step.op) {
    case 'get': return isSet ? `check ${base} for ${show(step.key)}` : `read ${step.path} → ${show(step.after)}`;
    case 'set': return isSet ? `add ${show(step.key)} to ${base}` : `write ${step.path}: ${show(step.before)} → ${show(step.after)}`;
    case 'delete': return isSet ? `remove ${show(step.key)} from ${base}` : `delete ${step.path}`;
    case 'call': return `${step.path}.${step.method}(${step.method === 'push' ? step.changes.map((c) => show(c[2])).join(', ') : ''})`;
    case 'watch': return `new ${step.name}`;
    case 'mark': return step.value === undefined ? `drop pointer ${step.name}` : `pointer ${step.name} = ${show(step.value)}`;
    default: return '';
  }
}

/** Offers the earlier arrays of a re-watched name; returns the one chosen, or the latest. */
function chooseCall(select, panel, state) {
  const ids = watchedIds(panel, state);
  select.hidden = ids.length < 2;
  if (select.options.length !== ids.length + 1) {
    const chosen = select.value;
    select.innerHTML = `<option value="">latest of ${ids.length}</option>${ids.map((_, i) => `<option value="${i}">call ${i + 1}</option>`).join('')}`;
    select.value = Number(chosen) < ids.length ? chosen : '';
  }
  return select.value === '' ? currentId(panel, state) : ids[Number(select.value)];
}

/** Where the named pointers stand, in words. */
function pointerText(state, meta, drawn) {
  const out = [];
  for (const [name, { value, target }] of state.marks) {
    if (value === null) out.push(`${name} on nothing`);
    else if (Array.isArray(value)) out.push(`${name} at row ${value[0]}, column ${value[1]}`);
    else if (typeof value === 'object') out.push(`${name} on ${text(state, value)}`);
    else if (typeof value === 'number' && (!drawn || (target ?? drawn.indexId) === drawn.id)) out.push(`${name} at ${value}`);
  }
  return out.length ? `. Pointers: ${out.join(', ')}` : '';
}

function summary(panel, state, meta, id) {
  if (panel.kind === 'graph') {
    const { pos, edges } = layoutGraph(state, meta.graph);
    const label = (id) => text(state, { $ref: id });
    return `${panel.name}: nodes ${[...pos.keys()].map(label).join(', ')}; links ${edges.map((e) => `${label(e.from)} ${e.key} ${label(e.to)}`).join(', ') || 'none'}${pointerText(state, meta)}`;
  }
  const node = state.nodes.get(id);
  if (!node) return `${panel.name}: not yet created`;
  const keyed = node.type === 'object' || node.type === 'map';
  const items = node.type === 'array' ? node.items.slice(0, DRAWN_MAX).map((v) => text(state, v))
    : [...node.items.values()].slice(0, DRAWN_MAX).map(([k, v]) => (keyed ? `${text(state, k)}: ${text(state, v)}` : text(state, v)));
  const indexId = meta.indexPanel && (meta.indexPanel === panel ? id : currentId(meta.indexPanel, state));
  return `${panel.name}: ${items.join(', ') || 'empty'}${pointerText(state, meta, { id, indexId })}`;
}

/** data is what trace() returns, or the same {initial, steps, source} sent back by a worker. */
export function createPlayer(element, data, { views, start = 0, label = 'Trace player' } = {}) {
  const { initial, steps } = data;
  const meta = analyze(data, views);
  const at = replayer(initial, steps);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let position = 0, timer = null, speed = 1;

  element.classList.add('theater');
  element.innerHTML = `
    <div class="theater-body" tabindex="0" role="group" aria-label="${esc(label)}. Arrow keys step, space plays.">
      <div class="stage">
        ${meta.panels.map((p) => `<div class="panel panel-${p.kind}"><div class="panel-name">${esc(p.name)} <select class="calls" aria-label="Which ${esc(p.name)} to show" hidden></select></div><div class="panel-scroll" tabindex="0" role="group" aria-label="${esc(p.name)}"><div class="panel-body"></div></div></div>`).join('')}
        <ul class="legend"></ul>
      </div>
      <p class="note"></p>
      <p class="announce sr-only" aria-live="polite"></p>
      <div class="controls">
        <button type="button" data-act="back" aria-label="Step back">‹</button>
        <button type="button" data-act="play">Play</button>
        <button type="button" data-act="forward" aria-label="Step forward">›</button>
        <label class="speed">Speed <select><option value="0.5">0.5×</option><option value="1" selected>1×</option><option value="2">2×</option><option value="4">4×</option></select></label>
        <output class="counter" aria-live="off"></output>
        <span class="now"></span>
      </div>
      <div class="track">${minimap(steps)}<input type="range" min="0" max="${steps.length}" value="0" aria-label="Timeline"></div>
      ${data.source ? `<pre class="source" tabindex="0" role="region" aria-label="Source">${data.source.split('\n').map((l) => `<span class="line">${esc(l) || ' '}</span>`).join('')}</pre>` : ''}
    </div>`;

  const $ = (q) => element.querySelector(q);
  const bodies = element.querySelectorAll('.panel-body');
  const scrollers = element.querySelectorAll('.panel-scroll');
  const lines = element.querySelectorAll('.source .line');
  const range = $('input');
  const calls = element.querySelectorAll('.calls');
  const playButton = $('[data-act=play]');
  const interval = () => 1000 / (STEPS_PER_SECOND * speed);
  const boxes = () => new Map([...element.querySelectorAll('[data-key]')].map((n) => [n.dataset.key, [Number(n.dataset.x), Number(n.dataset.y ?? 0)]]));

  function move(key, dx, dy, lift) {
    element.querySelector(`[data-key="${CSS.escape(key)}"] > .move`)?.animate(
      [{ transform: `translate(${dx}px, ${dy}px)` }, { transform: `translate(${dx / 2}px, ${dy / 2 + lift}px)` }, { transform: 'translate(0, 0)' }],
      { duration: Math.min(420, interval() * 0.9), easing: 'ease-in-out' },
    );
  }

  // Only single steps tween; a scrub jumps.
  function tween(before, from, to) {
    if (reduced.matches || Math.abs(to - from) !== 1) return;
    const k = Math.max(from, to), step = steps[k - 1], after = boxes();
    for (const [key, [x, y]] of after) {
      const old = before.get(key);
      if (old && key.startsWith('node') && (old[0] !== x || old[1] !== y)) move(key, old[0] - x, old[1] - y, 0);
    }
    for (const panel of meta.panels) {
      if (panel.kind === 'graph' || currentId(panel, at(position)) !== step.id) continue;
      const slot = (i) => `${panel.name}:${i}`;
      const shift = (i, j, lift) => after.has(slot(i)) && before.has(slot(j)) && move(slot(i), before.get(slot(j))[0] - after.get(slot(i))[0], 0, lift);
      const swap = findSwap(steps, k);
      if (swap) { shift(swap[0], swap[1], -26); shift(swap[1], swap[0], 26); }
      else if (step.method === 'sort' || step.method === 'reverse') {
        const [was, is] = to > from ? [1, 2] : [2, 1];
        const free = step.changes.slice();
        for (const change of step.changes) {
          const n = free.findIndex((c) => c && token(c[was]) === token(change[is]));
          if (n >= 0) { shift(change[0], free[n][0], 0); free[n] = null; }
        }
      } else if (/shift/.test(step.method ?? '')) {
        const by = (step.method === 'shift') === to > from ? 48 : -48;
        for (const key of after.keys()) if (key.startsWith(`${panel.name}:`)) move(key, by, 0, 0);
      }
    }
    if (to > from && step.op === 'set') {
      element.querySelector('.edge.is-write')?.animate([{ strokeDasharray: '1 1', strokeDashoffset: 1 }, { strokeDasharray: '1 1', strokeDashoffset: 0 }], { duration: Math.min(420, interval() * 0.9) });
    }
  }

  function render() {
    const state = at(position);
    const step = steps[position - 1];
    const hi = highlight(step);
    meta.panels.forEach((panel, i) => {
      const id = panel.kind === 'graph' ? panel.id : chooseCall(calls[i], panel, state);
      bodies[i].innerHTML = renderPanel(panel, state, meta, hi, id);
      scrollers[i].setAttribute('aria-label', summary(panel, state, meta, id));
    });
    const loose = [...state.marks].filter(([, m]) => m.value === null || (typeof m.value !== 'object' && !(typeof m.value === 'number' && meta.indexPanel)));
    $('.legend').innerHTML = [...meta.scalars.map((s) => [s.name, s.value]), ...loose.map(([name, m]) => [name, m.value])]
      .map(([name, v]) => `<li>${esc(name)} = <b>${esc(v === null ? '∅' : text(state, v))}</b></li>`).join('');
    $('.note').textContent = state.note ?? '';
    $('.counter').textContent = `${position} / ${steps.length}`;
    const what = describe(step, state);
    $('.now').textContent = what;
    $('.now').dataset.kind = hi?.kind ?? step?.op ?? '';
    scrollers.forEach(keepTouchedInView);
    range.value = position;
    range.setAttribute('aria-valuetext', `Step ${position} of ${steps.length}: ${what}`);
    let line;
    for (let i = position - 1; i >= 0 && !line && i > position - 40; i--) line = steps[i].line;
    lines.forEach((l, i) => l.classList.toggle('is-current', i + 1 === line));
    if (lines[line - 1]) keepInView(lines[line - 1]);
  }

  // A drawing wider than its box follows the step, so playback on a phone stays visible.
  function keepTouchedInView(box) {
    const hit = box.querySelector('.is-write, .is-read');
    if (!hit) return;
    const a = hit.getBoundingClientRect(), b = box.getBoundingClientRect();
    if (a.left < b.left || a.right > b.right) box.scrollLeft += a.left - b.left - (b.width - a.width) / 2;
  }

  // Scrolls the source box only, never the page.
  function keepInView(current) {
    const box = current.parentElement, a = current.getBoundingClientRect(), b = box.getBoundingClientRect();
    if (a.top < b.top || a.bottom > b.bottom) box.scrollTop += a.top - b.top - b.height / 2;
  }

  function seek(k) {
    const from = position;
    position = Math.max(0, Math.min(steps.length, Math.trunc(Number(k)) || 0));
    const before = boxes();
    render();
    tween(before, from, position);
  }

  // Said once per manual step and on pause; playback itself stays quiet.
  function announce() {
    const what = describe(steps[position - 1], at(position));
    $('.announce').textContent = [$('.note').textContent, what, `Step ${position} of ${steps.length}`].filter(Boolean).join('. ');
  }

  function pause() {
    const was = timer;
    clearTimeout(timer);
    timer = null;
    playButton.textContent = 'Play';
    if (was !== null) announce();
  }

  function tick() {
    if (!element.isConnected || position >= steps.length) return pause();
    seek(position + 1);
    timer = setTimeout(tick, interval());
  }

  function play() {
    if (position >= steps.length) seek(0);
    playButton.textContent = 'Pause';
    timer = setTimeout(tick, 0);
  }

  const toggle = () => (timer ? pause() : play());
  const go = (k) => { pause(); seek(k); announce(); };
  const stepBy = (n) => go(position + n);

  const actions = { back: () => stepBy(-1), forward: () => stepBy(1), play: toggle };
  element.querySelectorAll('button').forEach((b) => b.addEventListener('click', actions[b.dataset.act]));
  $('.speed select').addEventListener('change', (e) => { speed = Number(e.target.value); });
  calls.forEach((select) => select.addEventListener('change', render));
  range.addEventListener('input', () => go(range.value));
  // One listener per player; onkeydown so a second createPlayer on the same element replaces it.
  element.onkeydown = (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.target.matches('select')) return;
    const jump = { ArrowLeft: position - 1, ArrowRight: position + 1, Home: 0, End: steps.length }[e.key];
    // A panel or source wider than the page keeps the arrow keys for scrolling.
    const scrolls = e.target.matches('.panel-scroll, .source') && e.target.scrollWidth > e.target.clientWidth;
    if (jump !== undefined && !scrolls) go(jump);
    else if (e.key === ' ' && !e.target.matches('button')) toggle();
    else return;
    e.preventDefault();
  };

  seek(start);
  return { seek, play, pause, element, meta, length: steps.length, get position() { return position; }, get playing() { return timer !== null; } };
}
