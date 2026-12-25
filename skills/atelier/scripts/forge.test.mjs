// node --test scripts/*.test.mjs   (from the skill folder)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { readdirSync, writeFileSync, mkdtempSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { forgeTheme, contrast } from './forge.mjs';

const here = new URL('.', import.meta.url).pathname;
const themes = new URL('../assets/foundations/themes/', import.meta.url).pathname;

test('forge passes every pair across hues, chromas, modes and accent offsets', () => {
  for (let hue = 0; hue < 360; hue += 10) for (const chroma of [0, 0.1, 0.2, 0.3]) for (const dark of [false, true]) for (const off of [0, 120, 200]) {
    for (const r of forgeTheme({ hue, chroma, dark, accentHue: hue + off }).report) assert.ok(r.ratio >= r.min, `hue ${hue} c ${chroma} dark ${dark} +${off}: ${r.fg}/${r.bg} ${r.ratio.toFixed(2)}`);
  }
});

test('white on black is 21:1', () => assert.ok(Math.abs(contrast([1, 0, 0], [0, 0, 0]) - 21) < 0.01));

test('every shipped theme passes check-theme', () => {
  for (const f of readdirSync(themes)) execFileSync('node', [join(here, 'check-theme.mjs'), join(themes, f)]);
});

test('check-theme fails a low-contrast theme and names the pair', () => {
  const dir = mkdtempSync(join(tmpdir(), 'atelier-'));
  const css = forgeTheme({ name: 'x', hue: 200 }).css.replace(/--ink-3: [^;]+;/, '--ink-3: #bbbbbb;');
  writeFileSync(join(dir, 'x.css'), css);
  const r = spawnSync('node', [join(here, 'check-theme.mjs'), join(dir, 'x.css')], { encoding: 'utf8' });
  assert.equal(r.status, 1);
  assert.match(r.stdout, /--ink-3 on --bg/);
});

test('forge-cli rejects a missing name with a reason', () => {
  const r = spawnSync('node', [join(here, 'forge-cli.mjs'), '--hue', '20'], { encoding: 'utf8' });
  assert.equal(r.status, 2);
  assert.match(r.stderr, /--name is required/);
});
