/** One hyphenator for English text: British patterns for en-GB, American for any other en. */
export const byLang = ({ us, gb }) => (word, leftMin, rightMin, lang) =>
  (/^en-gb\b/i.test(lang ?? '') ? gb : us)(word, leftMin, rightMin);

// Liang's pattern hyphenation (F. M. Liang, "Word Hy-phen-a-tion by Com-put-er", Stanford, 1983).
export function createHyphenator(patterns, exceptions = '') {
  const table = new Map();
  let longest = 0;
  for (const pattern of patterns.split(/\s+/).filter(Boolean)) {
    const letters = pattern.replace(/\d/g, '');
    const points = new Array(letters.length + 1).fill(0);
    let at = 0;
    for (const c of pattern) {
      if (c >= '0' && c <= '9') points[at] = Number(c);
      else at++;
    }
    table.set(letters, points);
    longest = Math.max(longest, letters.length);
  }
  const fixed = new Map();
  for (const entry of exceptions.split(/\s+/).filter(Boolean)) {
    const cuts = [];
    let at = 0;
    for (const c of entry) {
      if (c === '-') cuts.push(at);
      else at++;
    }
    fixed.set(entry.replaceAll('-', ''), cuts);
  }

  /** Indices at which `word` (letters only) may be cut. */
  return function hyphenate(word, leftMin = 2, rightMin = 3) {
    const n = word.length;
    if (n < leftMin + rightMin) return [];
    const lower = word.toLowerCase();
    let cuts = fixed.get(lower);
    if (!cuts) {
      const dotted = `.${lower}.`;
      const points = new Array(dotted.length + 1).fill(0);
      for (let i = 0; i < dotted.length; i++) {
        for (let j = i + 1; j <= Math.min(dotted.length, i + longest); j++) {
          const found = table.get(dotted.slice(i, j));
          if (found) for (let k = 0; k < found.length; k++) points[i + k] = Math.max(points[i + k], found[k]);
        }
      }
      cuts = [];
      for (let k = 1; k < n; k++) if (points[k + 1] % 2) cuts.push(k);
    }
    return cuts.filter((k) => k >= leftMin && n - k >= rightMin);
  };
}
