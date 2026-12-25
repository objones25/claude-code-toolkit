/* date-span: dated intervals on one axis, where a guess does not look like a fact.
   atelierViz.dateSpan(rows, options) -> HTMLElement. rows: [{ label, date }], date an EDTF string.
   atelierViz.parseDate(edtf) and atelierViz.dateWords(edtf) are the parser and the sentence.

   The subset (https://www.loc.gov/standards/datetime/), anything else throws:
     1890  1924-03  1924-03-09   a year, month or day
     1890? 1890~ 1890%           uncertain, approximate, both
     189X 18XX                   last digits not known
     [..1720] [2001..]           that date or before, that date or after
     A/B  A/..  ../B  A/  /B     interval; ".." is no end (open), empty is an end nobody knows
     ""                          date unknown */
(function (g) {
  const v = (g.atelierViz = g.atelierViz || {});
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const ROWS_MAX = 100;

  function single(text, fail) {
    const m = /^(\d{4}|\d{3}X|\d{2}XX)(?:-(\d\d)(?:-(\d\d))?)?([?~%])?$/.exec(text);
    if (!m) fail('is not a date in the supported subset');
    const [, year, month, day, q] = m;
    const spread = 10 ** (year.match(/X/g)?.length ?? 0);
    const y = Number(year.replace(/X/g, '0'));
    const end = { kind: 'date', lo: y, hi: y + spread, approx: q === '~' || q === '%', uncertain: q === '?' || q === '%', decade: spread > 1 };
    if (month !== undefined) {
      if (spread > 1) fail('cannot give a month for an unknown year');
      const mo = Number(month);
      if (mo < 1 || mo > 12) fail('has no such month');
      const leap = (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
      const lengths = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
      end.lo = y + (mo - 1) / 12;
      end.hi = y + mo / 12;
      if (day !== undefined) {
        const d = Number(day), length = lengths[mo - 1];
        if (d < 1 || d > length) fail('has no such day');
        end.lo = y + (mo - 1 + (d - 1) / length) / 12;
        end.hi = y + (mo - 1 + d / length) / 12;
      }
    }
    return end;
  }

  function parseDate(edtf) {
    if (typeof edtf !== 'string') throw new TypeError(`date-span: a date is a string, got ${typeof edtf}`);
    const fail = (why) => { throw new RangeError(`date-span: ${JSON.stringify(edtf)} ${why}`); };
    if (edtf === '') return { type: 'unknown' };
    const bound = /^\[(?:\.\.([^.\]]+)|([^.\]]+)\.\.)\]$/.exec(edtf);
    if (bound) return bound[1] !== undefined ? { type: 'before', start: single(bound[1], fail) } : { type: 'after', start: single(bound[2], fail) };
    const parts = edtf.split('/');
    if (parts.length === 1) return { type: 'date', start: single(edtf, fail) };
    if (parts.length !== 2) fail('has more than two ends');
    const [start, end] = parts.map((p) => (p === '..' ? { kind: 'open' } : p === '' ? { kind: 'unknown' } : single(p, fail)));
    if (start.kind !== 'date' && end.kind !== 'date') fail('has no date at either end');
    if (start.kind === 'date' && end.kind === 'date' && start.lo >= end.hi) fail('ends before it starts');
    return { type: 'interval', start, end };
  }

  // the date as written, without its qualifier
  function plain(text) {
    const bare = text.replace(/[?~%]$/, '');
    const [year, month, day] = bare.split('-');
    if (/XX$/.test(year)) return `${year.slice(0, 2)}00 to ${year.slice(0, 2)}99, year not known`;
    if (/X$/.test(year)) return `${year.slice(0, 3)}0s`;
    return month === undefined ? year : `${day === undefined ? '' : `${Number(day)} `}${MONTHS[month - 1]} ${year}`;
  }
  const qualified = (text, end) => `${end.uncertain ? 'possibly ' : ''}${end.approx ? 'c. ' : ''}${plain(text)}`;

  function dateWords(edtf) {
    const d = parseDate(edtf);
    if (d.type === 'unknown') return 'date unknown';
    if (d.type === 'date') return qualified(edtf, d.start);
    if (d.type === 'before') return `${qualified(edtf.slice(3, -1), d.start)} or before`;
    if (d.type === 'after') return `${qualified(edtf.slice(1, -3), d.start)} or after`;
    const [a, b] = edtf.split('/');
    if (d.end.kind === 'open') return `${qualified(a, d.start)} onward`;
    if (d.start.kind === 'open') return `up to ${qualified(b, d.end)}`;
    const word = (text, end) => (end.kind === 'unknown' ? 'an unknown date' : qualified(text, end));
    return `${word(a, d.start)} to ${word(b, d.end)}`;
  }
  Object.assign(v, { parseDate, dateWords });

  const HEAD_X = 24; // middle of a row's plot, px
  const pct = (x) => `${+x.toFixed(3)}%`;

  function dateSpan(rows, options = {}) {
    if (!Array.isArray(rows) || !rows.length || rows.length > ROWS_MAX) throw new RangeError(`date-span: expected 1 to ${ROWS_MAX} rows`);
    const parsed = rows.map((r) => {
      if (!r?.label) throw new TypeError('date-span: every row needs a label');
      return { ...r, d: parseDate(r.date), words: dateWords(r.date) };
    });
    const ends = parsed.flatMap(({ d }) => [d.start, d.end].filter((e) => e?.kind === 'date'));
    const years = ends.length ? ends.flatMap((e) => [e.lo, e.hi]) : [0, 1];
    const min = options.min ?? Math.min(...years), max = options.max ?? Math.max(...years);
    const step = v.niceStep(Math.max(1, (max - min) / 5));
    // an eighth of clear room each side, for arrows and for ends nobody knows
    const room = Math.max(1, max - min) * 0.14;
    const lo = min - room, hi = max + room;
    const at = (year) => ((year - lo) / (hi - lo)) * 100;

    const title = options.title ?? 'Dates';
    const fig = v.figure('date-span', title, options.title);
    const list = v.html('ol', { class: 'date-span__rows' }, fig);
    const ticks = [];
    // with every date unknown there is no scale to number
    if (ends.length) for (let y = Math.ceil(min / step) * step; y <= max; y += step) ticks.push(y);
    const used = new Set();

    const marks = parsed.map(({ label, d, words }) => {
      const li = v.html('li', { class: 'date-span__row' }, list);
      const text = v.html('p', { class: 'date-span__text' }, li);
      v.html('span', { class: 'date-span__label' }, text, label);
      v.html('span', { class: 'date-span__words' }, text, words);
      const svg = v.svg('svg', { width: '100%', height: HEAD_X * 2, class: 'viz__plot' }, li);
      const hatch = v.uid('date-span-hatch');
      const pattern = v.svg('pattern', { id: hatch, width: 5, height: 5, patternUnits: 'userSpaceOnUse' }, v.svg('defs', {}, svg));
      v.svg('path', { d: 'M-1 1l2-2M0 5l5-5M4 6l2-2', class: 'date-span__hatch' }, pattern);
      for (const y of ticks) v.svg('line', { class: 'date-span__grid', x1: pct(at(y)), x2: pct(at(y)), y1: 0, y2: '100%' }, svg);
      const mark = v.svg('g', {}, svg);
      v.svg('rect', { class: 'date-span__hit', x: 0, y: 2, width: '100%', height: HEAD_X * 2 - 4 }, mark);
      draw(mark, d, at, hatch, used);
      return [{ node: mark, text: `${label}: ${words}` }];
    });

    const axis = v.svg('svg', { width: '100%', height: 20, class: 'viz__plot date-span__axis', 'aria-hidden': 'true' }, fig);
    for (const y of ticks) v.svg('text', { x: pct(at(y)), y: 14, 'text-anchor': 'middle' }, axis, String(y));

    const KEY = [['exact', 'exact end'], ['approx', 'c. (about)'], ['uncertain', '? not certain'], ['unsure-year', 'year not known'], ['open', 'goes on'], ['lost', 'end unknown'], ['bound', 'or before / or after']];
    const key = v.html('ul', { class: 'viz__key' }, fig);
    for (const [kind, words] of KEY) if (used.has(kind)) {
      const li = v.html('li', {}, key);
      v.html('span', { class: `date-span__swatch date-span__swatch--${kind}`, 'aria-hidden': 'true' }, li);
      li.append(words);
    }
    v.marks(fig, marks);
    v.table(fig, ['Item', 'Date', 'EDTF'], parsed.map((r) => [r.label, r.words, r.date || '(empty)']));
    return fig;
  }

  const inner = (parent, x) => v.svg('svg', { x: pct(x), y: HEAD_X, overflow: 'visible' }, parent);
  const cap = (g, x) => v.svg('path', { d: 'M0 -10V10', class: 'date-span__cap' }, inner(g, x));
  const arrow = (g, x, dir) => v.svg('path', { d: `M${11 * dir} 0L0 -8V8Z`, class: 'date-span__arrow' }, inner(g, x));
  const bar = (g, x1, x2) => v.svg('rect', { class: 'date-span__bar', x: pct(x1), width: pct(Math.max(0, x2 - x1)), y: HEAD_X - 5, height: 10 }, g);
  const lead = (g, x1, x2) => v.svg('line', { class: 'date-span__lead', x1: pct(x1), x2: pct(x2), y1: HEAD_X, y2: HEAD_X }, g);

  function yearBox(g, x1, x2, used) {
    used.add('unsure-year');
    v.svg('rect', { class: 'date-span__box', x: pct(x1), width: pct(x2 - x1), y: HEAD_X - 7, height: 14 }, g);
  }

  // one end of a bar: how sure it is decides its shape
  function endMark(g, end, x, at, hatch, used) {
    // a year known only to the decade or century: box the whole stretch it could fall in
    if (end.decade) yearBox(g, at(end.lo), at(end.hi), used);
    if (end.approx) {
      used.add('approx');
      // the fade is a fixed width, a sign for "about", not a measured error
      v.svg('rect', { class: 'date-span__fuzz', y: -7, height: 14, fill: `url(#${hatch})` }, inner(g, x));
    } else if (!end.decade) {
      used.add('exact');
      cap(g, x);
    }
    if (end.uncertain) {
      used.add('uncertain');
      v.svg('text', { class: 'date-span__query', y: -12, 'text-anchor': 'middle' }, inner(g, x), '?');
    }
  }

  function draw(g, d, at, hatch, used) {
    if (d.type === 'unknown') {
      used.add('lost');
      v.svg('line', { class: 'date-span__lost', x1: '2%', x2: '98%', y1: HEAD_X, y2: HEAD_X }, g);
      return;
    }
    if (d.type === 'before' || d.type === 'after') {
      used.add('bound');
      const back = d.type === 'before';
      const x = at(back ? d.start.hi : d.start.lo), far = back ? 2 : 98;
      lead(g, x, far);
      arrow(g, far, back ? -1 : 1);
      endMark(g, d.start, x, at, hatch, used);
      return;
    }
    const s = d.start, e = d.type === 'date' ? d.start : d.end;
    const x1 = s.kind === 'date' ? at(s.lo) : null;
    const x2 = e.kind === 'date' ? at(e.hi) : null;
    if (d.type === 'date' && s.decade) {
      yearBox(g, x1, x2, used);
      return;
    }
    // ends nobody knows get a fixed stub of loose pieces; open ends run to the edge and point on
    const from = s.kind === 'date' ? x1 : s.kind === 'open' ? 2 : x2 - 10;
    const to = e.kind === 'date' ? x2 : e.kind === 'open' ? 98 : x1 + 10;
    if (s.kind === 'unknown') { used.add('lost'); v.svg('line', { class: 'date-span__broken', x1: pct(x2), x2: pct(from), y1: HEAD_X, y2: HEAD_X }, g); }
    else if (e.kind === 'unknown') { used.add('lost'); v.svg('line', { class: 'date-span__broken', x1: pct(x1), x2: pct(to), y1: HEAD_X, y2: HEAD_X }, g); }
    else bar(g, from, to).style.minWidth = '3px';
    if (s.kind === 'open') { used.add('open'); arrow(g, from, -1); }
    if (e.kind === 'open') { used.add('open'); arrow(g, to, 1); }
    if (s.kind === 'date') endMark(g, s, x1, at, hatch, used);
    if (e.kind === 'date') endMark(g, e, x2, at, hatch, used);
  }
  v.dateSpan = dateSpan;
})(globalThis);
