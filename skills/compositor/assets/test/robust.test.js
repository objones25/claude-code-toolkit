// A page that changes under the setter, and input it has to survive (real Chromium; needs the network).
// Contents: page edits and styles, removal and destroy, font changes, NBSP, report.broken, ligatures, skips, copy, selection.
import { test, before, after, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { chromium } from 'playwright';
import { serve } from './serve.mjs';

let site, browser, page;
const errors = [];
before(async () => {
  site = await serve();
  browser = await chromium.launch();
  page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`${site.url}index.html`);
  await page.waitForSelector('body[data-ready]');
  await page.evaluate(async () => {
    await document.fonts.load('italic 18px "EB Garamond"');
    document.body.style.cssText = 'font:18px/1.4 "EB Garamond";background:white;color:black;margin:20px';
    window.C = await import('./compositor.js');
    window.PROSE = 'An extraordinarily representative paragraph of ordinary prose, which runs on for several lines of the column so that there is something to set and hyphenate properly.';
    window.mk = (html, css = 'width:300px') => {
      const p = document.createElement('p');
      p.style.cssText = css;
      p.innerHTML = html;
      document.body.append(p);
      return p;
    };
    window.wait = (ms = 250) => new Promise((r) => setTimeout(r, ms)); // past the 100 ms debounce
    window.isSet = (el) => !!el.querySelector('[data-c]');
    /** Rows the browser drew, counted from the text's rectangles. */
    window.rowCount = (el) => C.readLines(el).length;
  });
});
beforeEach(() => page.evaluate(() => document.body.replaceChildren()));
after(async () => {
  await browser.close();
  site.close();
});
const run = (fn) => page.evaluate(fn);

test('a re-set keeps inline styles the page changed afterwards', async () => {
  const got = await run(async () => {
    const p = mk(PROSE);
    const made = C.compose(p);
    await wait();
    p.style.display = 'none';
    await wait();
    const hidden = p.style.display;
    p.style.display = '';
    p.style.color = 'red';
    p.style.width = '260px';
    await wait();
    const live = [hidden, p.style.color, p.style.width, isSet(p)];
    made.destroy();
    return { live, after: [p.style.color, p.style.width, p.style.textAlign, p.style.hyphens] };
  });
  // While set, a paragraph with its own width is widened by what hangs past the measure.
  const [hidden, color, width, set] = got.live;
  assert.deepEqual([hidden, color, set, got.after], ['none', 'red', true, ['red', '260px', '', '']]);
  assert.ok(parseFloat(width) >= 260 && parseFloat(width) < 270, width);
});

test('a removed paragraph is put back as it was and let go', async () => {
  const before = errors.length;
  const got = await run(async () => {
    const p = mk('An <em>extraordinarily representative</em> paragraph of ordinary prose.');
    const source = p.innerHTML;
    const made = C.compose(p);
    await wait();
    p.remove();
    await wait();
    document.fonts.dispatchEvent(new Event('loadingdone'));
    await wait();
    return { report: made.report, restored: p.innerHTML === source };
  });
  assert.deepEqual(errors.slice(before), []);
  assert.deepEqual(got, { report: null, restored: true });
});

test('destroy leaves nothing behind: pending re-set, resize, font and text observers', async () => {
  const got = await run(async () => {
    const p = mk(PROSE);
    const pending = C.compose(p);
    p.style.width = '260px';
    await wait(30); // the resize has been seen, the debounced re-set has not run
    pending.destroy();
    await wait();
    const afterPending = isSet(p);
    const made = C.compose(p);
    made.destroy();
    let sets = 0;
    p.addEventListener('compositor:set', () => sets++);
    p.style.width = '240px';
    document.fonts.dispatchEvent(new Event('loadingdone'));
    p.append(' More.');
    await wait();
    made.set();
    return { afterPending, sets, set: isSet(p) };
  });
  assert.deepEqual(got, { afterPending: false, sets: 0, set: false });
});

test('composing twice and destroying both leaves the element as it was', async () => {
  const got = await run(() => {
    const p = mk(PROSE);
    const source = p.outerHTML;
    const a = C.compose(p);
    const b = C.compose(p);
    a.destroy();
    b.destroy();
    return p.outerHTML === source;
  });
  assert.ok(got);
});

test('text the page edits is kept and set again, however it was edited', async () => {
  const got = await run(async () => {
    const make = () => mk('Total is <b>one</b> item, in an extraordinarily representative paragraph of ordinary prose.');
    const text = (p) => p.textContent.replaceAll('\u00ad', '');
    const out = {};
    const edits = {
      held: (p, node) => (node.data = 'Price is '),
      drawn: (p) => (p.querySelector('b [data-c]').textContent = '99'),
      replaced: (p) => (p.textContent = 'New text from the server, long enough to be set on more than one line.'),
      removed: (p) => p.querySelector('b').remove(),
      appended: (p) => p.append(' And more.'),
    };
    for (const [name, edit] of Object.entries(edits)) {
      const p = make();
      const node = p.firstChild;
      const made = C.compose(p);
      await wait();
      edit(p, node);
      await wait();
      const live = [text(p), isSet(p), made.report.broken];
      made.destroy();
      out[name] = [...live, text(p)];
      p.remove();
    }
    return out;
  });
  const rest = ' item, in an extraordinarily representative paragraph of ordinary prose.';
  const expect = (s) => [s, true, 0, s];
  assert.deepEqual(got, {
    held: expect(`Price is one${rest}`),
    drawn: expect(`Total is 99${rest}`),
    replaced: expect('New text from the server, long enough to be set on more than one line.'),
    removed: expect(`Total is ${rest}`),
    appended: expect(`Total is one${rest} And more.`),
  });
});

test('a change of font size is set again, with the width and height unchanged', async () => {
  const got = await run(async () => {
    const box = document.body.appendChild(document.createElement('div'));
    const p = mk(PROSE, 'width:300px;height:400px;line-height:26px');
    box.append(p);
    const made = C.compose(p);
    await wait();
    const out = [];
    for (const size of ['22px', '14px']) {
      box.style.fontSize = size;
      await wait(400);
      out.push([made.report.lines - rowCount(p), made.report.broken, made.report.lines]);
    }
    made.destroy();
    return out;
  });
  assert.deepEqual(got.map((g) => g.slice(0, 2)), [[0, 0], [0, 0]]);
  assert.ok(got[0][2] > got[1][2]);
});

test('non-breaking spaces do not push lines past the measure', async () => {
  const got = await run(() => {
    const p = mk('Dr.&nbsp;A.&nbsp;B.&nbsp;Smith paid 10&nbsp;000&nbsp;km at 5&nbsp;p.m.&nbsp;on the 3rd&nbsp;of&nbsp;May and Mr.&nbsp;Jones paid 20&nbsp;kg of it to Mrs.&nbsp;Brown in&nbsp;an extraordinary way today, &nbsp;indeed.');
    const bad = [];
    for (let width = 200; width <= 400; width += 10) {
      p.style.width = `${width}px`;
      const made = C.compose(p);
      if (made.report.broken || rowCount(p) !== made.report.lines) bad.push([width, made.report.broken, made.report.lines, rowCount(p)]);
      made.destroy();
    }
    return bad;
  });
  assert.deepEqual(got, []);
});

test('report.broken counts every line the browser broke elsewhere, overfull and last lines too', async () => {
  const got = await run(() => {
    const cases = {
      wbr: 'see /usr/<wbr>local/<wbr>share/<wbr>documentation/<wbr>packages/<wbr>something/<wbr>further/<wbr>still',
      cjk: 'これは日本語の長い段落です。組版は行分割の位置を決める仕事であり、禁則処理も必要になります。',
      lastOnly: 'documentation/<wbr>packages/<wbr>something',
    };
    return Object.fromEntries(Object.entries(cases).map(([name, html]) => {
      const p = mk(html, 'width:150px');
      p.lang = 'de'; // no hyphenation: these are unbreakable as far as compositor knows
      const made = C.compose(p);
      const result = [made.report.broken > 0, rowCount(p) > made.report.lines];
      made.destroy();
      return [name, result];
    }));
  });
  assert.deepEqual(got, { wbr: [true, true], cjk: [true, true], lastOnly: [true, true] });
});

test('letter-spaced lines keep their ligatures', async () => {
  const got = await run(() => {
    const p = mk('The office staff find fifty difficult affidavits, suffice to say, filed in the official file of fine fittings for the first floor offices, and five more efficient fixes.');
    const canvas = document.createElement('canvas').getContext('2d');
    const errorsPx = [];
    for (let width = 180; width <= 420; width += 6) {
      p.style.width = `${width}px`;
      const made = C.compose(p, { expansion: 0.02 });
      for (const span of p.querySelectorAll('[data-c="seg"]')) {
        const spacing = parseFloat(span.style.letterSpacing);
        const at = span.firstChild.data.indexOf('ffi');
        if (!spacing || at < 0) continue;
        const range = document.createRange();
        range.setStart(span.firstChild, at);
        range.setEnd(span.firstChild, at + 3);
        canvas.font = '18px "EB Garamond"';
        // A ligature is one glyph, so it takes one letter-space.
        errorsPx.push(Math.abs(range.getBoundingClientRect().width - spacing - canvas.measureText('ffi').width));
      }
      made.destroy();
    }
    return { seen: errorsPx.length, worst: Math.max(...errorsPx) };
  });
  assert.ok(got.seen > 0, 'no tracked line held a ligature');
  assert.ok(got.worst < 0.2, `ffi is ${got.worst}px from its ligature width`);
});

test('setProse skips what it cannot set faithfully, and says why', async () => {
  const got = await run(async () => {
    const box = document.body.appendChild(document.createElement('div'));
    box.style.width = '300px';
    box.innerHTML = `
      <p dir="rtl">זהו משפט ארוך בעברית שנועד לבדוק את המערכת.</p>
      <p style="direction:rtl">זהו משפט ארוך בעברית.</p>
      <p style="white-space:pre-line">Roses are red,\nViolets are blue.</p>
      <p style="white-space:pre">Sugar is sweet.</p>
      <p style="white-space:pre-wrap">And so are you.</p>
      <p style="text-transform:uppercase">Shouted paragraph of prose.</p>
      <p>One <span style="text-transform:uppercase">shouted</span> word.</p>
      <p class="metadata authority">An ordinary paragraph whose class names merely contain other words.</p>
      <p class="post-meta">By a reporter</p>
      <p>Read this <span style="display:none">hidden </span>paragraph, and <span style="position:absolute;width:1px;overflow:hidden">(opens in a new tab)</span> then that one too.</p>`;
    const made = await C.setProse(box.querySelectorAll('p'));
    const set = made.set.map((s) => s.report.broken);
    const again = await C.setProse(box.querySelectorAll('p'));
    const result = {
      reasons: made.skipped.map((s) => s.reason),
      set,
      again: again.set.length,
    };
    again.set.forEach((s) => s.destroy());
    return result;
  });
  assert.deepEqual(got, {
    reasons: ['right-to-left', 'right-to-left', 'preformatted', 'preformatted', 'preformatted', 'text-transform', 'text-transform', 'byline'],
    set: [0, 0],
    again: 2,
  });
});

test('copying leaves a site’s own copy handler in charge', async () => {
  const got = await run(() => {
    const p = mk(PROSE);
    const made = C.compose(p);
    const site = (e) => {
      e.clipboardData.setData('text/plain', 'SITE HANDLER');
      e.preventDefault();
    };
    document.addEventListener('copy', site, true); // runs before compositor's
    getSelection().selectAllChildren(p);
    const data = new DataTransfer();
    document.dispatchEvent(new ClipboardEvent('copy', { clipboardData: data, cancelable: true }));
    document.removeEventListener('copy', site, true);
    made.destroy();
    return data.getData('text/plain');
  });
  assert.equal(got, 'SITE HANDLER');
});

test('the reader’s selection survives a re-set', async () => {
  const got = await run(async () => {
    const p = mk('Alpha <em>beta</em> gamma extraordinarily representative delta epsilon zeta eta theta.');
    const made = C.compose(p);
    const text = () => getSelection().toString().replaceAll('\u00ad', '');
    getSelection().collapse(document.body, 0);
    window.find('gamma extraordinarily representative delta');
    const before = text();
    p.style.width = '220px';
    await wait();
    const after = text();
    made.destroy();
    return { before, after, destroyed: text() };
  });
  const s = 'gamma extraordinarily representative delta';
  assert.deepEqual(got, { before: s, after: s, destroyed: s });
});

test('by default a paragraph ends on at least twelve characters', async () => {
  const got = await run(() => {
    const words = 'It was the best of times it was the worst of times and then some more of it came to us all at once in a heap of printer’s type'.split(' ');
    const short = [];
    for (let n = 8; n <= words.length; n++) {
      for (let width = 260; width <= 380; width += 30) {
        const p = mk(words.slice(0, n).join(' '), `width:${width}px`);
        const made = C.compose(p);
        const last = C.readLines(p);
        const range = document.createRange();
        range.selectNodeContents(p);
        const rows = [...range.getClientRects()].filter((r) => r.width > 0);
        const bottom = Math.max(...rows.map((r) => r.top));
        const text = [...p.textContent.replaceAll('\u00ad', '')];
        let tail = '';
        const walker = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
        for (let node; (node = walker.nextNode()); ) {
          for (let i = 0; i < node.length; i++) {
            range.setStart(node, i);
            range.setEnd(node, i + 1);
            const rect = [...range.getClientRects()].at(-1);
            if (rect && Math.abs(rect.top - bottom) < 8) tail += node.data[i];
          }
        }
        if (last.length > 1 && text.length && tail.replace(/\s|\u00ad/g, '').length < 12) short.push([n, width, tail]);
        made.destroy();
        p.remove();
      }
    }
    return short;
  });
  assert.deepEqual(got, []);
});

test('no page errors', () => assert.deepEqual(errors, []));
