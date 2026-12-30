// Canvas side of the plate: paper and lettering once, then one cached sprite per plant and growth stage,
// recomposited only in the tiles that changed. Both jobs are time-boxed, so a frame never runs long:
// a jump across the whole history fills in over several frames.
// Contents: the pen (waver, paint); createPlate (sprite cache, dirty tiles); paper, ground, lettering, key.
import { INK, PAPER, authorMark, bloom, captions, eraAt, hash, layout, leaf, plural, rng, shape, stageAt, truncationNote } from './garden.js';

const TILE = 96;
const SPRITE_BUDGET_PX = 120e6;
const REGROW_MS = 2.5;
const REPAINT_MS = 2.5;
const SCRIPT = '"Pinyon Script", cursive';
const FELL = '"IM Fell English", Georgia, serif';

export async function loadFonts() {
  const wait = new Promise(done => setTimeout(done, 3000));
  await Promise.race([wait, Promise.all([`40px ${SCRIPT}`, `italic 20px ${FELL}`, `20px ${FELL}`].map(f => document.fonts.load(f)))]);
}

// ---- the pen ------------------------------------------------------------------------------------

// Smooth 1-D value noise in [-1, 1]; the tremor is read along the length of each stroke.
const NOISE = Array.from({ length: 256 }, ((r) => () => r(-1, 1))(rng('tremor')));
function noise(t) {
  const i = Math.floor(t), f = t - i;
  const a = NOISE[i & 255], b = NOISE[(i + 1) & 255];
  return a + (b - a) * f * f * (3 - 2 * f);
}

// Resample a polyline and push it along its normal by smooth noise of its arc length.
function waver(p, amp, wavelength, offset) {
  const out = [p[0], p[1]];
  let run = 0;
  for (let i = 2; i < p.length; i += 2) {
    const x0 = p[i - 2], y0 = p[i - 1], dx = p[i] - x0, dy = p[i + 1] - y0;
    const len = Math.hypot(dx, dy);
    if (!len) continue;
    const steps = Math.min(200, Math.ceil(len / (wavelength / 3)));
    for (let k = 1; k <= steps; k++) {
      const t = k / steps;
      const push = noise(offset + (run + len * t) / wavelength) * amp;
      out.push(x0 + dx * t - (dy / len) * push, y0 + dy * t + (dx / len) * push);
    }
    run += len;
  }
  return out;
}

function trace(ctx, p) {
  ctx.beginPath();
  ctx.moveTo(p[0], p[1]);
  for (let i = 2; i < p.length; i += 2) ctx.lineTo(p[i], p[i + 1]);
}

// Strokes waver; fills are laid as three faint, differing washes that pool at the edge.
export function paint(ctx, ops) {
  ctx.lineCap = ctx.lineJoin = 'round';
  for (const op of ops) {
    const p = op.p;
    const seed = Math.abs(p[0] * 7.3 + p[1] * 3.1 + p.length);
    if (op.w) {
      trace(ctx, waver(p, Math.min(0.7, 0.25 + op.w * 0.3), 14, seed));
      ctx.lineWidth = op.w;
      ctx.strokeStyle = op.c;
      ctx.stroke();
      continue;
    }
    ctx.fillStyle = op.c;
    const small = p.length < 12 || typeof op.c !== 'string';
    for (let layer = 0; layer < (small ? 1 : 3); layer++) {
      trace(ctx, small ? p : waver(p, 0.6 + layer * 0.7, 9 + layer * 4, seed + layer * 31));
      ctx.globalAlpha = small ? 1 : 0.56;
      ctx.fill();
    }
    if (!small) {
      ctx.globalAlpha = 0.22;
      ctx.lineWidth = 1.6;
      ctx.strokeStyle = op.c;
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }
}

// ---- plants -------------------------------------------------------------------------------------

export function createPlate(host, model, cssWidth) {
  const form = cssWidth < 700 ? 'tall' : 'wide';
  const layouts = model.eras.map((_, era) => layout(model, form, era));
  const dpr = window.devicePixelRatio || 1;
  const k = (cssWidth * dpr) / layouts[0].w;
  const blank = () => Object.assign(document.createElement('canvas'),
    { width: Math.round(layouts[0].w * k), height: Math.round(layouts[0].h * k) });
  const [back, front] = ['paper', 'plants'].map(name => {
    const c = blank();
    c.className = name;
    c.setAttribute('aria-hidden', 'true');
    host.append(c);
    return c;
  });
  // one printed sheet per planting, lettered now so that turning to it later is a single copy
  const printed = [];
  const sheets = layouts.map(L => {
    const c = blank();
    printed.push(drawPaper(c.getContext('2d'), model, L, k));
    return c;
  });
  const paper = back.getContext('2d');
  const ctx = front.getContext('2d');

  const shown = new Array(model.plants.length).fill(null); // {key, sprite}
  const cache = new Map();
  let cachedPx = 0;
  let commit = 0;
  let queue = [];
  const cols = Math.ceil(front.width / TILE), lines = Math.ceil(front.height / TILE);
  const onTile = Array.from({ length: cols * lines }, () => new Set()); // plant ids whose sprite touches it
  const dirty = new Set(); // tiles waiting to be repainted, oldest first
  let L, order, rank;

  function turnTo(era) {
    L = layouts[era];
    order = model.plants.map(p => p.id).filter(id => L.slots[id])
      .sort((a, b) => L.slots[a].z - L.slots[b].z || L.slots[a].y - L.slots[b].y || a - b);
    rank = [];
    order.forEach((id, i) => (rank[id] = i));
    shown.fill(null);
    for (const tile of onTile) tile.clear();
    dirty.clear();
    paper.drawImage(sheets[era], 0, 0);
    ctx.clearRect(0, 0, front.width, front.height);
  }
  turnTo(0);

  function tiles(sprite, visit) {
    const x1 = Math.min(cols - 1, Math.floor((sprite.x + sprite.canvas.width - 1) / TILE));
    const y1 = Math.min(lines - 1, Math.floor((sprite.y + sprite.canvas.height - 1) / TILE));
    for (let y = Math.max(0, Math.floor(sprite.y / TILE)); y <= y1; y++) {
      for (let x = Math.max(0, Math.floor(sprite.x / TILE)); x <= x1; x++) visit(y * cols + x);
    }
  }

  function spriteFor(plant, stage) {
    const id = `${L.era}|${plant.id}|${stage.key}`;
    let sprite = cache.get(id);
    if (sprite) {
      cache.delete(id); // re-insert: Map order is the eviction order
      cache.set(id, sprite);
      return sprite;
    }
    const slot = L.slots[plant.id];
    const { ops, box } = shape(plant, stage, slot);
    const x = Math.floor((slot.x + box[0]) * k), y = Math.floor((slot.y + box[1]) * k);
    const canvas = document.createElement('canvas');
    canvas.width = Math.ceil((slot.x + box[2]) * k) - x;
    canvas.height = Math.ceil((slot.y + box[3]) * k) - y;
    const c = canvas.getContext('2d');
    c.setTransform(k, 0, 0, k, slot.x * k - x, slot.y * k - y);
    paint(c, ops);
    sprite = { canvas, x, y };
    cache.set(id, sprite);
    cachedPx += canvas.width * canvas.height;
    for (const [old, s] of cache) {
      if (cachedPx <= SPRITE_BUDGET_PX || old === id) break;
      cachedPx -= s.canvas.width * s.canvas.height;
      cache.delete(old);
      // free the bitmap now rather than at the next garbage collection, unless it is still on screen
      if (shown[Number(old.split('|')[1])]?.sprite !== s) s.canvas.width = 0;
    }
    return sprite;
  }

  // Whole-pixel copies of just the part of each sprite inside the tile, so no clip is needed.
  function repaint(tile) {
    const tx = (tile % cols) * TILE, ty = Math.floor(tile / cols) * TILE;
    ctx.clearRect(tx, ty, TILE, TILE);
    for (const id of [...onTile[tile]].sort((a, b) => rank[a] - rank[b])) {
      const { canvas, x, y } = shown[id].sprite;
      const x0 = Math.max(x, tx), y0 = Math.max(y, ty);
      const w = Math.min(x + canvas.width, tx + TILE) - x0, h = Math.min(y + canvas.height, ty + TILE) - y0;
      if (w > 0 && h > 0) ctx.drawImage(canvas, x0 - x, y0 - y, w, h, x0, y0, w, h);
    }
  }

  const keyAt = id => stageAt(model, model.plants[id], commit)?.key ?? null;

  function regrow(id) {
    const plant = model.plants[id];
    const stage = stageAt(model, plant, commit);
    const was = shown[id];
    if ((stage?.key ?? null) === (was?.key ?? null)) return;
    if (was) tiles(was.sprite, t => { onTile[t].delete(id); dirty.add(t); });
    shown[id] = stage ? { key: stage.key, sprite: spriteFor(plant, stage) } : null;
    if (stage) tiles(shown[id].sprite, t => { onTile[t].add(id); dirty.add(t); });
  }

  // Returns how much work still waits; step(Infinity) finishes it all.
  function step(limit) {
    let stop = performance.now() + (limit ?? REGROW_MS);
    while (queue.length) {
      regrow(queue.pop());
      if (performance.now() > stop) break;
    }
    stop = performance.now() + (limit ?? REPAINT_MS);
    for (const tile of dirty) {
      repaint(tile);
      dirty.delete(tile);
      if (performance.now() > stop) break;
    }
    return queue.length + dirty.size;
  }

  return {
    get layout() { return L; },
    canvases: [back, front],
    // per plate, for the checks
    captions: printed.map(p => p.captions),
    furniture: printed.map(p => p.furniture),
    notes: printed.map(p => p.note),
    setCommit(n) {
      commit = n;
      const era = eraAt(model, n);
      if (era !== L.era) turnTo(era);
      queue = order.filter(id => keyAt(id) !== (shown[id]?.key ?? null)).reverse();
    },
    step,
    // Sprite box of a plant in plate units, or null while it is not in the ground.
    box(id) {
      const s = shown[id]?.sprite;
      return s ? [s.x / k, s.y / k, s.canvas.width / k, s.canvas.height / k] : null;
    },
    destroy() {
      back.remove();
      front.remove();
      cache.clear();
    },
  };
}

// ---- paper, ground and lettering ----------------------------------------------------------------

function text(ctx, value, x, y, size, { align = 'center', face = FELL, italic = face === FELL, max, min = 12 } = {}) {
  const font = px => `${italic ? 'italic ' : ''}${px}px ${face}`;
  ctx.font = font(size);
  let shown = value;
  if (max) {
    const wide = ctx.measureText(shown).width;
    if (wide > max) ctx.font = font(Math.max(min, Math.floor((size * max) / wide)));
    while (shown.length > 2 && ctx.measureText(shown).width > max) shown = `${shown.replace(/…$/, '').slice(0, -1)}…`;
  }
  ctx.fillStyle = INK;
  ctx.textAlign = align;
  ctx.fillText(shown, x, y);
  const m = ctx.measureText(shown);
  return [x - m.actualBoundingBoxLeft, y - m.actualBoundingBoxAscent, x + m.actualBoundingBoxRight, y + m.actualBoundingBoxDescent];
}

const ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII'];
const day = s => new Date(s * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

function sheet(ctx, w, h) {
  ctx.fillStyle = PAPER;
  ctx.fillRect(0, 0, w, h);
  const r = rng('paper');
  const tile = document.createElement('canvas');
  tile.width = tile.height = 256;
  const t = tile.getContext('2d');
  const grain = t.createImageData(256, 256);
  for (let i = 0; i < grain.data.length; i += 4) {
    const v = r();
    grain.data.set([120, 90, 50, v < 0.5 ? 0 : (v - 0.5) * 44], i);
  }
  t.putImageData(grain, 0, 0);
  ctx.fillStyle = ctx.createPattern(tile, 'repeat');
  ctx.fillRect(0, 0, w, h);
  for (let i = 0; i < 1400; i++) { // fibres
    const x = r(0, w), y = r(0, h), a = r(0, 6.3), len = r(3, 11);
    ctx.strokeStyle = i % 4 ? 'rgba(135,106,62,.16)' : 'rgba(255,250,232,.5)';
    ctx.lineWidth = r(0.4, 1);
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.quadraticCurveTo(x + Math.cos(a) * len, y + Math.sin(a) * len * 0.4, x + Math.cos(a + 0.7) * len, y + Math.sin(a + 0.7) * len);
    ctx.stroke();
  }
  for (let i = 0; i < 26; i++) { // foxing, mostly near the edges
    const x = i % 3 ? r(0, w) : (i % 2 ? r(0, 90) : w - r(0, 90)), y = r(0, h), rad = r(2, i < 4 ? 40 : 9);
    const spot = ctx.createRadialGradient(x, y, 0, x, y, rad);
    spot.addColorStop(0, 'rgba(150,96,40,.13)');
    spot.addColorStop(1, 'rgba(150,96,40,0)');
    ctx.fillStyle = spot;
    ctx.fillRect(x - rad, y - rad, rad * 2, rad * 2);
  }
  const age = ctx.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.35, w / 2, h / 2, Math.hypot(w, h) * 0.56);
  age.addColorStop(0, 'rgba(120,84,36,0)');
  age.addColorStop(1, 'rgba(120,84,36,.2)');
  ctx.fillStyle = age;
  ctx.fillRect(0, 0, w, h);
}

function rule(ctx, x, y, w, h, width) {
  ctx.strokeStyle = INK;
  ctx.lineWidth = width;
  trace(ctx, waver([x, y, x + w, y, x + w, y + h, x, y + h, x, y], 0.6, 40, y + w));
  ctx.stroke();
}

function ground(ctx, seg) {
  const r = rng(`ground|${seg.name}|${seg.row}`);
  const x0 = seg.x0 - 6, x1 = seg.x1 + 6, y = seg.y;
  const top = [];
  const n = Math.max(2, Math.round((x1 - x0) / 14));
  for (let i = 0; i <= n; i++) top.push(x0 + ((x1 - x0) * i) / n, y + (i % n ? r(-2, 2) : 3));
  const wash = ctx.createLinearGradient(0, y, 0, y + 15);
  wash.addColorStop(0, 'rgba(146,104,54,.34)');
  wash.addColorStop(1, 'rgba(146,104,54,0)');
  paint(ctx, [{ p: [...top, x1 - 8, y + 15, x0 + 8, y + 15], c: wash }, { p: top, c: 'rgba(46,35,24,.85)', w: 1.1 }]);
  const soil = [];
  for (let x = x0 + 4; x < x1 - 4; x += r(3, 8)) {
    const d = r(3, 10), len = r(2, 6);
    soil.push({ p: [x, y + d, x - len * 0.7, y + d + len * 0.5], w: 0.6, c: 'rgba(46,35,24,.55)' });
    if (r() < 0.1) soil.push({ p: [x, y - 1, x + r(-3, 3), y - r(4, 9)], w: 0.8, c: 'rgba(92,104,48,.9)' });
  }
  paint(ctx, soil);
}

function drawPaper(ctx, model, L, k) {
  ctx.setTransform(k, 0, 0, k, 0, 0);
  const { w, h } = L;
  const wide = L.shape === 'wide';
  sheet(ctx, w, h);
  rule(ctx, 22, 22, w - 44, h - 44, 2.2);
  rule(ctx, 30, 30, w - 60, h - 60, 0.8);
  const number = text(ctx, `Pl. ${ROMAN[L.era]}.`, w - 52, 62, 24, { align: 'right' });

  for (const seg of L.segments) {
    ground(ctx, seg);
    if (seg.plot) feltPlot(ctx, seg);
  }
  if (!model.plants.length) text(ctx, 'Nothing has been planted yet.', w / 2, h * 0.4, 30);

  // centred caption and imprint at the foot
  const note = truncationNote(model.truncated);
  const count = model.commits.length;
  const people = model.authors.length === 1 ? 'one gardener' : `${model.authors.length} gardeners`;
  // the narrow plate is shown at under half size, so its small lettering is set larger
  const type = wide ? { sub: 21, date: 19, imprint: 15, lead: [34, 61] } : { sub: 26, date: 24, imprint: 20, lead: [38, 70] };
  const cy = (wide ? h - 128 : h - 519) - (note ? 6 : 0);
  const room = wide ? 490 : w - 110;
  const title = [text(ctx, `Hortus ${model.repo}`, w / 2, cy, 58, { face: SCRIPT, max: room, min: 30 }),
    text(ctx, `A history in ${plural(count, 'commit')}, tended by ${people}`, w / 2, cy + type.lead[0], type.sub, { max: room })];
  const foot = [];
  if (count) {
    const [first, latest] = model.span;
    title.push(text(ctx, `${day(first)} to ${day(latest)}`, w / 2, cy + type.lead[1], type.date, { max: room }));
    foot.push(text(ctx, `Drawn from the log at ${model.commits[count - 1].sha.slice(0, 7)} by git garden.`, w / 2, h - (wide ? 36 : 40), type.imprint));
  }
  if (note) foot.push(text(ctx, note, w / 2, h - (wide ? 52 : 64), type.imprint, { max: room }));
  const union = boxes => [Math.min(...boxes.map(b => b[0])), Math.min(...boxes.map(b => b[1])),
    Math.max(...boxes.map(b => b[2])), Math.max(...boxes.map(b => b[3]))];
  const keyBox = wide ? [1064, h - 178, 486, 134] : [62, h - 298, w - 124, 212];
  const sign = wide ? [62, h - 150, 440] : [62, h - 408, w - 124];
  // everything else printed, which the captions must go round
  const furniture = [number, union(title), ...(foot.length ? [union(foot)] : []),
    [keyBox[0], keyBox[1] - (wide ? 18 : 26), keyBox[0] + keyBox[2], keyBox[1] + keyBox[3]],
    [sign[0], sign[1] - (wide ? 20 : 24), sign[0] + sign[2], sign[1] + (wide ? 62 : 84)]];
  const measure = (value, px) => {
    ctx.font = `italic ${px}px ${FELL}`;
    return ctx.measureText(value).width;
  };
  const placed = captions(L, measure, furniture);
  for (const { lines, box } of placed) {
    let y = box[1];
    for (const [value, px] of lines) {
      text(ctx, value, (box[0] + box[2]) / 2, y + px * 0.85, px);
      y += px;
    }
  }
  drawGardeners(ctx, model, sign, wide);
  drawKey(ctx, model, keyBox, wide);
  return { captions: placed, furniture, note };
}

// A cleared bed: stippled bare ground, a few stumps and what fell from them.
function feltPlot(ctx, seg) {
  const r = rng(`plot|${seg.name}`);
  const width = seg.x1 - seg.x0;
  for (let i = 0; i < width * 0.9; i++) { // stipple, thickest at the ground line
    ctx.fillStyle = `rgba(92,66,38,${r(0.25, 0.6)})`;
    ctx.beginPath();
    ctx.arc(r(seg.x0, seg.x1), seg.y - 34 * r() ** 2.2, r(0.5, 1.2), 0, 7);
    ctx.fill();
  }
  const fallen = [];
  const browns = ['rgba(168,112,44,.75)', 'rgba(132,86,40,.7)', 'rgba(184,140,60,.7)', 'rgba(122,116,52,.6)'];
  for (let i = 0; i < Math.min(34, width / 6); i++) {
    leaf(fallen, r(seg.x0 + 4, seg.x1 - 4), seg.y - r(-2, 14), r(-0.5, 0.5) + (r() < 0.5 ? 0 : Math.PI), r(8, 13), r(2.2, 3.4), browns[i % 4]);
  }
  paint(ctx, fallen);
  const stumps = Math.max(1, Math.min(5, Math.round(width / 70), seg.plot.count));
  for (let i = 0; i < stumps; i++) {
    ctx.save();
    ctx.translate(seg.x0 + (width * (i + 0.5)) / stumps + r(-10, 10), seg.y - r(0, 10));
    paint(ctx, shape({ seed: `${seg.name}|${i}` }, { stump: true }, { h: 110, stump: r(0.75, 1.25) }).ops);
    ctx.restore();
  }
}

// Bottom left, where the artist signs a plate: who tended it, each with their blossom or berry.
function drawGardeners(ctx, model, [x, y, w], wide) {
  const [head, name, lead, pitch, others] = wide ? [19, 18, 28, 27, 16] : [26, 24, 34, 34, 22];
  const tally = model.authors.map(() => 0);
  for (const c of model.commits) tally[c.author]++;
  const top = tally.map((n, i) => [n, i]).sort((a, b) => b[0] - a[0]);
  if (!top.length) return;
  text(ctx, 'Gardeners', x, y, head, { align: 'left' });
  const shown = top.slice(0, 6);
  const column = w / Math.ceil(shown.length / 2);
  shown.forEach(([count, i], row) => {
    const col = Math.floor(row / 2), cx = x + col * column + 8, cy = y + lead + (row % 2) * pitch;
    const ops = [];
    bloom(ops, cx, cy - 5 - (authorMark(i).berry ? 4 : 0), 6, i, hash(model.authors[i]) % 6);
    paint(ctx, ops);
    text(ctx, `${model.authors[i]}, ${count.toLocaleString('en-GB')}`, cx + 18, cy, name, { align: 'left', max: column - 36 });
  });
  if (top.length > shown.length) text(ctx, `and ${plural(top.length - shown.length, 'other')}`, x + (wide ? 110 : 150), y, others, { align: 'left' });
}

function specimen(ctx, species, x, y, { depth = 2, fixes = 0, wilts = 0, stump = false, marks = [] } = {}) {
  const plant = { seed: `key|${species}`, species, fixShas: Array.from({ length: fixes }, (_, i) => `k${i}`) };
  const stage = { size: 1, depth, fixes, wilts, age: 1, marks, stump };
  ctx.save();
  ctx.translate(x, y);
  // moss and succulents grow low, so they are drawn from a taller slot to be seen at this size
  paint(ctx, shape(plant, stage, { h: stump ? 58 : { moss: 62, succulent: 42 }[species] ?? 30, maxW: 40 }).ops);
  ctx.restore();
}

export const KEY = [
  ['broadleaf', 'Python'], ['willow', 'JS, TS'], ['conifer', 'other code'], ['fern', 'docs'], ['grass', 'young docs'],
  ['herb', 'styles'], ['succulent', 'config'], ['moss', 'small config'], ['hedge', 'tests'], ['shrub', 'the rest'],
  ['stump', 'deleted'], ['cut', 'a fix'], ['wilt', 'a revert'],
];
export const KEY_NOTE = 'within one kind, taller: more lines (log scale)';

// Bottom right: the printed key.
function drawKey(ctx, model, [x, y, w, h], wide) {
  const [cols, head, label, note, first, pitch, drop] = wide ? [7, 18, 16, 15, 40, (h - 30) / 2, 17] : [5, 24, 23, 20, 40, 58, 23];
  rule(ctx, x, y, w, h, 0.8);
  text(ctx, 'Key', x + w / 2, y - 5, head);
  KEY.forEach(([kind, name], i) => {
    const cw = (w - 10) / cols;
    const cx = x + 5 + (i % cols) * cw + cw / 2, cy = y + first + Math.floor(i / cols) * pitch;
    if (kind === 'stump') specimen(ctx, 'shrub', cx, cy, { stump: true });
    else if (kind === 'cut') specimen(ctx, 'shrub', cx, cy, { fixes: 3, depth: 0 });
    else if (kind === 'wilt') specimen(ctx, 'hedge', cx, cy, { wilts: 2, depth: 0 });
    else specimen(ctx, kind, cx, cy, { marks: kind === 'herb' ? [0, 0, 0] : [] });
    text(ctx, name, cx, cy + drop, label, { max: cw - 4 });
  });
  text(ctx, KEY_NOTE, x + w - 6, y + h - 8, note, { align: 'right', max: w - 12 });
}
