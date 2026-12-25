// compositor: sets the text of a block element with total-fit line breaking, hyphenation,
// optical margins and river avoidance, leaving the DOM's own elements and text in place.
//
// Contents
//   measuring and collecting text: measure, styleOf, unseen, collect, contentBox
//   drawing the chosen breaks: segment, render, lineHeights
//   choosing a mode: modeFor
//   one element and its life on the page: keepSelection, compose
//   many elements: byDesign (what is skipped), setProse, install (copy handler)
//   reading lines back: readLines, summarize
import { createHyphenator, byLang } from './hyphen.js';
import { buildItems } from './items.js';
import { setParagraph, findRivers } from './linebreak.js';
import { patterns as usPatterns, exceptions as usExceptions } from './patterns-en-us.js';
import { patterns as gbPatterns, exceptions as gbExceptions } from './patterns-en-gb.js';

const hyphenate = byLang({
  us: createHyphenator(usPatterns, usExceptions),
  gb: createHyphenator(gbPatterns, gbExceptions),
});
/** Content the setter cannot measure. */
export class Unsupported extends Error {}

const NO_HYPHEN = 'code, pre, kbd, samp, [data-no-hyphen]';
const px = (v) => parseFloat(v) || 0;

let context;
const widths = new Map();
/** Canvas advance of `text` (with kerning and ligatures) in a run's font. */
function measure(text, run) {
  const key = `${run.font} ${run.caps}\n${text}`;
  let w = widths.get(key);
  if (w === undefined) {
    context ??= document.createElement('canvas').getContext('2d');
    context.font = run.font;
    context.fontKerning = 'normal';
    context.fontVariantCaps = run.caps;
    w = context.measureText(text).width;
    if (widths.size > 50000) widths.clear();
    widths.set(key, w);
  }
  return w + run.spacing * text.length;
}

function styleOf(element) {
  const cs = getComputedStyle(element);
  return {
    font: `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`,
    spacing: px(cs.letterSpacing),
    italic: cs.fontStyle !== 'normal',
    caps: cs.fontVariantCaps,
    features: cs.fontFeatureSettings,
    ligatures: cs.fontVariantLigatures === 'normal' && !px(cs.letterSpacing),
    lang: element.closest('[lang]')?.lang || 'en',
    noHyphen: !!element.closest(NO_HYPHEN),
  };
}

/** Not drawn, or out of the flow (screen-reader text): no part of any line. */
function unseen(element) {
  const { display, position } = getComputedStyle(element);
  return display === 'none' || position === 'absolute' || position === 'fixed';
}

/** The element's text nodes in reading order, each with the style it is set in. */
function collect(root) {
  const runs = [];
  const walk = (element) => {
    const style = styleOf(element);
    for (const node of element.childNodes) {
      if (node.nodeType === Node.TEXT_NODE) runs.push({ ...style, node, text: node.data, padStart: 0, padEnd: 0 });
      else if (node.nodeType !== Node.ELEMENT_NODE) continue;
      else if (node.tagName === 'BR') runs.push({ br: true });
      else if (node.dataset?.c === 'probe' || unseen(node)) continue;
      else if (node.matches('img, svg, video, canvas, iframe, math')) throw new Unsupported(`compositor: <${node.localName}> inside the text is not supported`);
      else {
        const cs = getComputedStyle(node);
        if (cs.display !== 'inline') throw new Unsupported(`compositor: <${node.localName}> inside the text is not inline`);
        const first = runs.length;
        walk(node);
        const inside = runs.slice(first).filter((r) => r.node);
        if (inside.length) {
          inside[0].padStart += px(cs.marginLeft) + px(cs.borderLeftWidth) + px(cs.paddingLeft);
          inside.at(-1).padEnd += px(cs.marginRight) + px(cs.borderRightWidth) + px(cs.paddingRight);
        }
      }
    }
  };
  walk(root);
  return runs;
}

function contentBox(element) {
  const cs = getComputedStyle(element);
  const left = px(cs.borderLeftWidth) + px(cs.paddingLeft);
  const width = element.getBoundingClientRect().width - left - px(cs.borderRightWidth) - px(cs.paddingRight);
  return { left, width, indent: px(cs.textIndent) };
}

function segment() {
  const el = document.createElement('span');
  el.dataset.c = 'seg';
  return el;
}

const SHY = '\u00ad';
const REPAIRS = 3;

/**
 * Lets the browser do the breaking where the breaker chose to: each line is justified so full that
 * nothing more fits, and a soft hyphen marks a break inside a word. No word is cut into two boxes,
 * so find-in-page and screen readers see it whole. Returns the undo list and how many lines the
 * browser broke elsewhere.
 */
function render(element, runs, items, set, box, hang, ragged) {
  const { lines } = set;
  const boxesOf = (line) => items.slice(line.start, line.end).filter((i) => i.t === 'box' && !i.indent);
  const forced = (line) => items[line.end].t === 'pen' && items[line.end].p <= -10000;
  const shys = runs.map(() => new Set()); // offsets before which a soft hyphen goes
  const hangs = runs.map(() => new Map()); // offset -> left protrusion of the line starting there
  const cuts = runs.map(() => new Set()); // offsets where the spacing changes
  const starts = []; // [run, offset, line] where each line's spacing begins
  lines.forEach((line, i) => {
    const first = boxesOf(line)[0];
    if (!first) return;
    const brk = i ? items[lines[i - 1].end] : null;
    if (brk?.hyphen) {
      const last = boxesOf(lines[i - 1]).at(-1);
      if (runs[last.run].text[last.end - 1] !== SHY) shys[last.run].add(last.end);
    }
    let [run, offset] = [first.run, first.start];
    if (brk?.t === 'pen' && !forced(lines[i - 1])) {
      // Inside a word: the spacing changes at the next space, so the rest of the word stays whole.
      for (; run < runs.length; run++, offset = 0) {
        const at = runs[run].text?.slice(offset).search(/[ \t\n\r\f]/) ?? -1;
        if (at >= 0) {
          offset += at;
          break;
        }
      }
      if (run === runs.length) return;
    } else if (line.L) hangs[run].set(offset, line.L);
    if (i) {
      cuts[run].add(offset);
      starts.push([run, offset, i]);
    }
  });
  const lineAt = (run, offset) => {
    let line = 0;
    for (const [r, o, i] of starts) if (r < run || (r === run && o <= offset)) line = i;
    return line;
  };

  const align = getComputedStyle(element).textAlign;
  const fills = []; // [run, offset, float] that keep the browser from putting more on a ragged line
  if (ragged) {
    const sides = align === 'center' ? ['left', 'right'] : align === 'right' || align === 'end' ? ['left'] : ['right'];
    lines.forEach((line, i) => {
      if (forced(line) || line.overfull || !boxesOf(line).length) return;
      const [run, offset] = starts.find((s) => s[2] === i)?.slice(0, 2) ?? [boxesOf(line)[0].run, boxesOf(line)[0].start];
      const room = Math.max(0, line.target - line.natural - RAG_SLACK_PX);
      const floats = sides.map((side) => {
        const float = document.createElement('span');
        float.dataset.c = 'fill';
        float.style.cssText = `float:${side};display:block;height:1px;margin:0;padding:0;border:0;width:${room / sides.length}px`;
        return float;
      });
      fills.push({ run, offset, line: i, floats });
      cuts[run].add(offset);
    });
  }

  const spacing = lines.map((line) => {
    const chars = boxesOf(line).reduce((n, b) => n + b.chars, 0);
    return {
      track: chars ? line.track / chars : 0,
      r: Math.max(-1, Number.isFinite(line.r) ? line.r : 0),
      spaces: items.slice(line.start, line.end).filter((it) => it.t === 'glue' && it.y !== Infinity).length,
      held: !forced(line) && !line.overfull,
      segments: [],
    };
  });
  const undo = [];
  const placed = runs.map(() => []); // the new text nodes of each run, with the source span of each
  runs.forEach((run, r) => {
    if (!run.node || !run.text) return;
    const offsets = [...new Set([0, run.text.length, ...cuts[r], ...hangs[r].keys()])].sort((a, b) => a - b);
    const nodes = [];
    offsets.forEach((from, i) => {
      if (i + 1 === offsets.length) return;
      const to = offsets[i + 1];
      const line = spacing[lineAt(r, from)];
      const space = measure(' ', run);
      const word = line.r * (line.r > 0 ? space / 2 : space / 4) - line.track;
      const span = segment();
      // On the span that holds the text: an empty spacer before it stays on the line above.
      if (hangs[r].has(from)) span.style.marginLeft = `${-hangs[r].get(from)}px`;
      if (!ragged) span.style.wordSpacing = `${word}px`;
      if (line.track) {
        span.style.letterSpacing = `${run.spacing + line.track}px`;
        // Chromium drops ligatures from spaced text unless the features are asked for by name.
        const own = run.features === 'normal' ? '' : `${run.features}, `;
        if (run.ligatures) span.style.fontFeatureSettings = `${own}"liga" 1, "clig" 1`;
      }
      const inside = [...shys[r]].filter((at) => at > from && at <= to).sort((a, b) => a - b);
      span.textContent = [from, ...inside].map((at, k) => run.text.slice(at, inside[k] ?? to)).join(SHY);
      for (const fill of fills) if (fill.run === r && fill.offset === from) nodes.push(...fill.floats);
      nodes.push(span);
      line.segments.push(span);
      placed[r].push({ from, to, text: span.firstChild, shys: inside, span, written: span.textContent });
    });
    run.node.replaceWith(...nodes);
    undo.push({ original: run.node, data: run.text, nodes, parts: placed[r] });
  });

  // Where the character at `offset` of run `r` now is. `after` picks the soft hyphen that follows it.
  const range = document.createRange();
  const rectOf = (r, offset, after = false) => {
    const part = placed[r].find((p) => offset >= p.from && offset < p.to);
    const at = offset - part.from + part.shys.filter((s) => s <= offset).length + (after ? 1 : 0);
    range.setStart(part.text, at);
    range.setEnd(part.text, at + 1);
    // Chrome also reports the drawn hyphen, on the line above, for the letter after a soft hyphen;
    // the letter's own rectangle is the last one. A soft hyphen's is the one that has width.
    const rects = [...range.getClientRects()].filter((q) => q.width > 0);
    return (after ? rects[0] : rects.at(-1)) ?? range.getBoundingClientRect();
  };
  const edge = element.getBoundingClientRect().left + box.left + box.width;
  let broken = 0;
  // Each pass reads every line, then writes, so a pass costs one layout.
  for (let pass = 0; pass <= REPAIRS; pass++) {
    const seen = lines.map((line, i) => {
      const boxes = boxesOf(line);
      const next = lines[i + 1] && boxesOf(lines[i + 1])[0];
      if (!boxes.length) return null;
      const last = boxes.at(-1);
      const hyphen = items[line.end].hyphen;
      const end = rectOf(last.run, last.end - 1, hyphen && runs[last.run].text[last.end - 1] !== SHY);
      const start = rectOf(boxes[0].run, boxes[0].start);
      const mid = (rect) => (rect.top + rect.bottom) / 2;
      const row = Math.max(start.height, end.height) / 2;
      const wrapped = Math.abs(mid(end) - mid(start)) >= row;
      const ran = next && mid(rectOf(next.run, next.start)) - mid(end) <= row; // the next line's word came up
      const ok = !wrapped && !ran && !(hyphen && !end.width);
      const pad = !hyphen && last.end === runs[last.run].text.length ? runs[last.run].padEnd : 0;
      return { ok, wrapped, off: edge + line.R - (end.right + pad) };
    });
    broken = seen.filter((s) => s && !s.ok).length;
    let changed = false;
    seen.forEach((s, i) => {
      if (!s || !spacing[i].held || !lines[i + 1]) return;
      if (ragged) {
        if (s.ok) return;
        // The next word came up: take more room. This line's own word went down: give some back.
        for (const fill of fills.filter((f) => f.line === i)) {
          for (const float of fill.floats) float.style.width = `${Math.max(0, px(float.style.width) + (s.wrapped ? -1.5 : 2) / fill.floats.length)}px`;
          changed = true;
        }
        return;
      }
      if (!spacing[i].spaces) return;
      // A line that wrapped is drawn tighter; one that held is moved onto the margin.
      const by = s.ok ? s.off - 0.05 : -1.5;
      if (Math.abs(by) < 0.1) return;
      changed = true;
      for (const span of spacing[i].segments) {
        span.style.wordSpacing = `${parseFloat(span.style.wordSpacing) + by / spacing[i].spaces}px`;
      }
    });
    if (!changed) break;
  }
  return { undo, broken, heights: lineHeights(lines.map((line) => {
    const first = boxesOf(line)[0];
    const part = first && placed[first.run].find((p) => first.start >= p.from && first.start < p.to);
    return part && [part.text, first.start - part.from + part.shys.filter((s) => s <= first.start).length + 1];
  })) };
}

/**
 * Height of each line box, given a text position just after each line's first character. A zero-size
 * probe aligned to the top and one to the bottom of the line box read it, then are taken out again.
 */
function lineHeights(positions) {
  const probe = (side) => {
    const el = document.createElement('span');
    el.style.cssText = `display:inline-block;width:0;height:0;margin:0;padding:0;border:0;vertical-align:${side}`;
    return el;
  };
  // Last first, so that splitting a text node leaves the earlier positions in it where they were.
  const probes = positions.map((_, i) => positions.length - 1 - i).map((i) => {
    if (!positions[i]) return null;
    const [head, offset] = positions[i];
    const tail = head.splitText(offset);
    const pair = [probe('top'), probe('bottom')];
    tail.before(...pair);
    return { i, head, tail, pair };
  }).filter(Boolean);
  const heights = [];
  for (const { i, pair } of probes) heights[i] = pair[1].getBoundingClientRect().bottom - pair[0].getBoundingClientRect().top;
  for (const { head, tail, pair } of probes.reverse()) {
    for (const el of pair) el.remove();
    head.appendData(tail.data);
    tail.remove();
  }
  return heights;
}

const RAG_SLACK_PX = 1; // room left on a ragged line beyond its own length, for canvas error
const BODY_RATIO = 1.25; // auto rags type larger than this times the body's
const MIN_JUSTIFY_CHARS = 30; // and measures shorter than this many characters
const STANDFIRST = /standfirst|dek\b|lede|subtitle/i; // and these by name, at any size

/** 'auto' decides from what the element is, how big its type is and how long its lines are. */
function modeFor(element, mode, width) {
  if (mode !== 'auto') return mode;
  if (element.matches('h1, h2, h3, h4, h5, h6')) return 'balance';
  const style = styleOf(element);
  if (STANDFIRST.test(element.className)) return 'ragged';
  if (px(getComputedStyle(element).fontSize) > BODY_RATIO * px(getComputedStyle(document.body).fontSize)) return 'ragged';
  const sample = 'the quick brown fox jumps over the lazy dog ';
  return width / (measure(sample, style) / sample.length) < MIN_JUSTIFY_CHARS ? 'ragged' : 'justify';
}

const median = (values) => values.filter(Boolean).sort((a, b) => a - b)[values.length >> 1];
const DEBOUNCE_MS = 100;
const MIN_MEASURE_EM = 5; // narrower than this there is nothing to justify: visually hidden text, say
const DEFAULT_OPTIONS = { mode: 'justify', hyphenate: true, protrusion: true, expansion: 0.02, minLastChars: 12, looseness: 0 };
const composed = new Set();
const handles = new WeakMap();

/** The reader's selection inside `element` as character offsets, and a way to put it back. */
function keepSelection(element) {
  const selection = getSelection();
  const { anchorNode, focusNode } = selection;
  if (!anchorNode || anchorNode === focusNode && selection.isCollapsed) return () => {};
  if (!element.contains(anchorNode) || !element.contains(focusNode)) return () => {};
  const range = document.createRange();
  const offsetOf = (node, offset) => {
    range.setStart(element, 0);
    range.setEnd(node, offset);
    return range.toString().replaceAll(SHY, '').length;
  };
  const points = [offsetOf(anchorNode, selection.anchorOffset), offsetOf(focusNode, selection.focusOffset)];
  const pointAt = (count) => {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    let last = [element, 0];
    for (let node; (node = walker.nextNode()); ) {
      for (let i = 0; i < node.length; i++) if (node.data[i] !== SHY && count-- === 0) return [node, i];
      last = [node, node.length];
    }
    return last;
  };
  return () => getSelection().setBaseAndExtent(...pointAt(points[0]), ...pointAt(points[1]));
}

/**
 * Sets `element` (a block holding text and inline elements) and keeps it set across resizes.
 * Returns {report, set(), destroy()}. report describes the last setting.
 */
export function compose(element, options = {}) {
  handles.get(element)?.destroy();
  const o = { ...DEFAULT_OPTIONS, ...options };
  let undo = [];
  let probe = null; // 1em wide, so a change of font size is noticed
  const written = new Map(); // style property -> {before, priority, after}
  let styleBefore = null;
  let styleAfter = null;
  let seen = '';
  const measures = () => {
    const cs = getComputedStyle(element);
    return [contentBox(element).width.toFixed(1), element.parentElement?.clientWidth, cs.fontSize, cs.fontFamily, cs.fontWeight, cs.letterSpacing].join();
  };
  let timer;
  let report = null;
  let destroyed = false;

  function write(property, value) {
    const { style } = element;
    if (!written.has(property)) written.set(property, { before: style.getPropertyValue(property), priority: style.getPropertyPriority(property) });
    style.setProperty(property, value);
    written.get(property).after = style.getPropertyValue(property);
  }

  /** Takes back what was written to the style, and nothing the page has written since. */
  function restoreStyle() {
    if (!written.size) return;
    const untouched = element.getAttribute('style') === styleAfter;
    if (!untouched) {
      for (const [property, { before, priority, after }] of written) {
        if (element.style.getPropertyValue(property) !== after) continue;
        if (before) element.style.setProperty(property, before, priority);
        else element.style.removeProperty(property);
      }
    }
    written.clear();
    if (untouched || (styleBefore === null && !element.style.length)) {
      // Set first: Chrome writes style="" back if the attribute is removed before it has caught up
      // with changes made through element.style.
      element.setAttribute('style', styleBefore ?? '');
      if (styleBefore === null) element.removeAttribute('style');
    }
  }

  /** Puts the source nodes back, carrying over any edit the page made to them or to what was drawn. */
  function restore() {
    for (const { original, data, nodes, parts } of undo) {
      const live = nodes.filter((node) => element.contains(node));
      if (!live.length) continue; // the page replaced it
      if (original.data === data) {
        const now = parts.map(({ span, written, from, to }) => {
          if (!element.contains(span)) return '';
          return span.textContent === written ? data.slice(from, to) : span.textContent.replaceAll(SHY, '');
        }).join('');
        if (now !== data) original.data = now;
      }
      live[0].before(original);
      for (const node of nodes) node.remove();
    }
    undo = [];
    if (probe) {
      observer.unobserve(probe);
      probe.remove();
      probe = null;
    }
    restoreStyle();
  }

  function set() {
    mutations.disconnect();
    const reselect = keepSelection(element);
    restore();
    styleBefore = element.getAttribute('style');
    layOut();
    styleAfter = element.getAttribute('style');
    reselect();
    seen = measures();
    mutations.observe(element, { subtree: true, childList: true, characterData: true });
    // The page may hold on to a text node that is now out of the document, and edit that.
    for (const { original } of undo) mutations.observe(original, { characterData: true });
    if (report) element.dispatchEvent(new CustomEvent('compositor:set', { bubbles: true }));
  }

  function layOut() {
    report = null;
    const box = contentBox(element);
    const { width } = box;
    // Detached, hidden or visually hidden: the resize observer sets it if it ever gets room.
    if (!element.isConnected || !(width >= MIN_MEASURE_EM * px(getComputedStyle(element).fontSize))) return;
    const mode = modeFor(element, o.mode, width);
    // The browser's own balancing chose the same breaks as a total-fit one, so it does the work.
    if (mode === 'balance') {
      write('text-wrap-style', 'balance');
      report = { mode };
      return;
    }
    const runs = collect(element);
    const items = buildItems(runs, {
      measure, indent: box.indent, protrusion: o.protrusion,
      hyphenate: o.hyphenate ? hyphenate : () => [],
    });
    if (!items.some((i) => i.t === 'box' && !i.indent)) return;
    const ragged = mode === 'ragged';
    const align = getComputedStyle(element).textAlign;
    // Only a flush-left line has a left margin for punctuation to hang into.
    const flush = align === 'left' || align === 'start' || align === 'justify';
    if (ragged && !flush) for (const item of items) if (item.pl) item.pl = 0;
    const result = setParagraph(items, width, { ...o, mode });
    // The browser breaks the lines, so the box must have room for what hangs past the measure.
    const hang = Math.max(0, ...result.lines.map((l) => l.R));
    const cs = getComputedStyle(element);
    const { marginRight, width: cssWidth } = cs;
    // A ragged setting keeps the author's alignment; justification is done line by line here.
    if (!ragged || align === 'justify') write('text-align', 'left');
    for (const [property, value] of [
      ['white-space-collapse', 'collapse'], ['text-wrap-mode', 'wrap'], ['text-wrap-style', 'auto'], ['hyphens', 'manual'],
      ['hyphenate-character', '"-"'], ['overflow-wrap', 'normal'], ['word-break', 'normal'], ['margin-right', `${px(marginRight) - hang}px`],
    ]) write(property, value);
    // An element with a width of its own does not grow into the freed margin.
    if (contentBox(element).width < width + hang - 0.1) write('width', `${px(cssWidth) + hang}px`);
    const drawn = render(element, runs, items, result, box, hang, ragged);
    const lineHeight = px(getComputedStyle(element).lineHeight) || median(drawn.heights);
    undo = drawn.undo;
    probe = document.createElement('span');
    probe.dataset.c = 'probe';
    probe.style.cssText = 'position:absolute;left:0;top:0;width:1em;height:0;margin:0;padding:0;border:0;visibility:hidden';
    element.append(probe);
    observer.observe(probe);
    report = {
      mode,
      lines: result.lines.length,
      // Lines that something on them (a superscript, say) has pushed off the leading.
      uneven: drawn.heights.flatMap((h, i) => (Math.abs(h - lineHeight) > 1 ? [i] : [])),
      broken: drawn.broken,
      demerits: result.demerits,
      rivers: result.rivers.length,
      hyphens: result.lines.filter((l) => l.flagged).length,
      tracked: result.lines.filter((l) => l.track).length,
      overfull: result.lines.filter((l) => l.overfull).length,
      ratios: result.lines.map((l) => l.r),
    };
  }

  // A paragraph the page has removed is put back as it was and let go.
  const reset = () => (element.isConnected ? set() : handle.destroy());
  const later = () => {
    clearTimeout(timer);
    timer = setTimeout(reset, DEBOUNCE_MS);
  };
  const observer = new ResizeObserver(() => {
    if (measures() !== seen) later();
  });
  const mutations = new MutationObserver(later);
  const fontsArrived = () => {
    widths.clear();
    reset();
  };
  const handle = {
    get report() {
      return report;
    },
    set() {
      if (!destroyed) set();
    },
    destroy() {
      if (destroyed) return;
      destroyed = true;
      observer.disconnect();
      mutations.disconnect();
      clearTimeout(timer);
      document.fonts.removeEventListener('loadingdone', fontsArrived);
      composed.delete(element);
      handles.delete(element);
      report = null;
      const reselect = keepSelection(element);
      restore();
      reselect();
    },
  };

  install();
  composed.add(element);
  try {
    set();
  } catch (error) {
    composed.delete(element);
    throw error;
  }
  observer.observe(element);
  if (element.parentElement) observer.observe(element.parentElement);
  document.fonts.addEventListener('loadingdone', fontsArrived);
  handles.set(element, handle);
  return handle;
}

// A whole class token or a part of one set off by - or _: "post-meta", not "metadata".
const BYLINE = /(^|[-_\s])(byline|dateline|author|kicker|credit|meta)($|[-_\s])/i;
const MONOSPACE = /mono|courier|consolas|menlo/i;

/** Why setProse leaves an element as the page has it, or null. */
function byDesign(element, mode) {
  const cs = getComputedStyle(element);
  if (element.closest('[data-compositor="off"]')) return 'opted out';
  if (element.matches('address') || BYLINE.test(`${element.className} ${element.getAttribute('rel') ?? ''}`)) return 'byline';
  const styles = [cs, ...[...element.querySelectorAll('*')].map((el) => getComputedStyle(el))];
  if (styles.some((s) => s.direction === 'rtl')) return 'right-to-left';
  if (cs.whiteSpaceCollapse !== 'collapse') return 'preformatted';
  if (styles.some((s) => s.textTransform !== 'none')) return 'text-transform';
  if (MONOSPACE.test(cs.fontFamily.split(',')[0]) || /\bmonospace\b/.test(cs.fontFamily)) return 'monospace';
  // The initial value is "start", so any of these was chosen. Balancing keeps a heading's alignment.
  if (/left|right|center|end/.test(cs.textAlign) && modeFor(element, mode, contentBox(element).width) !== 'balance') {
    return 'aligned by the author';
  }
  return null;
}

/**
 * Sets every element of a list (a NodeList of paragraphs, say) once the fonts are in, choosing a
 * mode for each unless told. Elements left as the browser set them are returned in `skipped`, each
 * with the reason.
 */
export async function setProse(elements, options) {
  await document.fonts.ready;
  const o = { mode: 'auto', ...options };
  const set = [];
  const skipped = [];
  for (const element of elements) {
    handles.get(element)?.destroy(); // judge the page's own style, not an earlier setting's
    const reason = byDesign(element, o.mode);
    if (reason) {
      skipped.push({ element, reason });
      continue;
    }
    try {
      set.push(compose(element, o));
    } catch (error) {
      if (!(error instanceof Unsupported)) throw error;
      console.warn(error.message, element);
      skipped.push({ element, reason: error.message, error });
    }
  }
  return { set, skipped };
}

// ---- Copying gives back the source text -------------------------------------------------------

let installed = false;
function install() {
  if (installed) return;
  installed = true;
  document.addEventListener('copy', (event) => {
    const selection = getSelection();
    // A page's own handler wins.
    if (event.defaultPrevented || !selection.rangeCount || selection.isCollapsed || !event.clipboardData) return;
    const ranges = Array.from({ length: selection.rangeCount }, (_, i) => selection.getRangeAt(i));
    if (![...composed].some((el) => ranges.some((r) => r.intersectsNode(el)))) return;
    const text = selection.toString();
    const holder = document.createElement('div');
    for (const range of ranges) holder.append(range.cloneContents());
    for (const el of holder.querySelectorAll('[data-c="fill"], [data-c="probe"]')) el.remove();
    for (const el of holder.querySelectorAll('[data-c="seg"]')) el.replaceWith(...el.childNodes);
    holder.normalize();
    event.clipboardData.setData('text/plain', text.replaceAll('\u00ad', ''));
    event.clipboardData.setData('text/html', holder.innerHTML.replaceAll('\u00ad', ''));
    event.preventDefault();
  });
}

// ---- Measuring what is on screen, whoever set it ----------------------------------------------

/**
 * Lines of a laid-out element as the browser drew them: {gaps: [{x0, x1, natural}], ratio,
 * hyphenated, top, bottom}, x from the column's left edge and y from the element's top. Works on native text and on composed text alike.
 */
export function readLines(element) {
  const box = contentBox(element);
  const bounds = element.getBoundingClientRect();
  const left = bounds.left + box.left;
  const lines = [];
  const range = document.createRange();
  let line = null;
  let previous = null; // last fragment placed: {right, mid, text}
  let space = 0; // natural width of the space since the previous fragment, 0 if none
  for (const run of collect(element)) {
    if (run.br) continue;
    const size = px(getComputedStyle(run.node.parentElement).fontSize);
    for (const m of run.text.matchAll(SPACE_OR_WORD)) {
      if (/^[ \t\n\r\f]/.test(m[0])) {
        space = measure(' ', run);
        continue;
      }
      range.setStart(run.node, m.index);
      range.setEnd(run.node, m.index + m[0].length);
      // A word the browser hyphenated has one rectangle per line.
      [...range.getClientRects()].filter((rect) => rect.width > 0.5).forEach((rect, part) => {
        const mid = (rect.top + rect.bottom) / 2;
        if (!line || Math.abs(mid - previous.mid) > size * 0.7) {
          if (line) line.hyphenated = part > 0 || (!space && !/[–—]$/.test(previous.text));
          line = { gaps: [], hyphenated: false, top: rect.top - bounds.top, bottom: rect.bottom - bounds.top, right: rect.right, space: measure(' ', run) };
          lines.push(line);
        } else if (space && !part) {
          line.gaps.push({ x0: previous.right - left, x1: rect.left - left, natural: space });
        }
        line.right = rect.right;
        previous = { right: rect.right, mid, text: m[0] };
        space = 0;
      });
    }
  }
  const ratioOf = (gap, natural) => (gap - natural) / (gap > natural ? natural / 2 : natural / 3);
  lines.forEach((l, i) => {
    if (i === lines.length - 1) l.ratio = 0;
    else if (l.gaps.length) l.ratio = l.gaps.reduce((s, g) => s + ratioOf(g.x1 - g.x0, g.natural), 0) / l.gaps.length;
    // A line of one word cannot justify; count its shortfall as if it sat in one space.
    else l.ratio = ratioOf(l.space + Math.max(0, left + box.width - l.right), l.space);
  });
  return lines;
}
const SPACE_OR_WORD = /[ \t\n\r\f]+|[^ \t\n\r\f–—]*[–—]+|[^ \t\n\r\f–—]+/g;

/** Totals for measured lines. Demerits use the paper's published values (alpha = gamma = 3000). */
export function summarize(paragraphs) {
  const totals = { lines: 0, rivers: 0, hyphens: 0, worstStretch: 0, worstSqueeze: 0, looseLines: 0, demerits: 0 };
  for (const lines of paragraphs) {
    totals.lines += lines.length;
    totals.rivers += findRivers(lines.map((l) => l.gaps)).length;
    let prev = { fitness: 1, hyphenated: false };
    for (const l of lines) {
      totals.hyphens += l.hyphenated;
      totals.worstStretch = Math.max(totals.worstStretch, l.ratio);
      totals.worstSqueeze = Math.min(totals.worstSqueeze, l.ratio);
      totals.looseLines += l.ratio > 1;
      const fitness = l.ratio < -0.5 ? 0 : l.ratio <= 0.5 ? 1 : l.ratio <= 1 ? 2 : 3;
      let d = (1 + 100 * Math.abs(l.ratio) ** 3 + (l.hyphenated ? 50 : 0)) ** 2;
      if (l.hyphenated && prev.hyphenated) d += 3000;
      if (Math.abs(fitness - prev.fitness) > 1) d += 3000;
      totals.demerits += d;
      prev = { fitness, hyphenated: l.hyphenated };
    }
  }
  return totals;
}
