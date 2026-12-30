// The mapping: history -> plant state -> layout -> ink geometry. Pure: no DOM, no canvas, no Math.random.
// Geometry is a list of ops, {p: [x0, y0, x1, y1, ...], c: colour, w: stroke width}; without w the path is filled.
// Contents: pigments and species; model (buildModel, erasOf, stageAt); layout; captions; ink (pen helpers,
// one drawing per species, shape, fit); facts for the label and table.

export const INK = '#2e2318';
export const PAPER = '#efe4c8';
const CUT_WOOD = '#ead3a0';
const CUT_RING = '#9c3d22';
const WILT = 'rgba(150,104,42,.78)';

// Herbarium pigments, ordered so neighbours differ in hue and value. Greens are left to the leaves.
const PIGMENTS = ['#c03a22', '#2c4a9e', '#dd9a12', '#762d72', '#d8688c', '#147a86', '#262038', '#9c5418'];
export const authorMark = i => ({ color: PIGMENTS[i % PIGMENTS.length], berry: (i + Math.floor(i / PIGMENTS.length)) % 2 === 1 });

export const SPECIES = {
  broadleaf: { latin: 'Arbor serpentina', plain: 'Python tree' },
  willow: { latin: 'Salix scriptorum', plain: 'JavaScript / TypeScript tree' },
  conifer: { latin: 'Pinus machinalis', plain: 'other code, a conifer' },
  fern: { latin: 'Filix documentorum', plain: 'docs, a fern' },
  grass: { latin: 'Gramen notarum', plain: 'docs, a grass' },
  herb: { latin: 'Flos ornatus', plain: 'styles, a flowering herb' },
  succulent: { latin: 'Sedum configuratum', plain: 'config, a succulent' },
  moss: { latin: 'Muscus optionum', plain: 'config, a moss' },
  hedge: { latin: 'Buxus probationis', plain: 'tests, a clipped hedge' },
  shrub: { latin: 'Frutex varius', plain: 'anything else, a shrub' },
};

const EXT = {
  broadleaf: 'py pyi ipynb',
  willow: 'js mjs cjs jsx ts tsx',
  conifer: 'go rs java kt c h cc cpp hpp rb php swift scala sh bash zsh lua sql zig',
  fern: 'md mdx txt rst adoc',
  herb: 'css scss sass less',
  succulent: 'json toml yml yaml ini cfg',
};
const BY_EXT = new Map(Object.entries(EXT).flatMap(([s, list]) => list.split(' ').map(e => [e, s])));

// A test folder, or a file named as a test; "latest.py" and "contest/" are neither.
const TEST_PATH = /(^|\/)(tests?|__tests__)\/|(^|\/)(test_[^/]*|tests?)\.[^/.]+$|(_test|\.test|\.spec)\.[^/.]+$/i;

export function familyOf(path) {
  if (TEST_PATH.test(path)) return 'hedge';
  const name = path.slice(path.lastIndexOf('/') + 1);
  const dot = name.lastIndexOf('.');
  return (dot > 0 && BY_EXT.get(name.slice(dot + 1).toLowerCase())) || 'shrub';
}

export const bedOf = path => (path.includes('/') ? path.slice(0, path.indexOf('/')) : '.');

export function hash(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  return h >>> 0;
}

export function rng(seed) {
  let a = hash(seed);
  return (lo = 0, hi = 1) => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return lo + (((t ^ (t >>> 14)) >>> 0) / 4294967296) * (hi - lo);
  };
}

// ---- model -------------------------------------------------------------------------------------

export const plural = (n, one, many = `${one}s`) => `${n.toLocaleString('en-GB')} ${n === 1 ? one : many}`;

// Commit dates need not rise along the log: clocks differ and history gets rebased.
export const dateSpan = commits => commits.reduce(([lo, hi], c) => [Math.min(lo, c.date), Math.max(hi, c.date)], [Infinity, -Infinity]);

export function truncationNote(truncated) {
  const parts = [];
  if (truncated?.commits) parts.push('older commits are left out');
  const files = Number(truncated?.files) || 0;
  if (files > 0) parts.push(`${plural(files, 'less-changed file')} ${files === 1 ? 'is' : 'are'} left out`);
  return parts.length ? `Cut short: ${parts.join('; ')}.` : '';
}

const LIMITS = { commits: 100_000, files: 20_000, changes: 1_000_000 };

function need(ok, what) {
  if (!ok) throw new Error(`Not a garden.json file: ${what}`);
}

// The file can be dropped in by anyone, so its shape and bounds are checked before it is used.
export function buildModel(data) {
  need(data && data.version === 1, 'version 1 expected');
  const { commits, files, authors } = data;
  need(Array.isArray(commits) && commits.length <= LIMITS.commits, 'commits');
  need(Array.isArray(files) && files.length <= LIMITS.files, 'files');
  need(Array.isArray(authors) && authors.every(a => typeof a === 'string'), 'authors');
  for (const c of commits) {
    need(c && typeof c.sha === 'string' && Number.isFinite(c.date) && Math.abs(c.date) < 1e11
      && typeof c.subject === 'string' && c.author >= 0 && c.author < authors.length, 'a commit');
  }
  let total = 0;
  let maxAdded = 1;
  const plants = files.map((f, id) => {
    need(f && typeof f.path === 'string' && Array.isArray(f.changes) && f.changes.length > 0, 'a file');
    total += f.changes.length;
    need(total <= LIMITS.changes, 'too many changes');
    const at = [], added = [], fixes = [], wilts = [], dead = [], fixShas = [];
    let lines = 0, fixed = 0, reverted = 0, last = -1;
    for (const [i, plus, minus, gone] of f.changes) {
      need(Number.isInteger(i) && i >= last && i < commits.length && plus >= 0 && minus >= 0, 'a change');
      last = i;
      const c = commits[i];
      lines += plus;
      if (c.kind === 'fix') { fixed++; fixShas.push(c.sha); }
      if (c.kind === 'revert') reverted++;
      at.push(i); added.push(lines); fixes.push(fixed); wilts.push(reverted); dead.push(Boolean(gone));
    }
    maxAdded = Math.max(maxAdded, lines);
    return {
      id, path: f.path, born: String(f.born ?? f.path), created: at[0], at, added, fixes, wilts, dead, fixShas,
      species: familyOf(f.path), bed: bedOf(f.path), seed: `${f.born ?? f.path}@${commits[at[0]].sha}`,
    };
  });
  return { repo: String(data.repo ?? 'repository'), commits, authors, plants, maxAdded, truncated: data.truncated, span: dateSpan(commits),
    eras: erasOf(plants, commits.length) };
}

const MAX_ERAS = 8;

// A commit that fells most of what is standing ends one planting and begins another: [start, end) commit ranges.
function erasOf(plants, count) {
  const born = new Array(count).fill(0), felled = new Array(count).fill(0);
  for (const p of plants) {
    let up = false;
    p.at.forEach((i, k) => {
      if (p.dead[k] && up) felled[i]++;
      if (!p.dead[k] && !up) born[i]++;
      up = !p.dead[k];
    });
  }
  const breaks = [];
  let standing = 0;
  for (let i = 0; i < count; i++) {
    if (felled[i] >= 20 && felled[i] > standing / 2) breaks.push(i);
    standing += born[i] - felled[i];
  }
  const cuts = breaks.sort((a, b) => felled[b] - felled[a]).slice(0, MAX_ERAS - 1).sort((a, b) => a - b);
  return [0, ...cuts].map((start, i) => [start, cuts[i] ?? count]);
}

// The planting on show once the first n commits have happened.
export const eraAt = (model, n) => Math.max(0, model.eras.findLastIndex(([start]) => start < n));

export const sizeOf = (model, lines) => Math.log1p(lines) / Math.log1p(model.maxAdded);

// Number of changes a plant has had once the first n commits have happened.
export function seen(plant, n) {
  let lo = 0, hi = plant.at.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (plant.at[mid] < n) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

// Coarse growth stage: geometry only changes when one of these steps does. null before planting.
export function stageAt(model, plant, n) {
  const count = seen(plant, n);
  if (!count) return null;
  const k = count - 1;
  if (plant.dead[k]) return { key: 'stump', stump: true, size: 0, depth: 0, fixes: 0, wilts: 0, age: 0, marks: [] };
  const { commits } = model;
  const [first, latest] = model.span;
  const span = latest - first || 1;
  const age = Math.min(3, Math.max(0, Math.floor((4 * (commits[n - 1].date - commits[plant.created].date)) / span)));
  const size = Math.round(12 * sizeOf(model, plant.added[k])) / 12;
  const depth = Math.min(4, Math.floor(Math.log2(count)));
  const fixes = Math.min(5, plant.fixes[k]);
  const wilts = Math.min(2, plant.wilts[k]);
  const marks = []; // one blossom per recent commit, so busy files flower more
  for (let i = Math.max(0, count - [1, 2, 4, 7, 10][depth]); i < count; i++) marks.push(commits[plant.at[i]].author);
  return { key: `${size}.${depth}.${fixes}.${wilts}.${age}.${marks.join(',')}`, size, depth, fixes, wilts, age, marks };
}

// ---- layout ------------------------------------------------------------------------------------

export const PLATES = { wide: { w: 1600, h: 1120 }, tall: { w: 820, h: 1520 } };

// Positions are fixed for the length of a planting, from everything it will hold, so nothing moves while scrubbing.
export function layout(model, shape = 'wide', era = model.eras.length - 1) {
  const { w, h } = PLATES[shape];
  const left = 70, right = w - 70, top = 80, bottom = h - (shape === 'wide' ? 222 : 610);
  const end = model.eras[era][1];
  const beds = new Map();
  for (const p of model.plants) {
    const count = seen(p, end);
    if (!count) continue;
    if (!beds.has(p.bed)) beds.set(p.bed, { name: p.bed, born: p.created, living: [], gone: [] });
    const bed = beds.get(p.bed);
    bed.born = Math.min(bed.born, p.created);
    (p.dead[count - 1] ? bed.gone : bed.living).push(p);
  }
  const order = [...beds.values()].sort((a, b) => a.born - b.born || (a.name < b.name ? -1 : 1));
  const sizeAtEnd = p => sizeOf(model, p.added[seen(p, end) - 1]);
  const weight = p => 0.55 + sizeAtEnd(p);
  const start = model.eras[era][0];
  const floor = Math.max(2.6, order.reduce((s, b) => s + b.living.reduce((t, p) => t + weight(p), 0), 0) * 0.02);
  for (const bed of order) {
    bed.living.sort((a, b) => (a.path < b.path ? -1 : 1));
    bed.gone.sort((a, b) => (a.path < b.path ? -1 : 1));
    // A bed cleared before this plate opens is drawn as one felled plot, not a stump for every file.
    bed.plot = !bed.living.length && bed.gone.every(p => seen(p, start + 1) === seen(p, end) && p.dead[seen(p, end) - 1]);
    if (bed.plot) {
      bed.w = Math.max(floor, 3 + 1.5 * Math.log10(bed.gone.length + 1));
      bed.items = [{ plant: null, w: bed.w }];
      continue;
    }
    // The few biggest files of a bed stand as specimens: in front, with more room.
    const bySize = [...bed.living].sort((a, b) => sizeAtEnd(a) - sizeAtEnd(b) || (a.path < b.path ? -1 : 1));
    const specimens = Math.max(1, Math.round(bySize.length * 0.06));
    const big = new Set(bySize.slice(-specimens));
    bed.items = bed.living.map(p => ({ plant: p, big: big.has(p), w: weight(p) + (big.has(p) ? 1.3 : 0) }));
    const own = bed.items.reduce((s, i) => s + i.w, 0);
    // wide enough for its own caption, however small the bed is beside its neighbours
    const want = Math.max(own, bed.gone.length * 0.03, floor);
    if (!bed.items.length) bed.items = Array.from({ length: Math.ceil(want) }, () => ({ plant: null, w: want / Math.ceil(want) }));
    else for (const item of bed.items) item.w *= want / own;
    bed.w = want;
  }
  const gap = 0.9;
  const total = order.reduce((s, b) => s + b.w + gap, 0);
  // Choose how many strips of ground, and how many ranks deep to plant each, for the largest legible plants.
  const depthOf = (r, d) => ((bottom - top) / r - 36) / (1 + 0.3 * (d - 1));
  let rows = 1, ranks = 1, best = 0;
  for (let r = 1; r <= 9; r++) {
    for (let d = 1; d <= 4; d++) {
      const pitch = ((right - left) * r * 0.93) / (total || 1);
      const score = Math.min(depthOf(r, d) * 0.55, pitch * d * 1.25);
      if (score > best + 0.5) { best = score; rows = r; ranks = d; }
    }
  }
  const rowH = (bottom - top) / rows;
  const tallest = Math.min(230, depthOf(rows, ranks));
  const cap = total / rows;
  const lines = [[]];
  let used = 0;
  for (const bed of order) {
    let i = 0;
    while (i < bed.items.length) {
      const last = lines.length === rows;
      let room = cap - used, j = i, width = 0;
      while (j < bed.items.length && (last || width + bed.items[j].w <= room + 0.4)) width += bed.items[j++].w;
      if (j === i || (width < 2.2 && j < bed.items.length)) {
        if (used === 0) { j = i + 1; width = bed.items[i].w; } else { lines.push([]); used = 0; continue; }
      }
      lines[lines.length - 1].push({ bed, items: bed.items.slice(i, j), w: width, first: i === 0 });
      used += width + gap;
      i = j;
      if (i < bed.items.length && lines.length < rows) { lines.push([]); used = 0; }
    }
  }
  const segments = [];
  const slots = new Array(model.plants.length);
  const filled = lines.filter(l => l.length);
  const need = []; // height each strip of plants wants
  filled.forEach((line, row) => {
    const sum = line.reduce((s, seg) => s + seg.w, 0) + gap * (line.length - 1);
    const unit = Math.min((right - left) / sum, (right - left) / (cap * 0.8));
    let x = left + (right - left - sum * unit) / 2;
    need[row] = 70;
    for (const seg of line) {
      const x0 = x, width = seg.w * unit;
      const count = seg.bed.gone.length;
      segments.push({
        name: seg.bed.name, first: seg.first, felled: !seg.bed.living.length, x0, x1: x0 + width, y: 0, row,
        plot: seg.bed.plot ? { count, date: Math.max(...seg.bed.gone.map(p => model.commits[p.at[seen(p, end) - 1]].date)),
          ids: seg.bed.gone.map(p => p.id) } : null,
      });
      seg.items.forEach((item, k) => {
        const slot = item.w * unit;
        if (item.plant) {
          const back = item.big ? 0 : k % ranks; // specimens stand in front, where they are not hidden
          const p = item.plant;
          slots[p.id] = {
            x: Math.round(x + slot / 2), back, mound: back > 0, row,
            h: tallest, jitter: rng(`${p.seed}|size`)(0.98, 1.02), // too small to reorder two sizes
            maxW: Math.max(18, slot * ranks * (ranks > 2 ? 1.25 : 1.6)) * (item.big ? 1.15 : 1),
            z: row * 10 + 3 - back / 2,
          };
          const low = LOW[kindAtEnd(p, seen(p, end))] ?? 1;
          need[row] = Math.max(need[row], back * tallest * 0.25 + tallest * low * stature(sizeAtEnd(p)));
        }
        x += slot;
      });
      x = x0 + width + gap * unit;
    }
  });
  // Share the page between the strips by what each holds, so no strip floats under an empty sky.
  const CAPTION = shape === 'wide' ? 56 : 80; // narrow plates wrap captions to four lines
  const space = bottom - 24 - top - CAPTION * (filled.length - 1);
  const grow = Math.min(1.5, space / (need.reduce((a, b) => a + b, 0) || 1));
  const pad = Math.max(0, space - grow * need.reduce((a, b) => a + b, 0)) / (filled.length || 1);
  const grounds = [];
  need.reduce((y, height, row) => (grounds[row] = y + pad + height * grow) + CAPTION, top);
  for (const seg of segments) seg.y = grounds[seg.row];
  for (const slot of slots) {
    if (!slot) continue;
    slot.h *= grow;
    slot.maxW *= grow;
    slot.reach = [slot.x - 36, w - 36 - slot.x]; // no crown crosses the printed border
    slot.y = Math.round(grounds[slot.row] - slot.back * tallest * grow * 0.25 - 1);
  }
  // Felled plants share their bed's ground: a few ranks in front of the living, or, where the whole bed
  // was cleared, a felled plot receding up the page.
  for (const bed of order) {
    if (bed.plot) continue;
    const own = segments.filter(s => s.name === bed.name);
    const span = own.reduce((s, seg) => s + seg.x1 - seg.x0, 0);
    // a bed felled during this plate still needs a place for each plant while it stands
    const cleared = !bed.living.length;
    const deep = cleared ? Math.max(1, Math.min(8, Math.ceil((bed.gone.length * 17) / span))) : 3;
    const perRank = Math.ceil(bed.gone.length / deep);
    bed.gone.forEach((p, k) => {
      const rank = k % deep;
      let along = ((Math.floor(k / deep) + 0.25 + 0.5 * (rank % 2)) / perRank) * span, seg = own[0];
      for (const s of own) {
        seg = s;
        if (along <= s.x1 - s.x0) break;
        along -= s.x1 - s.x0;
      }
      const jitter = rng(p.seed);
      // crowded stumps are drawn smaller, so paper still shows between them
      const between = span / perRank, sway = Math.min(8, Math.max(2, between * 0.4));
      slots[p.id] = {
        x: Math.round(Math.min(seg.x1, seg.x0 + along) + jitter(-sway, sway)),
        y: Math.round(seg.y + (cleared ? 2 - (deep - 1 - rank) * 13 : rank * 4 - 3) + jitter(-3, 3)),
        h: Math.min(70, tallest * 0.5), maxW: 46, stump: Math.max(0.38, Math.min(1, between / 24)), z: seg.row * 10 + 4 + rank / 100,
      };
    });
  }
  return { shape, era, w, h, rows: filled.length, segments, slots };
}

const shortDay = s => new Date(s * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
const clip = (text, max) => (text.length > max ? `${text.slice(0, max - 1)}…` : text);

function wordings(seg, figure) {
  const name = seg.name === '.' ? 'the root' : `${seg.name}/`;
  const fig = `Fig. ${figure}.`;
  if (seg.plot) {
    const plants = plural(seg.plot.count, 'plant');
    const when = `felled ${shortDay(seg.plot.date)}`;
    return [[[`${fig} ${name}`, 19], [`${when}, ${plants}`, 15]], [[`${fig} ${clip(name, 14)}`, 16], [`${when}, ${plants}`, 13]],
      [[fig, 14], [clip(name, 9), 12], [when, 11], [plants, 11]], [[fig, 15], [when, 12], [plants, 12]], [[fig, 13]]];
  }
  if (!seg.first) return [[[`${name}, continued`, 20]], [[`${clip(name, 12)} cont.`, 14]], [['cont.', 13]]];
  const full = `${fig} ${name}${seg.felled ? ', felled' : ''}`;
  return [[[full, 20]], [[fig, 17], [name, 15]], [[fig, 15], [clip(name, 9), 12]], [[fig, 13]]];
}

const overlaps = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];

// Place every bed's caption under its ground so that none touches another or the printed furniture:
// try it whole, then wrapped, then abbreviated, sliding right past a neighbour; boxes are [x0, y0, x1, y1].
export function captions(plate, measure, obstacles = []) {
  // Set larger where there is room (more so on the narrow plate, shown under half size), at the plain sizes where not.
  const [scale, least] = plate.shape === 'wide' ? [1, 13] : [1.35, 18];
  const figures = new Map();
  const placed = [...obstacles];
  return [...plate.segments].sort((a, b) => a.row - b.row || a.x0 - b.x0).map(seg => {
    if (!figures.has(seg.name)) figures.set(seg.name, figures.size + 1);
    const mid = (seg.x0 + seg.x1) / 2;
    const attempt = (lines, drop) => {
      const w = Math.max(...lines.map(([t, px]) => measure(t, px))) + 2;
      const h = lines.reduce((s, [, px]) => s + px, 0) + 4;
      const y = seg.y + 13 + drop;
      let x = Math.max(36, Math.min(mid - w / 2, plate.w - 36 - w));
      for (const other of placed) if (overlaps([x, y, x + w, y + h], other)) x = other[2] + 6;
      const box = [x, y, x + w, y + h];
      const fits = Math.abs(x + w / 2 - mid) <= Math.max(36, (seg.x1 - seg.x0) / 2) && x + w <= plate.w - 34
        && !placed.some(other => overlaps(box, other));
      return fits ? { name: seg.name, lines, box } : null;
    };
    const plain = wordings(seg, figures.get(seg.name));
    const larger = plain.slice(0, -1).map(lines => lines.map(([t, px]) => [t, Math.max(least, Math.round(px * scale))]));
    const options = [...larger, ...plain];
    let found = null;
    // first only wordings that sit under their own bed, so no caption takes a neighbour's room
    const own = lines => Math.max(...lines.map(([t, px]) => measure(t, px))) <= seg.x1 - seg.x0 + 16;
    for (const lines of options.filter(own)) if ((found = attempt(lines, 0))) break;
    for (const lines of options) if (!found) found = attempt(lines, 0);
    for (let drop = 14; !found && drop <= 280; drop += 14) found = attempt(options[options.length - 1], drop);
    if (!found) throw new Error(`no room for the caption of ${seg.name}`);
    placed.push(found.box);
    return found;
  });
}

// ---- ink ---------------------------------------------------------------------------------------

const TAU = Math.PI * 2;
const UP = -Math.PI / 2;
const polar = (x, y, a, len) => [x + Math.cos(a) * len, y + Math.sin(a) * len];

// A gently bent path from (x, y) heading a; returns points and the end heading.
function arc(x, y, a, len, bend, steps = 6) {
  const p = [x, y];
  for (let i = 0; i < steps; i++) {
    a += bend / steps;
    [x, y] = polar(x, y, a, len / steps);
    p.push(x, y);
  }
  return { p, x, y, a };
}

const stroke = (ops, p, w, c = INK) => ops.push({ p, w, c });
const fill = (ops, p, c) => ops.push({ p, c });

function ring(x, y, rx, ry, n = 12, turn = 0) {
  const p = [];
  const cos = Math.cos(turn), sin = Math.sin(turn);
  for (let i = 0; i <= n; i++) {
    const u = Math.cos((i / n) * TAU) * rx, v = Math.sin((i / n) * TAU) * ry;
    p.push(x + u * cos - v * sin, y + u * sin + v * cos);
  }
  return p;
}

// Tapered woody limb along a path: wash, two ink edges, hatching on the shaded side.
function limb(ops, path, w0, w1, color, r) {
  const n = path.length / 2, a = [], b = [];
  for (let i = 0; i < n; i++) {
    const j = Math.min(n - 2, i);
    const dx = path[2 * j + 2] - path[2 * j], dy = path[2 * j + 3] - path[2 * j + 1];
    const d = Math.hypot(dx, dy) || 1;
    const half = (w0 + (w1 - w0) * (i / (n - 1))) / 2;
    a.push(path[2 * i] - (dy / d) * half, path[2 * i + 1] + (dx / d) * half);
    b.push(path[2 * i] + (dy / d) * half, path[2 * i + 1] - (dx / d) * half);
  }
  const back = [];
  for (let i = n - 1; i >= 0; i--) back.push(b[2 * i], b[2 * i + 1]);
  fill(ops, a.concat(back), color);
  const pen = Math.min(0.75, 0.3 + w0 * 0.07);
  stroke(ops, a, pen);
  stroke(ops, b, pen);
  if (w0 > 3.5) {
    for (let i = 0; i < n - 1; i++) {
      for (let k = 0; k < 2; k++) {
        const t = (k + r()) / 2;
        const x = a[2 * i] + (a[2 * i + 2] - a[2 * i]) * t, y = a[2 * i + 1] + (a[2 * i + 3] - a[2 * i + 1]) * t;
        const u = r(0.25, 0.55);
        stroke(ops, [x, y, x + (b[2 * i] - a[2 * i]) * u, y + (b[2 * i + 1] - a[2 * i + 1]) * u + r(0.3, 1.4)], 0.45);
      }
    }
  }
}

export function leaf(ops, x, y, a, len, wid, color, rib = true) {
  const side = [], other = [];
  for (let i = 0; i <= 6; i++) {
    const t = i / 6, bulge = Math.sin(Math.PI * t ** 0.85) * wid;
    const [cx, cy] = polar(x, y, a, len * t);
    side.push(...polar(cx, cy, a + Math.PI / 2, bulge));
    other.unshift(...polar(cx, cy, a - Math.PI / 2, bulge));
  }
  const outline = side.concat(other);
  fill(ops, outline, color);
  // second coat on the half turned away from the light, which comes from the upper left
  fill(ops, (Math.cos(a + Math.PI / 2) + Math.sin(a + Math.PI / 2) > 0 ? side : other).concat(polar(x, y, a, len * 0.55)), color);
  stroke(ops, outline, 0.6);
  if (rib && len > 6) stroke(ops, [x, y, ...polar(x, y, a, len * 0.82)], 0.4);
}

// Blossom or berry in its author's pigment; the two shapes differ so colour is not the only cue.
export function bloom(ops, x, y, size, author, turn = 0) {
  const { color, berry } = authorMark(author);
  if (berry) {
    for (const [dx, dy] of [[0, 0], [1.25, 0.55], [0.25, 1.4]]) {
      const bx = x + dx * size, by = y + dy * size;
      fill(ops, ring(bx, by, size * 0.78, size * 0.78, 10), color);
      stroke(ops, ring(bx, by, size * 0.78, size * 0.78, 10), 0.6);
      fill(ops, ring(bx - size * 0.24, by - size * 0.26, size * 0.18, size * 0.18, 6), PAPER);
    }
    return;
  }
  for (let i = 0; i < 5; i++) {
    const a = turn + (i / 5) * TAU;
    const [px, py] = polar(x, y, a, size * 0.95);
    fill(ops, ring(px, py, size * 0.95, size * 0.66, 10, a), color);
    stroke(ops, ring(px, py, size * 0.95, size * 0.66, 10, a), 0.55);
  }
  fill(ops, ring(x, y, size * 0.45, size * 0.45, 8), '#f4dc8a');
  stroke(ops, ring(x, y, size * 0.45, size * 0.45, 8), 0.5);
}

// Pruning cut: a short stub with a pale, ringed face.
function cut(ops, x, y, a, len, width, bark, r) {
  const stub = arc(x, y, a, len, r(-0.3, 0.3), 2);
  limb(ops, stub.p, width * 1.15, width, bark, r);
  const face = ring(stub.x, stub.y, Math.max(3, width * 0.8), Math.max(1.8, width * 0.45), 12, stub.a + Math.PI / 2);
  fill(ops, face, CUT_WOOD);
  stroke(ops, face, 1.3, CUT_RING);
  stroke(ops, ring(stub.x, stub.y, 1.6, 0.9, 8, stub.a + Math.PI / 2), 0.6, CUT_RING);
}

// A reverted change: a limp sprig hanging with browned leaves.
function wilt(ops, x, y, dir, len, r) {
  const sprig = arc(x, y, UP + dir * 0.9, len, dir * 2.6, 8);
  stroke(ops, sprig.p, 1.1);
  for (let i = 3; i <= 8; i += 1) {
    leaf(ops, sprig.p[2 * i], sprig.p[2 * i + 1], Math.PI / 2 + r(-0.45, 0.45), len * r(0.2, 0.3), len * 0.055, WILT, false);
  }
}

const GREENS = {
  broadleaf: ['rgba(103,122,52,.55)', 'rgba(128,134,56,.55)', 'rgba(82,108,62,.55)'],
  willow: ['rgba(134,140,62,.55)', 'rgba(110,132,74,.55)', 'rgba(150,142,66,.55)'],
  conifer: ['rgba(62,100,82,.55)', 'rgba(74,110,88,.55)', 'rgba(56,90,70,.55)'],
  fern: ['rgba(96,128,56,.55)', 'rgba(120,138,60,.55)', 'rgba(78,116,66,.55)'],
  grass: ['rgba(150,140,70,.6)', 'rgba(128,132,66,.6)', 'rgba(162,134,72,.6)'],
  herb: ['rgba(112,136,78,.55)', 'rgba(126,148,100,.55)', 'rgba(100,126,66,.55)'],
  succulent: ['rgba(112,148,128,.6)', 'rgba(138,154,112,.6)', 'rgba(126,136,140,.6)'],
  moss: ['rgba(122,136,50,.6)', 'rgba(104,120,48,.6)', 'rgba(140,142,56,.6)'],
  hedge: ['rgba(72,104,58,.6)', 'rgba(88,112,52,.6)', 'rgba(66,96,68,.6)'],
  shrub: ['rgba(116,124,60,.55)', 'rgba(132,118,58,.55)', 'rgba(94,116,70,.55)'],
};
const barkOf = age => ['rgba(160,122,72,.62)', 'rgba(136,100,60,.7)', 'rgba(108,78,50,.78)', 'rgba(82,60,42,.86)'][age];

// Every species draws at a nominal height of about 100; shape() scales it into its slot.
// Each limb, blade or frond takes its own random stream, so growth adds to a plant without reshuffling it.
const DRAW = {
  broadleaf: (ops, c) => tree(ops, c, { leafLen: 11, leafWid: 4.3, leaves: 7, spread: 0.62, hang: 0 }),
  willow(ops, c) {
    const { r, green, bark, s, stem } = c;
    const q = r('trunk');
    const trunk = arc(0, 0, UP + q(-0.12, 0.12), 34, q(-0.3, 0.3), 6);
    limb(ops, trunk.p, stem * 2, stem * 1.2, bark, q);
    const boughs = 4 + s.depth;
    const ends = [];
    for (let i = 0; i < boughs; i++) {
      const p = r(`b${i}`);
      const t = i / (boughs - 1) - 0.5; // fanned from left to right
      const from = 4 + (i % 3);
      const x = trunk.p[2 * from], y = trunk.p[2 * from + 1];
      if (c.pruned.has(i)) { cut(ops, x, y, UP + t * 2, 14, stem * 0.55, bark, p); continue; }
      const bough = arc(x, y, UP + t * 1.9 + p(-0.15, 0.15), p(30, 46) * (1 - Math.abs(t) * 0.25), t * 1.3, 6);
      limb(ops, bough.p, stem * 0.9, 0.7, bark, p);
      for (let k = 2; k <= 6; k++) { // the crown's own leaves, so no bough shows as a bare hoop
        leaf(ops, bough.p[2 * k], bough.p[2 * k + 1], Math.PI / 2 + (k % 2 ? 0.8 : -0.8) + p(-0.3, 0.3), p(9, 13), 2.4, green[(i + k) % 3], false);
      }
      // strands fall from several points along the bough, long ones from its outer end
      for (let k = 2; k <= 6; k += 2) {
        const side = t < 0 ? -1 : 1;
        const strand = arc(bough.p[2 * k], bough.p[2 * k + 1], UP + side * p(1.2, 1.7), p(20, 30) + k * 3.5, side * p(1.3, 1.6), 7);
        for (let j = 1; j < strand.p.length; j += 2) strand.p[j] = Math.min(strand.p[j], -13); // trails stop above the soil
        stroke(ops, strand.p, 0.55);
        for (let j = 1; j <= 7; j++) {
          leaf(ops, strand.p[2 * j], strand.p[2 * j + 1], Math.PI / 2 + (j % 2 ? 0.45 : -0.45) + p(-0.2, 0.2), p(8, 12), 2.1, green[(i + j) % 3], false);
        }
        if (k === 4) ends.push(strand);
      }
    }
    s.marks.forEach((author, i) => {
      const at = ends[(i * 3 + 1) % ends.length];
      if (at) bloom(ops, at.p[6], at.p[7], 2.8, author, i);
    });
    for (let i = 0; i < s.wilts; i++) wilt(ops, 0, -24 - i * 8, i % 2 ? -1 : 1, 44, r(`wilt${i}`));
  },

  conifer(ops, c) {
    const { r, green, bark, s, stem } = c;
    const lean = r('lean')(-0.06, 0.06);
    const trunk = arc(0, 0, UP + lean, 100, -lean, 8);
    limb(ops, trunk.p, stem * 1.1, 0.7, bark, r('trunk'));
    const tiers = 4 + s.depth * 2;
    for (let i = 0; i < tiers; i++) {
      const t = 0.18 + (0.8 * i) / tiers;
      const x = trunk.p[0] + (trunk.x - trunk.p[0]) * t, y = -100 * t;
      for (const dir of [-1, 1]) {
        const q = r(`w${i}${dir}`);
        const len = (1 - t) * 40 + q(5, 11);
        const bough = arc(x, y + q(-2, 2), UP + dir * q(1.6, 2.0), len, -dir * q(0.3, 0.8));
        if (c.pruned.has((i * 2 + (dir > 0)) % (tiers * 2))) { cut(ops, x, y, UP + dir * 1.7, 6, 2.4, bark, q); continue; }
        stroke(ops, bough.p, 0.9);
        for (let k = 1; k <= 6; k++) {
          for (const side of [-1, 1]) {
            const nx = bough.p[2 * k], ny = bough.p[2 * k + 1];
            const [ex, ey] = polar(nx, ny, Math.PI / 2 + dir * -0.3 + side * 0.6, q(3.5, 7) * (1 - k / 14));
            stroke(ops, [nx, ny, ex, ey], 1.7, green[(i + k) % 3]);
            stroke(ops, [nx, ny, ex, ey], 0.4);
          }
        }
        if (dir === (i % 2 ? 1 : -1) && i < s.marks.length) bloom(ops, bough.x, bough.y + 2, 2.8, s.marks[i], q(0, TAU));
      }
    }
    if (s.wilts) for (let i = 0; i < s.wilts; i++) wilt(ops, 0, -38 - i * 22, i % 2 ? -1 : 1, 36, r(`wilt${i}`));
  },

  fern(ops, c) {
    const { r, green, s } = c;
    const fronds = 3 + s.depth;
    for (let i = 0; i < fronds; i++) {
      const q = r(`f${i}`);
      const dir = i % 2 ? 1 : -1;
      const a = UP + dir * (0.12 + 0.2 * Math.ceil(i / 2)) + q(-0.08, 0.08);
      const rachis = arc(q(-3, 3), 0, a, q(72, 100) * (1 - i * 0.03), dir * q(0.7, 1.4), 12);
      if (c.pruned.has(i)) { cut(ops, 0, 0, a, 22, 2.4, c.bark, q); continue; }
      stroke(ops, rachis.p, 1.1);
      for (let k = 2; k < 12; k++) {
        const t = k / 12, len = (1 - t) * 17 + 3;
        const heading = Math.atan2(rachis.p[2 * k + 1] - rachis.p[2 * k - 1], rachis.p[2 * k] - rachis.p[2 * k - 2]);
        for (const side of [-1, 1]) {
          leaf(ops, rachis.p[2 * k], rachis.p[2 * k + 1], heading + side * q(0.85, 1.15), len, len * 0.19, green[i % 3], false);
        }
      }
      if (i < s.marks.length) bloom(ops, rachis.x, rachis.y, 2.6, s.marks[i], q(0, TAU));
    }
    if (s.depth >= 2) { // a young unrolled frond
      const p = [0, 0];
      for (let i = 1; i <= 26; i++) {
        const t = i / 26, a = t * 9;
        if (t < 0.45) p.push(t * 8, -t * 110);
        else { const rad = (1 - t) * 14 + 1; p.push(3.6 + 8 - Math.cos(a - 4) * rad, -52 - Math.sin(a - 4) * rad); }
      }
      stroke(ops, p, 1.3);
    }
    for (let i = 0; i < s.wilts; i++) wilt(ops, 0, -20 - i * 10, i % 2 ? -1 : 1, 40, r(`wilt${i}`));
  },

  grass(ops, c) {
    const { r, green, s } = c;
    const blades = 9 + s.depth * 4 + Math.floor(r('tuft')(0, 7));
    for (let i = 0; i < blades; i++) {
      const q = r(`b${i}`);
      const dir = q() < 0.5 ? -1 : 1;
      const blade = arc(q(-7, 7), 0, UP + dir * q(0.02, 0.45), q(34, 70), dir * q(0.3, 1.5), 7);
      const back = [];
      for (let k = 7; k >= 0; k--) back.push(blade.p[2 * k] + (1 - k / 7) * 2.6, blade.p[2 * k + 1]);
      fill(ops, blade.p.concat(back), green[i % 3]);
      stroke(ops, blade.p, 0.65);
    }
    const heads = Math.max(1, s.marks.length);
    for (let i = 0; i < heads; i++) {
      const q = r(`h${i}`);
      const dir = i % 2 ? 1 : -1;
      const culm = arc(q(-4, 4), 0, UP + dir * q(0.02, 0.22), q(72, 100), dir * q(0.1, 0.6), 9);
      if (c.pruned.has(i)) { cut(ops, culm.p[6], culm.p[7], culm.a, 5, 2, c.bark, q); continue; }
      stroke(ops, culm.p, 0.9);
      for (let k = 0; k < 7; k++) {
        const x = culm.p[2 * (9 - (k >> 1))], y = culm.p[2 * (9 - (k >> 1)) + 1];
        leaf(ops, x, y, culm.a + (k % 2 ? 0.5 : -0.5), 8, 1.7, 'rgba(178,140,68,.75)', false);
      }
      if (i < s.marks.length) bloom(ops, culm.x, culm.y - 2, 2.5, s.marks[i], q(0, TAU));
    }
    for (let i = 0; i < s.wilts; i++) wilt(ops, 0, -18, i % 2 ? -1 : 1, 38, r(`wilt${i}`));
  },

  herb(ops, c) {
    const { r, green, s, bark, stem } = c;
    const stems = 3 + s.depth;
    for (let i = 0; i < stems; i++) {
      const q = r(`s${i}`);
      const dir = i % 2 ? 1 : -1;
      const shoot = arc(q(-3, 3), 0, UP + dir * q(0.05, 0.5), q(55, 92), -dir * q(0.1, 0.6), 8);
      if (c.pruned.has(i)) { cut(ops, 0, 0, shoot.a, 26, stem * 0.5, bark, q); continue; }
      stroke(ops, shoot.p, 1.2);
      for (let k = 1; k < 7; k += 2) {
        for (const side of [-1, 1]) {
          leaf(ops, shoot.p[2 * k], shoot.p[2 * k + 1], shoot.a + side * q(0.8, 1.3), q(9, 15), 2.8, green[k % 3]);
        }
      }
      // styles always flower: the head takes the pigment of whoever last worked that stem
      bloom(ops, shoot.x, shoot.y, q(4.5, 6), s.marks[i % s.marks.length], q(0, TAU));
    }
    for (let i = 0; i < s.wilts; i++) wilt(ops, 0, -30, i % 2 ? -1 : 1, 36, r(`wilt${i}`));
  },

  succulent(ops, c) {
    const { r, green, s } = c;
    const n = 9 + s.depth * 3;
    // back leaves first, splayed wide, then the upright heart
    for (let i = 0; i < n; i++) {
      const q = r(`l${i}`);
      const t = i / (n - 1), dir = i % 2 ? 1 : -1;
      const a = UP + dir * (1.45 - 1.3 * t) + q(-0.1, 0.1);
      if (c.pruned.has(i)) { cut(ops, dir * 5, -5, a, 14, 6, 'rgba(128,150,120,.7)', q); continue; }
      leaf(ops, q(-4, 4), -2 - t * 6, a, q(34, 46) * (0.75 + 0.4 * t), q(7, 10), green[i % 3]);
    }
    if (s.depth) {
      const q = r('spike');
      for (let i = 0; i < Math.min(s.depth, s.marks.length); i++) {
        const spike = arc(0, -20, UP + (i % 2 ? 1 : -1) * q(0.1, 0.45), q(50, 72), q(-0.5, 0.5));
        stroke(ops, spike.p, 1);
        bloom(ops, spike.x, spike.y, 3.4, s.marks[i], q(0, TAU));
      }
    } else bloom(ops, 2, -48, 3, s.marks[0]);
    for (let i = 0; i < s.wilts; i++) wilt(ops, 0, -14, i % 2 ? -1 : 1, 34, r(`wilt${i}`));
  },

  moss(ops, c) {
    const { r, green, s } = c;
    const q = r('cushion');
    const dome = [-44, 0];
    for (let i = 1; i < 16; i++) dome.push(-44 + i * 5.5, -Math.sin((i / 16) * Math.PI) * 30 - q(-3, 4));
    dome.push(44, 0);
    fill(ops, dome, green[0]);
    for (let i = 0; i < 150; i++) {
      const u = q(-0.94, 0.94), x = u * 44, y = -q() * Math.sqrt(1 - u * u) * 30;
      stroke(ops, [x - 2.4, y - 2.6, x, y, x + 2.2, y - 3], 0.6, i % 3 ? INK : green[2]);
    }
    for (let i = 0; i < 2 + s.depth * 2; i++) {
      const p = r(`cap${i}`);
      const x = p(-28, 28), stalk = arc(x, -22, UP + p(-0.4, 0.4), p(22, 38), p(-0.6, 0.6));
      if (c.pruned.has(i)) { cut(ops, x, -22, UP, 7, 3, c.bark, p); continue; }
      stroke(ops, stalk.p, 0.8, '#7a3b1c');
      leaf(ops, stalk.x, stalk.y, stalk.a + p(-0.3, 0.3), 8, 3, i < s.marks.length ? authorMark(s.marks[i]).color : 'rgba(150,88,40,.8)', false);
    }
    for (let i = 0; i < s.wilts; i++) wilt(ops, i ? 14 : -14, -18, i % 2 ? -1 : 1, 34, r(`wilt${i}`));
  },

  hedge(ops, c) {
    const { r, green, bark, s, stem } = c;
    const q = r('form');
    const form = Math.floor(q(0, 3));
    limb(ops, [0, 0, 0, -12, 0, -24], stem * 1.3, stem, bark, r('trunk'));
    // clipped forms as stacked blocks [centre height, half width, half height, squareness]
    const blocks = [
      [[-58, 30 + s.depth * 3, 40, 0.3]],
      [[-60, 36, 40, 1]],
      [[-37, 36, 17, 0.55], [-70, 26, 14, 0.55], [-96, 15, 11, 0.8]],
    ][form];
    blocks.forEach(([cy, hw, hh, round], b) => {
      const p = [];
      const power = 0.25 + round * 0.75;
      for (let i = 0; i <= 48; i++) {
        const a = (i / 48) * TAU;
        const snip = i % 2 ? 1.07 : 0.97; // the leafy edge the shears leave
        const x = Math.sign(Math.cos(a)) * Math.abs(Math.cos(a)) ** power * hw * snip;
        const y = cy + Math.sign(Math.sin(a)) * Math.abs(Math.sin(a)) ** power * hh * snip;
        p.push(x, y);
      }
      fill(ops, p, green[b % 3]);
      const l = r(`leaves${b}`);
      for (let i = 0; i < hw * hh * 0.17; i++) {
        const u = l(-0.92, 0.92), v = l(-0.9, 0.9);
        if (round === 1 && u * u + v * v > 0.86) continue;
        const x = u * hw, y = cy + v * hh, shade = (u + v) / 2;
        stroke(ops, [x - 2.6, y, x - 0.5, y - 2.2, x + 2, y - 0.4], shade > 0.15 ? 1.1 : 0.7, shade > -0.1 ? INK : 'rgba(44,70,34,.9)');
      }
      stroke(ops, p, 1);
    });
    const top = blocks[blocks.length - 1];
    for (let i = 0; i < s.marks.length; i++) {
      const p = r(`m${i}`);
      const [cy, hw, hh] = blocks[i % blocks.length];
      bloom(ops, p(-0.7, 0.7) * hw, cy + p(-0.7, 0.7) * hh, 2.8, s.marks[i], p(0, TAU));
    }
    for (let i = 0; i < s.fixes; i++) {
      const p = r(`cut${i}`);
      const [cy, hw, hh] = blocks[i % blocks.length];
      const dir = i % 2 ? 1 : -1;
      cut(ops, dir * hw * 0.82, cy + p(-0.6, 0.6) * hh, UP + dir * 1.5, 9, 3.6, bark, p);
    }
    for (let i = 0; i < s.wilts; i++) wilt(ops, (i % 2 ? -1 : 1) * top[1] * 0.5, top[0], i % 2 ? -1 : 1, 40, r(`wilt${i}`));
  },

  shrub(ops, c) {
    const { r, green, bark, s, stem } = c;
    const stems = 4 + s.depth;
    for (let i = 0; i < stems; i++) {
      const q = r(`s${i}`);
      const a = UP + ((i / (stems - 1)) - 0.5) * 1.5 + q(-0.12, 0.12);
      if (c.pruned.has(i)) { cut(ops, q(-3, 3), 0, a, q(20, 32), stem * 0.55, bark, q); continue; }
      const cane = arc(q(-3, 3), 0, a, q(48, 82), q(-0.5, 0.5), 7);
      limb(ops, cane.p, stem * 0.55, 0.7, bark, q);
      for (let k = 2; k <= 7; k++) {
        leaf(ops, cane.p[2 * k], cane.p[2 * k + 1], cane.a + (k % 2 ? 1 : -1) * q(0.7, 1.2), q(9, 14), q(3.4, 4.6), green[(i + k) % 3]);
      }
      leaf(ops, cane.x, cane.y, cane.a, 12, 4, green[i % 3]);
      if (i < s.marks.length) bloom(ops, cane.x, cane.y, 3, s.marks[i], q(0, TAU));
    }
    for (let i = 0; i < s.wilts; i++) wilt(ops, 0, -32, i % 2 ? -1 : 1, 40, r(`wilt${i}`));
  },
};

function tree(ops, c, kind) {
  const { r, green, bark, s, stem } = c;
  const levels = 2 + Math.min(3, s.depth);
  const tips = [];
  let twig = 0;
  const grow = (x, y, a, len, width, level, id) => {
    const q = r(id);
    const branch = arc(x, y, a, len, q(-0.35, 0.35), 5);
    if (level === levels) {
      if (c.pruned.has(twig++)) { cut(ops, x, y, a, len * 0.4, Math.max(2.4, width), bark, q); return; }
      tips.push({ ...branch, q, extra: Math.floor(q(-3, 3)) });
      stroke(ops, branch.p, Math.max(0.8, width * 0.7));
      return;
    }
    limb(ops, branch.p, width, width * 0.62, bark, q);
    if (level === levels - 1 && level > 1) {
      for (let k = 0; k < 4; k++) {
        const side = k % 2 ? 1 : -1;
        leaf(ops, branch.p[4 + 2 * (k >> 1)], branch.p[5 + 2 * (k >> 1)], branch.a + side * q(0.7, 1.4), kind.leafLen * q(0.7, 1), kind.leafWid, green[k % 3], kind.leafWid > 3);
      }
    }
    const kids = level === 1 ? 3 : 2;
    for (let i = 0; i < kids; i++) {
      const turn = (i - (kids - 1) / 2) * kind.spread * (kids === 2 ? 2 : 1.5) + q(-0.2, 0.2);
      const next = branch.a + turn;
      // pull limbs back toward the sky so crowns stay crowns
      grow(branch.x, branch.y, next + (UP - next) * 0.12, len * q(0.68, 0.82), width * 0.62, level + 1, `${id}.${i}`);
    }
  };
  const lean = r('lean')(-0.1, 0.1);
  grow(0, 0, UP + lean, 26, stem * 1.6, 1, 't');
  tips.forEach((tip, i) => {
    for (let k = 0; k < kind.leaves + tip.extra; k++) {
      const at = 2 + (k % 4);
      let a = tip.a + (k % 2 ? 1 : -1) * tip.q(0.3, 1.5);
      a += (Math.PI / 2 - a) * kind.hang * tip.q(0.4, 0.9);
      const x = k === 0 ? tip.x : tip.p[2 * at], y = k === 0 ? tip.y : tip.p[2 * at + 1];
      leaf(ops, x, y, a, kind.leafLen * tip.q(0.75, 1.25), kind.leafWid, green[(i + k) % 3], kind.leafWid > 3);
    }
  });
  const every = Math.max(1, Math.floor(tips.length / Math.max(1, s.marks.length)));
  s.marks.forEach((author, i) => {
    const tip = tips[(i * every + 1) % tips.length];
    if (tip) bloom(ops, tip.x, tip.y, 3, author, i);
  });
  for (let i = 0; i < s.wilts; i++) wilt(ops, 0, -26 - i * 8, i % 2 ? -1 : 1, 44, r(`wilt${i}`));
}

function stumpOps(ops, r) {
  const q = r('stump');
  const w = q(9, 13), h = q(9, 17);
  const body = [-w - 6, 0, -w, -4, -w + 1, -h, w - 1, -h, w, -4, w + 7, 0, w * 0.4, -2, 0, 1, -w * 0.5, -2, -w - 6, 0];
  fill(ops, body, 'rgba(126,92,56,.72)');
  stroke(ops, body, 1);
  for (let x = -w + 3; x < w - 1; x += q(2.6, 4.4)) stroke(ops, [x, -h + 3, x + q(-1.5, 1.5), -q(1, 6)], 0.6);
  const face = ring(0, -h, w - 1, (w - 1) * 0.36, 16);
  fill(ops, face, CUT_WOOD);
  for (const k of [0.68, 0.36]) stroke(ops, ring(q(-1, 1), -h, (w - 1) * k, (w - 1) * 0.36 * k, 14), 0.6, '#8a5a2c');
  stroke(ops, face, 1.1);
  for (let i = 0; i < 4; i++) {
    const x = q(-w - 9, w + 9);
    stroke(ops, [x, 1, x + q(-3, 3), -q(4, 9)], 0.7, 'rgba(100,118,56,.95)');
  }
}

// some species are drawn low even when large
const LOW = { moss: 0.34, succulent: 0.55, grass: 0.72, hedge: 0.78, shrub: 0.8, herb: 0.8, fern: 0.85 };
const kindOf = (species, depth, size) =>
  (species === 'fern' && depth < 2 ? 'grass' : species === 'succulent' && size < 0.42 ? 'moss' : species);
const kindAtEnd = (plant, count) => kindOf(plant.species, Math.floor(Math.log2(count)), 1);
// share of the full height for a size in 0..1 (log lines)
const stature = size => 0.25 + 0.75 * size;

// every plant stands a little off the vertical, its own way
function lean(ops, a) {
  const cos = Math.cos(a), sin = Math.sin(a);
  for (const op of ops) {
    const p = op.p.slice();
    for (let i = 0; i < p.length; i += 2) {
      p[i] = op.p[i] * cos - op.p[i + 1] * sin;
      p[i + 1] = op.p[i] * sin + op.p[i + 1] * cos;
    }
    op.p = p;
  }
}

// The finished drawing of one plant at one stage, relative to the foot of its stem.
export function shape(plant, stage, slot) {
  const r = tag => rng(`${plant.seed}|${tag}`);
  let ops = [];
  if (stage.stump) {
    stumpOps(ops, r);
    // a plant felled later in this planting stands in an ordinary slot until then
    const k = Math.min(1, slot.h / 110) * (slot.stump ?? 1);
    return fit(ops, k, k);
  }
  const kind = kindOf(plant.species, stage.depth, stage.size);
  const green = GREENS[kind];
  const twist = hash(plant.seed) % 3;
  const pruned = new Set();
  plant.fixShas.slice(0, stage.fixes).forEach((sha, i) => {
    const twigs = { broadleaf: 2 * 2 ** Math.min(3, stage.depth), willow: 4 + stage.depth, conifer: 8 + stage.depth * 4, shrub: 4 + stage.depth, herb: 3 + stage.depth, fern: 3 + stage.depth, grass: 2 + stage.depth, succulent: 9 + stage.depth * 3, moss: 2 + stage.depth * 2, hedge: 1 }[kind];
    let pick = hash(`${plant.seed}|${sha}|${i}`) % twigs;
    for (let tries = 0; pruned.has(pick) && tries < twigs; tries++) pick = (pick + 1) % twigs;
    if (pruned.size < twigs - 1) pruned.add(pick);
  });
  DRAW[kind](ops, {
    // a small plant keeps only its latest blossoms, or a crowded plate turns to confetti
    r, pruned, s: slot.h * stature(stage.size) < 80 ? { ...stage, marks: stage.marks.slice(-Math.max(2, stage.depth + 1)) } : stage, green: [green[twist], green[(twist + 1) % 3], green[(twist + 2) % 3]],
    bark: barkOf(stage.age), stem: 3.2 + stage.age * 1.5 + stage.depth * 0.4,
  });
  if (slot.jitter) lean(ops, r('tilt')(-0.1, 0.1));
  let minY = 0, minX = 0, maxX = 0;
  for (const { p } of ops) {
    for (let i = 0; i < p.length; i += 2) {
      minX = Math.min(minX, p[i]); maxX = Math.max(maxX, p[i]); minY = Math.min(minY, p[i + 1]);
    }
  }
  const low = LOW[kind] ?? 1;
  const ky = (slot.h * (slot.jitter ?? 1) * low * stature(stage.size)) / Math.max(1, -minY);
  // A narrow slot squeezes the crown, to half at most, and never the height, which stands for lines.
  const kx = Math.max(ky / 2, Math.min(ky, slot.maxW / Math.max(1, maxX - minX)));
  const [left, right] = slot.reach ?? [Infinity, Infinity];
  const grown = fit(ops, Math.min(kx, left / Math.max(1, -minX), right / Math.max(1, maxX)), ky);
  if (slot.mound) {
    // a back rank stands on its own tuft of earth, or it would float
    const half = Math.min(slot.maxW * 0.36, Math.max(9, (grown.box[2] - grown.box[0]) * 0.34)), q = r('mound');
    const soil = [-half, 2, -half * 0.5, -1.5, 0, -2, half * 0.55, -1, half, 2];
    const earth = [{ p: [...soil, half * 0.5, 5, -half * 0.55, 5], c: 'rgba(146,104,54,.3)' }, { p: soil, c: 'rgba(46,35,24,.7)', w: 0.8 }];
    for (let x = -half * 0.7; x < half * 0.8; x += q(3, 6)) earth.push({ p: [x, 1, x - 2.4, 4], c: 'rgba(46,35,24,.5)', w: 0.6 });
    grown.ops.push(...earth);
    grown.box = [Math.min(grown.box[0], -half - 4), grown.box[1], Math.max(grown.box[2], half + 4), Math.max(grown.box[3], 10)];
  }
  return grown;
}

function fit(ops, kx, ky) {
  const kw = Math.min(1.5, Math.max(0.6, Math.sqrt(ky)));
  let x0 = 0, y0 = 0, x1 = 0, y1 = 0;
  for (const op of ops) {
    if (op.w) op.w *= kw;
    op.p = op.p.map((v, i) => v * (i % 2 ? ky : kx)); // a copy: a fill and its outline share one array
    for (let i = 0; i < op.p.length; i += 2) {
      x0 = Math.min(x0, op.p[i]); x1 = Math.max(x1, op.p[i]);
      y0 = Math.min(y0, op.p[i + 1]); y1 = Math.max(y1, op.p[i + 1]);
    }
  }
  return { ops, box: [x0 - 4, y0 - 4, x1 + 4, y1 + 4] };
}

// ---- what the label and the table say -----------------------------------------------------------

export function facts(model, plant, n) {
  const count = seen(plant, n);
  if (!count) return null;
  const tally = new Map();
  for (let i = 0; i < count; i++) {
    const a = model.commits[plant.at[i]].author;
    tally.set(a, (tally.get(a) || 0) + 1);
  }
  const [top] = [...tally].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0];
  const last = model.commits[plant.at[count - 1]];
  return {
    path: plant.path, bed: plant.bed, species: plant.species, removed: plant.dead[count - 1],
    created: model.commits[plant.created].date, commits: count, added: plant.added[count - 1],
    fixes: plant.fixes[count - 1], reverts: plant.wilts[count - 1],
    lastDate: last.date, lastSubject: last.subject, topAuthor: model.authors[top],
  };
}
