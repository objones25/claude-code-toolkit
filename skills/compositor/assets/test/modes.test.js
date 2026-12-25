// Ragged and automatic settings in real Chromium (needs the network for EB Garamond).
// Contents: ragged, balance, auto, setProse skip rules, report.uneven, ragged copy and destroy.
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { chromium } from 'playwright';
import { serve } from './serve.mjs';

let site, browser, page;
before(async () => {
  site = await serve();
  browser = await chromium.launch();
  page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
  await page.goto(`${site.url}index.html`);
  await page.waitForSelector('body[data-ready]');
  await page.evaluate(async () => {
    await document.fonts.load('italic 18px "EB Garamond"');
    document.body.replaceChildren();
    document.body.style.cssText = 'font:18px "EB Garamond";background:white;color:black;margin:20px';
    window.compositor = await import('./compositor.js');
    /** The rows of an element as drawn: text, width of the ink and left edge. */
    window.rows = (element) => {
      const range = document.createRange();
      const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
      const rows = [];
      for (let node; (node = walker.nextNode()); ) {
        for (let i = 0; i < node.length; i++) {
          range.setStart(node, i);
          range.setEnd(node, i + 1);
          const rects = [...range.getClientRects()].filter((r) => r.width > 0);
          const rect = node.data[i] === '\u00ad' ? rects[0] : rects.at(-1);
          if (!rect) continue;
          let row = rows.at(-1);
          if (!row || rect.top > row.top + rect.height * 0.6) rows.push((row = { top: rect.top, left: rect.left, right: rect.right, text: '' }));
          row.text += node.data[i] === '\u00ad' ? '-' : node.data[i];
          if (!/\s/.test(node.data[i])) row.right = Math.max(row.right, rect.right);
        }
      }
      return rows.map((r) => ({ text: r.text.trim(), length: r.right - r.left, left: r.left, right: r.right }));
    };
  });
});
after(async () => {
  await browser.close();
  site.close();
});

const PROSE = 'He said <em>“rivers”</em> and “whites” of the page, a blemish which can be nearly, though not wholly, avoided by care and forethought; I am of a mind to say that the extraordinary considerations of representative typography are to be had in a book of the best sort, and so on. ';

test('ragged: the browser keeps every planned break, words stay whole, and the rag beats the greedy one', async (t) => {
  const result = await page.evaluate((html) => {
    const make = () => {
      const p = document.createElement('p');
      p.innerHTML = html.repeat(3);
      p.lang = 'en-GB';
      document.body.append(p);
      return p;
    };
    const [ours, plain] = [make(), make()];
    const totals = { broken: 0, ours: [0, 0, 0], plain: [0, 0, 0], worstOver: -Infinity, spaced: 0 };
    for (let width = 200; width <= 600; width += 9) {
      ours.style.width = plain.style.width = `${width}px`;
      const made = window.compositor.compose(ours, { mode: 'ragged' });
      totals.broken += made.report.broken;
      totals.spaced += [...ours.querySelectorAll('[data-c="seg"]')].filter((s) => s.style.wordSpacing).length;
      for (const [key, element] of [['ours', ours], ['plain', plain]]) {
        const lines = window.rows(element);
        for (const line of lines.slice(0, -1)) {
          totals[key][0] += ((element.getBoundingClientRect().right - line.right) / width) ** 2;
          totals[key][1] += /(^| )(a|I|of|to|so|be|in|on)$/i.test(line.text);
          totals[key][2] += 1;
          if (key === 'ours') totals.worstOver = Math.max(totals.worstOver, line.right - element.getBoundingClientRect().right);
        }
      }
      made.destroy();
    }
    ours.remove();
    plain.remove();
    return totals;
  }, PROSE);
  const variance = (k) => result[k][0] / result[k][2];
  t.diagnostic(`rag variance ${variance('ours').toFixed(5)} against greedy ${variance('plain').toFixed(5)}; short line ends ${result.ours[1]} against ${result.plain[1]}`);
  assert.equal(result.broken, 0);
  assert.equal(result.spaced, 0);
  assert.ok(result.worstOver < 0.5, `a line runs ${result.worstOver}px past the measure`);
  assert.ok(variance('ours') < variance('plain'));
  assert.ok(result.ours[1] < result.plain[1] / 2);
});

test('balance hands the heading to CSS text-wrap, leaving its text and alignment alone', async () => {
  const result = await page.evaluate(() => {
    const h = document.createElement('h2');
    h.innerHTML = 'Route 14 was late <em>most often</em> after it left the bridge';
    h.style.cssText = 'width:300px;text-align:center';
    document.body.append(h);
    const [html, style] = [h.innerHTML, h.getAttribute('style')];
    const made = window.compositor.compose(h, { mode: 'balance' });
    const set = { mode: made.report.mode, wrap: getComputedStyle(h).textWrap, align: getComputedStyle(h).textAlign, untouched: h.innerHTML === html };
    made.destroy();
    set.restored = h.getAttribute('style') === style;
    h.remove();
    return set;
  });
  assert.deepEqual(result, { mode: 'balance', wrap: 'balance', align: 'center', untouched: true, restored: true });
});

test('auto: balances headings, rags display sizes and short measures, justifies body text', async () => {
  const modes = await page.evaluate((text) => {
    const mode = (tag, style, className = '') => {
      const el = document.createElement(tag);
      el.className = className;
      el.textContent = text;
      el.style.cssText = style;
      document.body.append(el);
      const made = window.compositor.compose(el, { mode: 'auto' });
      const result = made.report.mode;
      made.destroy();
      el.remove();
      return result;
    };
    return [
      mode('h2', 'width:500px'),
      mode('p', 'width:500px;font-size:24px'),
      mode('p', 'width:180px'),
      mode('p', 'width:500px'),
      mode('p', 'width:500px;font-size:21px'),
      mode('p', 'width:500px;font-size:19px', 'long-read__standfirst'),
    ];
  }, 'The night bus loses its schedule at the first signal on the south bank of the river, and nowhere else.');
  assert.deepEqual(modes, ['balance', 'ragged', 'ragged', 'justify', 'justify', 'ragged']);
});

test('setProse leaves bylines, author-aligned text, monospace and tiny elements alone, and says why', async () => {
  const result = await page.evaluate(async () => {
    const article = document.createElement('article');
    article.style.width = '420px';
    article.innerHTML = `
      <h1 style="text-align:center">A heading the author centred on purpose here</h1>
      <p class="long-read__byline">Transit desk, 24 December 2026, six minute read</p>
      <p style="text-align:left">Ragged by the author’s choice, and it should stay just so.</p>
      <p style="text-align:center">Centred by the author, and it should stay just so too.</p>
      <p style="font-family:'IBM Plex Mono', monospace">const set = in_a_fixed_width_face(and_left_alone);</p>
      <p data-compositor="off">The author opted this one out of being set at all.</p>
      <p>An ordinary paragraph of body text, long enough to run to a few lines and be justified.</p>`;
    document.body.append(article);
    const before = article.innerHTML;
    const made = await window.compositor.setProse(article.querySelectorAll('h1, p'));
    const reasons = made.skipped.map((s) => s.reason);
    const modes = made.set.map((c) => c.report.mode);
    made.set.forEach((c) => c.destroy());
    const same = article.innerHTML === before;
    article.remove();
    return { reasons, modes, same };
  });
  assert.deepEqual(result.modes, ['balance', 'justify']);
  assert.deepEqual(result.reasons, ['byline', 'aligned by the author', 'aligned by the author', 'monospace', 'opted out']);
  assert.ok(result.same);
});

test('report.uneven lists the lines whose height differs from the leading', async () => {
  const uneven = await page.evaluate(() => {
    const report = (html) => {
      const p = document.createElement('p');
      p.style.cssText = 'width:300px;line-height:26px';
      p.innerHTML = html;
      document.body.append(p);
      const made = window.compositor.compose(p);
      const result = { uneven: made.report.uneven, lines: made.report.lines };
      made.destroy();
      p.remove();
      return result;
    };
    const words = 'The arrival log mostly agrees that the bus is within three minutes of schedule four times in five. ';
    return [report(words.repeat(2)), report(`${words}${words.trim()}<sup>1</sup>`), report(`Note<sup>2</sup> ${words.repeat(2)}`), report(`<em>${words}</em><code>${words}</code>`)];
  });
  assert.deepEqual(uneven[0].uneven, []);
  assert.deepEqual(uneven[1].uneven, [uneven[1].lines - 1]);
  assert.deepEqual(uneven[2].uneven, [0]);
  assert.ok(uneven[3].uneven.length <= 1, 'another face on a line is not by itself an uneven line');
});

test('ragged: copy returns the source, a hyphenated word is still found, and destroy restores', async () => {
  const result = await page.evaluate(() => {
    const source = 'An <a href="#x">extraordinarily representative</a> consideration of incomprehensibilities and other characteristically unmanageable words.';
    const p = document.createElement('p');
    p.innerHTML = source;
    document.body.append(p);
    let made;
    // The first width at which the rag has to hyphenate.
    for (let width = 100; width < 300 && !p.textContent.includes('\u00ad'); width++) {
      made?.destroy();
      p.style.width = `${width}px`;
      made = window.compositor.compose(p, { mode: 'ragged' });
    }
    const whole = p.textContent.replaceAll('\u00ad', '');
    const divided = whole.match(/\p{L}+/gu).filter((word) => !p.textContent.includes(word));
    const found = divided.map((word) => {
      getSelection().collapse(document.body, 0);
      return window.find(word) && p.contains(getSelection().anchorNode);
    });
    getSelection().selectAllChildren(p);
    const data = new DataTransfer();
    document.dispatchEvent(new ClipboardEvent('copy', { clipboardData: data, cancelable: true }));
    made.destroy();
    getSelection().removeAllRanges();
    const out = { divided: divided.length, found, text: data.getData('text/plain'), expected: whole, html: data.getData('text/html'), restored: p.innerHTML === source };
    p.remove();
    return out;
  });
  assert.ok(result.divided > 0, 'no word was hyphenated');
  assert.ok(result.found.every(Boolean));
  assert.equal(result.text, result.expected);
  assert.doesNotMatch(result.html, /data-c|float/);
  assert.ok(result.restored);
});
