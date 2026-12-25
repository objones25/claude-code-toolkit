// Run from a folder where `npm install` has been run: node --test qa.test.mjs
import { test, before } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = (p) => fileURLToPath(new URL(p, import.meta.url));
const THEMES = ['attr', 'class', 'dark', 'light', 'query'];
const EVERYWHERE = [1440, 390].flatMap((w) => [...THEMES.map((t) => `${w}/${t}`), `${w}/light/forced-colors`, `${w}/light/reduced-motion`]).sort();
const only = (suffix) => [`1440/${suffix}`, `390/${suffix}`];

const qa = (args) => spawnSync(process.execPath, [here('./qa.mjs'), ...args], { encoding: 'utf8', timeout: 120000 });
let out, run, report;
before(() => {
  out = mkdtempSync(join(tmpdir(), 'layout-qa-'));
  run = qa([here('./fixtures/qa.config.json'), '--out', out]);
  report = JSON.parse(readFileSync(join(out, 'report.json'), 'utf8'));
});
process.on('exit', () => out && rmSync(out, { recursive: true, force: true }));

test('the clean page has no failures, explained exclusions included', () => {
  assert.deepEqual(report.failures.filter((f) => f.page === 'clean.html'), []);
});

test('the planted page fails exactly as planted, in the settings that were planted', () => {
  const got = Object.fromEntries(report.failures.filter((f) => f.page === 'defects.html').map((f) => [`${f.kind} ${f.key}`, f.where]));
  const expected = Object.fromEntries([
    'page-overflow body', 'overflow #spill', 'overflow #after', 'clipped #cut', 'clipped #field', 'overlap #under',
    'wrap #wrap', 'unit-split #unit', 'scroller #scroll', 'font #face', 'numerals #figures', 'unexplained #unexplained',
    'console planted console error', 'console Failed to load resource: the server responded with a status of 404 (Not Found)',
    'exception planted exception', 'request /missing.png',
    'axe image-alt #noalt', 'axe scrollable-region-focusable #scroll',
  ].map((k) => [k, EVERYWHERE]));
  Object.assign(expected, {
    'clipped #in-dark': only('dark'), 'clipped #in-class': only('class'), 'clipped #in-attr': only('attr'), 'clipped #in-query': only('query'),
    'clipped #in-still': only('light/reduced-motion'), 'clipped #in-forced': only('light/forced-colors'),
  });
  assert.deepEqual(Object.keys(got).sort(), Object.keys(expected).sort());
  assert.deepEqual(got, expected);
});

test('failures exit 1 and reach the markdown report', () => {
  assert.equal(run.status, 1, run.stderr);
  assert.match(readFileSync(join(out, 'report.md'), 'utf8'), /\| defects\.html \| unit-split \|/);
});

test('a bad config exits 2 and names the problem', () => {
  const file = join(out, 'bad.json');
  for (const [config, message] of [
    [{ root: '.', pages: ['a.html'], theme: [] }, /unknown key "theme"/],
    [{ root: '.', pages: [] }, /"pages"/],
    [{ baseUrl: 'https://example.com', pages: ['/'] }, /allowRemote/],
  ]) {
    writeFileSync(file, JSON.stringify(config));
    const r = qa([file, '--out', out]);
    assert.equal(r.status, 2, r.stderr);
    assert.match(r.stderr, message);
  }
});
