// End-to-end checks in Chromium. Needs playwright and axe-core: see package.json.
// Contents: determinism; frame time; keyboard; captions; label and announcements; loading; axe; screenshots.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { fixture } from './fixture.mjs';
import { serve } from './serve.mjs';

const AXE = createRequire(import.meta.url).resolve('axe-core/axe.min.js');
const SHOTS = fileURLToPath(new URL('./shots/', import.meta.url));
const sample = fixture();
const tmp = mkdtempSync(join(tmpdir(), 'garden-'));
execFileSync('python3', ['-B', fileURLToPath(new URL('../make_synthetic.py', import.meta.url)), '-o', join(tmp, 'synthetic.json')]);
// the histories are made up here and handed to the page, so no data file needs to exist
const DATA = { 'garden.json': JSON.stringify(sample), 'synthetic.json': readFileSync(join(tmp, 'synthetic.json'), 'utf8') };
rmSync(tmp, { recursive: true });
const total = sample.commits.length;
let server, browser;
const errors = [];

before(async () => {
  mkdirSync(SHOTS, { recursive: true });
  server = await serve();
  browser = await chromium.launch();
});
after(async () => {
  await browser.close();
  server.close();
});

const give = route => route.fulfill({ contentType: 'application/json', body: DATA[route.request().url().split('/').pop()] });

async function open(query = '', options = {}) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1100 }, reducedMotion: 'reduce', ...options });
  page.on('console', m => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/data/*.json', give);
  await page.goto(server.url + query);
  await page.evaluate(() => window.garden.ready);
  return page;
}

const settle = page => page.evaluate(() => { while (window.garden.plate.step(Infinity)); });
async function inkHash(page) {
  await settle(page);
  const pixels = await page.evaluate(() => window.garden.plate.canvases.map(c => c.toDataURL()).join());
  return createHash('sha256').update(pixels).digest('hex');
}

test('the same history gives the same pixels, however the slider got there', async () => {
  const [a, b] = [await open(), await open()];
  assert.equal(await inkHash(a), await inkHash(b));
  const half = Math.floor(total / 2);
  const fresh = await inkHash(await open(`?n=${half}`));
  assert.notEqual(fresh, await inkHash(a));
  // wander: far back, forward in small steps, so the tile repaint path does the work
  await a.evaluate(n => window.garden.show(n), 3);
  await settle(a);
  for (let n = half - 30; n <= half; n += 3) {
    await a.evaluate(v => window.garden.show(v), n);
    await settle(a);
  }
  assert.equal(await inkHash(a), fresh);
  await a.evaluate(n => window.garden.show(n), total);
  assert.equal(await inkHash(a), await inkHash(b));
});

test('scrubbing 1,000 files and 5,000 commits stays inside a frame', async t => {
  const page = await open('?src=data/synthetic.json', { deviceScaleFactor: 2 });
  const result = await page.evaluate(async () => {
    const { plate, model } = window.garden;
    const probe = plate.canvases[1].getContext('2d');
    const frame = () => new Promise(requestAnimationFrame);
    const work = [], settled = [];
    const total = model.commits.length;
    // one-commit steps, a steady drag, then jumps across the whole history
    const stops = [...Array.from({ length: 60 }, (_, i) => total - i), ...Array.from({ length: 100 }, (_, i) => total - 60 - i * 49),
      ...Array.from({ length: 40 }, (_, i) => (i * 1931 + 17) % total)];
    for (const n of stops) {
      await frame();
      let start = performance.now();
      window.garden.show(n);
      let waiting = plate.step();
      probe.getImageData(0, 0, 1, 1); // force the raster, or only the command queue is timed
      work.push(performance.now() - start);
      let frames = 1;
      while (waiting && frames < 500) {
        await frame();
        start = performance.now();
        waiting = plate.step();
        probe.getImageData(0, 0, 1, 1);
        work.push(performance.now() - start);
        frames++;
      }
      settled.push(frames);
    }
    const sorted = [...work].sort((a, b) => a - b);
    const at = q => sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))];
    return { files: model.plants.length, commits: total, frames: work.length, median: at(0.5), p95: at(0.95), p99: at(0.99),
      max: sorted.at(-1), settleMax: Math.max(...settled), canvas: `${plate.canvases[1].width}x${plate.canvases[1].height}` };
  });
  t.diagnostic(JSON.stringify(result, (k, v) => (typeof v === 'number' ? Math.round(v * 10) / 10 : v)));
  assert.equal(result.files, 1000);
  assert.ok(result.max < 16, `slowest frame ${result.max} ms`);
});

test('playback on the large history holds the display rate', async t => {
  const page = await open('?src=data/synthetic.json', { reducedMotion: 'no-preference' });
  const gaps = await page.evaluate(() => new Promise(done => {
    const gaps = [];
    let last = performance.now();
    const tick = now => {
      gaps.push(now - last);
      last = now;
      if (gaps.length < 300) requestAnimationFrame(tick);
      else done(gaps.slice(5).sort((a, b) => a - b));
    };
    requestAnimationFrame(tick);
  }));
  const at = q => Math.round(gaps[Math.floor(q * (gaps.length - 1))] * 10) / 10;
  t.diagnostic(`rAF gaps while playing: median ${at(0.5)} ms, p95 ${at(0.95)} ms, max ${at(1)} ms`);
  assert.ok(at(0.5) < 20);
});

// The label's facts, worked out again from the raw JSON rather than through garden.js.
function expected(file, n = total) {
  const date = s => new Date(s * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  const changes = file.changes.filter(c => c[0] < n);
  const commits = changes.map(c => sample.commits[c[0]]);
  const tally = new Map();
  for (const c of commits) tally.set(c.author, (tally.get(c.author) ?? 0) + 1);
  const top = [...tally].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0][0];
  const fixes = commits.filter(c => c.kind === 'fix').length;
  const reverts = commits.filter(c => c.kind === 'revert').length;
  const last = commits.at(-1);
  return {
    path: file.path, created: date(commits[0].date),
    commits: `${commits.length} ${commits.length === 1 ? 'commit' : 'commits'}`,
    fixes: `${fixes} ${fixes === 1 ? 'fix' : 'fixes'}, ${reverts} ${reverts === 1 ? 'revert' : 'reverts'}`,
    added: ((lines) => `${lines.toLocaleString('en-GB')} ${lines === 1 ? 'line' : 'lines'} added`)(changes.reduce((s, c) => s + c[1], 0)),
    last: `${date(last.date)}: ${last.subject}`, author: sample.authors[top],
  };
}

// Walk every tab stop and arrow key on the plate for the commit shown; returns what was reached.
async function walk(page, n = total) {
  const beds = await page.locator('#beds [role=group]').count();
  const sizes = await page.locator('#beds [role=group]')
    .evaluateAll(g => g.map(x => x.querySelectorAll('button:not([hidden])').length));
  await page.locator('#file').focus();
  const plants = new Set(), plots = [];
  const read = () => page.evaluate(() => ({
    id: document.activeElement.dataset.id, bed: document.activeElement.dataset.bed,
    name: document.activeElement.getAttribute('aria-label'),
    card: Object.fromEntries([...document.querySelectorAll('#card dd')].map(d => [d.dataset.field, d.textContent])),
  }));
  for (let bed = 0; bed < beds; bed++) {
    if (!sizes[bed]) continue;
    await page.keyboard.press('Tab'); // one stop per bed
    for (let i = 0; i < sizes[bed]; i++) {
      if (i) await page.keyboard.press('ArrowRight');
      const at = await read();
      if (at.bed !== undefined) { plots.push(at); continue; }
      const file = sample.files[Number(at.id)];
      assert.equal(at.name, file.path);
      assert.deepEqual(at.card, expected(file, n), file.path);
      plants.add(Number(at.id));
    }
  }
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(() => document.activeElement.closest('#beds') === null), true, 'more stops than beds');
  return { plants, plots };
}

test('every plant is reachable by keyboard: each on its own while it stands, a felled bed as one summary', async t => {
  const page = await open();
  const last = await walk(page);
  const bedOf = path => (path.includes('/') ? path.slice(0, path.indexOf('/')) : '.');
  const covered = new Set(last.plants);
  for (const plot of last.plots) {
    const files = sample.files.map((f, id) => ({ f, id })).filter(({ f }) => bedOf(f.path) === plot.bed);
    const felled = Math.max(...files.map(({ f }) => sample.commits[f.changes.at(-1)[0]].date));
    const date = new Date(felled * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
    assert.ok(files.every(({ f }) => f.deleted !== null), plot.bed);
    assert.equal(plot.card.count, String(files.length));
    assert.equal(plot.card.felled, date);
    assert.match(plot.name, new RegExp(`felled ${date}, ${files.length} plants?$`));
    for (const { id } of files) covered.add(id);
  }
  assert.equal(covered.size, sample.files.length);
  // back before the clearance, the felled beds are plants again, each with its own label
  const firstPlate = await page.evaluate(() => window.garden.model.eras[0][1]);
  await page.evaluate(n => window.garden.show(n), firstPlate);
  await settle(page);
  const early = await walk(page, firstPlate);
  const each = new Set([...last.plants, ...early.plants]);
  for (const { id } of sample.files.map((f, id) => ({ f, id })).filter(({ f }) => f.deleted !== null && f.changes[0][0] < firstPlate)) {
    assert.ok(each.has(id), sample.files[id].path);
  }
  t.diagnostic(`${covered.size} files at the last commit (${last.plots.length} felled plots); ${early.plants.size} plants on the first plate`);
});

test('no two captions touch, on any plate, in the real face', async () => {
  for (const query of ['', '?src=data/synthetic.json']) {
    for (const options of [{}, { viewport: { width: 400, height: 860 } }]) {
      const page = await open(query, options);
      const plates = await page.evaluate(() => window.garden.plate.captions.map((c, era) =>
        [...window.garden.plate.furniture[era], ...c.map(x => x.box)]));
      for (const boxes of plates) {
        assert.ok(boxes.length >= 5, 'title, imprint, number, key and signatures are obstacles too');
        boxes.forEach((a, i) => boxes.slice(i + 1).forEach(b =>
          assert.ok(!(a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]), `${query} ${a} / ${b}`)));
      }
    }
  }
});

test('pointing reads a label, clicking pins it, Escape puts it away', async () => {
  const page = await open();
  const at = await page.evaluate(() => {
    const { plate, model } = window.garden;
    const p = model.plants.find(q => q.path === 'README.md');
    const r = document.getElementById('plate').getBoundingClientRect();
    const s = plate.layout.slots[p.id], [, y, , h] = plate.box(p.id);
    return { x: r.x + (s.x / plate.layout.w) * r.width, y: r.y + ((y + h * 0.6) / plate.layout.h) * r.height };
  });
  await page.mouse.click(at.x, at.y);
  await page.mouse.move(5, 5);
  assert.equal(await page.locator('#card [data-field=path]').textContent(), 'README.md');
  await page.screenshot({ path: `${SHOTS}label.png` });
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#card').isVisible(), false);
});

test('reduced motion shows the finished garden, and the slider still works', async () => {
  const page = await open();
  assert.equal(await page.locator('#commit').inputValue(), String(total));
  assert.equal(await page.locator('#play').isVisible(), false);
  await page.locator('#commit').focus();
  await page.keyboard.press('Home');
  assert.equal(await page.locator('#count').textContent(), `commit 0 of ${total}`);
  assert.equal(await page.locator('#beds button:visible').count(), 0);
});

test('a dropped file is planted, and a bad one is refused with the garden left alone', async () => {
  const page = await open();
  const give = (name, body) => page.locator('#file').setInputFiles({ name, mimeType: 'application/json', buffer: Buffer.from(body) });
  await give('bad.json', '{"version":1}');
  await page.locator('#problem').waitFor();
  assert.match(await page.locator('#problem').textContent(), /Not a garden.json/);
  assert.equal(await page.locator('#commit').getAttribute('max'), String(total));
  await give('tiny.json', JSON.stringify({ version: 1, repo: '<img src=x onerror=alert(1)>', authors: ['A'],
    commits: [{ sha: 'a', date: 0, author: 0, subject: 'one', kind: 'other' }], files: [{ path: 'a.py', changes: [[0, 1, 0]] }] }));
  await page.locator('#commit[max="1"]').waitFor();
  assert.equal(await page.locator('#problem').isVisible(), false);
  assert.equal(await page.locator('img').count(), 0);
});

const tiny = (extra = {}) => JSON.stringify({ version: 1, repo: 'tiny', authors: ['A'],
  commits: [{ sha: 'a', date: 0, author: 0, subject: 'one', kind: 'other' }], files: [{ path: 'a.py', changes: [[0, 1, 0]] }],
  ...extra });
const drop = (page, body) => page.locator('#file').setInputFiles({ name: 'tiny.json', mimeType: 'application/json', buffer: Buffer.from(body) });

test('the label is announced on a click or Enter, never on hover or during playback', async () => {
  const page = await open('', { reducedMotion: 'no-preference' });
  await page.evaluate(() => {
    window.said = [];
    for (const node of document.querySelectorAll('[role=status], [role=alert], [aria-live]')) {
      new MutationObserver(() => !node.hidden && node.textContent && window.said.push(node.textContent))
        .observe(node, { subtree: true, childList: true, characterData: true, attributes: true });
    }
  });
  const box = await page.locator('#plate').boundingBox();
  for (let i = 1; i < 30; i++) {
    await page.mouse.move(box.x + (box.width * i) / 30, box.y + box.height * 0.55);
    await page.waitForTimeout(60);
  }
  await page.evaluate(() => window.garden.show(window.garden.model.commits.length));
  assert.deepEqual(await page.evaluate(() => window.said), []);
  await page.locator('#beds button:visible').first().focus();
  await page.keyboard.press('Enter');
  const said = await page.evaluate(() => window.said);
  assert.equal(said.length, 1, said.join(' | '));
  assert.match(said[0], new RegExp((await page.locator('#card [data-field=path]').textContent()).replaceAll('.', '\\.')));
});

test('a dropped file is not overwritten when the default one arrives late', async () => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1100 }, reducedMotion: 'reduce' });
  page.on('pageerror', e => errors.push(e.message));
  let release;
  const held = new Promise(done => (release = done));
  await page.route('**/data/garden.json', async route => { await held; await give(route); });
  await page.goto(server.url);
  await page.waitForFunction(() => window.garden);
  await drop(page, tiny());
  await page.locator('#commit[max="1"]').waitFor();
  release();
  await page.evaluate(() => window.garden.ready);
  assert.equal(await page.locator('#commit').getAttribute('max'), '1');
});

test('singular counts read as singular, and a cut history is printed on the plate', async () => {
  const page = await open();
  await drop(page, tiny({ truncated: { commits: true, files: 3 } }));
  await page.locator('#commit[max="1"]').waitFor();
  await page.waitForFunction(() => document.querySelectorAll('#twin li').length === 1); // the table is debounced
  assert.equal(await page.locator('#twin li').textContent(), 'a.py, 1 line, 1 commit');
  const note = await page.evaluate(() => window.garden.plate.notes[0]);
  assert.match(note, /older commits.*3 less-changed files/);
  assert.match(await page.locator('#plate').getAttribute('aria-label'), /older commits/);
});

test('the comma after a path in the table never starts a line', async () => {
  const page = await open('', { viewport: { width: 390, height: 844 } });
  await page.waitForFunction(() => document.querySelector('#twin li'));
  const orphans = await page.evaluate(() => [...document.querySelectorAll('#twin li')].filter(li => {
    const walker = document.createTreeWalker(li, NodeFilter.SHOW_TEXT);
    const chars = [];
    while (walker.nextNode()) {
      const node = walker.currentNode;
      for (let i = 0; i < node.length; i++) {
        const range = document.createRange();
        range.setStart(node, i);
        range.setEnd(node, i + 1);
        chars.push([node.data[i], range.getClientRects()[0]?.top]);
      }
    }
    const comma = chars.findIndex(([c]) => c === ',');
    return Math.abs(chars[comma][1] - chars[comma - 1][1]) > 4;
  }).map(li => li.textContent));
  assert.deepEqual(orphans, []);
});

test('axe finds nothing serious, light, dark and narrow', async () => {
  for (const options of [{}, { colorScheme: 'dark' }, { viewport: { width: 400, height: 860 } }]) {
    const page = await open('', options);
    await page.locator('#beds button:visible').first().focus();
    await page.addScriptTag({ path: AXE });
    const bad = await page.evaluate(async () => (await window.axe.run()).violations
      .filter(v => v.impact === 'serious' || v.impact === 'critical').map(v => `${v.id}: ${v.nodes[0].target}`));
    assert.deepEqual(bad, [], JSON.stringify(options));
    const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.equal(over, 0, 'page scrolls sideways');
  }
});

test('screenshots at 10, 50 and 100 percent of the history', async () => {
  for (const percent of [10, 50, 100]) {
    const page = await open(`?n=${Math.round((total * percent) / 100)}`, { deviceScaleFactor: 2 });
    await settle(page);
    await page.screenshot({ path: `${SHOTS}garden-${percent}.png` });
  }
  const narrow = await open('', { viewport: { width: 400, height: 860 }, colorScheme: 'dark', deviceScaleFactor: 2 });
  await narrow.screenshot({ path: `${SHOTS}narrow-dark.png` });
  const big = await open('?src=data/synthetic.json', { deviceScaleFactor: 2 });
  await big.screenshot({ path: `${SHOTS}synthetic.png` });
});

test('no console errors on any page above', () => assert.deepEqual(errors, []));
