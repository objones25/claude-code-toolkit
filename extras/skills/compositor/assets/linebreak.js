// Total-fit line breaking after D. E. Knuth and M. F. Plass, "Breaking Paragraphs into Lines",
// Software: Practice and Experience 11 (1981) 1119-1184. See research.md for what follows the
// paper and what follows TeX.
//
// Contents
//   DEFAULTS (every price)
//   the dynamic programme: prepare (line measures and costs), solve, offer
//   entry points: breakLines, evaluate, gapPositions, findRivers, setParagraph

export const DEFAULTS = {
  tolerance: 10, // largest adjustment ratio tried first; badness is 100|r|^3
  linePenalty: 1, // the "1 +" of the paper's demerit formula
  fitnessDemerits: 3000, // paper's gamma
  // Paper's alpha is 3000. These three outweigh any line within tolerance (about 1e10 at r = 10),
  // so each rule is broken only when the paragraph cannot be set without breaking it.
  flaggedDemerits: 1e11,
  finalHyphenDemerits: 1e11, // hyphen at the end of the next-to-last line
  widowDemerits: 1e11,
  riverDemerits: 0, // per space that stacks three or more lines deep; setParagraph sets it
  minLastChars: 0,
  expansion: 0, // largest letterspacing as a fraction of a line's glyph width
  looseness: 0,
  mode: 'justify', // or 'ragged': spaces stay natural and line lengths are costed
  // For ragged mode. Demerits add up linearly; ragDemerits is per (shortfall / measure)^2.
  ragDemerits: 2000,
  shortWordDemerits: 25, // a word of one or two characters left at a line's end
  wedgeDemerits: 20, // third line in a run of lines each longer, or each shorter, than the last
  hyphenDemerits: 250, // the price of a line about 65% full
};
const FORCED = -10000;
const EPS = 1e-9;
const OVERFULL = 1e14;
// Ways of reaching one break kept when rivers are costed. 3, 6 and 12 gave the same settings.
const STATES_PER_BREAK = 4;

function prepare(items, width, options) {
  const o = { ...DEFAULTS, ...options };
  const rag = o.mode !== 'justify';
  const n = items.length;
  const sum = { w: [0], y: [0], z: [0], e: [0], box: [0], chars: [0], inf: [0] };
  let hangMax = 0;
  for (const it of items) {
    const box = it.t === 'box';
    const glue = it.t === 'glue';
    const inf = glue && it.y === Infinity;
    sum.w.push(sum.w.at(-1) + (box || glue ? it.w : 0));
    sum.y.push(sum.y.at(-1) + (glue && !inf ? it.y : 0));
    sum.z.push(sum.z.at(-1) + (glue ? it.z : 0));
    sum.box.push(sum.box.at(-1) + (box && !it.indent ? it.w : 0));
    sum.e.push(sum.box.at(-1) * o.expansion);
    sum.chars.push(sum.chars.at(-1) + (box ? it.chars : 0));
    sum.inf.push(sum.inf.at(-1) + (inf ? 1 : 0));
    hangMax = Math.max(hangMax, it.pr ?? 0);
  }
  const widthOf = typeof width === 'function' ? width : () => width;

  const forced = (i) => items[i].t === 'pen' && items[i].p <= FORCED;
  const startAfter = (b) => {
    let i = b + 1;
    while (i < n && (items[i].t === 'glue' || (items[i].t === 'pen' && items[i].p > FORCED))) i++;
    return i;
  };
  const legal = (i) =>
    items[i].t === 'pen'
      ? items[i].p < 10000
      // Not at a non-breaking space, nor at the finishing glue: that would add an empty last line.
      : items[i].t === 'glue' && !items[i].nobreak && items[i].y !== Infinity && items[i - 1]?.t === 'box';

  /** A ragged line: natural spacing, so it only fits or does not. */
  function measureRag(from, b, lineNo) {
    const start = from < 0 ? 0 : startAfter(from);
    const at = items[b];
    const pen = at.t === 'pen';
    const L = items[start]?.pl ?? 0;
    const natural = sum.w[b] - sum.w[start] + (pen ? at.w : 0);
    const target = widthOf(lineNo) + L;
    const excess = Math.max(0, natural - target);
    return {
      from, start, end: b, r: 0, track: 0, natural, target, L, R: 0,
      overfull: excess > EPS, excess, beyond: excess, badness: 0, fitness: 1,
      flagged: pen && !!at.hyphen, // a dash already in the text is not a hyphenation
      chars: sum.chars[b] - sum.chars[start],
    };
  }

  /** Characters of the word that ends at item `b`. */
  function wordBefore(b) {
    let chars = 0;
    for (let i = b - 1; i >= 0 && items[i].t !== 'glue'; i--) chars += items[i].chars ?? 0;
    return chars;
  }

  function costRag(line, prev) {
    const last = prev.m ?? prev;
    line.before = last.natural;
    if (line.overfull) return OVERFULL + line.excess;
    const final = line.end === n - 1;
    const width = line.target - line.L;
    let d = o.linePenalty;
    // The last line may be any length.
    if (!final) d += o.ragDemerits * ((line.target - line.natural) / width) ** 2;
    if (line.flagged) d += o.hyphenDemerits + (prev.flagged ? o.flaggedDemerits : 0);
    if (items[line.end].t === 'glue' && wordBefore(line.end) <= 2) d += o.shortWordDemerits;
    if (!final && last.before !== undefined) {
      const [one, two] = [last.natural - last.before, line.natural - last.natural];
      if (one * two > 0 && Math.min(Math.abs(one), Math.abs(two)) > width / 100) d += o.wedgeDemerits;
    }
    if (final && line.from >= 0) {
      if (line.chars < o.minLastChars) d += o.widowDemerits;
      if (prev.flagged) d += o.finalHyphenDemerits;
    }
    return d;
  }

  /** The line that runs from the break at `from` (-1: paragraph start) to the break at `b`. */
  function measure(from, b, lineNo) {
    const start = from < 0 ? 0 : startAfter(from);
    const at = items[b];
    const pen = at.t === 'pen';
    const L = items[start]?.pl ?? 0;
    const R = (pen ? (at.w || at.pr ? at.pr : items[b - 1]?.pr) : items[b - 1]?.pr) ?? 0;
    const natural = sum.w[b] - sum.w[start] + (pen ? at.w : 0);
    const target = widthOf(lineNo) + L + R;
    const short = target - natural;
    // (A forced end with nothing before it, as between two <br>s, has no glue of its own left.)
    const infinite = sum.inf[b] > sum.inf[start] || forced(b);
    let r = 0;
    let track = 0;
    const can = short > 0 ? sum.y[b] - sum.y[start] : sum.z[b] - sum.z[start];
    const e = sum.e[b] - sum.e[start];
    if (Math.abs(short) > EPS && !(short > 0 && infinite)) {
      // Letterspacing takes up only what the word spaces cannot (|r| > 1).
      if (e > 0 && Math.abs(short) > can) track = Math.sign(short) * Math.min(e, Math.abs(short) - can);
      const rest = short - track;
      r = Math.abs(rest) <= EPS ? 0 : can > 0 ? rest / can : Math.sign(rest) * Infinity;
    }
    const overfull = r < -1 - EPS;
    const excess = overfull ? natural + track - (sum.z[b] - sum.z[start]) - target : 0;
    // How far past the measure even the tightest setting is, ignoring where this line happens to end.
    const beyond = natural - (sum.z[b] - sum.z[start]) - e - L - widthOf(lineNo);
    return {
      from, start, end: b, r, track, natural, target, L, R, overfull, excess, beyond,
      badness: 100 * Math.min(Math.abs(r), 1000) ** 3 + (track ? (50 * Math.abs(track)) / e : 0),
      fitness: r < -0.5 ? 0 : r <= 0.5 ? 1 : r <= 1 ? 2 : 3,
      flagged: pen && !!at.flagged,
      chars: sum.chars[b] - sum.chars[start],
    };
  }

  /** Spaces of `line`, each with how many lines deep the column of spaces ending in it is. */
  function stack(line, above) {
    let rivers = 0;
    const gaps = gapsOf(items, line);
    for (const g of gaps) {
      g.depth = 1;
      for (const a of above) if (g.x0 < a.x1 && a.x0 < g.x1 && a.depth >= g.depth) g.depth = a.depth + 1;
      if (g.depth >= 3) rivers++;
    }
    line.gaps = gaps;
    return rivers;
  }

  /** Demerits of `line` when the line before it was `prev` (paper's formula plus extras). */
  function cost(line, prev) {
    const at = items[line.end];
    const p = at.t === 'pen' ? at.p : 0;
    const base = o.linePenalty + line.badness;
    let d = p >= 0 ? (base + p) ** 2 : p > FORCED ? base ** 2 - p ** 2 : base ** 2;
    if (line.overfull) d = OVERFULL + line.excess;
    if (line.flagged && prev.flagged) d += o.flaggedDemerits;
    if (Math.abs(line.fitness - prev.fitness) > 1) d += o.fitnessDemerits;
    if (line.end === n - 1) {
      if (prev.flagged) d += o.finalHyphenDemerits;
      if (line.chars < o.minLastChars && line.from >= 0) d += o.widowDemerits;
    }
    if (o.riverDemerits && !line.overfull) d += o.riverDemerits * stack(line, prev.gaps ?? prev.m?.gaps ?? []);
    return d;
  }

  return {
    o, n, legal, forced, hangMax,
    measure: rag ? measureRag : measure,
    cost: rag ? costRag : cost,
    // Rivers and rag shape look two lines back, so ways of reaching a break differ by the one before.
    history: rag || o.riverDemerits > 0,
    byLine: o.looseness !== 0 || typeof width === 'function',
  };
}

const ORIGIN = { pos: -1, line: 0, fitness: 1, flagged: false, demerits: 0, prev: null };

function solve(p, tolerance, emergency) {
  const { o, n, measure, cost } = p;
  let active = [ORIGIN];
  for (let b = 0; b < n; b++) {
    if (!p.legal(b)) continue;
    const forced = p.forced(b);
    const best = new Map(); // fitness class (and line number) -> cheapest way to end a line here
    const stay = [];
    let lastDropped = null;
    for (const a of active) {
      const line = measure(a.pos, b, a.line);
      const drop = forced || (line.overfull && line.beyond > p.hangMax);
      if (drop) {
        // Kept in case nothing fits: the least overfull line, then the cheapest way to it.
        const less = lastDropped && (line.excess - lastDropped.line.excess || a.demerits - lastDropped.node.demerits);
        if (!lastDropped || less < 0) lastDropped = { node: a, line };
      } else stay.push(a);
      if (!line.overfull && line.r <= tolerance) offer(best, a, line, a.demerits + cost(line, a), p);
    }
    if (!stay.length && !best.size && emergency && lastDropped) {
      // TeX's last pass: never lose the paragraph; take an overfull or very loose line instead.
      const { node, line } = lastDropped;
      offer(best, node, line, node.demerits + cost(line, node), p);
    }
    active = stay;
    let least = Infinity;
    for (const c of best.values()) least = Math.min(least, c.demerits);
    // A class that is worse by more than gamma can never be part of the optimum (paper, p. 1155).
    if (o.looseness) {
      // A way that is dearer now may be the only one with the line count asked for.
      active.push(...best.values());
    } else if (p.history) {
      const near = [...best.values()].filter((c) => c.demerits <= least + o.fitnessDemerits + o.riverDemerits);
      active.push(...near.sort((x, y) => x.demerits - y.demerits).slice(0, STATES_PER_BREAK));
    } else {
      for (const c of best.values()) if (c.demerits <= least + o.fitnessDemerits) active.push(c);
    }
    if (!active.length) return null;
  }
  const done = active.filter((a) => a.pos === n - 1);
  if (!done.length) return null;
  let chosen = done.reduce((x, y) => (y.demerits < x.demerits ? y : x));
  if (o.looseness) {
    const want = chosen.line + o.looseness;
    chosen = done.reduce((x, y) => {
      const dx = Math.abs(x.line - want);
      const dy = Math.abs(y.line - want);
      return dy < dx || (dy === dx && y.demerits < x.demerits) ? y : x;
    });
  }
  const lines = [];
  for (let node = chosen; node.prev; node = node.prev) lines.push({ ...node.m, demerits: node.demerits - node.prev.demerits });
  lines.reverse();
  return { lines, breaks: lines.map((l) => l.end), demerits: chosen.demerits };
}

function offer(best, a, line, demerits, p) {
  let key = p.byLine ? `${line.fitness}:${a.line}` : line.fitness;
  if (p.history) key = `${key}:${a.pos}`;
  const held = best.get(key);
  if (!held || demerits < held.demerits) {
    best.set(key, { pos: line.end, line: a.line + 1, fitness: line.fitness, flagged: line.flagged, demerits, prev: a, m: line });
  }
}

/** Optimum breaks for the paragraph. Always returns a setting; `overfull` marks lines that do not fit. */
export function breakLines(items, width, options) {
  const p = prepare(items, width, options);
  return solve(p, p.o.tolerance, false) ?? solve(p, Infinity, false) ?? solve(p, Infinity, true);
}

/** Scores a given list of breaks with the same measure and demerits the breaker uses. */
export function evaluate(items, width, breaks, options) {
  const p = prepare(items, width, options);
  let prev = ORIGIN;
  let demerits = 0;
  const lines = breaks.map((b, i) => {
    const line = p.measure(i ? breaks[i - 1] : -1, b, i);
    line.demerits = p.cost(line, prev);
    demerits += line.demerits;
    prev = line;
    return line;
  });
  return { lines, breaks, demerits };
}

/** Where each word space of a line falls, measured from the column's left edge. */
function gapsOf(items, line) {
  let boxes = 0;
  if (line.track) {
    for (let i = line.start; i < line.end; i++) if (items[i].t === 'box' && !items[i].indent) boxes += items[i].w;
  }
  const scale = boxes ? 1 + line.track / boxes : 1;
  const gaps = [];
  let x = -line.L;
  for (let i = line.start; i < line.end; i++) {
    const it = items[i];
    if (it.t === 'box') x += it.indent ? it.w : it.w * scale;
    else if (it.t === 'glue' && it.y !== Infinity) {
      const w = it.w + line.r * (line.r > 0 ? it.y : it.z);
      gaps.push({ x0: x, x1: x + w });
      x += w;
    }
  }
  return gaps;
}

export const gapPositions = (items, lines) => lines.map((line) => gapsOf(items, line));

/**
 * A river: word spaces that overlap horizontally on `minLines` or more consecutive lines.
 * Takes [[{x0, x1}]] per line and returns each river as its chain of {line, x0, x1}.
 */
export function findRivers(lineGaps, minLines = 3) {
  const rivers = [];
  let open = [];
  lineGaps.forEach((gaps, line) => {
    const extended = new Set();
    const next = gaps.map((g) => {
      let chain = null;
      for (const c of open) {
        const last = c.at(-1);
        if (g.x0 < last.x1 && last.x0 < g.x1) {
          extended.add(c);
          if (!chain || c.length > chain.length) chain = c;
        }
      }
      return [...(chain ?? []), { line, x0: g.x0, x1: g.x1 }];
    });
    for (const c of open) if (!extended.has(c) && c.length >= minLines) rivers.push(c);
    open = next;
  });
  return rivers.concat(open.filter((c) => c.length >= minLines));
}

/**
 * breakLines with rivers costed: each space that sits under two others adds riverDemerits. Total fit
 * is no longer exact, since a third line depends on more than the break before it.
 */
export function setParagraph(items, width, options) {
  if (options?.mode && options.mode !== 'justify') return { ...breakLines(items, width, { ...options, expansion: 0 }), rivers: [] };
  const set = breakLines(items, width, { riverDemerits: 200000, ...options });
  return { ...set, rivers: findRivers(gapPositions(items, set.lines)) };
}
