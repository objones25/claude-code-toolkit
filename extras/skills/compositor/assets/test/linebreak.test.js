// Contents: hand-checked cases; properties and brute force; hyphenation and protrusion items; rivers; ragged; regressions.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { breakLines, evaluate, findRivers, setParagraph, gapPositions } from '../linebreak.js';
import { buildItems } from '../items.js';
import { createHyphenator } from '../hyphen.js';
import { patterns, exceptions } from '../patterns-en-us.js';

const hyphenate = createHyphenator(patterns, exceptions);
const box = (w) => ({ t: 'box', w, chars: w, pl: 0, pr: 0 });
const glue = (w, y, z) => ({ t: 'glue', w, y, z });
const end = () => [glue(0, Infinity, 0), { t: 'pen', w: 0, p: -10000 }];
const words = (widths, y = 1, z = 0) => [...widths.flatMap((w, i) => (i ? [glue(1, y, z), box(w)] : [box(w)])), ...end()];
/** widths of the boxes on each line */
const shape = (items, lines) => lines.map((l) => items.slice(l.start, l.end).filter((i) => i.t === 'box').map((i) => i.w));
const plain = { fitnessDemerits: 3000 };

test('perfect fit: two lines, r = 0, one demerit each (paper formula with line penalty 1)', () => {
  const items = words([3, 3, 3, 3]);
  const set = breakLines(items, 7, plain);
  assert.deepEqual(shape(items, set.lines), [[3, 3], [3, 3]]);
  assert.deepEqual(set.lines.map((l) => l.r), [0, 0]);
  assert.equal(set.demerits, 2);
});

test('hand-checked: a shrunk last line beats two loose lines', () => {
  // [4 2 1] r=0 then [5 4] r=-1: 1 + 101^2 = 10202, against 101^2*2+1 = 20403 the other way.
  const items = words([4, 2, 1, 5, 4], 2, 1);
  const set = breakLines(items, 9, plain);
  assert.deepEqual(shape(items, set.lines), [[4, 2, 1], [5, 4]]);
  assert.equal(set.demerits, 10202);
});

test('hand-checked: total fit looks ahead where first fit strands a long word', () => {
  const items = words([3, 3, 1, 7, 3]);
  const set = breakLines(items, 10, plain);
  assert.deepEqual(shape(items, set.lines), [[3, 3], [1, 7], [3]]);
  assert.deepEqual(set.lines.map((l) => l.r), [3, 1, 0]);
});

test('fitness classes: adjacent contrasting lines cost extra', () => {
  const items = words([4, 2, 1, 5, 4], 2, 1);
  const { breaks } = breakLines(items, 9, plain);
  assert.equal(evaluate(items, 9, breaks, { fitnessDemerits: 0 }).demerits, 10202);
  assert.deepEqual(breakLines(items, 9, plain).lines.map((l) => l.fitness), [1, 0]);
});

test('looseness asks for one line more', () => {
  const items = words([2, 2, 2, 2, 2, 2, 2, 2, 2, 2], 3, 0.5);
  const base = breakLines(items, 14).lines.length;
  assert.equal(breakLines(items, 14, { looseness: 1 }).lines.length, base + 1);
});

test('an unbreakable word wider than the line is set overfull, not lost', () => {
  const items = words([3, 30, 3]);
  const set = breakLines(items, 10);
  assert.deepEqual(shape(items, set.lines).flat(), [3, 30, 3]);
  assert.ok(set.lines.some((l) => l.overfull));
});

test('expansion is used only when word spaces alone are out of range', () => {
  const calm = breakLines(words([3, 3, 3, 3]), 7, { expansion: 0.02 });
  assert.deepEqual(calm.lines.map((l) => l.track), [0, 0]);
  const loose = words([30, 30, 60, 30]);
  const set = breakLines(loose, 63, { expansion: 0.02 });
  assert.ok(set.lines[0].track > 0 && set.lines[0].track <= 0.02 * 60 + 1e-9);
});

// Seeded generator so a failure reproduces.
const rng = (seed) => () => ((seed = (seed * 48271) % 2147483647) / 2147483647);
const VOCAB = 'a of the to and book type page letter printing beautiful hyphenation arrangement consideration necessarily “quoted,” legibility well-made Oxford. However; typographical—indeed illegibility'.split(' ');
const measure = (s) => s.length;
function randomText(random) {
  return Array.from({ length: 5 + Math.floor(random() * 80) }, () => VOCAB[Math.floor(random() * VOCAB.length)]).join(' ');
}
const itemsFor = (text) => buildItems([{ text }], { measure, hyphenate, protrusion: false });

function greedy(items, width) {
  const breaks = [];
  let start = 0, w = 0, last = -1;
  for (let i = 0; i < items.length; i++) {
    const it = items[i];
    const legal = (it.t === 'glue' && items[i - 1]?.t === 'box') || (it.t === 'pen' && it.p < 10000);
    if (legal) {
      const natural = w + (it.t === 'pen' ? it.w : 0);
      if (natural > width && last >= 0) {
        breaks.push(last);
        i = last; start = last + 1; w = 0; last = -1;
        continue;
      }
      last = i;
      if (it.t === 'pen' && it.p <= -10000) { breaks.push(i); break; }
    }
    if (it.t === 'box' || (it.t === 'glue' && i > start && items.slice(start, i).some((x) => x.t === 'box'))) w += it.w;
  }
  return breaks;
}

test('property: every random paragraph fits, beats greedy, and keeps its text', () => {
  const random = rng(7);
  for (let n = 0; n < 300; n++) {
    const text = randomText(random);
    const width = 25 + Math.floor(random() * 50);
    const items = itemsFor(text);
    const opts = { tolerance: Infinity };
    const set = breakLines(items, width, opts);
    const first = evaluate(items, width, greedy(items, width), opts);
    assert.ok(set.demerits <= first.demerits + 1e-6, `#${n} ${set.demerits} > ${first.demerits}`);
    for (const l of set.lines) {
      assert.ok(!l.overfull && l.r >= -1 - 1e-9, `#${n} overfull line r=${l.r}`);
    }
    const out = items.filter((i) => i.t === 'box').map((i) => text.slice(i.start, i.end)).join('');
    assert.equal(out, text.replaceAll(' ', ''));
  }
});

test('property: matches brute force on small paragraphs', () => {
  const random = rng(11);
  for (let n = 0; n < 200; n++) {
    const items = words(Array.from({ length: 2 + Math.floor(random() * 9) }, () => 1 + Math.floor(random() * 6)), 2, 0.5);
    const glues = items.flatMap((it, i) => (it.t === 'glue' && items[i - 1].t === 'box' && it.y !== Infinity ? [i] : []));
    let best = Infinity;
    for (let mask = 0; mask < 1 << glues.length; mask++) {
      const breaks = [...glues.filter((_, i) => mask & (1 << i)), items.length - 1];
      const e = evaluate(items, 12, breaks, {});
      if (e.lines.every((l) => !l.overfull)) best = Math.min(best, e.demerits);
    }
    if (best < Infinity) assert.equal(breakLines(items, 12, { tolerance: Infinity }).demerits, best, `#${n}`);
  }
});

test('no two consecutive hyphenated lines, and none leading into the last line', () => {
  const random = rng(3);
  let hyphenated = 0;
  for (let n = 0; n < 200; n++) {
    const items = itemsFor(randomText(random));
    const { lines } = breakLines(items, 30 + Math.floor(random() * 30));
    lines.forEach((l, i) => {
      hyphenated += l.flagged;
      assert.ok(!(l.flagged && lines[i - 1]?.flagged), `#${n} stacked hyphens`);
    });
    assert.ok(!lines.at(-2)?.flagged, `#${n} hyphen into last line`);
  }
  assert.ok(hyphenated > 50, 'the test must actually exercise hyphenation');
});

test('the last line holds at least minLastChars characters', () => {
  const items = itemsFor('aaaa bbbb cccc dddd eeee f');
  const text = (set) => set.lines.at(-1);
  assert.equal(text(breakLines(items, 24)).chars, 1);
  assert.ok(text(breakLines(items, 24, { minLastChars: 6 })).chars >= 6);
});

test('buildItems: explicit hyphens and dashes allow a break, patterns leave compounds alone', () => {
  const items = itemsFor('well-made typographical—indeed');
  const pens = items.filter((i) => i.t === 'pen' && i.p > -10000);
  assert.ok(pens.some((p) => p.w === 0), 'zero-width break after the explicit hyphen');
  assert.equal(items.filter((i) => i.t === 'box')[0].end, 5);
});

test('buildItems: no hyphenation for other languages or unhyphenatable runs', () => {
  for (const run of [{ lang: 'de' }, { noHyphen: true }]) {
    const items = buildItems([{ text: 'representation', ...run }], { measure, hyphenate, protrusion: false });
    assert.equal(items.filter((i) => i.t === 'box').length, 1);
  }
});

test('buildItems: a word split across inline elements still hyphenates as one word', () => {
  const items = buildItems([{ text: 'repre' }, { text: 'sentation next' }], { measure, hyphenate, protrusion: false });
  const boxes = items.filter((i) => i.t === 'box');
  assert.equal(boxes.map((b) => [{ 0: 'repre', 1: 'sentation next' }[b.run].slice(b.start, b.end)]).join(''), 'representationnext');
});

test('an empty line between two forced breaks does not swamp the demerits', () => {
  const items = buildItems([{ text: 'one two' }, { br: true }, { br: true }, { text: 'three' }], { measure, hyphenate });
  const set = breakLines(items, 20);
  assert.equal(set.lines.length, 3);
  assert.ok(set.demerits < 100, String(set.demerits));
});

test('protrusion uses the EB Garamond table, as a fraction of the character width', () => {
  const items = buildItems([{ text: '“Or.' }], { measure: (s) => s.length * 10, hyphenate, protrusion: true });
  const b = items.filter((i) => i.t === 'box');
  assert.equal(b[0].pl, 3); // quotedblleft left 300/1000 of 10
  assert.equal(b.at(-1).pr, 6); // full stop right 600/1000 of 10
});

test('rivers: overlapping spaces on three lines are one river, two lines are not', () => {
  const gap = (x) => ({ x0: x, x1: x + 4 });
  assert.equal(findRivers([[gap(10)], [gap(12)], [gap(14)], [gap(80)]]).length, 1);
  assert.equal(findRivers([[gap(10)], [gap(12)], [gap(80)], [gap(14)]]).length, 0);
});

test('setParagraph trades demerits to break up a river', () => {
  const random = rng(5);
  let before = 0, after = 0;
  for (let n = 0; n < 150; n++) {
    const items = itemsFor(randomText(random));
    before += setParagraph(items, 40, { riverDemerits: 0 }).rivers.length;
    after += setParagraph(items, 40).rivers.length;
  }
  assert.ok(before > 0 && after < before, `${after} rivers, ${before} without the penalty`);
});

test('the pairwise river term in the breaker forms fewer rivers than the breaker without it', () => {
  const random = rng(5);
  let without = 0, within = 0;
  for (let n = 0; n < 150; n++) {
    const items = itemsFor(randomText(random));
    const rivers = (o) => findRivers(gapPositions(items, breakLines(items, 40, o).lines)).length;
    without += rivers({ riverDemerits: 0 });
    within += rivers({ riverDemerits: 50000 });
  }
  assert.ok(without > 0 && within < without, `${within} with the term, ${without} without`);
});

// ---- ragged setting ----

/** Lengths, end words and hyphens of lines, from any list of breaks. */
function shapeOf(items, width, breaks) {
  return breaks.map((b, i) => {
    let start = i ? breaks[i - 1] + 1 : 0;
    while (items[start] && items[start].t !== 'box') start++;
    let length = 0, chars = 0, endChars = 0;
    for (let k = start; k < b; k++) {
      const it = items[k];
      if (it.t === 'box') { length += it.w; chars += it.chars; endChars += it.chars; }
      if (it.t === 'glue') { length += it.w; endChars = 0; }
    }
    if (items[b].t === 'pen') length += items[b].w;
    return { length, chars, endsShort: items[b].t === 'glue' && i < breaks.length - 1 && endChars <= 2, hyphen: !!items[b].hyphen };
  });
}
function ragStats(sets, width) {
  let square = 0, lines = 0, short = 0, wedges = 0, hyphens = 0;
  for (const set of sets) {
    const body = set.slice(0, -1);
    for (const l of body) { square += ((width - l.length) / width) ** 2; short += l.endsShort; hyphens += l.hyphen; }
    lines += body.length;
    for (let i = 2; i < body.length; i++) {
      const [a, b, c] = [body[i - 2].length, body[i - 1].length, body[i].length];
      wedges += Math.abs(b - a) > 1 && Math.abs(c - b) > 1 && Math.sign(b - a) === Math.sign(c - b);
    }
  }
  return { variance: square / lines, short, wedges, hyphens, lines };
}

test('ragged: evener than first fit, fewer short words at line ends, fewer wedges, rarely hyphenated', () => {
  const random = rng(21);
  const ours = [], first = [];
  for (let n = 0; n < 300; n++) {
    const text = randomText(random);
    const items = itemsFor(text);
    const set = breakLines(items, 40, { mode: 'ragged' });
    assert.ok(set.lines.every((l) => l.r === 0 && l.track === 0 && !l.overfull), `#${n} spaces must stay natural`);
    ours.push(shapeOf(items, 40, set.breaks));
    // The browser's rag: first fit, with no hyphenation of its own.
    const native = buildItems([{ text }], { measure, hyphenate: () => [], protrusion: false });
    first.push(shapeOf(native, 40, greedy(native, 40)));
  }
  const [a, b] = [ragStats(ours, 40), ragStats(first, 40)];
  assert.ok(a.variance < b.variance, `variance ${a.variance} against ${b.variance}`);
  assert.ok(a.short < b.short / 2, `short ends ${a.short} against ${b.short}`);
  assert.ok(a.wedges < b.wedges, `wedges ${a.wedges} against ${b.wedges}`);
  assert.ok(a.hyphens < a.lines * 0.05, `${a.hyphens} hyphens in ${a.lines} lines`);
});

test('ragged: hyphenates only when the line would otherwise be very short', () => {
  const lines = (text, width) => {
    const items = itemsFor(text);
    return breakLines(items, width, { mode: 'ragged' }).lines;
  };
  assert.ok(lines('a representation', 12)[0].flagged, '"a" alone would leave the line nearly empty');
  assert.ok(!lines('seven words representation', 17)[0].flagged, 'a slightly short line is left short');
});

// ---- found by review ----

test('the finishing glue is not a break: no setting ends on an empty line', () => {
  const random = rng(1);
  for (let n = 0; n < 500; n++) {
    const items = itemsFor(randomText(random));
    const { lines } = setParagraph(items, 30 + Math.floor(random() * 50));
    assert.ok(lines.at(-1).chars > 0, `#${n} empty last line`);
  }
});

test('fitness demerits are charged when neighbouring lines differ by more than one class', () => {
  const items = words([4, 4, 2, 2, 4, 4], 2, 1);
  const cost = (o) => evaluate(items, 9, [3, 7, items.length - 1], o).demerits; // classes 1, 3, 1
  assert.equal(cost({}) - cost({ fitnessDemerits: 0 }), 6000);
});

test('a line is not given up while a later break could still hang far enough to fit', () => {
  const items = [box(11), { t: 'pen', w: 0, p: 50 }, { ...box(1), pr: 3 }, glue(1, 1, 0), box(5), ...end()];
  assert.ok(breakLines(items, 10).lines.every((l) => !l.overfull));
});

test('an unbreakable word takes a line to itself when the words around it can go elsewhere', () => {
  const items = words([2, 2, 2, 2, 30, 4]);
  for (const mode of ['justify', 'ragged']) {
    assert.deepEqual(shape(items, breakLines(items, 12, { mode }).lines).find((l) => l.includes(30)), [30], mode);
  }
});

test('looseness reaches the line count brute force reaches, at the least demerits', () => {
  const random = rng(99);
  for (let n = 0; n < 150; n++) {
    const items = words(Array.from({ length: 4 + Math.floor(random() * 8) }, () => 1 + Math.floor(random() * 6)), 3, 1);
    const places = items.flatMap((it, i) => (it.t === 'glue' && items[i - 1].t === 'box' && it.y !== Infinity ? [i] : []));
    const fits = [];
    for (let mask = 0; mask < 1 << places.length; mask++) {
      const e = evaluate(items, 12, [...places.filter((_, i) => mask & (1 << i)), items.length - 1]);
      if (e.lines.every((l) => !l.overfull && l.r <= 10)) fits.push(e);
    }
    if (!fits.length) continue;
    const best = fits.reduce((a, b) => (b.demerits < a.demerits ? b : a));
    for (const looseness of [1, -1]) {
      const want = best.breaks.length + looseness;
      const off = (e) => Math.abs(e.breaks.length - want);
      const ideal = fits.reduce((a, b) => (off(b) < off(a) || (off(b) === off(a) && b.demerits < a.demerits) ? b : a));
      const got = breakLines(items, 12, { looseness });
      assert.deepEqual([got.lines.length, got.demerits], [ideal.breaks.length, ideal.demerits], `#${n} looseness ${looseness}`);
    }
  }
});

test('a non-breaking space stretches like a space and is never a break', () => {
  const text = 'paid 10 000 km at 5 p.m. to'.replaceAll(/(?<=10|5) /g, '\u00a0');
  const items = buildItems([{ text }], { measure, hyphenate: () => [], protrusion: false });
  const glues = items.filter((i) => i.t === 'glue' && i.y !== Infinity);
  assert.equal(glues.length, 7);
  assert.equal(glues.filter((g) => g.nobreak).length, 2);
  for (let width = 6; width < 30; width++) {
    for (const b of breakLines(items, width).breaks) assert.ok(!items[b].nobreak, `${width}: broke at a non-breaking space`);
  }
});

test('typography: spaces keep four fifths of their width, hyphenated fragments hold three letters', () => {
  const random = rng(13);
  for (let n = 0; n < 200; n++) {
    const text = randomText(random);
    const items = itemsFor(text);
    for (const g of items) if (g.t === 'glue') assert.ok(g.z <= g.w / 5 + 1e-9);
    items.forEach((pen, i) => {
      if (pen.t !== 'pen' || !pen.hyphen) return;
      const fragment = text.slice(wordStart(items, i), items[i - 1].end).replace(/^[^\p{L}]+/u, '');
      assert.ok(fragment.length >= 3, `#${n} "${fragment}-"`);
    });
  }
});
/** Source offset at which the word holding item `i` starts. */
function wordStart(items, i) {
  while (items[i - 1] && items[i - 1].t !== 'glue') i--;
  return items[i].start;
}
