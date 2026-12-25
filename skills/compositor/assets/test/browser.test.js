// Real Chromium, real EB Garamond (loaded from Google Fonts, so these need the network).
// Contents: helpers; demo against native; breaks, hanging, find, copy, markup; axe; timings; phone; setProse.
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { chromium } from 'playwright';
import { serve } from './serve.mjs';

const AXE = createRequire(import.meta.url).resolve('axe-core/axe.min.js');
const WIDTHS = [260, 300, 360, 420, 500];
let site, browser, context, page;
const errors = [];

async function open() {
  const fresh = await context.newPage();
  fresh.on('pageerror', (e) => errors.push(e.message));
  await fresh.goto(`${site.url}index.html`);
  await fresh.waitForSelector('body[data-ready]');
  assert.ok(await fresh.evaluate(() => [...document.fonts].some((f) => f.family.includes('EB Garamond') && f.status === 'loaded')));
  return fresh;
}

/** Sets the measure and waits out the debounce until the composed column has been set again. */
async function setMeasure(width) {
  await page.evaluate(async (w) => {
    const column = document.querySelector('#composed .text');
    if (column.getBoundingClientRect().width === w) return;
    // Each paragraph sets itself; wait until all of them have.
    const waiting = new Set(column.querySelectorAll('p'));
    const done = new Promise((r) => column.addEventListener('compositor:set', (e) => waiting.delete(e.target) && !waiting.size && r()));
    document.querySelector('#measure').value = w;
    document.querySelector('#measure').dispatchEvent(new Event('input'));
    await done;
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  }, width);
}

const totals = (selector) =>
  page.evaluate(async (s) => {
    const { readLines, summarize } = await import('./compositor.js');
    return summarize([...document.querySelectorAll(s)].map(readLines));
  }, selector);

before(async () => {
  site = await serve();
  browser = await chromium.launch();
  context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: new URL(site.url).origin });
  page = await open();
});
after(async () => {
  await browser.close();
  site.close();
});

test('fewer rivers and a far tighter worst line than native justify, with and without its hyphens', async (t) => {
  const sum = { native: 0, auto: 0, composed: 0 };
  for (const width of WIDTHS) {
    await setMeasure(width);
    const composed = await totals('#composed .text p');
    const native = await totals('#native .text p');
    await page.evaluate(() => document.querySelector('#native').classList.add('browser-hyphens'));
    const auto = await totals('#native .text p');
    await page.evaluate(() => document.querySelector('#native').classList.remove('browser-hyphens'));
    const row = (s) => `rivers ${s.rivers}, worst ${s.worstStretch.toFixed(2)}, hyphens ${s.hyphens}, lines ${s.lines}`;
    t.diagnostic(`${width}px | native: ${row(native)} | native+hyphens: ${row(auto)} | compositor: ${row(composed)}`);
    assert.ok(composed.rivers < native.rivers, `${width}px rivers`);
    assert.ok(composed.worstStretch < native.worstStretch / 2, `${width}px worst stretch`);
    assert.ok(composed.worstStretch <= auto.worstStretch, `${width}px worst stretch against hyphens:auto`);
    sum.native += native.rivers;
    sum.auto += auto.rivers;
    sum.composed += composed.rivers;
  }
  t.diagnostic(`rivers over all widths: native ${sum.native}, native+hyphens ${sum.auto}, compositor ${sum.composed}`);
});

test('every justified line ends within its protrusion of the margin, never short of it', async () => {
  for (const width of WIDTHS) {
    await setMeasure(width);
    const ends = await page.evaluate(async () => {
      const { readLines } = await import('./compositor.js');
      return [...document.querySelectorAll('#composed .text p')].flatMap((p) => {
        const lines = readLines(p);
        const left = p.getBoundingClientRect().left;
        const range = document.createRange();
        range.selectNodeContents(p);
        const right = new Map();
        for (const rect of range.getClientRects()) {
          const line = lines.findIndex((l) => Math.abs(rect.top - p.getBoundingClientRect().top - l.top) < 8);
          if (rect.width) right.set(line, Math.max(right.get(line) ?? 0, rect.right - left));
        }
        // The margin is the column, not the paragraph, whose box is widened to hold what hangs.
        return lines.slice(0, -1).map((_, i) => right.get(i) - p.parentElement.clientWidth);
      });
    });
    for (const over of ends) assert.ok(over > -0.6 && over < 9, `${width}px: line ends ${over.toFixed(2)}px from the margin`);
    assert.ok(ends.some((over) => over > 1), 'some punctuation hangs');
  }
});

/** Words the setter divided between two lines, in the composed column. */
const dividedWords = () =>
  page.evaluate(() => {
    const found = [];
    for (const p of document.querySelectorAll('#composed .text p')) {
      const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
      const at = []; // source position -> [node, offset], soft hyphens skipped
      let text = '';
      for (let node; (node = walker.nextNode()); ) {
        for (let i = 0; i < node.data.length; i++) {
          if (node.data[i] === '\u00ad') continue;
          text += node.data[i];
          at.push([node, i]);
        }
      }
      const range = document.createRange();
      for (const m of text.matchAll(/\p{L}{5,}/gu)) {
        range.setStart(...at[m.index]);
        const [node, offset] = at[m.index + m[0].length - 1];
        range.setEnd(node, offset + 1);
        const rows = new Set([...range.getClientRects()].filter((r) => r.width > 1).map((r) => Math.round(r.top / 8)));
        if (rows.size > 1) found.push(m[0]);
      }
    }
    return found;
  });

test('a hyphenated word can still be found on the page and is read whole', async (t) => {
  await setMeasure(260);
  const words = await dividedWords();
  t.diagnostic(`divided: ${words.join(' ')}`);
  assert.ok(words.length >= 5, `only ${words.length} divided words`);
  // The rest of the page holds the same words unbroken, so take it out while looking.
  const others = '#native, header, .colophon, #composed h2, #composed dl';
  await page.evaluate((o) => document.querySelectorAll(o).forEach((el) => (el.style.display = 'none')), others);
  const source = await page.evaluate(() => document.querySelector('#composed .text').textContent.replaceAll('\u00ad', ''));
  const times = (text, word) => text.split(word).length - 1;
  const found = await page.evaluate((list) => list.map((word) => {
    const column = document.querySelector('#composed .text');
    getSelection().removeAllRanges();
    let n = 0;
    while (n < 50 && window.find(word, true, false, false)) n += column.contains(getSelection().anchorNode);
    getSelection().removeAllRanges();
    return n;
  }), words);
  const cdp = await context.newCDPSession(page);
  const { nodes } = await cdp.send('Accessibility.getFullAXTree');
  const spoken = nodes.filter((n) => n.role?.value === 'StaticText').map((n) => n.name.value.replaceAll('\u00ad', ''));
  await page.evaluate((o) => document.querySelectorAll(o).forEach((el) => (el.style.display = '')), others);
  words.forEach((word, i) => {
    assert.equal(found[i], times(source, word), `window.find "${word}"`);
    assert.equal(spoken.reduce((n, s) => n + times(s, word), 0), times(source, word), `accessibility tree "${word}"`);
  });
});

test('the browser breaks every line exactly where the breaker chose', async () => {
  for (const width of WIDTHS) {
    await setMeasure(width);
    const [planned, drawn] = await page.evaluate(async () => {
      const { readLines } = await import('./compositor.js');
      return [
        window.compositors.map((c) => [c.report.lines, c.report.broken]),
        [...document.querySelectorAll('#composed .text p')].map((p) => [readLines(p).length, 0]),
      ];
    });
    assert.deepEqual(planned, drawn, `${width}px`);
  }
});

test('quotes hang into the left margin, and no width makes the browser break elsewhere', async () => {
  const fresh = await open();
  const result = await fresh.evaluate(async () => {
    await document.fonts.load('italic 18px "EB Garamond"');
    const { compose } = await import('./compositor.js');
    const p = document.createElement('p');
    p.style.cssText = 'margin:0 0 0 40px;font:18px "EB Garamond";width:300px';
    p.innerHTML = 'He said <em>“rivers”</em> and “whites” and <em>“spacing”</em> of the page, “the breaking of the line” as in bonding; <em>“extraordinary”</em> considerations, “quoted” again and <em>“again”</em>, necessarily. '.repeat(4);
    document.body.append(p);
    let broken = 0, quoted = 0;
    const flush = [];
    for (let width = 180; width <= 520; width += 7) {
      p.style.width = `${width}px`;
      const made = compose(p);
      broken += made.report.broken;
      const range = document.createRange();
      const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
      let row = -1;
      for (let node; (node = walker.nextNode()); ) {
        for (let i = 0; i < node.length; i++) {
          range.setStart(node, i);
          range.setEnd(node, i + 1);
          const rect = [...range.getClientRects()].filter((r) => r.width > 0).at(-1);
          if (!rect || /\s/.test(node.data[i]) || rect.top < row + 9) continue;
          row = rect.top;
          if (node.data[i] !== '“') continue;
          quoted++;
          const hung = p.getBoundingClientRect().left - rect.left;
          if (hung < 1) flush.push(`${width}px: ${hung.toFixed(2)}`);
        }
      }
      made.destroy();
    }
    return { broken, quoted, flush };
  });
  assert.ok(result.quoted > 20, `only ${result.quoted} lines began with a quote`);
  assert.deepEqual(result.flush, []);
  assert.equal(result.broken, 0);
  await fresh.close();
});

test('the DOM keeps the source text, and copying returns it without hyphens or line breaks', async () => {
  await setMeasure(260);
  assert.ok((await dividedWords()).length, 'the measure must force hyphenation');
  const [source, inDom] = await page.evaluate(() => {
    const texts = (id) => [...document.querySelectorAll(`${id} .text p`)].map((p) => p.textContent);
    return [texts('#native'), texts('#composed')];
  });
  assert.deepEqual(inDom.map((t) => t.replaceAll('\u00ad', '')), source);
  await page.evaluate(() => getSelection().selectAllChildren(document.querySelector('#composed .text')));
  await page.keyboard.press('ControlOrMeta+c');
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  assert.equal(copied.trim(), source.map((t) => t.trim()).join('\n\n'));
  const html = await page.evaluate(async () => {
    const [item] = await navigator.clipboard.read();
    return (await item.getType('text/html')).text();
  });
  assert.ok(!html.includes('data-c') && !html.includes('<br') && !/\u00ad|&shy;/.test(html), html.slice(0, 200));
  assert.ok(html.includes('<a href='));
});

const FIXTURE = `
  <p id="mixed" lang="en">An <em>extraordinarily <strong>representative</strong></em> paragraph with
    <a href="#x">an unmistakably interminable hyperlink</a>, the function <code>uncharacteristically()</code>,
    typo<em>graphical</em> considerations,<br>and a forced break before the well-known conclusion\u00ad.</p>
  <p id="german" lang="de">Donaudampfschifffahrtsgesellschaft und außergewöhnliche Rechtschreibung bestimmen
    die Zeilenumbrüche dieses Absatzes.</p>`;

test('inline markup, <br>, lang and destroy', async () => {
  const fixture = await open();
  const result = await fixture.evaluate(async (html) => {
    const { compose } = await import('./compositor.js');
    const box = document.createElement('div');
    box.style.cssText = 'width:190px;background:white;color:black;text-align:justify';
    box.innerHTML = html;
    document.body.append(box);
    const [mixed, german] = box.querySelectorAll('p');
    const before = box.innerHTML;
    const link = mixed.querySelector('a');
    const made = [compose(mixed), compose(german)];
    const set = {
      text: mixed.textContent,
      links: mixed.querySelectorAll('a').length,
      sameLink: mixed.querySelector('a') === link,
      codeHyphens: mixed.querySelector('code').textContent.split('\u00ad').length - 1,
      hyphens: mixed.textContent.split('\u00ad').length - 1,
      german: german.textContent.split('\u00ad').length - 1,
    };
    made.forEach((c) => c.destroy());
    set.dom = [box.innerHTML, before];
    const holder = document.createElement('div');
    holder.innerHTML = html;
    set.source = holder.querySelector('p').textContent;
    box.remove();
    return set;
  }, FIXTURE);
  assert.equal(result.text.replaceAll('\u00ad', ''), result.source.replaceAll('\u00ad', ''));
  assert.equal(result.links, 1);
  assert.ok(result.sameLink);
  assert.equal(result.codeHyphens, 0);
  assert.ok(result.hyphens > 0);
  assert.equal(result.german, 0);
  assert.equal(result.dom[0], result.dom[1], 'destroy() puts the original DOM back');
  await fixture.close();
});

test('axe finds no violations, with the overlay off and on', async () => {
  await page.addScriptTag({ path: AXE });
  for (const tint of [false, true]) {
    await page.locator('#tint').setChecked(tint);
    const violations = await page.evaluate(async () => (await globalThis.axe.run()).violations.map((v) => `${v.id}: ${v.nodes[0].target}`));
    assert.deepEqual(violations, []);
  }
  await page.locator('#tint').uncheck();
});

test('sets a 1000-word article in under 50 ms', async (t) => {
  const fresh = await open();
  const { words, cold, warm } = await fresh.evaluate(async () => {
    const { compose } = await import('./compositor.js');
    const article = document.createElement('article');
    article.style.cssText = 'width:420px;font:18px "EB Garamond"';
    // Ten paragraphs of 100 words each.
    const words = [];
    while (words.length < 1000) words.push(...document.querySelector('#native .text').textContent.trim().split(/\s+/));
    for (let i = 0; i < 1000; i += 100) {
      const p = document.createElement('p');
      p.textContent = words.slice(i, i + 100).join(' ');
      article.append(p);
    }
    document.body.append(article);
    const run = () => {
      const start = performance.now();
      const made = [...article.children].map((p) => compose(p));
      void article.offsetHeight;
      const ms = performance.now() - start;
      made.forEach((c) => c.destroy());
      return ms;
    };
    article.style.fontSize = '17px'; // a size nothing has been measured at yet
    const cold = run();
    const times = [run(), run(), run(), run(), run()].sort((a, b) => a - b);
    return { words: [...article.children].reduce((n, p) => n + p.textContent.split(' ').length, 0), cold, warm: times[2] };
  });
  t.diagnostic(`${words} words: ${cold.toFixed(1)} ms with an empty width cache, ${warm.toFixed(1)} ms median of 5 warm`);
  assert.ok(cold < 50, `cold ${cold} ms`);
  await fresh.close();
});

test('sets a single 1000-word paragraph in under 50 ms', async (t) => {
  const fresh = await open();
  const times = await fresh.evaluate(async () => {
    const { compose } = await import('./compositor.js');
    const source = document.querySelector('#native .text').textContent.trim().split(/\s+/);
    const words = [];
    while (words.length < 1000) words.push(...source);
    const p = document.createElement('p');
    p.style.cssText = 'width:420px;font:17px "EB Garamond";text-align:justify';
    p.textContent = words.slice(0, 1000).join(' ');
    document.body.append(p);
    return [0, 1, 2, 3].map(() => {
      const start = performance.now();
      const made = compose(p);
      void p.offsetHeight;
      const ms = performance.now() - start;
      const { broken, rivers, lines } = made.report;
      made.destroy();
      return { ms, broken, rivers, lines };
    });
  });
  t.diagnostic(`first ${times[0].ms.toFixed(1)} ms, then ${times.slice(1).map((r) => r.ms.toFixed(1))} ms; ${times[0].lines} lines, ${times[0].rivers} rivers`);
  assert.equal(times[0].broken, 0);
  assert.ok(times[0].ms < 50, `${times[0].ms} ms`);
  await fresh.close();
});

test('at 390px the pages stack, nothing scrolls sideways and the controls work', async () => {
  const phone = await browser.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true });
  await phone.goto(`${site.url}index.html`);
  await phone.waitForSelector('body[data-ready]');
  const layout = await phone.evaluate(() => {
    const [a, b] = [...document.querySelectorAll('.page')].map((p) => p.getBoundingClientRect());
    const slider = document.querySelector('#measure');
    return {
      overflow: document.documentElement.scrollWidth - innerWidth,
      stacked: b.top >= a.bottom,
      room: slider.max - slider.min,
      measure: document.querySelector('#composed .text').getBoundingClientRect().width,
    };
  });
  assert.ok(layout.overflow <= 0, `scrolls sideways by ${layout.overflow}px`);
  assert.ok(layout.stacked);
  assert.ok(layout.room >= 40, `slider has only ${layout.room}px of travel`);
  assert.ok(layout.measure >= 250, `measure ${layout.measure}px`);
  await phone.close();
});

test('setProse sets every paragraph of an ordinary page and reports what it cannot set', async () => {
  const plain = await open();
  const result = await plain.evaluate(async () => {
    const { setProse } = await import('./compositor.js');
    const article = document.createElement('article');
    article.style.width = '300px';
    article.innerHTML = '<p>An extraordinarily representative paragraph of ordinary prose.</p><p>One with a picture <img alt="" width="9" height="9"> in it.</p><p style="width:200px">A paragraph with an explicit width, considerably narrower than the rest of the article.</p><p style="position:absolute;width:1px;overflow:hidden">Text for screen readers only.</p>';
    document.body.append(article);
    const made = await setProse(article.querySelectorAll('p'));
    const explicit = made.set[1].report;
    const hidden = article.lastChild;
    return { set: made.set.length, skipped: made.skipped.length, broken: explicit.broken, hidden: hidden.childElementCount + (hidden.getAttribute('style') === 'position:absolute;width:1px;overflow:hidden' ? 0 : 1) };
  });
  // The hidden paragraph is handed back a controller, but is too narrow to set and stays as it was.
  assert.deepEqual(result, { set: 3, skipped: 1, broken: 0, hidden: 0 });
  await plain.close();
});

test('the demo prints negative figures with a minus sign and keeps the tint key with its checkbox', async () => {
  await setMeasure(360);
  const got = await page.evaluate(() => ({
    figures: [...document.querySelectorAll('.page dd')].map((d) => d.textContent).join(' '),
    keyByControls: !!document.querySelector('header .controls ~ .legend .key'),
  }));
  assert.match(got.figures, /\u2212\d/);
  assert.doesNotMatch(got.figures, /-/);
  assert.ok(got.keyByControls);
});

test('no page errors', () => assert.deepEqual(errors, []));
