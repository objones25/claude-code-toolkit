// Contents (approximate line numbers)
//    16  server and helpers
//    60  determinism, timing, worker, suggestion
//   224  proof-sheet page
//   327  printElement and poster
//   471  fixes found by review
// Chromium test of the module and the proof-sheet page. Serves the folder above this one.
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { chromium } from 'playwright';

const root = fileURLToPath(new URL('../', import.meta.url)).replace(/\/$/, '');
const axePath = createRequire(import.meta.url).resolve('axe-core/axe.min.js');
const types = { js: 'text/javascript', html: 'text/html', jpg: 'image/jpeg', svg: 'image/svg+xml', css: 'text/css', ttf: 'font/ttf' };
let server, browser, base;

before(async () => {
  server = createServer(async (request, response) => {
    const path = new URL(request.url, 'http://x').pathname;
    try {
      const body = path === '/blank' ? '<!doctype html>' : await readFile(root + path); // URL() has already removed ".."
      response.setHeader('content-type', types[path === '/blank' ? 'html' : path.split('.').pop()] ?? 'application/octet-stream');
      response.end(body);
    } catch {
      response.statusCode = 404;
      response.end();
    }
  });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  base = `http://127.0.0.1:${server.address().port}`;
  browser = await chromium.launch();
});
after(async () => {
  await browser?.close();
  server?.close();
});

async function open(path, options) {
  const context = await browser.newContext(options);
  // fonts are decoration; the test must not depend on the network
  await context.route(/fonts\.(googleapis|gstatic)\.com/, (route) => route.abort());
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(base + path);
  return { page, errors, context };
}

const printHash = (page, file, options) => page.evaluate(async ({ file, options }) => {
  const { loadSource, printRiso } = await import('/riso.js');
  const canvas = printRiso(await loadSource(`/test/fixtures/${file}`), options);
  const { data } = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height);
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', data))).join();
}, { file, options });

test('same seed prints identical pixels, also after a reload', async () => {
  for (const [file, options] of [['citrus.jpg', { seed: 9, maxSide_px: 400 }], ['poster.svg', { seed: 9, maxSide_px: 400, screen: 'grain', inks: ['fluorescent-pink', 'blue', 'sunflower'] }]]) {
    const first = await open('/blank');
    const second = await open('/blank');
    const a = await printHash(first.page, file, options);
    assert.equal(await printHash(first.page, file, options), a);
    assert.equal(await printHash(second.page, file, options), a);
    assert.notEqual(await printHash(second.page, file, { ...options, seed: 10 }), a);
    await first.context.close();
    await second.context.close();
  }
});

test('2000x1500 renders in under 500 ms', async (t) => {
  const cases = {
    '2 inks, dots': {},
    '2 inks, grain': { screen: 'grain' },
    '3 inks, dots': { inks: ['fluorescent-pink', 'blue', 'yellow'] },
    '4 inks, dots': { inks: ['fluorescent-pink', 'blue', 'yellow', 'black'] },
  };
  for (const [label, options] of Object.entries(cases)) {
    const { page, context } = await open('/blank'); // new page: cold lookup table
    const times = await page.evaluate(async (options) => {
      const { loadSource, printRiso } = await import('/riso.js');
      const source = Object.assign(document.createElement('canvas'), { width: 2000, height: 1500 });
      source.getContext('2d').drawImage(await loadSource('/test/fixtures/citrus.jpg'), 0, 0, 2000, 1500);
      return [1, 2, 3, 4].map((seed) => {
        const start = performance.now();
        printRiso(source, { ...options, seed }).getContext('2d').getImageData(0, 0, 1, 1);
        return performance.now() - start;
      });
    }, options);
    await context.close();
    const [cold, ...warm] = times.map(Math.round);
    const median = warm.sort((a, b) => a - b)[1];
    t.diagnostic(`${label}: first ${cold} ms, then median ${median} ms`);
    assert.ok(cold < 500, `${label}: first render ${cold} ms`);
    assert.ok(median < 500, `${label}: median ${median} ms`);
  }
});

test('loadSource accepts an SVG element and SVG markup; printRiso accepts ImageData', async () => {
  const { page, context } = await open('/blank');
  const sizes = await page.evaluate(async () => {
    const { loadSource, printRiso } = await import('/riso.js');
    const markup = '<svg xmlns="http://www.w3.org/2000/svg" width="30" height="20"><rect width="30" height="20" fill="red"/></svg>';
    document.body.innerHTML = markup;
    const sources = [await loadSource(document.querySelector('svg')), await loadSource(markup), new ImageData(30, 20)];
    return sources.map((s) => { const c = printRiso(s); return [c.width, c.height]; });
  });
  assert.deepEqual(sizes, [[30, 20], [30, 20], [30, 20]]);
  await context.close();
});

test('printRisoAsync matches printRiso, leaves the main thread free, and can be aborted', async () => {
  const { page, errors, context } = await open('/blank');
  const got = await page.evaluate(async () => {
    const { loadSource, printRiso, printRisoAsync } = await import('/riso.js');
    const image = await loadSource('/test/fixtures/citrus.jpg');
    const bytes = (c) => c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
    const options = { seed: 3, inks: ['orange', 'teal', 'yellow', 'black'] };

    let last = performance.now(), worstGap_ms = 0;
    const beat = setInterval(() => { const now = performance.now(); worstGap_ms = Math.max(worstGap_ms, now - last); last = now; }, 5);
    const later = await printRisoAsync(image, options);
    clearInterval(beat);
    const fromWorker = bytes(later);
    const same = bytes(printRiso(image, options)).every((v, i) => v === fromWorker[i]);

    const stale = new AbortController();
    const first = printRisoAsync(image, options, { signal: stale.signal });
    const second = printRisoAsync(image, { ...options, seed: 4 });
    stale.abort();
    const reason = await first.then(() => 'resolved', (e) => e.name);
    const after = await second;
    const bad = await printRisoAsync(image, { inks: ['nope', 'blue'] }).catch((e) => e.name);
    return { same, worstGap_ms, reason, width: after.width, bad };
  });
  assert.equal(got.same, true, 'worker and main thread agree');
  assert.ok(got.worstGap_ms < 100, `main thread stalled ${got.worstGap_ms} ms`);
  assert.deepEqual([got.reason, got.width, got.bad], ['AbortError', 1500, 'RangeError']);
  assert.deepEqual(errors, []);
  await context.close();
});

test('the suggested pair for citrus keeps the limes green; poster keeps pink and blue', async (t) => {
  const { page, context } = await open('/blank');
  const got = await page.evaluate(async () => {
    const { loadSource, readPixels, suggestInks, buildSeparation, predict } = await import('/riso.js');
    const load = async (name, side) => readPixels(await loadSource(`/test/fixtures/${name}`), side);
    const image = await load('citrus.jpg', 600);
    const [top] = suggestInks(image, 2);
    // hue of an sRGB colour in CIELAB, degrees
    const lin = (v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    const lab = (rgb) => {
      const [r, g, b] = rgb.map(lin);
      const f = (v) => (v > 216 / 24389 ? Math.cbrt(v) : (24389 / 27 * v + 16) / 116);
      const x = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047), y = f(0.2126 * r + 0.7152 * g + 0.0722 * b);
      const z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883);
      return [500 * (x - y), 200 * (y - z)];
    };
    const hue = ([a, b]) => Math.atan2(b, a) * 180 / Math.PI;
    const separation = buildSeparation({ inks: top.inks });
    const source = [0, 0], printed = [0, 0];
    for (let i = 0; i < image.data.length; i += 4 * 7) {
      const rgb = [image.data[i], image.data[i + 1], image.data[i + 2]];
      const [a, b] = lab(rgb);
      if (hue([a, b]) < 97 || hue([a, b]) > 125 || Math.hypot(a, b) < 30) continue; // the limes
      const out = lab(predict(separation.lookup(rgb), { inks: top.inks }));
      source[0] += a; source[1] += b; printed[0] += out[0]; printed[1] += out[1];
    }
    const [poster] = suggestInks(await load('poster.svg', 600), 2);
    return { inks: top.inks, source: hue(source), printed: hue(printed), poster: poster.inks };
  });
  t.diagnostic(`citrus: ${got.inks.join(' + ')}, limes ${got.source.toFixed(0)} deg -> ${got.printed.toFixed(0)} deg; poster: ${got.poster.join(' + ')}`);
  assert.ok(Math.abs(got.source - got.printed) <= 15, `${got.inks}: limes turned from ${got.source.toFixed(0)} to ${got.printed.toFixed(0)} degrees`);
  assert.deepEqual([...got.poster].sort(), ['blue', 'fluorescent-pink']);
  await context.close();
});

test('a first 4-ink render through a fresh worker takes under 450 ms, with the same pixels', async (t) => {
  const times = [];
  for (let run = 0; run < 3; run++) {
    const { page, errors, context } = await open('/blank');
    const got = await page.evaluate(async (run) => {
      const { loadSource, printRiso, printRisoAsync } = await import('/riso.js');
      const source = Object.assign(document.createElement('canvas'), { width: 2000, height: 1501 });
      source.getContext('2d').drawImage(await loadSource('/test/fixtures/citrus.jpg'), 0, 0, 2000, 1501);
      const options = { inks: ['yellow', 'sunflower', 'orange', 'green'], margin_px: 7 };
      const start = performance.now();
      const out = await printRisoAsync(source, options);
      const bytes = out.getContext('2d').getImageData(0, 0, out.width, out.height).data;
      const ms = performance.now() - start;
      if (run) return { ms, same: true };
      const sync = printRiso(source, options).getContext('2d').getImageData(0, 0, out.width, out.height).data;
      return { ms, same: sync.length === bytes.length && sync.every((v, i) => v === bytes[i]) };
    }, run);
    assert.equal(got.same, true, 'worker pixels match the synchronous render, seams included');
    assert.deepEqual(errors, []);
    times.push(Math.round(got.ms));
    await context.close();
  }
  t.diagnostic(`cold 4-ink worker render: ${times.join(', ')} ms`);
  assert.ok(Math.max(...times) < 450, `${times} ms`);
});

test('suggestInks answers in under a second on a 2000x1500 image', async (t) => {
  for (const count of [2, 3, 4]) {
    const { page, context } = await open('/blank');
    const [ms, best] = await page.evaluate(async (count) => {
      const { loadSource, readPixels, suggestInks } = await import('/riso.js');
      const source = Object.assign(document.createElement('canvas'), { width: 2000, height: 1500 });
      source.getContext('2d').drawImage(await loadSource('/test/fixtures/citrus.jpg'), 0, 0, 2000, 1500);
      const image = readPixels(source);
      const start = performance.now();
      const [top] = suggestInks(image, count);
      return [Math.round(performance.now() - start), `${top.inks.join(' + ')} ${top.score.toFixed(1)}`];
    }, count);
    await context.close();
    t.diagnostic(`${count} inks: ${ms} ms, ${best}`);
    assert.ok(ms < 1000, `${count} inks took ${ms} ms`);
  }
});

const settled = (page) => page.waitForFunction(() => document.querySelector('#proofFigure').getAttribute('aria-busy') === 'false');

test('page: prints the sample, reorders drums by keyboard and drag, shows plates, exports', async () => {
  const { page, errors, context } = await open('/index.html', { viewport: { width: 1440, height: 1000 } });
  await settled(page);
  const order = () => page.locator('#drums b').allTextContents();
  const names = async () => (await order()).map((t) => t.replace(/^\d\. /, ''));
  const top = await page.locator('#suggestions button span').first().textContent();
  assert.deepEqual(await names(), top.split(' + '), 'starts with the closest suggested pair');
  assert.equal(await page.locator('#suggestions button').count(), 3);

  // switch to pink and blue by hand for the rest of the test
  const box = (name) => page.getByRole('checkbox', { name, exact: true });
  const wanted = ['Fluorescent Pink', 'Blue'];
  const extra = (await names()).filter((n) => !wanted.includes(n));
  for (const name of wanted) await box(name).check();
  for (const name of extra) await box(name).uncheck();
  if ((await names())[0] !== 'Fluorescent Pink') await page.getByRole('button', { name: 'Print Blue later' }).click();
  assert.deepEqual(await order(), ['1. Fluorescent Pink', '2. Blue']);

  await page.getByRole('button', { name: 'Print Blue earlier' }).focus();
  await page.keyboard.press('Enter');
  assert.deepEqual(await order(), ['1. Blue', '2. Fluorescent Pink']);
  assert.match(await page.evaluate(() => document.activeElement.getAttribute('aria-label')), /Print Blue later/);
  await page.locator('#drums li').nth(1).dragTo(page.locator('#drums li').nth(0));
  assert.deepEqual(await order(), ['1. Fluorescent Pink', '2. Blue']);

  await page.getByRole('checkbox', { name: 'Fluorescent Pink' }).click(); // the page ticks it again
  assert.equal(await page.getByRole('checkbox', { name: 'Fluorescent Pink' }).isChecked(), true, 'never fewer than two inks');
  await page.getByRole('checkbox', { name: 'Yellow', exact: true }).check();
  await page.getByRole('checkbox', { name: 'Black' }).check();
  assert.equal(await page.getByRole('checkbox', { name: 'Teal', exact: true }).isDisabled(), true, 'never more than four');

  await page.getByRole('radio', { name: 'Blue plate' }).check();
  await page.waitForFunction(() => document.querySelector('#proofName').textContent.includes('plate'));
  const coloured = await page.evaluate(() => {
    const c = document.querySelector('#proof');
    const { data } = c.getContext('2d').getImageData(0, 0, c.width, c.height);
    return data.some((v, i) => i % 4 === 0 && (v !== data[i + 1] || v !== data[i + 2]));
  });
  assert.equal(coloured, false, 'plate is black and white');

  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export PNG' }).click();
  assert.match((await download).suggestedFilename(), /^riso-blue-seed1\.png$/);

  await page.locator('#file').setInputFiles({ name: 'broken.png', mimeType: 'image/png', buffer: Buffer.from('nope') });
  await page.waitForFunction(() => document.querySelector('#status').textContent.startsWith('Could not open broken.png'));
  assert.deepEqual(errors, []);
  await context.close();
});

test('page: the first print builds up drum by drum, then stops', async () => {
  const { page, errors, context } = await open('/index.html');
  const shot = () => page.evaluate(() => document.querySelector('#proof').toDataURL());
  await page.waitForFunction(() => document.querySelector('#proof').width > 300);
  const early = await shot();
  await settled(page);
  const final = await shot();
  assert.notEqual(early, final, 'mid-sequence frame differs from the finished print');
  await page.waitForTimeout(300);
  assert.equal(await shot(), final);
  assert.deepEqual(errors, []);
  await context.close();
});

test('page: stale renders are dropped and the last setting wins', async () => {
  const proof = (page) => page.evaluate(() => document.querySelector('#proof').toDataURL());
  const busyPage = await open('/index.html');
  await settled(busyPage.page);
  for (let i = 0; i < 4; i++) {
    await busyPage.page.getByRole('button', { name: 'Next pull' }).click();
    await busyPage.page.waitForTimeout(170); // past the debounce, so a render is in flight
  }
  await settled(busyPage.page);
  const quiet = await open('/index.html');
  await settled(quiet.page);
  await quiet.page.locator('#seed').fill('5');
  await quiet.page.locator('#seed').blur();
  await settled(quiet.page);
  assert.equal(await proof(busyPage.page), await proof(quiet.page));
  assert.deepEqual([...busyPage.errors, ...quiet.errors], []);
  await busyPage.context.close();
  await quiet.context.close();
});

test('page: no axe violations, desktop and narrow, and no motion when reduced', async () => {
  for (const options of [{ viewport: { width: 1440, height: 1000 } }, { viewport: { width: 390, height: 800 }, reducedMotion: 'reduce' }]) {
    const { page, errors, context } = await open('/index.html', options);
    await settled(page);
    await page.getByRole('checkbox', { name: 'Loupe (actual pixels)' }).check();
    await page.addScriptTag({ path: axePath });
    const violations = await page.evaluate(async () => (await window.axe.run()).violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(' ')}`));
    assert.deepEqual(violations, []);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true, 'no sideways scroll');
    if (options.reducedMotion) {
      assert.equal(await page.locator('#export').evaluate((el) => getComputedStyle(el).transitionDuration), '0s');
    }
    assert.deepEqual(errors, []);
    await context.close();
  }
});

// ---------- printElement and the poster ----------
const pressed = (page) => page.waitForFunction(() => document.body.dataset.press === 'done', null, { timeout: 15000 });
const sheets = (page) => page.evaluate(async () => Promise.all([...document.querySelectorAll('canvas.riso-sheet')].map(async (c) => {
  const { data } = c.getContext('2d').getImageData(0, 0, c.width, c.height);
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', data))).join();
})));

test('poster: every block is pressed, the same way each load', async () => {
  const first = await open('/poster.html');
  await pressed(first.page);
  const second = await open('/poster.html', { reducedMotion: 'reduce' });
  await pressed(second.page);
  const a = await sheets(first.page);
  assert.equal(a.length, 2, 'the poster and the SVG chart');
  assert.deepEqual(a, await sheets(second.page), 'animated and reduced-motion loads end on identical pixels');
  // both drums left ink: pink-dominant and blue-dominant pixels on the poster
  const inks = await first.page.evaluate(() => {
    const c = document.querySelector('canvas.riso-sheet');
    const { data } = c.getContext('2d').getImageData(0, 0, c.width, c.height);
    let pink = 0, blue = 0;
    for (let i = 0; i < data.length; i += 4) {
      if (data[i] > 200 && data[i + 1] < 150) pink++;
      if (data[i] < 90 && data[i + 2] > 140) blue++;
    }
    return [pink / (data.length / 4), blue / (data.length / 4)];
  });
  assert.ok(inks[0] > 0.05 && inks[1] > 0.05, `pink ${inks[0]}, blue ${inks[1]}`);
  assert.deepEqual([...first.errors, ...second.errors], []);
  await first.context.close();
  await second.context.close();
});

test('poster: the whole pull sequence on load is over within 1.5 s of the first sheet', async (t) => {
  const { page, context } = await open('/poster.html');
  await page.locator('canvas.riso-sheet').first().waitFor();
  const start = Date.now();
  await pressed(page);
  const ms = Date.now() - start;
  t.diagnostic(`pull sequence on screen: ${ms} ms`);
  assert.ok(ms < 1500, `${ms} ms`);
  await context.close();
});

test('poster: the text stays real, selectable and accessible, and restores', async () => {
  const { page, errors, context } = await open('/poster.html', { reducedMotion: 'reduce' });
  await pressed(page);
  const heading = page.getByRole('heading', { level: 1 });
  assert.match((await page.locator('main').ariaSnapshot()), /heading "Low tide choir" \[level=1\]/);
  await heading.selectText();
  assert.match(await page.evaluate(() => getSelection().toString()), /low tide/i);
  assert.equal(await heading.evaluate((n) => getComputedStyle(n).webkitTextFillColor), 'rgba(0, 0, 0, 0)', 'the print is what shows');
  const styleBefore = await page.evaluate(() => document.querySelector('#poster').getAttribute('style'));
  await page.getByRole('button', { name: 'Show the HTML' }).click();
  assert.equal(await page.locator('canvas.riso-sheet').count(), 0);
  assert.equal(await page.locator('.riso-pressed').count(), 0);
  assert.notEqual(await heading.evaluate((n) => getComputedStyle(n).color), 'rgba(0, 0, 0, 0)');
  assert.notEqual(styleBefore, await page.evaluate(() => document.querySelector('#poster').getAttribute('style') ?? ''), 'inline position is given back');
  await page.getByRole('button', { name: 'Press it' }).click();
  await page.locator('canvas.riso-sheet').nth(1).waitFor();
  assert.deepEqual(errors, []);
  await context.close();
});

test('poster: no axe violations, pressed or not, desktop and narrow', async () => {
  for (const viewport of [{ width: 1280, height: 900 }, { width: 390, height: 800 }]) {
    const { page, errors, context } = await open('/poster.html', { viewport, reducedMotion: 'reduce' });
    await pressed(page);
    const run = async () => {
      await page.addScriptTag({ path: axePath });
      return page.evaluate(async () => (await axe.run(document)).violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(' ')}`));
    };
    assert.deepEqual(await run(), []);
    await page.getByRole('button', { name: 'Show the HTML' }).click();
    assert.deepEqual(await run(), []);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'no sideways scroll');
    assert.deepEqual(errors, []);
    await context.close();
  }
});

test('playPulls finishes inside 1.5 s on the last frame; reduced motion shows it at once', async () => {
  for (const reducedMotion of ['no-preference', 'reduce']) {
    const { page, context } = await open('/blank', { reducedMotion });
    const got = await page.evaluate(async () => {
      const { playPulls } = await import('/riso-element.js');
      const frame = (colour) => {
        const c = Object.assign(document.createElement('canvas'), { width: 60, height: 80 });
        const g = c.getContext('2d'); g.fillStyle = colour; g.fillRect(0, 0, 60, 80);
        return c;
      };
      const canvas = frame('#000');
      document.body.append(canvas);
      const pixel = () => Array.from(canvas.getContext('2d').getImageData(30, 40, 1, 1).data);
      const start = performance.now();
      const done = playPulls(canvas, [frame('#ff0000'), frame('#0000ff')]);
      const immediately = pixel();
      await done;
      const out = { ms: performance.now() - start, immediately, final: pixel() };
      // an aborted sequence must not paint over what replaced it
      const stale = new AbortController();
      const running = playPulls(canvas, [frame('#ff0000'), frame('#0000ff')], { signal: stale.signal });
      stale.abort();
      canvas.getContext('2d').drawImage(frame('#00ff00'), 0, 0);
      await running;
      await new Promise((ok) => setTimeout(ok, 200));
      return { ...out, afterAbort: pixel() };
    });
    assert.deepEqual(got.final, [0, 0, 255, 255]);
    assert.deepEqual(got.afterAbort, [0, 255, 0, 255]);
    if (reducedMotion === 'reduce') assert.deepEqual(got.immediately, got.final);
    else {
      assert.notDeepEqual(got.immediately, got.final, 'builds up');
      assert.ok(got.ms > 500 && got.ms < 1500, `${got.ms} ms`);
    }
    await context.close();
  }
});

test('printElement refuses what it cannot press faithfully', async () => {
  const { page, errors, context } = await open('/blank');
  const messages = await page.evaluate(async () => {
    const { printElement } = await import('/riso-element.js');
    const make = (html) => { document.body.innerHTML = `<div style="width:120px;height:60px">${html}</div>`; return document.body.firstChild; };
    const why = (p) => p.then(() => 'pressed', (e) => e.message);
    const out = [await why(printElement(make('<img alt="">')))];
    out.push(await why(printElement(make('<style>.x::before{content:"*"}</style><span class="x">a</span>'))));
    const el = make('<p>ok</p>');
    const handle = await printElement(el);
    out.push(await why(printElement(el)));
    handle.restore();
    handle.restore(); // a second restore is harmless
    out.push(el.getAttribute('style'), String(document.querySelectorAll('canvas').length));
    out.push(await why(printElement(make(''))));
    return out;
  });
  assert.match(messages[0], /img/);
  assert.match(messages[1], /::before/);
  assert.match(messages[2], /already pressed/);
  assert.deepEqual(messages.slice(3, 5), ['width:120px;height:60px', '0']);
  assert.match(messages[5], /blank/);
  assert.deepEqual(errors, []);
  await context.close();
});

// ---------- review fixes ----------
test('a call the worker cannot receive is rejected, and the queue carries on', async () => {
  const { page, errors, context } = await open('/blank');
  const got = await page.evaluate(async () => {
    const { printRisoAsync, runInWorker } = await import('/riso.js');
    const source = Object.assign(document.createElement('canvas'), { width: 40, height: 30 });
    const within = (p) => Promise.race([p.then(() => 'ok', (e) => e.name), new Promise((ok) => setTimeout(() => ok('HUNG'), 5000))]);
    const image = source.getContext('2d').getImageData(0, 0, 40, 30);
    return [
      await within(printRisoAsync(source, { signal: new AbortController().signal })),
      await within(printRisoAsync(source, { signal: AbortSignal.abort() })),
      await within(runInWorker('printPixels', [image, { note() {} }])),
      await within(printRisoAsync(source)),
    ];
  });
  assert.deepEqual(got, ['ok', 'AbortError', 'DataCloneError', 'ok']);
  assert.deepEqual(errors, []);
  await context.close();
});

test('page: suggesting while a new image is loading still prints it', async () => {
  const { page, errors, context } = await open('/index.html');
  await settled(page);
  await page.evaluate(() => new Promise((done) => {
    const status = document.querySelector('#status');
    new MutationObserver((_, me) => {
      if (status.textContent !== 'Choosing inks…') return;
      me.disconnect();
      document.querySelector('#suggest').click();
      done();
    }).observe(status, { childList: true, characterData: true, subtree: true });
    document.querySelector('[data-sample$="poster.svg"]').click();
  }));
  await page.waitForFunction(() => document.querySelector('#proof').getAttribute('aria-label').includes('sample poster')
    && document.querySelector('#proofFigure').getAttribute('aria-busy') === 'false', null, { timeout: 6000 });
  assert.equal(await page.locator('#export').isDisabled(), false);
  assert.equal(await page.locator('#suggest').isDisabled(), false);
  assert.deepEqual(errors, []);
  await context.close();
});

test('page: opens on a three-ink print that keeps the hues', async () => {
  const { page, context } = await open('/index.html');
  await settled(page);
  assert.equal(await page.locator('#drums li').count(), 3);
  const lost = (await page.locator('#suggestions small').first().textContent()).match(/hues lost (\d+)%/)[1];
  assert.ok(Number(lost) <= 10, `${lost}% of hues lost on the first print`);
  await context.close();
});

test('page: the result is announced once, after the sliders settle', async () => {
  const { page, context } = await open('/index.html', { reducedMotion: 'reduce' });
  const announced = () => page.waitForFunction(() => document.querySelector('#status').textContent.startsWith('Printed'));
  await announced();
  await page.evaluate(() => {
    window.said = [];
    const status = document.querySelector('#status');
    new MutationObserver(() => { if (status.textContent) window.said.push(status.textContent); }).observe(status, { childList: true, characterData: true, subtree: true });
  });
  for (let i = 0; i < 4; i++) {
    await page.locator('#dotGain').press('ArrowRight');
    await page.waitForTimeout(450); // long enough for each render to finish
  }
  await announced();
  await page.waitForTimeout(1500);
  const said = await page.evaluate(() => window.said);
  assert.equal(said.length, 1, said.join(' | '));
  await context.close();
});

test('page: the proof stays in view while the controls are used, desktop and phone', async () => {
  for (const viewport of [{ width: 1440, height: 800 }, { width: 390, height: 800 }]) {
    const { page, context } = await open('/index.html', { viewport, reducedMotion: 'reduce' });
    await settled(page);
    await page.locator('#dotGain').evaluate((n) => n.scrollIntoView({ block: 'end' }));
    const got = await page.evaluate(() => {
      const proof = document.querySelector('#proof').getBoundingClientRect();
      const slider = document.querySelector('#dotGain');
      const at = slider.getBoundingClientRect();
      return {
        visible: Math.min(proof.bottom, innerHeight) - Math.max(proof.top, 0),
        reachable: document.elementFromPoint(at.x + at.width / 2, at.y + at.height / 2) === slider,
        sideways: document.documentElement.scrollWidth > innerWidth,
      };
    });
    assert.ok(got.visible > 150, `${viewport.width}px: ${got.visible}px of the proof on screen`);
    assert.deepEqual([got.reachable, got.sideways], [true, false]);
    await context.close();
  }
});

test('printElement keeps focus rings, field text and links usable', async () => {
  const { page, errors, context } = await open('/blank');
  await page.evaluate(async () => {
    const { printElement } = await import('/riso-element.js');
    document.body.innerHTML = `<style>input { color: inherit; width: 120px; height: 30px; }</style>
      <div id="card" style="width:240px;height:120px;color:#0078bf"><a href="#x">read more</a><br>
      <input aria-label="name" value="hello" style="background:#000"></div>`;
    window.handle = await printElement(document.querySelector('#card'), { inks: ['fluorescent-pink', 'blue'] });
  });
  const seen = (selector) => page.locator(selector).evaluate((n) => {
    const s = getComputedStyle(n);
    return { outline: s.outlineStyle, ring: s.outlineColor, text: s.color, fill: s.webkitTextFillColor };
  });
  const clear = 'rgba(0, 0, 0, 0)';
  for (const selector of ['a', 'input']) {
    await page.keyboard.press('Tab');
    const got = await seen(selector);
    assert.notEqual(got.outline, 'none', `${selector} has a focus ring`);
    assert.notEqual(got.ring, clear, `${selector} ring is visible`);
  }
  const field = await seen('input');
  assert.deepEqual([field.text, field.fill], ['rgb(0, 120, 191)', 'rgb(0, 120, 191)'], 'typed text stays visible');
  assert.equal((await seen('a')).fill, clear, 'printed text is not doubled');
  // the field is live on top, so the print underneath must not hold a second, stale copy of it
  const dark = await page.evaluate(() => {
    const canvas = document.querySelector('canvas.riso-sheet');
    const at = document.querySelector('input').getBoundingClientRect(), sheet = canvas.getBoundingClientRect();
    const k = canvas.width / sheet.width;
    const { data } = canvas.getContext('2d').getImageData((at.x - sheet.x + 10) * k, (at.y - sheet.y + 5) * k, 80 * k, 20 * k);
    return data.filter((v, i) => i % 4 === 1 && v < 128).length / (data.length / 4);
  });
  assert.ok(dark < 0.05, `the field was printed too: ${dark}`);
  assert.equal(await page.evaluate(() => { window.handle.restore(); return document.querySelector('input').getAttribute('style'); }), 'background:#000');
  assert.deepEqual(errors, []);
  await context.close();
});

test('poster: the price is printed legibly', async () => {
  const { page, context } = await open('/poster.html', { reducedMotion: 'reduce' });
  await pressed(page);
  const contrast = await page.evaluate(() => {
    const canvas = document.querySelector('canvas.riso-sheet');
    const range = document.createRange();
    range.selectNodeContents(document.querySelector('.foot span:last-child'));
    const at = range.getBoundingClientRect(), sheet = canvas.getBoundingClientRect();
    const k = canvas.width / sheet.width;
    const { data } = canvas.getContext('2d').getImageData((at.x - sheet.x) * k, (at.y - sheet.y + at.height * 0.2) * k, at.width * k, at.height * 0.6 * k);
    const lin = (v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    const light = [];
    for (let i = 0; i < data.length; i += 4) light.push(0.2126 * lin(data[i]) + 0.7152 * lin(data[i + 1]) + 0.0722 * lin(data[i + 2]));
    light.sort((a, b) => a - b);
    return (light[Math.floor(light.length * 0.85)] + 0.05) / (light[Math.floor(light.length * 0.15)] + 0.05);
  });
  assert.ok(contrast >= 4.5, `printed contrast ${contrast.toFixed(2)}`);
  await context.close();
});

test('poster: forced colours get the HTML, not the print', async () => {
  const { page, errors, context } = await open('/poster.html', { forcedColors: 'active' });
  await page.waitForFunction(() => document.body.dataset.press === 'off', null, { timeout: 8000 });
  assert.equal(await page.locator('canvas.riso-sheet').count(), 0);
  assert.equal(await page.getByRole('heading', { level: 1 }).isVisible(), true);
  assert.equal(await page.locator('.waiting').count(), 0);
  assert.equal(await page.locator('#toggle').isVisible(), false);
  await page.emulateMedia({ forcedColors: 'none' });
  await pressed(page);
  await page.emulateMedia({ forcedColors: 'active' });
  await page.waitForFunction(() => !document.querySelector('canvas.riso-sheet'));
  assert.deepEqual(errors, []);
  await context.close();
});
