// Contents (approximate line numbers)
//    17  inks, papers, default options
//    58  colour spaces and deltaE
//    94  option checks and ink model
//   132  separation solver and lookup table
//   319  plates and error report
//   370  ink suggestion
//   510  seeded noise
//   598  screens
//   664  press faults and printPixels
//   824  loading images and printRiso
//   879  worker queue and printRisoAsync
// riso press: simulate a risograph print of any image. No dependencies, no build step.
// printRiso() needs a DOM; everything it is built on (printPixels, separate, predict) is pure.

// Swatch values from stencil.wiki's community ink list (see research.md).
export const INKS = [
  ['black', 'Black', '#000000'], ['blue', 'Blue', '#0078bf'], ['medium-blue', 'Medium Blue', '#3255a4'],
  ['federal-blue', 'Federal Blue', '#3d5588'], ['cornflower', 'Cornflower', '#62a8e5'], ['aqua', 'Aqua', '#5ec8e5'],
  ['teal', 'Teal', '#00838a'], ['green', 'Green', '#00a95c'], ['hunter-green', 'Hunter Green', '#407060'],
  ['kelly-green', 'Kelly Green', '#67b346'], ['mint', 'Mint', '#82d8d5'], ['yellow', 'Yellow', '#ffe800'],
  ['sunflower', 'Sunflower', '#ffb511'], ['orange', 'Orange', '#ff6c2f'], ['fluorescent-orange', 'Fluorescent Orange', '#ff7477'],
  ['bright-red', 'Bright Red', '#f15060'], ['red', 'Red', '#ff665e'], ['scarlet', 'Scarlet', '#f65058'],
  ['marine-red', 'Marine Red', '#d2515e'], ['fluorescent-pink', 'Fluorescent Pink', '#ff48b0'],
  ['bubblegum', 'Bubblegum', '#f984ca'], ['burgundy', 'Burgundy', '#914e72'], ['purple', 'Purple', '#765ba7'],
  ['violet', 'Violet', '#9d7ad2'], ['brown', 'Brown', '#925f52'], ['flat-gold', 'Flat Gold', '#bb8b41'],
  ['light-gray', 'Light Gray', '#88898a'],
].map(([id, name, hex]) => ({ id, name, hex }));

// Paper colours are our own choices, not measured stock.
export const PAPERS = { natural: '#f5f1e8', white: '#fbfaf7', cream: '#f3ead2', newsprint: '#e6e1d3', kraft: '#c9a87c' };

export const DEFAULTS = {
  inks: ['fluorescent-pink', 'blue'], // 2 to 4 ids, in print order
  paper: 'natural',        // a PAPERS key or #rrggbb
  seed: 1,
  screen: 'am',            // 'am' (round dots) or 'grain' (stochastic)
  pitch_px: 0,             // dot spacing; 0 = long side / 280, at least 4
  grain_px: 0,             // grain size; 0 = long side / 1000, at least 1
  angles_deg: [15, 75, 45, 0], // by print position; the first three are 30 degrees apart
  pitch_scales: [1, 1, 1, 1],  // line frequency per layer, as a multiple of pitch_px
  opacity: 0.96,           // ink film opacity, 0..1
  toneMap: 1,              // 0..1, lift shadows the inks cannot reach; midtones stay
  misregistration_px: 2.5, // largest per-layer offset
  misregistration_deg: 0.12,
  unevenness: 0.14,        // low-frequency density mottling
  streaks: 0.08,           // vertical drum roller streaks
  starve: 0.25,            // ink loss along the edges of solid shapes
  speckle: 0.5,            // pinholes where ink misses paper fibres
  texture: 0.07,           // paper tooth
  dotGain: 0.05,
  dotJitter: 0.5,          // 0..1, how uneven the stencil's dots are (round dots only)
  margin_px: 0,
  plate: null,             // ink id: return that drum's master in black, no press artefacts
  pulls: 4,                // 1..4: how many drums have printed, in print order
};

// ---------- colour ----------
const toLinear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const toSrgb = (v) => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);
const hexToLinear = (hex) => [1, 3, 5].map((i) => toLinear(parseInt(hex.slice(i, i + 2), 16) / 255));
const linearOf = (rgb8) => rgb8.map((v) => toLinear(v / 255));
const srgb8 = (lin) => lin.map((v) => 255 * toSrgb(Math.min(1, Math.max(0, v))));

const M1 = [[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]];
const M2 = [[0.2104542553, 0.793617785, -0.0040720468], [1.9779984951, -2.428592205, 0.4505937099], [0.0259040371, 0.7827717662, -0.808675766]];
const dot = (m, v) => m[0] * v[0] + m[1] * v[1] + m[2] * v[2];
function oklab(lin) {
  const lms = M1.map((row) => Math.cbrt(dot(row, lin)));
  return M2.map((row) => dot(row, lms));
}
function oklabToLinear([L, a, b]) {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
}
function cielab([r, g, b]) {
  const f = (t) => (t > 216 / 24389 ? Math.cbrt(t) : (24389 / 27 * t + 16) / 116);
  const x = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047);
  const y = f(0.2126 * r + 0.7152 * g + 0.0722 * b);
  const z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883);
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
}
const distance = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
/** Colour difference of two sRGB 0..255 colours: { ok: OKLab distance, lab: CIE76 deltaE }. */
export function deltaE(a, b) {
  const [la, lb] = [linearOf(a), linearOf(b)];
  return { ok: distance(oklab(la), oklab(lb)), lab: distance(cielab(la), cielab(lb)) };
}

// ---------- options and ink model ----------
function settings(options) {
  const o = { ...DEFAULTS, ...options };
  const ids = o.inks;
  if (!Array.isArray(ids) || ids.length < 2 || ids.length > 4 || new Set(ids).size !== ids.length) {
    throw new RangeError(`inks must be 2 to 4 different ids, got ${JSON.stringify(ids)}`);
  }
  if (o.screen !== 'am' && o.screen !== 'grain') throw new RangeError(`screen must be 'am' or 'grain', got ${o.screen}`);
  for (const [name, list, min] of [['angles_deg', o.angles_deg, -360], ['pitch_scales', o.pitch_scales, 0.1]]) {
    if (!ids.every((_, i) => Number.isFinite(list?.[i]) && list[i] >= min)) throw new RangeError(`${name} needs one number (>= ${min}) per ink`);
  }
  for (const [name, fallback] of Object.entries(DEFAULTS)) {
    if (typeof fallback === 'number' && !(Number.isFinite(o[name]) && o[name] >= 0)) throw new RangeError(`${name} must be a number >= 0, got ${o[name]}`);
  }
  if (![1, 2, 3, 4].includes(o.pulls)) throw new RangeError(`pulls must be 1, 2, 3 or 4, got ${o.pulls}`);
  if (o.opacity > 1 || o.toneMap > 1 || o.dotJitter > 1) throw new RangeError('opacity, toneMap and dotJitter go from 0 to 1');
  const paperHex = PAPERS[o.paper] ?? o.paper;
  if (!/^#[0-9a-f]{6}$/i.test(paperHex)) throw new RangeError(`unknown paper ${o.paper}`);
  const paperLin = hexToLinear(paperHex);
  return { ...o, paperLin, k: ids.map((id) => absorption(id, o.opacity)) };
}

/** Share of each channel that a solid film of the ink takes away. */
function absorption(id, opacity) {
  const ink = INKS.find((i) => i.id === id);
  if (!ink) throw new RangeError(`unknown ink ${id}`);
  return hexToLinear(ink.hex).map((t) => opacity * (1 - t));
}

/** Mean linear light of coverages `a` printed over each other: multiply, independent screens. */
function mix(a, { paperLin, k }) {
  const out = [...paperLin];
  for (let i = 0; i < a.length; i++) for (let c = 0; c < 3; c++) out[c] *= 1 - a[i] * k[i][c];
  return out;
}
/** sRGB 0..255 colour that the given coverages average to on the paper. */
export const predict = (coverages, options) => srgb8(mix(coverages, settings(options)));

// ---------- separation ----------
// The colour we try to print for a source colour: the source seen through the same ink film
// on this paper (so white is bare paper and an exact ink colour is that ink at 100%), and (with
// toneMap) shadows are squeezed into what the inks can reach. Above the knee nothing moves,
// so midtones and solid ink colours stay at full strength.
function makeTarget(s) {
  const floor = oklab(mix(s.k.map(() => 1), s))[0];
  const knee = Math.min(oklab(s.paperLin)[0], floor * 1.7);
  return (lin) => {
    const lab = oklab(lin.map((v, c) => (1 - s.opacity * (1 - v)) * s.paperLin[c]));
    if (lab[0] < knee) lab[0] += s.toneMap * (floor + lab[0] * (1 - floor / knee) - lab[0]);
    return lab;
  };
}

const LIGHTNESS_WEIGHT = 1.5; // out of gamut, keep the drawing (lightness) before the hue
const LEAST_INK = 1e-6;       // tie-break when several ink mixes match (4 inks)

function solveLinear(A, b) { // Gaussian elimination; A is small, symmetric positive definite
  const n = b.length;
  for (let p = 0; p < n; p++) {
    for (let r = p + 1; r < n; r++) {
      const f = A[r][p] / A[p][p];
      for (let c = p; c < n; c++) A[r][c] -= f * A[p][c];
      b[r] -= f * b[p];
    }
  }
  const x = new Array(n).fill(0);
  for (let r = n - 1; r >= 0; r--) {
    let v = b[r];
    for (let c = r + 1; c < n; c++) v -= A[r][c] * x[c];
    x[r] = v / A[r][r];
  }
  return x;
}

// Box-constrained Levenberg-Marquardt on the OKLab error. The matrix products are written out
// because this runs for every node of every table: callbacks and fresh arrays doubled its time.
function fit(want, start, s, iterations = 30) {
  const n = s.k.length, k = s.k;
  const [m0, m1, m2] = M1, [q0, q1, q2] = M2;
  // where coverages `a` land: their mix in linear light, how far that is from `want`, and the cost
  const at = (a) => {
    const lin = mix(a, s);
    const l = Math.cbrt(dot(m0, lin)), m = Math.cbrt(dot(m1, lin)), t = Math.cbrt(dot(m2, lin));
    const r = [
      (q0[0] * l + q0[1] * m + q0[2] * t - want[0]) * LIGHTNESS_WEIGHT,
      q1[0] * l + q1[1] * m + q1[2] * t - want[1],
      q2[0] * l + q2[1] * m + q2[2] * t - want[2],
    ];
    let ink = 0;
    for (let i = 0; i < n; i++) ink += a[i] * a[i];
    return { a, lin, r, e: r[0] ** 2 + r[1] ** 2 + r[2] ** 2 + LEAST_INK * ink };
  };
  let best = at([...start]);
  let damping = 1e-3;
  for (let iter = 0; iter < iterations && best.e > 1e-7 && damping < 1e5; iter++) {
    const { a, lin, r } = best;
    const [x, y, z] = lin;
    // the cube root's slope depends on the mix, not on which ink moves: work it out once
    const sl = 3 * Math.max(1e-6, dot(m0, lin)) ** (2 / 3);
    const sm = 3 * Math.max(1e-6, dot(m1, lin)) ** (2 / 3);
    const st = 3 * Math.max(1e-6, dot(m2, lin)) ** (2 / 3);
    const J = [];
    for (let i = 0; i < n; i++) { // d residual / d a[i]
      const kr = k[i][0], kg = k[i][1], kb = k[i][2];
      const dx = -x * kr / Math.max(1e-6, 1 - a[i] * kr);
      const dy = -y * kg / Math.max(1e-6, 1 - a[i] * kg);
      const dz = -z * kb / Math.max(1e-6, 1 - a[i] * kb);
      const dl = (m0[0] * dx + m0[1] * dy + m0[2] * dz) / sl;
      const dm = (m1[0] * dx + m1[1] * dy + m1[2] * dz) / sm;
      const dt = (m2[0] * dx + m2[1] * dy + m2[2] * dz) / st;
      J.push([
        (q0[0] * dl + q0[1] * dm + q0[2] * dt) * LIGHTNESS_WEIGHT,
        q1[0] * dl + q1[1] * dm + q1[2] * dt,
        q2[0] * dl + q2[1] * dm + q2[2] * dt,
      ]);
    }
    const g = J.map((col, i) => dot(col, r) + LEAST_INK * a[i]);
    // inks pinned at a bound with the gradient pushing outwards sit this step out
    const free = [];
    for (let i = 0; i < n; i++) if (!((a[i] <= 0 && g[i] > 0) || (a[i] >= 1 && g[i] < 0))) free.push(i);
    if (!free.length) break;
    const A = free.map((i) => free.map((j) => dot(J[i], J[j]) + (i === j ? LEAST_INK + damping : 0)));
    const step = solveLinear(A, free.map((i) => -g[i]));
    const trial = [...a];
    for (let f = 0; f < free.length; f++) trial[free[f]] = Math.min(1, Math.max(0, a[free[f]] + step[f]));
    const next = at(trial);
    if (next.e < best.e) {
      const gained = best.e - next.e;
      best = next; damping /= 4;
      if (gained < 1e-7) break;
    } else damping *= 6;
  }
  return { a: best.a, e: best.e };
}

function solveFrom(want, starts, s, iterations) {
  let best;
  for (const start of starts) {
    const found = fit(want, start, s, iterations);
    if (!best || found.e < best.e) best = found;
    if (best.e < 2e-5) break; // about 0.004 deltaE: invisible
  }
  return best.a;
}
const coldStarts = (n) => [new Array(n).fill(0.3), new Array(n).fill(0), new Array(n).fill(0.85)];

/** Exact per-colour solve: ink coverages (print order) whose printed mix best matches an sRGB 0..255 colour. */
export function separate(rgb8, options) {
  const s = settings(options);
  return solveFrom(oklab(linearOf(rgb8)), coldStarts(s.k.length), s);
}

/** The colour the press aims for when printing a source colour (paper-relative, tone-mapped). */
export function targetColor(rgb8, options) {
  return srgb8(oklabToLinear(makeTarget(settings(options))(linearOf(rgb8))));
}

const lutCache = new Map();
/** Precomputed separation of the RGB cube. lookup() interpolates it. */
export function buildSeparation(options) {
  const s = settings(options);
  // LUT nodes per channel: four inks cost the most per node, so they get a coarser grid
  const N = s.k.length === 4 ? 13 : 17;
  const key = JSON.stringify([s.inks, s.paperLin, s.opacity, s.toneMap]);
  let table = lutCache.get(key);
  if (!table) {
    const n = s.k.length;
    const target = makeTarget(s);
    table = new Float32Array(N * N * N * n);
    let previous = new Array(n).fill(0.3);
    for (let ri = 0, at = 0; ri < N; ri++) {
      for (let gi = 0; gi < N; gi++) {
        for (let bi = 0; bi < N; bi++, at += n) {
          const rgb = [ri, gi, bi].map((v) => v * 255 / (N - 1));
          // warm start from the neighbouring node keeps the plates continuous
          previous = solveFrom(target(linearOf(rgb)), [previous, coldStarts(n)[0]], s, 16);
          table.set(previous, at);
        }
      }
    }
    if (lutCache.size >= 12) lutCache.delete(lutCache.keys().next().value);
    lutCache.set(key, table);
  }
  const n = s.k.length;
  const scale = (N - 1) / 255;
  // apart from lookupInto so that both stay under the engine's size limit for inlining
  function blend(out, at, base, d1, d2, far, w0, w1, w2, w3) {
    for (let i = 0; i < n; i++) {
      const p = base + i;
      out[i][at] = w0 * table[p] + w1 * table[p + d1] + w2 * table[p + d2] + w3 * table[p + far];
    }
  }
  function lookupInto(out, at, r, g, b) {
    const x = r * scale, y = g * scale, z = b * scale;
    const x0 = Math.min(N - 2, x | 0), y0 = Math.min(N - 2, y | 0), z0 = Math.min(N - 2, z | 0);
    const fx = x - x0, fy = y - y0, fz = z - z0;
    const base = ((x0 * N + y0) * N + z0) * n;
    const dx = N * N * n, dy = N * n;
    // tetrahedral interpolation: walk the cell from its low to its high corner, largest fraction
    // first. Four reads per ink instead of trilinear's eight.
    let d1, d2, f1, f2, f3;
    if (fx >= fy) {
      if (fy >= fz) { d1 = dx; d2 = dx + dy; f1 = fx; f2 = fy; f3 = fz; }
      else if (fx >= fz) { d1 = dx; d2 = dx + n; f1 = fx; f2 = fz; f3 = fy; }
      else { d1 = n; d2 = n + dx; f1 = fz; f2 = fx; f3 = fy; }
    } else if (fx >= fz) { d1 = dy; d2 = dy + dx; f1 = fy; f2 = fx; f3 = fz; }
    else if (fy >= fz) { d1 = dy; d2 = dy + n; f1 = fy; f2 = fz; f3 = fx; }
    else { d1 = n; d2 = n + dy; f1 = fz; f2 = fy; f3 = fx; }
    blend(out, at, base, d1, d2, dx + dy + n, 1 - f1, f1 - f2, f2 - f3, f3);
  }
  return {
    options: { inks: s.inks, paper: s.paper, opacity: s.opacity, toneMap: s.toneMap },
    lookupInto,
    lookup(rgb8) {
      const out = Array.from({ length: n }, () => [0]);
      lookupInto(out, 0, ...rgb8);
      return out.map((v) => v[0]);
    },
  };
}

/**
 * Coverage plate per ink (Float32Array, width*height), transparency composited on white.
 * Only rows `from` up to `to` are separated; the rest stay blank.
 */
function plates({ data, width, height }, options, from, to) {
  const lut = buildSeparation(options);
  const out = lut.options.inks.map(() => new Float32Array(width * height));
  const row = (y) => {
    for (let p = y * width, i = p * 4, end = p + width; p < end; p++, i += 4) {
      const alpha = data[i + 3] / 255;
      const white = 255 * (1 - alpha);
      lut.lookupInto(out, p, data[i] * alpha + white, data[i + 1] * alpha + white, data[i + 2] * alpha + white);
    }
  };
  for (let y = from; y < to; y++) row(y);
  // as a prepress operator would: drop stray flecks, close up near-solids
  for (const whole of out) {
    const plate = whole.subarray(from * width, to * width);
    for (let p = 0; p < plate.length; p++) {
      if (plate[p] < 0.06) plate[p] = Math.max(0, plate[p] * 2 - 0.06);
      else if (plate[p] > 0.94) plate[p] = Math.min(1, plate[p] * 2 - 0.94);
    }
  }
  return out;
}

/**
 * How far the solved ink mix is from the source, before halftoning and press artefacts.
 * `toTarget` compares with the paper-relative, tone-mapped colour the solver aimed for (solver
 * error); `toSource` with the untouched source colour (also counts gamut, paper and tone map).
 */
export function reconstructionError({ data, width, height }, options, stride = 7) {
  const s = settings(options);
  const lut = buildSeparation(options);
  const target = makeTarget(s);
  const sum = { toTarget: { ok: 0, lab: 0 }, toSource: { ok: 0, lab: 0 } };
  let count = 0;
  // a stride sharing a factor with the width would only ever visit some of the columns
  const gcd = (a, b) => (b ? gcd(b, a % b) : a);
  while (gcd(stride, width) > 1) stride++;
  for (let p = 0; p < width * height; p += stride, count++) {
    const alpha = data[p * 4 + 3] / 255;
    const rgb = [0, 1, 2].map((c) => data[p * 4 + c] * alpha + 255 * (1 - alpha));
    const got = mix(lut.lookup(rgb), s);
    const lin = linearOf(rgb);
    const want = target(lin);
    const gotOk = oklab(got);
    sum.toSource.ok += distance(gotOk, oklab(lin));
    sum.toSource.lab += distance(cielab(got), cielab(lin));
    sum.toTarget.ok += distance(gotOk, want);
    sum.toTarget.lab += distance(cielab(got), cielab(oklabToLinear(want)));
  }
  for (const group of Object.values(sum)) for (const key in group) group[key] /= count;
  return sum;
}
// ---------- ink suggestion ----------
// The image as at most 96 colours with weights: a thumbnail's colours in 3-bit-per-channel bins.
function paletteOf({ data, width, height }) {
  const stride = Math.max(1, Math.round(Math.sqrt(width * height / 20000)));
  const bins = new Map();
  for (let y = Math.min(stride >> 1, height - 1); y < height; y += stride) {
    for (let x = Math.min(stride >> 1, width - 1); x < width; x += stride) {
      const i = (y * width + x) * 4;
      const alpha = data[i + 3] / 255;
      const rgb = [0, 1, 2].map((c) => data[i + c] * alpha + 255 * (1 - alpha));
      const key = ((rgb[0] >> 5) << 6) | ((rgb[1] >> 5) << 3) | (rgb[2] >> 5);
      const bin = bins.get(key) ?? bins.set(key, [0, 0, 0, 0]).get(key);
      for (let c = 0; c < 3; c++) bin[c] += rgb[c];
      bin[3]++;
    }
  }
  const top = [...bins.values()].sort((a, b) => b[3] - a[3]).slice(0, 96);
  const total = top.reduce((t, bin) => t + bin[3], 0);
  return top.map(([r, g, b, n]) => {
    const lin = linearOf([r / n, g / n, b / n]);
    return { lin, lab: cielab(lin), weight: n / total };
  });
}

// The palette's colourful entries grouped into its main hues: k-means on the hue direction,
// seeded farthest-first so it is deterministic. A group counts by area x chroma; greys have no hue.
function hueGroups(palette, count = 6) {
  const chroma = palette.map(({ lab: [, a, b] }) => Math.hypot(a, b));
  const colourful = palette.map((_, i) => i).filter((i) => chroma[i] > 12);
  if (!colourful.length) return [];
  const pull = (i) => palette[i].weight * chroma[i];
  const direction = (i) => [palette[i].lab[1] / chroma[i], palette[i].lab[2] / chroma[i]];
  const gap = (i, centre) => { const [x, y] = direction(i); return Math.hypot(x - centre[0], y - centre[1]); };
  const centres = [direction(colourful[0])];
  const nearest = (i) => centres.reduce((best, c, g) => (gap(i, c) < gap(i, centres[best]) ? g : best), 0);
  while (centres.length < Math.min(count, colourful.length)) {
    centres.push(direction(colourful.reduce((x, y) => (gap(y, centres[nearest(y)]) * pull(y) > gap(x, centres[nearest(x)]) * pull(x) ? y : x))));
  }
  let groups;
  for (let round = 0; round < 8; round++) {
    groups = centres.map(() => []);
    for (const i of colourful) groups[nearest(i)].push(i);
    groups.forEach((members, g) => {
      if (!members.length) return;
      const sum = [0, 1].map((c) => members.reduce((t, i) => t + pull(i) * direction(i)[c], 0));
      centres[g] = sum.map((v) => v / Math.hypot(...sum));
    });
  }
  return groups.filter((members) => members.length).map((members) => {
    const area = members.reduce((t, i) => t + palette[i].weight, 0);
    const ab = meanAB(members, palette, area, (i) => palette[i].lab);
    return { members, area, ab, weight: area * Math.hypot(...ab) };
  });
}
const meanAB = (members, palette, area, lab) => [1, 2].map((c) => members.reduce((t, i) => t + palette[i].weight * lab(i)[c], 0) / area);

const hueTurn = ([a, b], [c, d]) => Math.atan2(a * d - b * c, a * c + b * d) * 180 / Math.PI; // signed degrees

/**
 * 0..100: how much of the difference between the image's main hues the print loses. For each pair
 * of groups at least 20 degrees apart, the share of that angle which closes up (all of it if
 * either prints grey), as an area x chroma weighted root-mean-square. `got` is the printed Lab of
 * each palette entry. A colour that moves without merging into another costs nothing here:
 * deltaE already counts that.
 */
function hueLoss(groups, palette, got) {
  const printed = groups.map(({ members, area }) => meanAB(members, palette, area, (i) => got[i]));
  let sum = 0, total = 0;
  for (let i = 0; i < groups.length; i++) {
    for (let j = i + 1; j < groups.length; j++) {
      const want = hueTurn(groups[i].ab, groups[j].ab);
      if (Math.abs(want) < 20) continue;
      const grey = Math.hypot(...printed[i]) < 8 || Math.hypot(...printed[j]) < 8;
      const have = grey ? 0 : hueTurn(printed[i], printed[j]) * Math.sign(want);
      const weight = groups[i].weight * groups[j].weight;
      sum += weight * Math.min(1, Math.max(0, 1 - have / Math.abs(want))) ** 2;
      total += weight;
    }
  }
  return total ? 100 * Math.sqrt(sum / total) : 0;
}

const HUE_WEIGHT = 0.15; // deltaE units per point of hue loss

/**
 * The three best ink sets of size `count` for the image, best first, as
 * [{ inks, score, deltaE, hueLoss }]. deltaE is the mean CIELAB difference from the source
 * colours before halftoning, hueLoss is described above, and score (lower is better) is
 * deltaE + 0.15 x hueLoss.
 * Searches `candidates` (ink ids, default all) with a beam and then single-ink swaps, so it is
 * not guaranteed to be the best of every possible set.
 */
export function suggestInks(image, count = 2, { candidates = INKS.map((i) => i.id), ...options } = {}) {
  if (![2, 3, 4].includes(count) || new Set(candidates).size < count) {
    throw new RangeError(`suggestInks needs a count of 2 to 4 and at least that many candidate inks, got ${count}`);
  }
  const base = settings({ ...options, inks: DEFAULTS.inks });
  const palette = paletteOf(image);
  const groups = hueGroups(palette);
  const seen = new Map();
  const evaluate = (inks) => {
    const key = [...inks].sort().join();
    let found = seen.get(key);
    if (!found) {
      const s = { ...base, k: inks.map((id) => absorption(id, base.opacity)) };
      const target = makeTarget(s);
      const start = inks.map(() => 0.3);
      let mean = 0;
      const got = palette.map((colour) => {
        const lab = cielab(mix(fit(target(colour.lin), start, s, 12).a, s));
        mean += colour.weight * distance(lab, colour.lab);
        return lab;
      });
      const lost = hueLoss(groups, palette, got);
      found = { inks, score: mean + HUE_WEIGHT * lost, deltaE: mean, hueLoss: lost };
      seen.set(key, found);
    }
    return found;
  };
  const best = (sets, n) => [...new Set(sets)].sort((a, b) => a.score - b.score).slice(0, n);

  const BEAM = [10, 6, 4]; // sets kept at sizes 1, 2, 3
  let beam = [[]];
  for (let size = 1; size <= count; size++) {
    const grown = beam.flatMap((set) => candidates.filter((id) => !set.includes(id)).map((id) => evaluate([...set, id])));
    beam = best(grown, size === count ? 3 : BEAM[size - 1]).map((f) => f.inks);
  }
  let top = beam.map(evaluate);
  for (let round = 0; round < 4; round++) {
    const swaps = top.flatMap(({ inks }) => inks.flatMap((_, at) => candidates
      .filter((id) => !inks.includes(id)).map((id) => evaluate(inks.with(at, id)))));
    const next = best([...top, ...swaps], 3);
    if (next.every((f, i) => f === top[i])) break;
    top = next;
  }
  const lightness = (id) => -dot([0.2126, 0.7152, 0.0722], absorption(id, 1));
  // print order: light inks first
  return top.map((found) => ({ ...found, inks: [...found.inks].sort((a, b) => lightness(b) - lightness(a)) }));
}

// ---------- seeded noise ----------
function random(seed) { // mulberry32
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), a | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const TILE = 256, WRAP = TILE - 1;
function whiteTile(rand) {
  return Float32Array.from({ length: TILE * TILE }, rand);
}
const BLUR = [1, 4, 6, 4, 1];
// Ranked high-pass noise: thresholds spread evenly with few clumps (approximates blue noise).
function blueTile(rand) {
  const noise = whiteTile(rand);
  { // one high-pass
    const src = noise.slice();
    for (let y = 0; y < TILE; y++) {
      for (let x = 0; x < TILE; x++) {
        let near = 0;
        for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) near += BLUR[dy + 2] * BLUR[dx + 2] * src[((y + dy) & WRAP) * TILE + ((x + dx) & WRAP)];
        noise[y * TILE + x] = src[y * TILE + x] - near / 256;
      }
    }
  }
  for (let i = 0; i < noise.length; i++) noise[i] += (rand() - 0.5) * 0.8; // breaks up worm-like chains
  const order = Uint32Array.from(noise.keys()).sort((i, j) => noise[i] - noise[j]);
  const out = new Float32Array(TILE * TILE);
  order.forEach((index, rank) => { out[index] = (rank + 0.5) / out.length; });
  return out;
}
// Smooth value noise, 0..1, sampled once per pixel of a width x height field.
function valueNoise(rand, width, height, cell) {
  const gw = Math.ceil(width / cell) + 2, gh = Math.ceil(height / cell) + 2;
  const grid = Float32Array.from({ length: gw * gh }, rand);
  const out = new Float32Array(width * height);
  const ease = (t) => t * t * (3 - 2 * t);
  const column = new Int32Array(width), across = new Float64Array(width); // the same for every row
  for (let x = 0; x < width; x++) {
    const gx = x / cell, x0 = gx | 0;
    column[x] = x0;
    across[x] = ease(gx - x0);
  }
  for (let y = 0, p = 0; y < height; y++) {
    const gy = y / cell, y0 = gy | 0, fy = ease(gy - y0);
    for (let x = 0; x < width; x++, p++) {
      const fx = across[x];
      const i = y0 * gw + column[x];
      const top = grid[i] + (grid[i + 1] - grid[i]) * fx;
      const bottom = grid[i + gw] + (grid[i + gw + 1] - grid[i + gw]) * fx;
      out[p] = top + (bottom - top) * fy;
    }
  }
  return out;
}

// Broad mottling plus finer blotches.
function densityField(rand, width, height, broad) {
  const field = valueNoise(rand, width, height, broad);
  const blotch = valueNoise(rand, width, height, 2.25);
  for (let i = 0; i < field.length; i++) field[i] = field[i] * 0.75 + blotch[i] * 0.5;
  return field;
}

// Drum streaks: bands that wander, widen, narrow and fade down the sheet (quarter-size grid).
function streakField(rand, width, height) {
  const out = new Float32Array(width * height);
  const along = () => valueNoise(rand, 1, height, Math.max(4, height / 7));
  for (let band = 0, bands = Math.ceil(width / 40); band < bands; band++) {
    const centre = rand() * width, half = 7 + rand() ** 2 * 12;
    const strength = along(), girth = along(), wander = along();
    for (let y = 0; y < height; y++) {
      const depth = strength[y] * 2 - 0.9;
      if (depth <= 0) continue;
      const w = half * (0.6 + girth[y]), c = centre + (wander[y] - 0.5) * 5;
      for (let x = Math.max(0, Math.ceil(c - w)); x <= c + w && x < width; x++) {
        const fall = depth * (1 - ((x - c) / w) ** 2) ** 2; // fades to nothing, no hard edge
        if (fall > out[y * width + x]) out[y * width + x] = fall;
      }
    }
  }
  return out;
}

// ---------- screens ----------
// Radius (in cells) of a disc centred in a unit cell, clipped by it, that covers area a.
// Above 0.785 the discs merge and the gaps become the small holes of a real AM shadow.
const RADII = (() => {
  const area = (r) => {
    if (r <= 0.5) return Math.PI * r * r;
    const segment = r * r * Math.acos(0.5 / r) - 0.5 * Math.sqrt(r * r - 0.25);
    return Math.PI * r * r - 4 * segment;
  };
  return Float32Array.from({ length: 1025 }, (_, i) => {
    let lo = 0, hi = Math.SQRT1_2;
    for (let step = 0; step < 30; step++) {
      const mid = (lo + hi) / 2;
      if (area(mid) < i / 1024) lo = mid; else hi = mid;
    }
    return lo;
  });
})();

// Halftoned ink (0..1, anti-aliased) at sheet position (u, v) for coverage a.
function makeScreen(s, layer, width, height, blue) {
  const long = Math.max(width, height);
  if (s.screen === 'grain') {
    const size = s.grain_px || Math.max(1, Math.round(long / 1000));
    const ox = layer * 97, oy = layer * 61;
    return (a, u, v) => {
      // bilinear between the four nearest grains, so shifted layers stay soft-edged
      const gx = u / size + 1024 * TILE, gy = v / size + 1024 * TILE;
      const x0 = gx | 0, y0 = gy | 0, fx = gx - x0, fy = gy - y0;
      const x = (x0 + ox) & WRAP, x1 = (x + 1) & WRAP;
      const y = ((y0 + oy) & WRAP) * TILE, y1 = ((y0 + oy + 1) & WRAP) * TILE;
      return (a > blue[y + x] ? (1 - fx) * (1 - fy) : 0) + (a > blue[y + x1] ? fx * (1 - fy) : 0)
        + (a > blue[y1 + x] ? (1 - fx) * fy : 0) + (a > blue[y1 + x1] ? fx * fy : 0);
    };
  }
  const pitch = (s.pitch_px || Math.max(4, long / 280)) * s.pitch_scales[layer];
  const angle = s.angles_deg[layer] * Math.PI / 180;
  const cos = Math.cos(angle) / pitch, sin = Math.sin(angle) / pitch;
  const smallest = 0.6; // px; fainter tones print as fainter dots, not as sub-pixel ones
  // A thermal head does not cut two dots alike: each dot gets its own size and seating,
  // and the stencil fibres leave the edge ragged (a pixel-scale wobble of the radius).
  const jitter = s.dotJitter;
  const rand = random(s.seed * 31 + layer + 7);
  // [size, shiftU, shiftV] for 64x64 dots, and a 128px wobble tile: small enough to stay in cache
  const dots = Float32Array.from({ length: 64 * 64 * 3 }, (_, i) => (rand() - 0.5) * (i % 3 ? 0.12 : 0.65) * jitter);
  const ragged = valueNoise(rand, 128, 128, 1.6).map((v) => (v - 0.5) * 2.4 * jitter);
  const reach = 0.5 + 1.2 * jitter; // px either side of the edge where a pixel can be partly inked
  return (a, u, v) => {
    if (a >= 0.999) return 1;
    let cu = u * cos + v * sin, cv = v * cos - u * sin;
    const iu = (cu + 65536) | 0, iv = (cv + 65536) | 0;
    const cell = (((iv & 63) << 6) | (iu & 63)) * 3;
    cu -= iu - 65535.5 + dots[cell + 1]; // position within the cell, from the dot's own centre
    cv -= iv - 65535.5 + dots[cell + 2];
    // (1 - a*a): solids stay solid
    let r = RADII[(a * 1024 + 0.5) | 0] * pitch * (1 + dots[cell] * (1 - a * a));
    let weight = 1;
    if (r < smallest) { weight = (r / smallest) ** 2; r = smallest; }
    const d2 = (cu * cu + cv * cv) * pitch * pitch;
    if (d2 >= (r + reach) * (r + reach)) return 0;
    if (r > reach && d2 <= (r - reach) * (r - reach)) return weight;
    const inside = r + ragged[((v & 127) << 7) | (u & 127)] - Math.sqrt(d2) + 0.5;
    return inside <= 0 ? 0 : inside >= 1 ? weight : inside * weight;
  };
}

// ---------- press ----------
// 7-wide box along one axis (`step` apart in `src`, `limit` samples long), edges repeated.
function boxBlur(src, qw, step, limit) {
  const out = new Float32Array(src.length);
  for (let i = 0; i < src.length; i++) {
    const at = step === 1 ? i % qw : (i / qw) | 0;
    let sum = 0;
    if (at >= 3 && at < limit - 3) { // away from the edges: no clamping
      sum = sum + src[i - 3 * step] + src[i - 2 * step] + src[i - step] + src[i] + src[i + step] + src[i + 2 * step] + src[i + 3 * step];
    } else {
      for (let d = -3; d <= 3; d++) sum += src[i + (Math.max(0, Math.min(limit - 1, at + d)) - at) * step];
    }
    out[i] = sum / 7;
  }
  return out;
}

// Box-blurred coverage on the quarter-size grid. Where a plate is solid but its
// surroundings are not, the drum runs short of ink.
function surroundings(plate, width, height, qw, qh, margin) {
  const quarter = new Float32Array(qw * qh);
  for (let y = 0; y < qh; y++) {
    for (let x = 0; x < qw; x++) {
      const px = x * 4 + 2 - margin, py = y * 4 + 2 - margin;
      quarter[y * qw + x] = px < 0 || py < 0 || px >= width || py >= height ? 0 : plate[py * width + px];
    }
  }
  return boxBlur(boxBlur(quarter, qw, 1, qw), qw, qw, qh); // separable: across, then down
}

function thin(mottle, streak, { unevenness, streaks }) {
  const out = new Float32Array(mottle.length);
  for (let i = 0; i < out.length; i++) out[i] = unevenness * mottle[i] + streaks * streak[i];
  return out;
}

/**
 * Print RGBA pixels. Pure: same input, options and seed give the same bytes.
 * @param {{data: Uint8ClampedArray, width: number, height: number}} image
 * @param {object} [options] see DEFAULTS
 * @param {[number, number]} [band] [part, parts]: print only that horizontal slice of the sheet
 *   (the returned height is the slice's), so that workers can share a sheet
 * @returns {{data: Uint8ClampedArray, width: number, height: number}}
 */
export function printPixels(image, options = {}, [part, parts] = [0, 1]) {
  const s = settings(options);
  const { width, height } = image;
  const margin = Math.max(0, Math.round(s.margin_px));
  const W = width + 2 * margin, H = height + 2 * margin;
  const top = Math.floor(H * part / parts), bottom = Math.floor(H * (part + 1) / parts);
  const data = new Uint8ClampedArray(W * (bottom - top) * 4);
  // A band reads plate rows beyond its own: as far as a drum can be shifted and skewed, and as far
  // as the edge-starving blur looks (three quarter-size cells either way).
  const drift = s.misregistration_px + s.misregistration_deg * Math.PI / 180 * W / 2;
  const reach = Math.ceil(Math.max(drift, 4 * 4)) + 4;
  const rows = (y) => Math.max(0, Math.min(height, y - margin));
  const coverage = plates(image, { inks: s.inks, paper: s.paper, opacity: s.opacity, toneMap: s.toneMap }, rows(top - reach), rows(bottom + reach));
  const rand = random(s.seed);
  const blue = s.screen === 'grain' ? blueTile(random(s.seed + 1)) : null;

  const master = s.plate !== null;
  if (master && !s.inks.includes(s.plate)) throw new RangeError(`plate ${s.plate} is not one of the inks`);

  const qw = (W >> 2) + 1, qh = (H >> 2) + 1; // density varies slowly: a quarter-size field is enough
  const layers = s.inks.map((id, index) => {
    const offset = () => (rand() * 2 - 1);
    const dx = offset() * s.misregistration_px, dy = offset() * s.misregistration_px;
    const turn = offset() * s.misregistration_deg * Math.PI / 180;
    const mottle = densityField(rand, qw, qh, Math.max(2, Math.max(W, H) / 56));
    const streak = streakField(rand, qw, qh);
    return {
      id,
      plate: coverage[index],
      k: s.k[index],
      screen: makeScreen(s, index, width, height, blue),
      dx: master ? 0 : dx, dy: master ? 0 : dy, turn: master ? 0 : turn,
      thinning: thin(mottle, streak, s),
      around: !master && s.starve > 0 ? surroundings(coverage[index], width, height, qw, qh, margin) : null,
      speckleX: (rand() * TILE) | 0, speckleY: (rand() * TILE) | 0,
    };
  }).filter((l, i) => (master ? l.id === s.plate : i < s.pulls));

  const pinholes = whiteTile(rand);
  const tooth = valueNoise(rand, TILE, TILE, 3);
  const fibre = valueNoise(rand, TILE, TILE, 11);
  const paperTile = tooth.map((v, i) => (master ? 0 : v * 0.65 + fibre[i] * 0.35 - 0.5));
  const paperLin = master ? [1, 1, 1] : s.paperLin;
  const inkK = master ? [1, 1, 1] : null;
  const encode = Uint8ClampedArray.from({ length: 4097 }, (_, i) => Math.round(255 * toSrgb(i / 4096)));
  const cx = W / 2, cy = H / 2;

  // The sheet is composited a row at a time, one drum after another: everything that depends only
  // on the row or the drum is looked up once, and each small function is optimised early.
  const red = new Float64Array(W), green = new Float64Array(W), blueLight = new Float64Array(W);
  const bare = (y) => {
    const tileRow = (y & WRAP) * TILE;
    const pr = paperLin[0], pg = paperLin[1], pb = paperLin[2];
    for (let x = 0; x < W; x++) {
      const grain = paperTile[tileRow + (x & WRAP)];
      const shade = 1 + s.texture * grain * 2;
      red[x] = pr * shade;
      green[x] = pg * shade;
      blueLight[x] = pb * shade;
    }
  };
  const press = (l, y) => {
    const { plate, screen, thinning, around, turn, dx, speckleX } = l;
    const k = inkK ?? l.k;
    const kr = k[0], kg = k[1], kb = k[2];
    const skew = turn * (y - cy), down = y - margin - l.dy;
    const quarterRow = (y >> 2) * qw, tileRow = (y & WRAP) * TILE, holeRow = ((y + l.speckleY) & WRAP) * TILE;
    for (let x = 0; x < W; x++) {
      // where on this drum's master does sheet pixel (x, y) come from
      const u = x - margin - dx - skew;
      const v = down + turn * (x - cx);
      // nearest plate pixel: the screen supplies the sub-pixel detail, and this is much faster
      const su = u + 0.5, sv = v + 0.5;
      if (su < 0 || sv < 0 || su >= width || sv >= height) continue;
      const px = su | 0, py = sv | 0; // not negative here, so this is floor
      let a = plate[py * width + px];
      if (a < 0.004) continue;
      if (!master) a += s.dotGain * 4 * a * (1 - a);
      if (a > 1) a = 1;
      let ink = screen(a, u, v);
      if (ink === 0) continue;
      if (!master) {
        const quarter = quarterRow + (x >> 2);
        let density = 1 - thinning[quarter];
        const hole = pinholes[holeRow + ((x + speckleX) & WRAP)];
        // ink misses the low spots of the paper, more where the drum is starved
        let miss = hole - paperTile[tileRow + (x & WRAP)] * 0.5;
        if (around !== null) {
          const edge = a - around[quarter];
          if (edge > 0) { density -= s.starve * edge * hole; miss += s.starve * edge; }
        }
        if (miss > 0.86) density -= s.speckle * (miss - 0.86) * 5;
        density -= s.speckle * 0.12 * (hole - 0.5);
        ink *= density < 0 ? 0 : density > 1 ? 1 : density;
      }
      red[x] *= 1 - ink * kr;
      green[x] *= 1 - ink * kg;
      blueLight[x] *= 1 - ink * kb;
    }
  };
  const develop = (y) => {
    for (let x = 0, i = (y - top) * W * 4; x < W; x++, i += 4) {
      data[i] = encode[(Math.min(1, red[x]) * 4096 + 0.5) | 0];
      data[i + 1] = encode[(Math.min(1, green[x]) * 4096 + 0.5) | 0];
      data[i + 2] = encode[(Math.min(1, blueLight[x]) * 4096 + 0.5) | 0];
      data[i + 3] = 255;
    }
  };
  for (let y = top; y < bottom; y++) {
    bare(y);
    for (let n = 0; n < layers.length; n++) press(layers[n], y);
    develop(y);
  }
  return { data, width: W, height: bottom - top };
}

// ---------- DOM ----------
function makeCanvas(width, height) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  return canvas;
}

/** Turn a File/Blob, URL, SVG element or SVG markup into something printRiso() accepts. */
export async function loadSource(input) {
  let url = input;
  if (typeof SVGElement !== 'undefined' && input instanceof SVGElement) input = new XMLSerializer().serializeToString(input);
  if (typeof input === 'string' && input.trimStart().startsWith('<')) input = new Blob([input], { type: 'image/svg+xml' });
  if (input instanceof Blob) url = URL.createObjectURL(input);
  else url = input;
  const img = new Image();
  img.crossOrigin = 'anonymous';
  img.src = url;
  try {
    await img.decode();
  } catch (cause) {
    throw new Error('could not decode that image', { cause });
  } finally {
    if (input instanceof Blob) URL.revokeObjectURL(url);
  }
  return img;
}

/** RGBA pixels of a drawable (img, canvas, ImageBitmap, video frame) or ImageData, long side capped. */
export function readPixels(source, maxSide_px = 4096) {
  if (source?.data && source.width) {
    const c = makeCanvas(source.width, source.height);
    c.getContext('2d').putImageData(source, 0, 0);
    source = c;
  }
  const w = source.naturalWidth || source.videoWidth || source.width;
  const h = source.naturalHeight || source.videoHeight || source.height;
  if (!(w > 0 && h > 0)) throw new RangeError('source has no size (not loaded yet, or an SVG without width and height)');
  const scale = Math.min(1, maxSide_px / Math.max(w, h));
  const canvas = makeCanvas(Math.max(1, Math.round(w * scale)), Math.max(1, Math.round(h * scale)));
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  ctx.fillStyle = '#fff';
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
  return ctx.getImageData(0, 0, canvas.width, canvas.height);
}

/**
 * Print a loaded image-like source and return a new canvas. Options: see DEFAULTS, plus maxSide_px
 * (default 4096, larger sources are scaled down). For files, URLs or SVG, await loadSource() first.
 */
export function printRiso(source, options = {}) {
  return toCanvas(printPixels(readPixels(source, options.maxSide_px), options));
}

// ---------- worker ----------
let worker = null;
let running = null;
const waiting = [];

function pump() {
  if (running || !waiting.length) return;
  running = waiting.shift();
  if (!worker) {
    worker = new Worker(new URL('./riso-worker.js', import.meta.url), { type: 'module' });
    worker.onmessage = ({ data }) => {
      if (data.error) running.reject(Object.assign(new Error(data.error.message), { name: data.error.name }));
      else running.resolve(data.result);
      running = null;
      pump();
    };
    worker.onerror = (event) => {
      running.reject(new Error(`riso worker failed: ${event.message ?? 'could not load'}`));
      stopWorker();
    };
  }
  try {
    worker.postMessage({ task: running.task, args: running.args });
  } catch (error) { // an argument that cannot be cloned: fail this job, not every job after it
    running.reject(error);
    running = null;
    pump();
  }
}
function stopWorker() {
  worker.terminate();
  worker = null;
  running = null;
  pump();
}

/**
 * Run 'printPixels', 'suggestInks' or 'reconstructionError' off the main thread, one job at a
 * time. Aborting a running job kills the worker (there is no other way to stop a busy one), so
 * the next job starts with cold caches.
 */
export function runInWorker(task, args, { signal } = {}) {
  return new Promise((resolve, reject) => {
    signal?.throwIfAborted();
    const settle = (done) => (value) => { signal?.removeEventListener('abort', abort); done(value); };
    const job = { task, args, resolve: settle(resolve), reject: settle(reject) };
    const abort = () => {
      job.reject(signal.reason);
      if (running === job) stopWorker();
      else waiting.splice(waiting.indexOf(job), 1);
    };
    signal?.addEventListener('abort', abort, { once: true });
    waiting.push(job);
    pump();
  });
}

function toCanvas({ data, width, height }) {
  const canvas = makeCanvas(width, height);
  canvas.getContext('2d').putImageData(new ImageData(data, width, height), 0, 0);
  return canvas;
}

/** printRiso() without blocking the page. Pass an AbortSignal to drop a stale render. */
export async function printRisoAsync(source, { signal: inline, ...options } = {}, { signal = inline } = {}) {
  const image = readPixels(source, options.maxSide_px);
  return toCanvas(await runInWorker('printPixels', [image, options], { signal }));
}
