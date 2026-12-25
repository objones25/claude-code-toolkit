// Text runs -> Knuth-Plass boxes, glue and penalties. Pure: the caller supplies the measure.
// Contents: HYPHEN_PENALTY, the space and break patterns, buildItems.
import { protrusionOf } from './protrusion.js';

export const HYPHEN_PENALTY = 50;
const SPACE = /[ \t\n\r\f]+|\u00a0|[^ \t\n\r\f\u00a0]+/g;
const BREAK_AFTER = /[-‐–—](?=[\p{L}“‘(])/gu;

/**
 * runs: {text, lang?, noHyphen?, italic?, padStart?, padEnd?} in reading order, or {br: true}.
 * measure(string, run) returns a width. Each box records {run, start, end} in its run's text.
 */
export function buildItems(runs, { measure, hyphenate, indent = 0, protrusion = true, leftMin = 3, rightMin = 3 }) {
  const items = [];
  let word = []; // fragments of the current word: {run, start, end}
  let glue = null;
  if (indent) items.push({ t: 'box', w: indent, chars: 0, pl: 0, pr: 0, indent: true });

  const hang = (char, run, side) => (protrusion ? (protrusionOf(char, run.italic)[side] * measure(char, run)) / 1000 : 0);
  // TeX lets a space shrink by a third. EB Garamond's is narrow, so a fifth here.
  const space = (run, r) => {
    const w = measure(' ', run);
    return { t: 'glue', w, y: w / 2, z: w / 5, run: r };
  };
  const pad = () => items.push({ t: 'box', w: 0, chars: 0, pl: 0, pr: 0, indent: true });
  const pushSpace = () => {
    // Nothing to space after at the start of a paragraph or of a line after <br>.
    if (glue && items.at(-1)?.t === 'box' && !(indent && items.length === 1)) items.push(glue);
    glue = null;
  };
  const finishLine = () => items.push({ t: 'glue', w: 0, y: Infinity, z: 0 }, { t: 'pen', w: 0, p: -10000 });

  const flushWord = () => {
    if (!word.length) return;
    const text = word.map((f) => runs[f.run].text.slice(f.start, f.end)).join('');
    const runAt = (pos) => {
      for (const f of word) {
        if (pos < f.end - f.start) return runs[f.run];
        pos -= f.end - f.start;
      }
      return runs[word.at(-1).run];
    };
    // Break positions inside the word: after explicit hyphens and dashes, and from the patterns.
    const cuts = new Map();
    for (const m of text.matchAll(BREAK_AFTER)) cuts.set(m.index + 1, 'explicit');
    let from = 0;
    for (const part of text.split(/(?<=[–—])/)) {
      // As in TeX: a word with its own hyphen gets no more, and only the first run of letters is cut.
      const letters = !/[-‐\u00ad]/.test(part) && /\p{L}+/u.exec(part);
      if (letters) {
        const run = runAt(from + letters.index);
        if (!run.noHyphen && /^en\b/i.test(run.lang ?? 'en')) {
          for (const k of hyphenate(letters[0], leftMin, rightMin, run.lang)) cuts.set(from + letters.index + k, 'pattern');
        }
      }
      from += part.length;
    }
    for (const m of text.matchAll(/\u00ad(?=.)/g)) cuts.set(m.index + 1, 'pattern');

    let pos = 0;
    for (const f of word) {
      const run = runs[f.run];
      const length = f.end - f.start;
      const own = run.text.slice(f.start, f.end);
      const inner = [...cuts.keys()].filter((c) => c > pos && c < pos + length).sort((a, b) => a - b);
      const edges = [0, ...inner.map((c) => c - pos), length];
      for (let i = 0; i + 1 < edges.length; i++) {
        const [a, b] = [edges[i], edges[i + 1]];
        // Differences of prefix widths keep the kerning across a possible break.
        let w = measure(own.slice(0, b), run) - (a ? measure(own.slice(0, a), run) : 0);
        if (f.start + a === 0) w += run.padStart ?? 0;
        if (f.start + b === run.text.length) w += run.padEnd ?? 0;
        const chars = [...own.slice(a, b)];
        const box = {
          t: 'box', w, chars: chars.length, run: f.run, start: f.start + a, end: f.start + b,
          pl: hang(chars[0], run, 0), pr: hang(chars.at(-1), run, 1),
        };
        items.push(box);
        const kind = cuts.get(pos + b);
        if (kind === 'explicit') items.push({ t: 'pen', w: 0, p: HYPHEN_PENALTY, flagged: true, pr: box.pr });
        else if (kind) {
          items.push({ t: 'pen', w: measure('-', run), p: HYPHEN_PENALTY, flagged: true, hyphen: true, pr: hang('-', run, 1) });
        }
      }
      pos += length;
    }
    word = [];
  };

  runs.forEach((run, r) => {
    if (run.br) {
      flushWord();
      glue = null;
      finishLine();
      return;
    }
    for (const m of run.text.matchAll(SPACE)) {
      if (/^[ \t\n\r\f]/.test(m[0])) {
        flushWord();
        glue ??= space(run, r);
      } else if (m[0] === '\u00a0') {
        // CSS stretches it with the other spaces, so it is glue too, but never a break.
        flushWord();
        pushSpace();
        if (items.at(-1)?.t !== 'box') pad();
        items.push({ ...space(run, r), nobreak: true });
        pad();
      } else {
        pushSpace();
        word.push({ run: r, start: m.index, end: m.index + m[0].length });
      }
    }
  });
  flushWord();
  finishLine();
  return items;
}
