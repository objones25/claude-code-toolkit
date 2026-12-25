// Check every [data-theme="..."] block in a CSS file against atelier's 23 WCAG 2 contrast pairs.
// Colors may be oklch(L% C H), #rgb, #rrggbb or rgb(r g b). Exits 1 on a failing pair, 2 on a token it cannot read.
// node check-theme.mjs themes/brand.css
import { readFileSync } from 'node:fs';
import { PAIRS, luminance } from './forge.mjs';

const file = process.argv[2];
if (!file) { console.error('usage: node check-theme.mjs <theme.css>'); process.exit(2); }

const toLinear = (v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
function lum(value, where) {
  let m;
  if ((m = value.match(/^oklch\(\s*([\d.]+)(%?)\s+([\d.]+)\s+([\d.]+)/))) return luminance([m[2] ? m[1] / 100 : +m[1], +m[3], +m[4]]);
  if ((m = value.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i))) {
    const h = m[1].length === 3 ? [...m[1]].map((c) => c + c).join('') : m[1];
    const [r, g, b] = [0, 2, 4].map((i) => toLinear(parseInt(h.slice(i, i + 2), 16) / 255));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  if ((m = value.match(/^rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)/))) {
    const [r, g, b] = [m[1], m[2], m[3]].map((x) => toLinear(x / 255));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  console.error(`check-theme: ${where} is "${value}"; write it as oklch(), hex or rgb() so it can be measured`);
  process.exit(2);
}

const css = readFileSync(file, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
const blocks = [...css.matchAll(/\[data-theme="([^"]+)"\]\s*\{([^}]*)\}/g)];
if (!blocks.length) { console.error(`check-theme: no [data-theme="..."] block in ${file}`); process.exit(2); }
let failures = 0;
for (const [, name, body] of blocks) {
  const tokens = Object.fromEntries([...body.matchAll(/--([\w-]+)\s*:\s*([^;]+);/g)].map(([, k, val]) => [k, val.trim()]));
  for (const [fg, bg, min] of PAIRS) {
    for (const t of [fg, bg]) if (!(t in tokens)) { console.error(`check-theme: ${name} has no --${t}; every theme sets all contract colors`); process.exit(2); }
    const a = lum(tokens[fg], `${name} --${fg}`), b = lum(tokens[bg], `${name} --${bg}`);
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    if (ratio < min) { failures++; console.log(`FAIL ${name}: --${fg} on --${bg} = ${ratio.toFixed(2)}:1, needs ${min}`); }
  }
  console.log(`${name}: ${failures ? 'checked' : 'all 23 pairs pass'}`);
}
process.exit(failures ? 1 : 0);
