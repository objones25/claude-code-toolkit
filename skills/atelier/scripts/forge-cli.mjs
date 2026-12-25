// Forge a theme from a seed and print it as CSS. Exits 1 if any contrast pair fails (it should not).
// node forge-cli.mjs --name harbor --seed "harbor ops" [--hue 0-359] [--chroma 0-0.3] [--accent 0-359]
//                    [--dark] [--pairing editorial|instrument|grotesk|technical|print|terminal|book] [--radius sharp|soft|round]
import { parseArgs } from 'node:util';
import { forgeTheme, hueFromText, PAIRINGS, RADII } from './forge.mjs';

const { values: v } = parseArgs({ options: {
  name: { type: 'string' }, seed: { type: 'string' }, hue: { type: 'string' }, chroma: { type: 'string', default: '0.14' },
  accent: { type: 'string' }, dark: { type: 'boolean', default: false },
  pairing: { type: 'string', default: 'editorial' }, radius: { type: 'string', default: 'soft' },
} });
const die = (msg) => { console.error(`forge: ${msg}`); process.exit(2); };
if (!v.name || !/^[a-z][a-z0-9-]*$/.test(v.name)) die('--name is required, lowercase kebab-case (it becomes data-theme="<name>")');
if (v.hue === undefined && v.seed === undefined) die('give --hue (0-359) or --seed "<text>"');
if (!(v.pairing in PAIRINGS)) die(`--pairing must be one of ${Object.keys(PAIRINGS).join(', ')}`);
if (!(v.radius in RADII)) die(`--radius must be one of ${Object.keys(RADII).join(', ')}`);
const hue = v.hue !== undefined ? Number(v.hue) : hueFromText(v.seed);
const chroma = Number(v.chroma);
if (!(hue >= 0 && hue < 360)) die('--hue must be 0-359');
if (!(chroma >= 0 && chroma <= 0.3)) die('--chroma must be 0-0.3');
const accentHue = v.accent !== undefined ? Number(v.accent) : (hue + 20) % 360;

const { css, report, adjusted } = forgeTheme({ name: v.name, hue, chroma, accentHue, dark: v.dark, pairing: v.pairing, radius: v.radius });
process.stdout.write(css);
const failed = report.filter((r) => r.ratio < r.min);
console.error(`forge: ${report.length - failed.length}/${report.length} contrast pairs pass${adjusted.length ? '; repaired ' + adjusted.join(', ') : ''}`);
if (failed.length) process.exit(1);
