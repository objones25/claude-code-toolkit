// The page. Contents: drawing loop; plant buttons; pointing, pinning and announcing; determination label;
// text twin table; loading and dropped files.
import { SPECIES, buildModel, facts, plural, shape, stageAt, truncationNote } from './garden.js';
import { createPlate, loadFonts, paint } from './plate.js';

const MAX_FILE_BYTES = 40e6;
const PLAY_MS = 16_000;
const $ = id => document.getElementById(id);
const host = $('plate'), overlay = $('beds'), card = $('card'), slider = $('commit'), play = $('play');
const still = matchMedia('(prefers-reduced-motion: reduce)');
const day = s => new Date(s * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};

const breakable = path => path.split(/(?<=\/)/).flatMap(part => [part, el('wbr')]);

let model = null, plate = null, n = 0;
let buttons = [], beds = [], bedFor = [], arranged = -1;
let plots = new Map(); // bed name -> the felled plot drawn for it on this plate
let playing = false, playFrom = 0, frame = 0, twinTimer = 0;
let pinned = null, pointed = null;
let drawnWidth = 0;
let opened = false; // a file of the reader's own is on the plate

// ---- drawing loop -------------------------------------------------------------------------------

function tick(now) {
  frame = 0;
  if (playing) {
    const total = model.commits.length;
    const next = Math.min(total, Math.max(1, Math.round(((now - playFrom) / PLAY_MS) * total)));
    if (next !== n) show(next);
    if (next >= total) setPlaying(false);
  }
  if (plate.step() || playing) request();
}
const request = () => { frame ||= requestAnimationFrame(tick); };

function show(next) {
  n = Math.max(0, Math.min(model.commits.length, Math.round(next) || 0));
  plate.setCommit(n);
  slider.value = n;
  const at = model.commits[n - 1];
  const month = at ? new Date(at.date * 1000).getUTCMonth() : 2;
  const season = ['winter', 'spring', 'summer', 'autumn'][Math.floor(((month + 1) % 12) / 3)];
  host.dataset.season = season;
  host.style.setProperty('--sun', `${15 + month * 6}%`);
  const when = at ? `${day(at.date)}, ${season}` : 'Before the first commit';
  $('when').textContent = when;
  $('count').textContent = `commit ${n} of ${model.commits.length}`;
  $('subject').textContent = at ? at.subject : '';
  slider.setAttribute('aria-valuetext', `${when}, commit ${n} of ${model.commits.length}`);
  arrange();
  plantButtons();
  if (pinned !== null || pointed !== null) label();
  clearTimeout(twinTimer);
  twinTimer = setTimeout(twin, 150);
  request();
}

function setPlaying(on) {
  playing = on && model.commits.length > 0;
  if (playing) {
    if (n >= model.commits.length) show(0);
    playFrom = performance.now() - (n / model.commits.length) * PLAY_MS;
    request();
  }
  play.textContent = playing ? 'Pause' : 'Play';
}

// ---- one focusable button per plant, one tab stop per bed ---------------------------------------

function build() {
  overlay.replaceChildren();
  buttons = [];
  bedFor = [];
  arranged = -1;
  const names = [...new Set([...model.plants].sort((a, b) => a.created - b.created || (a.bed < b.bed ? -1 : 1)).map(p => p.bed))];
  beds = names.map(name => {
    const ids = model.plants.filter(p => p.bed === name).map(p => p.id);
    const bed = { name, ids, current: null };
    const group = el('div', { role: 'group' });
    group.setAttribute('aria-label', `${name === '.' ? 'root' : name} bed. Arrow keys move between plants.`);
    for (const id of ids) {
      const b = el('button', { type: 'button', className: 'plant', tabIndex: -1, hidden: true });
      b.dataset.id = id;
      b.setAttribute('aria-label', model.plants[id].path);
      b.setAttribute('aria-describedby', 'card');
      buttons[id] = b;
      bedFor[id] = bed;
      group.append(b);
    }
    // stands in for the plants of a felled plot
    bed.summary = el('button', { type: 'button', className: 'plant', hidden: true });
    bed.summary.dataset.bed = name;
    bed.summary.setAttribute('aria-describedby', 'card');
    group.append(bed.summary);
    overlay.append(group);
    return bed;
  });
}

// Each planting has its own places: put the buttons on them and walk each bed back row first, left to right.
function arrange() {
  const { era, slots, w, h } = plate.layout;
  if (era === arranged) return;
  arranged = era;
  plots = new Map(plate.layout.segments.filter(s => s.plot).map(s => [s.name, s]));
  const at = id => slots[id] ?? { x: 0, y: 0, z: Infinity };
  const row = id => Math.floor(at(id).z / 10);
  for (const bed of beds) {
    const plot = plots.get(bed.name);
    if (plot) {
      const what = `${bed.name === '.' ? 'root' : bed.name} bed, felled ${day(plot.plot.date)}, ${plural(plot.plot.count, 'plant')}`;
      bed.summary.setAttribute('aria-label', what);
      Object.assign(bed.summary.style, {
        left: `${(plot.x0 / w) * 100}%`, top: `${((plot.y - 56) / h) * 100}%`,
        width: `${((plot.x1 - plot.x0) / w) * 100}%`, height: `${(64 / h) * 100}%`,
      });
    }
    bed.ids.sort((a, b) => row(a) - row(b) || at(a).x - at(b).x || a - b);
    for (const id of bed.ids) {
      const slot = slots[id];
      if (!slot) continue;
      const bw = Math.min(slot.maxW, 56), bh = slot.h * 0.7;
      Object.assign(buttons[id].style, {
        left: `${((slot.x - bw / 2) / w) * 100}%`, top: `${((slot.y - bh) / h) * 100}%`,
        width: `${(bw / w) * 100}%`, height: `${((bh + 6) / h) * 100}%`,
      });
    }
  }
}

function plantButtons() {
  for (const bed of beds) {
    bed.summary.hidden = !plots.has(bed.name);
    let first = null;
    for (const id of bed.ids) {
      const planted = Boolean(plate.layout.slots[id]) && model.plants[id].at[0] < n;
      if (buttons[id].hidden === planted) buttons[id].hidden = !planted;
      if (planted) first ??= id;
    }
    const keep = bed.current !== null && !buttons[bed.current].hidden ? bed.current : first;
    for (const id of bed.ids) buttons[id].tabIndex = id === keep ? 0 : -1;
  }
}

// shrink the focus oval to what is actually drawn
function fit(id) {
  const box = plate.box(id);
  if (!box) return;
  const { w, h } = plate.layout;
  Object.assign(buttons[id].style, {
    left: `${(box[0] / w) * 100}%`, top: `${(box[1] / h) * 100}%`, width: `${(box[2] / w) * 100}%`, height: `${(box[3] / h) * 100}%`,
  });
}

const target = node => (node.dataset.bed !== undefined ? `bed:${node.dataset.bed}` : Number(node.dataset.id));
overlay.addEventListener('focusin', e => {
  if (e.target.dataset.bed !== undefined) {
    pointed = target(e.target);
    label();
    return;
  }
  const id = Number(e.target.dataset.id);
  const bed = bedFor[id];
  if (bed.current !== null) buttons[bed.current].tabIndex = -1;
  bed.current = id;
  e.target.tabIndex = 0;
  pointed = id;
  fit(id);
  label();
});
overlay.addEventListener('focusout', () => { pointed = null; label(); });
overlay.addEventListener('click', e => pin(target(e.target)));
overlay.addEventListener('keydown', e => {
  const move = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1, Home: -Infinity, End: Infinity }[e.key];
  if (!move) return;
  e.preventDefault();
  if (e.target.dataset.bed !== undefined) return; // a felled plot is a single item
  const id = Number(e.target.dataset.id);
  const live = bedFor[id].ids.filter(i => !buttons[i].hidden);
  buttons[live[Math.max(0, Math.min(live.length - 1, live.indexOf(id) + move))]].focus();
});
addEventListener('keydown', e => { if (e.key === 'Escape') { pinned = pointed = null; label(); } });

function pin(id) {
  pinned = pinned === id ? null : id;
  label();
  // said only for a deliberate choice: hover and playback redraw the card silently
  $('announce').textContent = pinned === null ? '' : [...card.querySelectorAll('p, dt, dd')].map(x => x.textContent).join(', ');
}

function under(event) {
  const rect = host.getBoundingClientRect();
  const x = ((event.clientX - rect.left) / rect.width) * plate.layout.w;
  const y = ((event.clientY - rect.top) / rect.height) * plate.layout.h;
  for (const [name, s] of plots) if (x >= s.x0 && x <= s.x1 && y >= s.y - 56 && y <= s.y + 6) return `bed:${name}`;
  let best = null, score = Infinity;
  for (const p of model.plants) {
    const box = plate.box(p.id);
    if (!box || x < box[0] || x > box[0] + box[2] || y < box[1] || y > box[1] + box[3]) continue;
    const slot = plate.layout.slots[p.id];
    const d = Math.abs(x - slot.x) + Math.abs(y - (box[1] + box[3] / 2)) * 0.25;
    if (d < score) { score = d; best = p.id; }
  }
  return best;
}
host.addEventListener('pointermove', e => {
  const id = under(e);
  host.classList.toggle('over', id !== null);
  if (id !== pointed) { pointed = id; label(); }
});
host.addEventListener('pointerleave', () => { pointed = null; label(); });
host.addEventListener('click', e => {
  if (e.target.closest('button')) return; // keyboard clicks arrive through the overlay
  const id = under(e);
  if (id === null) { pinned = null; label(); } else pin(id);
});

// ---- the determination label ---------------------------------------------------------------------

// The label for a felled plot names what stood there.
function plotLabel(key) {
  const name = key.slice(4), seg = plots.get(name);
  card.hidden = !seg;
  if (!seg) return;
  const all = seg.plot.ids.map(id => facts(model, model.plants[id], n)).filter(Boolean)
    .sort((a, b) => b.added - a.added || (a.path < b.path ? -1 : 1));
  const list = el('dl');
  const rows = [['Felled', day(seg.plot.date), 'felled'], ['Plants', String(seg.plot.count), 'count'],
    ['Largest', all.slice(0, 3).map(f => f.path).join(', '), 'largest']];
  for (const [term, value, field] of rows) {
    const dd = el('dd', {}, ...breakable(value));
    dd.dataset.field = field;
    list.append(el('dt', { textContent: term }), dd);
  }
  card.replaceChildren(el('p', { className: 'latin', textContent: 'Area succisa' }),
    el('p', { className: 'plain', textContent: `the ${name === '.' ? 'root' : name} bed, cleared` }), list);
  card.classList.toggle('left', (seg.x0 + seg.x1) / 2 > plate.layout.w / 2);
  card.classList.toggle('pinned', pinned === key);
}

function label() {
  const id = pointed ?? pinned;
  if (typeof id === 'string') return plotLabel(id);
  const info = id === null || !model ? null : facts(model, model.plants[id], n);
  card.hidden = !info;
  if (!info) return;
  const plant = model.plants[id];
  const stage = stageAt(model, plant, n);
  const { ops, box } = shape(plant, stage, { h: stage.stump ? 190 : 128 / (0.25 + 0.75 * stage.size), maxW: 200 });
  const zoom = stage.stump ? 5 : 2;
  const sketch = el('canvas', { width: 440, height: Math.ceil((box[3] - box[1]) * zoom) + 16 });
  sketch.setAttribute('aria-hidden', 'true');
  const ctx = sketch.getContext('2d');
  ctx.setTransform(zoom, 0, 0, zoom, 220, 8 - box[1] * zoom);
  paint(ctx, ops);
  const kind = SPECIES[info.species];
  const rows = [
    ['Locality', info.path, 'path'],
    ['Planted', day(info.created), 'created'],
    ['Gatherings', plural(info.commits, 'commit'), 'commits'],
    ['Pruned', `${plural(info.fixes, 'fix', 'fixes')}, ${plural(info.reverts, 'revert')}`, 'fixes'],
    ['Growth', `${plural(info.added, 'line')} added`, 'added'],
    ['Last change', `${day(info.lastDate)}: ${info.lastSubject}`, 'last'],
    ['Chief gardener', info.topAuthor, 'author'],
  ];
  const list = el('dl');
  for (const [term, value, field] of rows) {
    const dd = el('dd', {}, ...(field === 'path' ? breakable(value) : [value]));
    dd.dataset.field = field;
    list.append(el('dt', { textContent: term }), dd);
  }
  card.replaceChildren(
    sketch,
    el('p', { className: 'latin', textContent: kind.latin }),
    el('p', { className: 'plain', textContent: info.removed ? `${kind.plain}, since felled` : kind.plain }),
    list,
  );
  card.classList.toggle('left', plate.layout.slots[id].x > plate.layout.w / 2);
  card.classList.toggle('pinned', pinned === id);
}

// ---- the text twin ------------------------------------------------------------------------------

function twin() {
  const rows = beds.map(bed => {
    const all = bed.ids.map(id => facts(model, model.plants[id], n)).filter(Boolean);
    const living = all.filter(f => !f.removed).sort((a, b) => b.added - a.added || (a.path < b.path ? -1 : 1));
    const largest = el('ul');
    for (const f of living.slice(0, 3)) {
      largest.append(el('li', {}, el('span', {}, ...breakable(f.path.slice(0, -3))), el('span', { className: 'end', textContent: `${f.path.slice(-3)},` }), ` ${plural(f.added, 'line')}, ${plural(f.commits, 'commit')}`));
    }
    return el('tr', {},
      el('th', { scope: 'row', textContent: bed.name === '.' ? 'root' : `${bed.name}/` }),
      el('td', { textContent: living.length }),
      el('td', { textContent: all.length - living.length }),
      el('td', {}, living.length ? largest : 'nothing standing'));
  });
  $('twin').replaceChildren(...rows);
}

// ---- loading -------------------------------------------------------------------------------------

function fail(message) {
  $('problem').textContent = message;
  $('problem').hidden = !message;
}

function mount(at) {
  plate?.destroy();
  drawnWidth = Math.round(host.clientWidth);
  plate = createPlate(host, model, drawnWidth);
  host.style.aspectRatio = `${plate.layout.w} / ${plate.layout.h}`;
  build();
  show(at);
  plate.step(Infinity);
}

function grow(data) {
  const next = buildModel(data); // throws before anything on screen is touched
  if (model) setPlaying(false);
  model = next;
  pinned = pointed = null;
  card.hidden = true;
  $('announce').textContent = '';
  fail('');
  slider.max = model.commits.length;
  document.title = `${model.repo}, a git garden`;
  host.setAttribute('aria-label', `Botanical plate of ${model.repo}: ${plural(model.plants.length, 'file')} drawn as plants in ${plural(new Set(model.plants.map(p => p.bed)).size, 'bed')}. ${truncationNote(model.truncated)} The table below lists them.`);
  const asked = new URLSearchParams(location.search).get('n');
  const animate = !still.matches && asked === null;
  host.style.aspectRatio = '';
  mount(animate ? 0 : asked === null ? model.commits.length : Number(asked));
  play.hidden = still.matches;
  setPlaying(animate);
}

async function open(file) {
  try {
    if (file.size > MAX_FILE_BYTES) throw new Error(`It is over ${MAX_FILE_BYTES / 1e6} MB.`);
    grow(JSON.parse(await file.text()));
    opened = true;
  } catch (err) {
    fail(`Could not plant ${file.name}. ${err.message}`);
  }
}

slider.addEventListener('input', () => { setPlaying(false); show(Number(slider.value)); });
play.addEventListener('click', () => setPlaying(!playing));
still.addEventListener('change', () => { play.hidden = still.matches; if (still.matches && model) setPlaying(false); });
$('file').addEventListener('change', e => e.target.files[0] && open(e.target.files[0]));
addEventListener('dragover', e => e.preventDefault());
addEventListener('drop', e => {
  e.preventDefault();
  if (e.dataTransfer.files[0]) open(e.dataTransfer.files[0]);
});
let resizing = 0;
addEventListener('resize', () => {
  clearTimeout(resizing);
  resizing = setTimeout(() => {
    if (model && Math.abs(host.clientWidth - drawnWidth) > 2) mount(n);
  }, 200);
});

async function start() {
  await loadFonts();
  const src = new URL(new URLSearchParams(location.search).get('src') ?? 'data/garden.json', location.href);
  try {
    if (src.origin !== location.origin) throw new Error('only files served beside this page can be loaded');
    const reply = await fetch(src, { signal: AbortSignal.timeout(15_000) });
    if (!reply.ok) throw new Error(`the server answered ${reply.status}`);
    const data = await reply.json();
    if (!opened) grow(data);
  } catch (err) {
    if (!opened) fail(`Could not load ${src.pathname}: ${err.message}. Drop a garden.json onto this page instead.`);
  }
}

// for the checks in test/browser.mjs
window.garden = {
  ready: start(),
  get model() { return model; },
  get plate() { return plate; },
  show: next => { setPlaying(false); show(next); },
};
