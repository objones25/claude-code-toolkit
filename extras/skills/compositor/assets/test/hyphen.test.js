import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHyphenator, byLang } from '../hyphen.js';
import { patterns as gbPatterns, exceptions as gbExceptions } from '../patterns-en-gb.js';
import { patterns, exceptions } from '../patterns-en-us.js';

const hyphenate = createHyphenator(patterns, exceptions);
const show = (word) => {
  const cuts = hyphenate(word);
  return [0, ...cuts].map((from, i) => word.slice(from, cuts[i])).join('-');
};

test('known words from the TeXbook and the en-us exception list', () => {
  // TeXbook appendix H works through "hyphenation"; the rest are in hyph-en-us.hyp.txt.
  for (const expected of ['hy-phen-ation', 'al-go-rithm', 'as-so-ciate', 'ref-or-ma-tion', 'ta-ble', 'present', 'project']) {
    assert.equal(show(expected.replaceAll('-', '')), expected);
  }
});

test('agrees with TeX itself (\\showhyphens, left 2, right 3) on 3009 dictionary words', () => {
  const expected = readFileSync(new URL('tex-hyphens.txt', import.meta.url), 'utf8').trim().split('\n');
  assert.equal(expected.length, 3009);
  const wrong = expected.filter((e) => show(e.replaceAll('-', '')) !== e);
  assert.deepEqual(wrong.map((e) => [e, show(e.replaceAll('-', ''))]), []);
});

test('case does not change the break points, and short words are never cut', () => {
  assert.deepEqual(hyphenate('Hyphenation'), hyphenate('hyphenation'));
  assert.deepEqual(hyphenate('into'), []);
  assert.deepEqual(hyphenate(''), []);
});

test('left and right minimums are honoured', () => {
  for (const [left, right] of [[2, 3], [4, 4], [5, 2]]) {
    for (const word of ['hyphenation', 'representation', 'typographical']) {
      for (const cut of hyphenate(word, left, right)) {
        assert.ok(cut >= left && word.length - cut >= right, `${word} ${cut}`);
      }
    }
  }
});

test('British patterns agree with TeX (hyph-en-gb) on the same 3009 words', () => {
  const gb = createHyphenator(gbPatterns, gbExceptions);
  const expected = readFileSync(new URL('tex-hyphens-gb.txt', import.meta.url), 'utf8').trim().split('\n');
  assert.equal(expected.length, 3009);
  const cut = (word) => {
    const cuts = gb(word);
    return [0, ...cuts].map((from, i) => word.slice(from, cuts[i])).join('-');
  };
  assert.deepEqual(expected.filter((e) => cut(e.replaceAll('-', '')) !== e), []);
});

test('lang picks the patterns: en-GB is British, any other en is American', () => {
  const pick = byLang({ us: hyphenate, gb: createHyphenator(gbPatterns, gbExceptions) });
  const word = 'acknowledgment';
  assert.notDeepEqual(pick(word, 2, 3, 'en-GB'), pick(word, 2, 3, 'en-US'));
  assert.deepEqual(pick(word, 2, 3, 'en'), pick(word, 2, 3, 'en-US'));
  assert.deepEqual(pick(word, 2, 3, undefined), pick(word, 2, 3, 'en-US'));
  assert.deepEqual(pick(word, 2, 3, 'en-gb'), pick(word, 2, 3, 'en-GB'));
});
