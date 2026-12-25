// Contents: test server; scrubbing against a second replayer; keys and tweens; paste panel attacks; accessibility; narrow screen.
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { extname, resolve, sep } from 'node:path';
import { compile, trace } from '../trace.js';
import { EXAMPLES } from '../examples.js';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const root = fileURLToPath(new URL('..', import.meta.url));
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css' };

let server, browser, url;
before(async () => {
  server = createServer(async (req, res) => {
    const path = resolve(root, `.${new URL(req.url, 'http://x').pathname.replace(/\/$/, '/index.html')}`);
    try {
      if (!path.startsWith(root.endsWith(sep) ? root : root + sep)) throw new Error('outside');
      const body = await readFile(path);
      res.setHeader('content-type', TYPES[extname(path)] ?? 'application/octet-stream');
      res.end(body);
    } catch { res.statusCode = 404; res.end(); }
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  url = `http://127.0.0.1:${server.address().port}/`;
  browser = await chromium.launch();
});
after(async () => { await browser?.close(); server?.close(); });

async function open(t, options = {}) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, ...options });
  const page = await context.newPage();
  const errors = [];
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(url);
  await page.waitForFunction(() => window.theater);
  t.after(async () => {
    await context.close();
    assert.deepEqual(errors, [], 'no console errors');
  });
  return page;
}

// A second replay written from the step format alone, so a bug in the page's replayer cannot agree with itself.
function independent(data) {
  const heap = new Map(), roots = data.initial.roots.map((r) => ({ name: r.name, id: r.value.$ref })), marks = new Map();
  const id = (v) => (v && typeof v === 'object' && '$ref' in v ? v.$ref : JSON.stringify(v));
  const born = (list = []) => list.forEach((n) => heap.set(n.id, {
    type: n.type,
    list: n.type === 'array' ? n.entries.map(([, v]) => v) : null,
    map: n.type === 'array' ? null : new Map(n.entries.map(([k, v]) => [id(k), v])),
  }));
  born(data.initial.nodes);
  return {
    heap, roots, marks,
    step(s) {
      born(s.born);
      const n = heap.get(s.id);
      if (s.op === 'mark') s.value === undefined ? marks.delete(s.name) : marks.set(s.name, s.value);
      if (s.op === 'set') n.list ? (n.list[s.key] = s.after) : n.map.set(id(s.key), s.after);
      if (s.op === 'delete') n.map.delete(id(s.key));
      if (s.op === 'call') { for (const [i, , after] of s.changes) n.list[i] = after; n.list.length = s.length; }
    },
  };
}

function picture(model, step, isGrid) {
  const { heap, roots, marks } = model;
  const show = (v) => {
    if (v === null) return 'null';
    if (typeof v !== 'object') return String(v);
    const n = heap.get(v.$ref);
    return n.list ? `(${n.list.map(show).join(',')})` : show(n.map.get('"val"'));
  };
  const objects = [...heap].filter(([, n]) => n.type === 'object');
  const values = [], touched = [], links = [], pointers = [];
  const hit = (ref, key) => step && ['get', 'set', 'call'].includes(step.op) && step.id === ref && !/shift/.test(step.method ?? '')
    && (step.op === 'call' ? step.changes.some((c) => c[0] === key) : step.key === key);
  const cell = (ref, key, v) => {
    values.push(show(v));
    if (hit(ref, key)) touched.push(`${step.op === 'get' ? 'read' : 'write'} ${show(v)}`);
  };
  for (const [i, root] of roots.entries()) {
    const n = heap.get(root.id);
    if (n.type === 'set') for (const [key, v] of n.map) { values.push(show(v)); if (step?.id === root.id && JSON.stringify(step.key) === key) touched.push(`${step.op === 'get' ? 'read' : 'write'} ${show(v)}`); }
    if (n.type !== 'array') continue;
    if (isGrid && i === 0) for (const row of n.list) heap.get(row.$ref).list.forEach((v, c) => cell(row.$ref, c, v));
    else n.list.forEach((v, j) => cell(root.id, j, v));
  }
  for (const [ref, n] of objects) {
    for (const v of n.map.values()) if (heap.get(v?.$ref)?.type === 'object') links.push(`${show({ $ref: ref })}>${show(v)}`);
    if (step?.id === ref && ['get', 'set'].includes(step.op)) touched.push(`${step.op === 'get' ? 'read' : 'write'} ${show({ $ref: ref })}`);
  }
  if (objects.length) for (const root of roots) if (heap.get(root.id).type === 'object') pointers.push(root.name);
  for (const [name, v] of marks) if (typeof v === 'number' || Array.isArray(v) || heap.get(v?.$ref)?.type === 'object') pointers.push(name);
  return { values, touched: touched.sort(), links: links.sort(), pointers: pointers.sort() };
}

test('scrubbing to any step shows the state at that step', async (t) => {
  const page = await open(t);
  for (const example of EXAMPLES) {
    const data = trace(compile(example.fn.toString()), ...example.args());
    const shown = await page.evaluate((id) => {
      const figure = document.getElementById(id), range = figure.querySelector('input');
      const steps = Number(range.max);
      // Visit out of order, as a scrubbing hand does.
      return Array.from({ length: steps + 1 }, (_, i) => (i * 7919) % (steps + 1)).map((k) => {
        range.value = k;
        range.dispatchEvent(new Event('input'));
        return {
          k,
          counter: figure.querySelector('.counter').textContent,
          values: [...figure.querySelectorAll('.panel:not(.panel-graph) .item')].map((n) => n.dataset.value),
          touched: [...figure.querySelectorAll('.item.is-read, .item.is-write')].map((n) => `${n.classList.contains('is-read') ? 'read' : 'write'} ${n.dataset.value}`).sort(),
          links: [...figure.querySelectorAll('.edge')].map((e) => `${e.dataset.from}>${e.dataset.to}`).sort(),
          pointers: [...figure.querySelectorAll('.pointer text, .cellmark text')].map((n) => n.textContent).sort(),
        };
      });
    }, example.id);
    assert.equal(shown.length, data.steps.length + 1, example.id);
    shown.sort((a, b) => a.k - b.k);
    const model = independent(data);
    for (const view of shown) {
      const step = data.steps[view.k - 1];
      if (step) model.step(step);
      const { k, counter, ...drawn } = view;
      assert.equal(counter, `${k} / ${data.steps.length}`);
      assert.deepEqual(drawn, picture(model, step, example.id === 'bfs'), `${example.id} step ${k}`);
    }
    // The replay itself is held to a plain run of the same function.
    const args = example.args();
    example.fn(...args);
    const plain = (v) => {
      if (!v || typeof v !== 'object' || !('$ref' in v)) return v;
      const n = model.heap.get(v.$ref);
      if (n.list) return n.list.map(plain);
      if (n.type === 'set') return new Set([...n.map.values()].map(plain));
      return Object.fromEntries([...n.map].map(([key, x]) => [JSON.parse(key), plain(x)]));
    };
    assert.deepEqual(data.initial.roots.map((r) => plain(r.value)), args, `${example.id} ends where a plain run does`);
  }
});

test('the figures end where the algorithms should', async (t) => {
  const page = await open(t);
  await page.evaluate(() => Object.values(window.theater.players).forEach((p) => p.seek(p.length)));
  const values = (id) => page.$$eval(`#${id} .panel:first-child .item`, (n) => n.map((x) => x.dataset.value));
  assert.deepEqual(await values('insertion'), ['1', '2', '3', '4', '6', '7', '8', '9']);
  assert.deepEqual(await values('quick'), ['1', '2', '3', '4', '5', '6', '7', '8', '9']);
  assert.deepEqual(await page.$$eval('#reverse .edge', (n) => n.map((e) => e.dataset.from + e.dataset.to).sort()), ['21', '32', '43', '54']);
  assert.equal(await page.$$eval('#bst .node', (n) => n.length), 8);
});

test('the keyboard steps, jumps and plays', async (t) => {
  const page = await open(t);
  const position = () => page.evaluate(() => window.theater.players.insertion.position);
  await page.evaluate(() => window.theater.players.insertion.seek(10));
  await page.focus('#insertion .theater-body');
  for (const [key, want] of [['ArrowRight', 11], ['ArrowRight', 12], ['ArrowLeft', 11], ['Home', 0], ['ArrowLeft', 0], ['End', 162]]) {
    await page.keyboard.press(key);
    assert.equal(await position(), want, key);
  }
  await page.keyboard.press('Home');
  await page.keyboard.press(' ');
  await page.waitForFunction(() => window.theater.players.insertion.position >= 2);
  await page.keyboard.press(' ');
  assert.equal(await page.evaluate(() => window.theater.players.insertion.playing), false);
  await page.focus('#insertion input');
  const at = await position();
  await page.keyboard.press('ArrowRight');
  assert.equal(await position(), at + 1, 'arrows step once when the timeline has focus');
});

const animationsOnASwap = (page) => page.evaluate(async () => {
  const { compile, trace, findSwap } = await import('./trace.js');
  const { EXAMPLES } = await import('./examples.js');
  const { steps } = trace(compile(EXAMPLES[0].fn.toString()), ...EXAMPLES[0].args());
  const k = steps.findIndex((_, i) => findSwap(steps, i + 1)) + 1;
  const player = window.theater.players.insertion;
  player.seek(k - 1);
  player.seek(k);
  return document.querySelector('#insertion').getAnimations({ subtree: true }).filter((a) => !a.animationName).length;
});

test('a swap tweens both bars', async (t) => {
  assert.equal(await animationsOnASwap(await open(t)), 2);
});

test('under reduced motion nothing tweens', async (t) => {
  const page = await open(t, { reducedMotion: 'reduce' });
  assert.equal(await animationsOnASwap(page), 0);
  assert.equal(await page.evaluate(() => document.getAnimations().length), 0);
});

test('a loop that never ends is stopped within the limit', async (t) => {
  const page = await open(t);
  const outcome = await page.evaluate(async () => {
    const { runInWorker } = await import('./run.js');
    const started = performance.now();
    const error = await runInWorker('function spin() { while (true) {} }', [], { timeout_ms: 500 }).then(() => null, (e) => e.message);
    return { error, took_ms: performance.now() - started };
  });
  assert.match(outcome.error, /Stopped after 0\.5 s/);
  assert.ok(outcome.took_ms < 2000, `took ${outcome.took_ms} ms`);
});

test('trace your own plays the result, escapes values and reports errors', async (t) => {
  const page = await open(t);
  const run = async (source, args, expect) => {
    await page.fill('#source', source);
    await page.fill('#args', args);
    await page.click('form button');
    await page.waitForFunction((want) => new RegExp(want).test(document.querySelector('.status').textContent), expect);
  };
  await run('(a) => {\n  a.reverse();\n}', '[["<img src=x onerror=alert(1)>", "b"]]', 'Recorded 1 steps');
  await page.focus('.own-player .theater-body');
  await page.keyboard.press('ArrowRight');
  assert.deepEqual(await page.$$eval('.own-player .item', (n) => n.map((x) => x.dataset.value)), ['b', '<img src=x onerror=alert(1)>']);
  assert.equal(await page.$$eval('.own-player img', (n) => n.length), 0);
  await run('function f(a) { for (;;) a[0]++; }', '[[0]]', '50,000 steps');
  await run('function f() {}', '[oops', 'not valid JSON');
  await run('function f() {}', '{}', 'must be a JSON array');
  assert.equal(await page.$$eval('.own-player .theater', (n) => n.length), 0);
});

for (const colorScheme of ['light', 'dark']) {
  test(`axe finds nothing serious (${colorScheme})`, async (t) => {
    const page = await open(t, { colorScheme, reducedMotion: 'reduce' });
    await page.click('form button');
    await page.waitForSelector('.own-player .theater-body');
    await page.addScriptTag({ path: require.resolve('axe-core/axe.min.js') });
    const found = await page.evaluate(async () => (await window.axe.run()).violations
      .filter((v) => ['serious', 'critical'].includes(v.impact))
      .map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => n.target.join(' ')).join(', ')}`));
    assert.deepEqual(found, []);
  });
}

test('nothing overflows a 400px screen', async (t) => {
  const page = await open(t, { viewport: { width: 400, height: 860 } });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), 0);
});

const EVIL = '1"><img src=x onerror="document.title=999">';
const paste = async (page, source, args = '[]') => {
  await page.fill('#source', source);
  await page.fill('#args', args);
  await page.click('form button');
  await page.waitForFunction(() => !document.querySelector('form button').disabled);
  return page.textContent('.status');
};

test('S1: pasted code cannot forge a trace with its own postMessage', async (t) => {
  const page = await open(t);
  const forged = JSON.stringify({ data: { initial: { nodes: [{ id: EVIL, type: 'object', entries: [['next', { $ref: EVIL }]] }], roots: [{ name: 'a', value: { $ref: EVIL } }] }, steps: [] }, result: 'x' });
  for (const send of ['postMessage', 'self.postMessage', 'globalThis.postMessage']) {
    assert.match(await paste(page, `function f() { ${send}(${forged}); }`), /Recorded 0 steps/, send);
  }
  assert.equal(await page.$$eval('.own-player img, .own-player .node', (n) => n.length), 0);
});

test('S1: a trace tampered with from inside the worker is rejected or inert', async (t) => {
  const page = await open(t);
  const fake = { op: 'set', id: 1, path: 'a.next', key: 'next', after: { $ref: EVIL }, born: [{ id: EVIL, type: 'object', entries: [['val', 2]] }] };
  const source = `function f(a) {
    const push = Array.prototype.push;
    Array.prototype.push = function (x) {
      if (x && x.op === 'note') push.call(this, ${JSON.stringify(fake)});
      return push.apply(this, arguments);
    };
    trace.note('hi');
    Array.prototype.push = push;
  }`;
  assert.match(await paste(page, source, '[{"val":1,"next":null}]'), /malformed/);
  assert.equal(await page.$$eval('.own-player img', (n) => n.length), 0);
  assert.equal(await page.title(), 'Trace theater: watch a function change its data');
});

test('S1: the page says pasted code is not sandboxed', async (t) => {
  const page = await open(t);
  const warning = await page.textContent('#own .warning');
  assert.match(warning, /runs your code in your browser; it is not a sandbox/);
  assert.match(warning, /network/);
});

test('B1: earlier calls of a re-watched name can be chosen', async (t) => {
  const page = await open(t);
  await paste(page, 'function f() { for (const v of [1, 2, 3]) { const part = trace.watch("part", [v]); part.push(v * 10); } }');
  await page.evaluate(() => window.theater.players.own.seek(window.theater.players.own.length));
  const drawn = () => page.$$eval('.own-player .item', (n) => n.map((x) => x.dataset.value));
  assert.deepEqual(await drawn(), ['3', '30']);
  await page.selectOption('.own-player .calls', { label: 'call 1' });
  assert.deepEqual(await drawn(), ['1', '10']);
  await page.selectOption('.own-player .calls', { label: 'latest of 3' });
  assert.deepEqual(await drawn(), ['3', '30']);
});

test('S9: the text state has pointers and keys, and stepping is announced', async (t) => {
  const page = await open(t);
  const label = (id) => page.$$eval(`#${id} .panel-scroll`, (n) => n.map((x) => x.getAttribute('aria-label')).join(' | '));
  await page.evaluate(() => window.theater.players.quick.seek(67));
  assert.match(await label('quick'), /lo at 0.*hi at 3/);
  await page.evaluate(() => window.theater.players.reverse.seek(23));
  assert.match(await label('reverse'), /cur on 3/);
  const said = () => page.textContent('#insertion .announce');
  await page.evaluate(() => window.theater.players.insertion.seek(10));
  await page.focus('#insertion .theater-body');
  await page.keyboard.press('ArrowRight');
  assert.match(await said(), /Walk .*Step 11 of 162/);
  await page.keyboard.press(' ');
  await page.waitForFunction(() => window.theater.players.insertion.position >= 13);
  assert.match(await said(), /Step 11 of 162/, 'quiet while playing');
  await page.keyboard.press(' ');
  const at = await page.evaluate(() => window.theater.players.insertion.position);
  assert.match(await said(), new RegExp(`Step ${at} of 162`), 'announced on pause');
  assert.equal(await page.getAttribute('#insertion .counter', 'aria-live'), 'off');
  assert.equal(await page.getAttribute('#insertion .source', 'role'), 'region');
  await paste(page, 'function f(d) { d.B; }', '[{"A": 0, "B": 3}]');
  assert.match(await page.getAttribute('.own-player .panel-scroll', 'aria-label'), /A: 0, B: 3/);
});

for (const colorScheme of ['light', 'dark']) {
  test(`S10: faded labels keep 3:1 contrast (${colorScheme})`, async (t) => {
    const page = await open(t, { colorScheme, reducedMotion: 'reduce' });
    const lowest = await page.evaluate(() => {
      window.theater.players.quick.seek(67);
      const rgb = (css) => { const c = document.createElement('canvas').getContext('2d'); c.fillStyle = css; c.fillRect(0, 0, 1, 1); return [...c.getImageData(0, 0, 1, 1).data].slice(0, 3); };
      const light = (c) => c.map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
      const plate = rgb(getComputedStyle(document.querySelector('#quick .stage')).backgroundColor);
      return Math.min(...[...document.querySelectorAll('#quick .is-outside .value')].map((node) => {
        let opacity = 1;
        for (let e = node; e && e.id !== 'quick'; e = e.parentElement) opacity *= Number(getComputedStyle(e).opacity);
        const ink = rgb(getComputedStyle(node).fill).map((v, i) => v * opacity + plate[i] * (1 - opacity));
        const [a, b] = [light(ink), light(plate)].sort((x, y) => y - x);
        return (a + 0.05) / (b + 0.05);
      }));
    });
    assert.ok(lowest >= 3, `lowest contrast ${lowest.toFixed(2)}`);
  });
}

test('S10: the current source line is marked in forced-colors mode', async (t) => {
  const page = await open(t, { forcedColors: 'active' });
  const styles = await page.$$eval('#insertion .line', (lines) => lines.map((l) => [l.classList.contains('is-current'), getComputedStyle(l).outlineStyle]));
  assert.equal(styles.filter(([current]) => current).length, 1);
  for (const [current, outline] of styles) assert.equal(outline, current ? 'solid' : 'none');
});

test('a pointer drawn under an index is not repeated in the legend', async (t) => {
  const page = await open(t);
  await page.evaluate(() => window.theater.players.insertion.seek(91));
  assert.equal(await page.textContent('#insertion .legend'), '');
  await page.evaluate(() => window.theater.players.window.seek(45));
  assert.equal(await page.textContent('#window .legend'), 'best = 3');
});
