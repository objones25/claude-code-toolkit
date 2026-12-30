// The mapping in garden.js, without a browser. Contents: species and stages; drawing and places; eras;
// captions; key and wording; clearances.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync, rmSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { fixture } from './fixture.mjs';
import { SPECIES, authorMark, buildModel, captions, dateSpan, eraAt, facts, familyOf, layout, plural, shape, stageAt,
  truncationNote } from '../garden.js';
import { KEY, KEY_NOTE } from '../plate.js';

const commit = (kind, author = 0, i = 0) => ({ sha: `sha${i}`, date: 1000 + i * 100, author, subject: kind, kind });
const data = () => ({
  version: 1, repo: 'demo', authors: ['Ann', 'Bo'],
  commits: ['feat', 'fix', 'other', 'revert', 'other'].map((k, i) => commit(k, i === 3 ? 1 : 0, i)),
  files: [
    { path: 'src/a.py', changes: [[0, 10, 0], [1, 5, 1], [2, 40, 0], [3, 1, 1]] },
    { path: 'old.md', changes: [[0, 3, 0], [2, 0, 3, 1]] },
  ],
});
// 1,000 files and 5,000 commits, written by the script that ships with the page.
function synthetic() {
  const dir = mkdtempSync(join(tmpdir(), 'garden-'));
  const out = join(dir, 'synthetic.json');
  execFileSync('python3', ['-B', fileURLToPath(new URL('../make_synthetic.py', import.meta.url)), '-o', out]);
  const data = JSON.parse(readFileSync(out, 'utf8'));
  rmSync(dir, { recursive: true });
  return data;
}
const SLOT = { x: 100, y: 500, h: 120, maxW: 80 };

test('the extension picks the species, and a test path wins', () => {
  const cases = { 'a.py': 'broadleaf', 'a.TS': 'willow', 'a.rs': 'conifer', 'a.md': 'fern', 'a.css': 'herb',
    'a.yml': 'succulent', 'tests/a.py': 'hedge', 'x/a_test.go': 'hedge', Makefile: 'shrub', '.gitignore': 'shrub' };
  for (const [path, species] of Object.entries(cases)) assert.equal(familyOf(path), species, path);
});

test('stages follow history', () => {
  const model = buildModel(data());
  const [a, old] = model.plants;
  assert.equal(stageAt(model, a, 0), null);
  assert.deepEqual([1, 2, 4].map(n => stageAt(model, a, n).fixes), [0, 1, 1]);
  assert.equal(stageAt(model, a, 4).wilts, 1);
  assert.ok(stageAt(model, a, 3).size > stageAt(model, a, 1).size);
  assert.ok(stageAt(model, a, 4).depth > stageAt(model, a, 1).depth);
  assert.equal(stageAt(model, old, 2).stump, undefined);
  assert.equal(stageAt(model, old, 3).stump, true);
});

test('facts read back the history', () => {
  const info = facts(buildModel(data()), buildModel(data()).plants[0], 5);
  assert.deepEqual([info.commits, info.added, info.fixes, info.reverts, info.topAuthor, info.lastSubject, info.created],
    [4, 56, 1, 1, 'Ann', 'revert', 1000]);
});

test('the same history draws the same ink, and a fill keeps to its outline', () => {
  const draw = () => {
    const model = buildModel(data());
    return shape(model.plants[0], stageAt(model, model.plants[0], 5), SLOT);
  };
  assert.deepEqual(draw(), draw());
  const { ops, box } = draw();
  assert.ok(ops.every(op => op.p.every(Number.isFinite)));
  assert.ok(box[2] - box[0] < SLOT.maxW + 20 && -box[1] < SLOT.h + 20, `box ${box}`);
});

test('every plant gets a place on either plate, including a wholly felled bed', () => {
  const big = data();
  for (let i = 0; i < 300; i++) big.files.push({ path: `gone/f${i}.py`, changes: [[0, 4, 0], [2, 0, 4, 1]] });
  const model = buildModel(big);
  for (const shapeName of ['wide', 'tall']) {
    const plate = layout(model, shapeName);
    const plotted = new Set(plate.segments.flatMap(s => s.plot?.ids ?? []));
    for (const p of model.plants) {
      if (plotted.has(p.id)) continue;
      const s = plate.slots[p.id];
      assert.ok(s && s.x > 0 && s.x < plate.w && s.y > 0 && s.y < plate.h && s.h > 0, `${shapeName} ${p.path}`);
    }
  }
});

test('an empty history is a bare plate', () => {
  const model = buildModel({ version: 1, repo: 'x', authors: [], commits: [], files: [] });
  assert.equal(layout(model).segments.length, 0);
});

test('a file that is not a garden is refused', () => {
  for (const bad of [null, {}, { version: 1 }, { ...data(), files: [{ path: 'a', changes: [[99, 1, 1]] }] },
    { ...data(), commits: [{ sha: 1 }] }]) {
    assert.throws(() => buildModel(bad), /Not a garden.json/);
  }
});

test('the first sixteen gardeners each get their own mark', () => {
  const marks = Array.from({ length: 16 }, (_, i) => JSON.stringify(authorMark(i)));
  assert.equal(new Set(marks).size, 16);
});

test('a clearance starts a new plate, planted for what stood before and after it', () => {
  const big = data();
  for (let i = 0; i < 40; i++) big.files.push({ path: `gone/f${i}.py`, changes: [[0, 4, 0], [2, 0, 4, 1]] });
  big.files.push({ path: 'new.py', changes: [[4, 9, 0]] });
  const model = buildModel(big);
  assert.deepEqual(model.eras, [[0, 2], [2, 5]]);
  assert.deepEqual([0, 1, 2, 3, 5].map(n => eraAt(model, n)), [0, 0, 0, 1, 1]);
  const [before, after] = [layout(model, 'wide', 0), layout(model, 'wide', 1)];
  const added = model.plants.find(p => p.path === 'new.py').id, felled = model.plants.find(p => p.bed === 'gone').id;
  assert.equal(before.slots[added], undefined);
  assert.ok(after.slots[added]);
  // standing on the first plate, then one felled plot with a count and no stump of its own
  assert.ok(before.slots[felled]);
  assert.equal(after.slots[felled], undefined);
  const plot = after.segments.find(s => s.name === 'gone').plot;
  assert.deepEqual([plot.count, plot.date], [40, 1200]);
});

test('no two captions touch, on any plate, however crowded', async () => {
  const crowded = data();
  for (let i = 0; i < 40; i++) crowded.files.push({ path: `a-rather-long-folder-name-${i}/f.py`, changes: [[0, 4, 0]] });
  const measure = (text, px) => text.length * px * 0.55; // wider than the real face
  for (const model of [buildModel(fixture()), buildModel(synthetic()), buildModel(crowded)]) {
    for (const shapeName of ['wide', 'tall']) {
      model.eras.forEach((_, era) => {
        const plate = layout(model, shapeName, era);
        const boxes = captions(plate, measure).map(c => c.box);
        assert.equal(boxes.length, plate.segments.length);
        boxes.forEach((a, i) => boxes.slice(i + 1).forEach(b =>
          assert.ok(!(a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]), `${shapeName} era ${era}: ${a} / ${b}`)));
      });
    }
  }
});

test('only a test folder or a test file name makes a hedge', () => {
  for (const path of ['test/a.py', 'src/tests/a.js', '__tests__/a.ts', 'a_test.go', 'x/test_a.py', 'a.test.js', 'ui/a.spec.ts',
    'Test/a.py', 'test.py']) assert.equal(familyOf(path), 'hedge', path);
  for (const path of ['latest.py', 'contest/main.go', 'attestation.md', 'testimonials.html', 'fastest.js', 'protest_x.py',
    'docs/testing.md', 'inspect.py']) assert.notEqual(familyOf(path), 'hedge', path);
});

test('within one kind, more lines is always taller, whatever the bed or however tight the slot', () => {
  const sizes = [1, 4, 16, 64, 400];
  const files = [{ path: 'alone/one.py', changes: [[0, 1, 0]] }];
  for (let i = 0; i < 120; i++) files.push({ path: `b${i % 3}/f${i}.py`, changes: [[0, sizes[i % 5], 0]] });
  const model = buildModel({ version: 1, repo: 'h', authors: ['A'], commits: [commit('other')], files });
  for (const form of ['wide', 'tall']) {
    const { slots } = layout(model, form);
    const tallest = new Map(), shortest = new Map();
    for (const p of model.plants) {
      const height = -shape(p, stageAt(model, p, 1), slots[p.id]).box[1] - 4;
      const lines = p.added[0];
      tallest.set(lines, Math.max(height, tallest.get(lines) ?? 0));
      shortest.set(lines, Math.min(height, shortest.get(lines) ?? Infinity));
    }
    sizes.slice(1).forEach((lines, i) => assert.ok(shortest.get(lines) > tallest.get(sizes[i]),
      `${form}: ${lines} lines drew ${shortest.get(lines)}, ${sizes[i]} lines drew ${tallest.get(sizes[i])}`));
  }
});

test('the key names every species and says what height means', () => {
  const drawn = new Set(KEY.map(([kind]) => kind));
  for (const species of Object.keys(SPECIES)) assert.ok(drawn.has(species), species);
  assert.match(KEY_NOTE, /within one kind/);
});

test('the date range covers commits that are out of order', () => {
  assert.deepEqual(dateSpan([{ date: 500 }, { date: 100 }, { date: 900 }, { date: 300 }]), [100, 900]);
});

test('counts agree with their nouns', () => {
  assert.deepEqual([0, 1, 2, 1200].map(n => plural(n, 'line')), ['0 lines', '1 line', '2 lines', '1,200 lines']);
});

test('a cut history says so', () => {
  assert.equal(truncationNote({ commits: false, files: 0 }), '');
  assert.equal(truncationNote(undefined), '');
  assert.match(truncationNote({ commits: true, files: 0 }), /older commits are left out/);
  assert.match(truncationNote({ commits: false, files: 1 }), /1 less-changed file is left out/);
  assert.match(truncationNote({ commits: true, files: 7 }), /older commits.*7 less-changed files/);
});

test('plants keep inside the border and out of the captions of the strip above', async () => {
  const model = buildModel(fixture());
  for (const [form, captionDepth] of [['wide', 48], ['tall', 62]]) {
    model.eras.forEach(([, end], era) => {
      const plate = layout(model, form, era);
      const grounds = [...new Set(plate.segments.map(s => s.y))].sort((a, b) => a - b);
      for (const p of model.plants) {
        const slot = plate.slots[p.id], stage = stageAt(model, p, end);
        if (!slot || !stage || stage.stump) continue;
        const [x0, y0, x1] = shape(p, stage, slot).box;
        assert.ok(slot.x + x0 >= 30 && slot.x + x1 <= plate.w - 30, `${form} era ${era} ${p.path}: crosses the border`);
        const above = grounds.filter(y => y < slot.y - 20).at(-1);
        // a few units of leaf may brush the last line
        assert.ok(above === undefined || slot.y + y0 + 4 >= above + captionDepth - 4, `${form} era ${era} ${p.path}: in a caption`);
      }
    });
  }
});

test('a caption pushed clear of one box is not left on another', () => {
  const plate = { shape: 'wide', w: 1600, segments: [{ name: 'a', first: true, felled: false, plot: null, x0: 100, x1: 900, y: 100, row: 0 }] };
  // the far box is listed first: it is clear of the caption's first position and in the way of the second
  const obstacles = [[560, 113, 620, 140], [440, 113, 520, 140]];
  const [{ box }] = captions(plate, (text, px) => text.length * px * 0.5, obstacles);
  for (const o of obstacles) assert.ok(!(box[0] < o[2] && o[0] < box[2] && box[1] < o[3] && o[1] < box[3]), `${box} on ${o}`);
});
