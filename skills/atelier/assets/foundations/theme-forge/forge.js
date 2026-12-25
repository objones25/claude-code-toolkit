// theme-forge core: seed -> a complete atelier theme that passes WCAG 2 contrast.
// Pure functions, no DOM. Used by theme-forge.js (UI) and scripts/test-forge.mjs.

export const PAIRINGS = {
  editorial: { display: '"Fraunces", Georgia, serif', body: '"Newsreader", Georgia, serif', mono: '"IBM Plex Mono", ui-monospace, monospace', families: 'Fraunces:opsz,wght@9..144,400..700&family=Newsreader:opsz,wght@6..72,400..600&family=IBM+Plex+Mono:wght@400;500' },
  instrument: { display: '"Instrument Serif", Georgia, serif', body: '"Geist", system-ui, sans-serif', mono: '"Geist Mono", ui-monospace, monospace', families: 'Instrument+Serif:ital@0;1&family=Geist:wght@400;500;600&family=Geist+Mono:wght@400;500' },
  grotesk: { display: '"Archivo", "Helvetica Neue", sans-serif', body: '"Archivo", "Helvetica Neue", sans-serif', mono: '"IBM Plex Mono", ui-monospace, monospace', families: 'Archivo:wdth,wght@62..125,400..800&family=IBM+Plex+Mono:wght@400;500' },
  technical: { display: '"Space Grotesk", system-ui, sans-serif', body: '"Space Grotesk", system-ui, sans-serif', mono: '"IBM Plex Mono", ui-monospace, monospace', families: 'Space+Grotesk:wght@400;500;700&family=IBM+Plex+Mono:wght@400;500' },
  print: { display: '"Bricolage Grotesque", system-ui, sans-serif', body: '"Space Mono", ui-monospace, monospace', mono: '"Space Mono", ui-monospace, monospace', families: 'Bricolage+Grotesque:opsz,wght@12..96,400..800&family=Space+Mono:wght@400;700' },
  terminal: { display: '"JetBrains Mono", ui-monospace, monospace', body: '"JetBrains Mono", ui-monospace, monospace', mono: '"JetBrains Mono", ui-monospace, monospace', families: 'JetBrains+Mono:wght@400;500;700' },
  book: { display: '"Literata", Georgia, serif', body: '"Literata", Georgia, serif', mono: '"IBM Plex Mono", ui-monospace, monospace', families: 'Literata:opsz,wght@7..72,400..700&family=IBM+Plex+Mono:wght@400;500' },
};
export const RADII = { sharp: [0, 0, 0], soft: [3, 6, 12], round: [6, 10, 18] };

// pairs the forge guarantees: [fg, bg, minimum ratio]; same list as scripts/check.mjs
export const PAIRS = [
  ['ink', 'bg', 4.5], ['ink-2', 'bg', 4.5], ['ink-3', 'bg', 4.5],
  ['ink', 'surface', 4.5], ['ink-2', 'surface', 4.5], ['ink-3', 'surface', 4.5],
  ['ink', 'surface-2', 4.5], ['ink-2', 'surface-2', 4.5],
  ['accent-ink', 'accent', 4.5], ['ink', 'accent-soft', 4.5],
  ['accent', 'bg', 3], ['line-strong', 'bg', 3], ['focus', 'bg', 3],
  ['good', 'bg', 3], ['warn', 'bg', 3], ['bad', 'bg', 3],
  ['viz-1', 'bg', 3], ['viz-2', 'bg', 3], ['viz-3', 'bg', 3], ['viz-4', 'bg', 3], ['viz-5', 'bg', 3], ['viz-6', 'bg', 3], ['viz-seq-hi', 'bg', 3],
];

// OKLCH -> linear sRGB (Björn Ottosson's OKLab matrices), clamped to gamut
function linearRgb([L, C, H]) {
  const a = C * Math.cos((H * Math.PI) / 180), b = C * Math.sin((H * Math.PI) / 180);
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ].map((v) => Math.min(1, Math.max(0, v)));
}
export const luminance = (c) => { const [r, g, b] = linearRgb(c); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
export const contrast = (x, y) => { const a = luminance(x), b = luminance(y); return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05); };
export const css = ([L, C, H]) => `oklch(${(L * 100).toFixed(1)}% ${C.toFixed(3)} ${Math.round(((H % 360) + 360) % 360)})`;

// a stable hue from any text, so a project name can seed its theme
export function hueFromText(text) {
  let h = 2166136261;
  for (const ch of text) h = Math.imul(h ^ ch.codePointAt(0), 16777619);
  return (h >>> 0) % 360;
}

export function forgeTheme({ hue = 35, chroma = 0.16, accentHue = hue, dark = false, name = 'forge', pairing = 'editorial', radius = 'soft' } = {}) {
  const tint = Math.min(chroma * 0.1, 0.016);
  const inkC = Math.min(chroma * 0.15, 0.025);
  const L = dark
    ? { bg: 0.17, surface: 0.205, 'surface-2': 0.25, ink: 0.93, 'ink-2': 0.8, 'ink-3': 0.68, line: 0.31, 'line-strong': 0.54, accent: 0.78, soft: 0.3, status: 0.76, viz: 0.74, seqLo: 0.26, seqHi: 0.86 }
    : { bg: 0.972, surface: 0.99, 'surface-2': 0.935, ink: 0.22, 'ink-2': 0.38, 'ink-3': 0.5, line: 0.86, 'line-strong': 0.58, accent: 0.55, soft: 0.92, status: 0.52, viz: 0.55, seqLo: 0.93, seqHi: 0.45 };
  const accentC = Math.min(chroma, dark ? 0.15 : 0.2);
  const t = {
    bg: [L.bg, tint, hue], surface: [L.surface, tint * 0.5, hue], 'surface-2': [L['surface-2'], tint * 1.3, hue],
    ink: [L.ink, inkC, hue], 'ink-2': [L['ink-2'], inkC, hue], 'ink-3': [L['ink-3'], inkC, hue],
    line: [L.line, tint * 1.4, hue], 'line-strong': [L['line-strong'], tint * 1.4, hue],
    accent: [L.accent, accentC, accentHue], 'accent-soft': [L.soft, Math.min(accentC * 0.3, 0.06), accentHue],
    good: [L.status, 0.13, 150], warn: [L.status, 0.13, 72], bad: [L.status, 0.17, 27],
    'viz-seq-lo': [L.seqLo, Math.min(chroma * 0.25, 0.04), accentHue], 'viz-seq-hi': [L.seqHi, accentC * 0.9, accentHue],
  };
  // categorical: golden-angle walk from the accent so neighbours never share a hue family
  for (let i = 0; i < 6; i++) t[`viz-${i + 1}`] = [L.viz + (i % 2 ? 0.04 : 0) * (dark ? 1 : -1), i === 5 ? 0.04 : 0.13, accentHue + i * 137.5];
  // accent-ink: whichever end of the ramp reads better on the accent
  const lightInk = [0.985, tint, hue], darkInk = [0.17, tint, hue];
  t['accent-ink'] = contrast(lightInk, t.accent) >= contrast(darkInk, t.accent) ? lightInk : darkInk;
  t.focus = [...t.accent];

  // repair: walk each failing foreground's lightness away from its background, at most 60 steps
  const adjusted = [];
  for (const [fg, bg, min] of PAIRS) {
    const dir = t[fg][0] > t[bg][0] ? 1 : -1;
    let steps = 0;
    while (contrast(t[fg], t[bg]) < min && steps < 60) { t[fg][0] = Math.min(1, Math.max(0, t[fg][0] + dir * 0.01)); steps++; }
    if (steps) adjusted.push(`${fg} ${dir > 0 ? 'lightened' : 'darkened'} ${steps}%`);
    // fg hit the end of the ramp (e.g. text on a mid-yellow accent): move the background the other way
    let bgSteps = 0;
    while (contrast(t[fg], t[bg]) < min && bgSteps < 60) { t[bg][0] = Math.min(1, Math.max(0, t[bg][0] - dir * 0.01)); bgSteps++; }
    if (bgSteps) adjusted.push(`${bg} ${dir > 0 ? 'darkened' : 'lightened'} ${bgSteps}% for ${fg}`);
  }
  const report = PAIRS.map(([fg, bg, min]) => ({ fg, bg, min, ratio: contrast(t[fg], t[bg]) }));
  const p = PAIRINGS[pairing], r = RADII[radius];
  const lines = Object.entries(t).map(([k, v]) => `  --${k}: ${css(v)};`);
  const out = `/* ${name}: forged from hue ${Math.round(hue)}, chroma ${chroma.toFixed(2)}, accent hue ${Math.round(accentHue)}, ${dark ? 'dark' : 'light'}.
   https://fonts.googleapis.com/css2?family=${p.families}&display=swap */
[data-theme="${name}"] {
  color-scheme: ${dark ? 'dark' : 'light'};
${lines.join('\n')}
  --font-body: ${p.body}; --font-display: ${p.display}; --font-mono: ${p.mono};
  --radius-s: ${r[0]}px; --radius-m: ${r[1]}px; --radius-l: ${r[2]}px;
  --frame: var(--border-w) solid var(--line); --heading-rule: none; --heading-rule-gap: 0;
  --backdrop: none; --backdrop-size: auto;
}
`;
  return { tokens: t, css: out, report, adjusted, fontsUrl: `https://fonts.googleapis.com/css2?family=${p.families}&display=swap` };
}
