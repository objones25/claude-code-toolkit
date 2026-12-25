#!/usr/bin/env node
// Layout QA: every page, theme and width, plus reduced motion and forced colours, after seeded interaction.
// Run: node qa.mjs qa.config.json [--page text] [--out dir]
// Writes report.md, report.json and screenshots to --out (default: qa-report beside the config).
// Exit code: 0 clean, 1 failures, 2 the run could not start.
import { readFileSync, writeFileSync, mkdirSync, realpathSync, statSync } from 'node:fs';
import { resolve, dirname, join, extname, sep } from 'node:path';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import { cpus } from 'node:os';
import { parseArgs } from 'node:util';
import { chromium } from 'playwright';
import { inspect, interact, settle } from './checks.mjs';

const ROUNDS = 3, ACTIONS_MAX = 8, TABS = 8;
const LOCAL = ['localhost', '127.0.0.1', '[::1]'];
const MIME = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.wasm': 'application/wasm' };

function fail(message) { console.error(`layout-qa: ${message}`); process.exit(2); }
process.on('uncaughtException', (e) => fail(e.message));

const { values, positionals } = parseArgs({ allowPositionals: true, options: { page: { type: 'string' }, out: { type: 'string' } } });
if (positionals.length !== 1) fail('usage: node qa.mjs qa.config.json [--page text] [--out dir]');
const configPath = resolve(positionals[0]);
const config = JSON.parse(readFileSync(configPath, 'utf8'));
const KEYS = ['root', 'baseUrl', 'allowRemote', 'pages', 'themes', 'widths'];
for (const k of Object.keys(config)) if (!KEYS.includes(k)) fail(`unknown key "${k}" in ${configPath}; known keys: ${KEYS.join(', ')}`);
const themes = config.themes ?? [{ name: 'light', colorScheme: 'light' }, { name: 'dark', colorScheme: 'dark' }];
const widths = config.widths ?? [1440, 390];
if (!config.pages?.length) fail('"pages" must list at least one path');
if (!themes.length || themes.some((t) => !t.name)) fail('"themes" must be a non-empty list, each with a "name"');
if (!widths.length || !widths.every((w) => w > 0)) fail('"widths" must be a non-empty list of pixel widths');
if (!config.root === !config.baseUrl) fail('give exactly one of "root" (a folder to serve) or "baseUrl" (a running server)');
if (config.baseUrl && !config.allowRemote && !LOCAL.includes(new URL(config.baseUrl).hostname)) fail('"baseUrl" is not local and the run clicks buttons and submits forms; set "allowRemote": true if that is safe there');
const pages = config.pages.filter((p) => !values.page || p.includes(values.page));
if (!pages.length) fail(`no page matches --page ${values.page}`);
const OUT = resolve(values.out ?? join(dirname(configPath), 'qa-report'));
mkdirSync(join(OUT, 'shots'), { recursive: true });
const AXE = readFileSync(createRequire(import.meta.url).resolve('axe-core/axe.min.js'), 'utf8');

let server, base = config.baseUrl;
if (config.root) {
  const root = realpathSync(resolve(dirname(configPath), config.root));
  server = createServer((req, res) => {
    let file;
    try {
      file = realpathSync(join(root, decodeURIComponent(new URL(req.url, 'http://x').pathname)));
      if (statSync(file).isDirectory()) file = realpathSync(join(file, 'index.html'));
    } catch { file = null; } /* answered with a 404, which the run reports */
    if (!file?.startsWith(root + sep)) { res.writeHead(req.url === '/favicon.ico' ? 204 : 404); return res.end(); }
    res.writeHead(200, { 'content-type': MIME[extname(file)] ?? 'application/octet-stream' });
    res.end(readFileSync(file));
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  base = `http://127.0.0.1:${server.address().port}`;
}

const hash = (s) => createHash('sha1').update(s).digest().readUInt32BE(0);
const failures = new Map();

async function run(browser, { path, width, theme, mode }) {
  const context = await browser.newContext({
    viewport: { width, height: width < 600 ? 844 : 900 },
    reducedMotion: mode === 'reduced-motion' ? 'reduce' : 'no-preference',
    forcedColors: mode === 'forced-colors' ? 'active' : 'none',
    colorScheme: theme.colorScheme ?? 'light',
  });
  const page = await context.newPage();
  const found = [];
  let round = 'load';
  const note = (kind, key, detail) => found.push({ kind, key, at: key, detail, round });
  const short = (url) => url.replace(base.replace(/\/$/, ''), '');
  page.on('console', (m) => m.type() === 'error' && note('console', m.text().slice(0, 200), 'console.error'));
  page.on('pageerror', (e) => note('exception', e.message.slice(0, 200), 'uncaught'));
  page.on('requestfailed', (r) => r.failure()?.errorText !== 'net::ERR_ABORTED' && note('request', short(r.url()), r.failure()?.errorText));
  page.on('response', (r) => r.status() >= 400 && note('request', short(r.url()), String(r.status())));
  page.on('dialog', (d) => d.dismiss().catch(() => {}));
  const check = async () => {
    await page.evaluate(settle);
    for (const f of await page.evaluate(inspect)) found.push({ ...f, round });
  };
  try {
    const url = new URL(path.replace(/^\//, ''), base.replace(/\/?$/, '/'));
    for (const [k, v] of Object.entries(theme.query ?? {})) url.searchParams.set(k, v);
    await page.goto(url.href, { waitUntil: 'load', timeout: 20000 });
    await page.evaluate(({ attribute = {}, className }) => {
      for (const [k, v] of Object.entries(attribute)) document.documentElement.setAttribute(k, v);
      if (className) document.documentElement.classList.add(...className.split(' '));
    }, { attribute: theme.attribute, className: theme.class });
    await page.evaluate(() => document.fonts.ready.then(() => true));
    await check();
    /* a click that leaves the page would end the checks on it; 'aborted' keeps the page where it is */
    await context.route('**/*', (route) => route.request().isNavigationRequest() && route.request().frame() === page.mainFrame() ? route.abort('aborted') : route.continue());
    for (let i = 1; i <= ROUNDS; i++) {
      round = `round ${i}`;
      await page.evaluate(interact, { seed: hash(`${path}:${i}`), max: ACTIONS_MAX });
      for (let t = 0; t < TABS; t++) await page.keyboard.press('Tab');
      for (const input of await page.locator('input[type=file]').all()) await input.setInputFiles({ name: 'quarterly-capacity-review-final-version-3.csv', mimeType: 'text/csv', buffer: Buffer.from('a,b\n1,2\n') });
      await check();
      if (i < ROUNDS) await page.keyboard.press('Escape');
    }
    round = 'final';
    /* evaluate, not script and style tags, so a page's content security policy does not block the audit.
       A mark still fading in has no settled contrast, hence no animation. */
    await page.evaluate(() => {
      const still = new CSSStyleSheet();
      still.replaceSync('*, *::before, *::after { animation-duration: 0s !important; animation-delay: 0s !important; transition: none !important; }');
      document.adoptedStyleSheets = [...document.adoptedStyleSheets, still];
    });
    await page.evaluate(AXE);
    const axe = await page.evaluate((forced) => window.axe.run(document, {
      runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'],
      /* forced colours replace the page's palette, so contrast there is the system's */
      rules: forced ? { 'color-contrast': { enabled: false } } : {},
    }), mode === 'forced-colors');
    for (const v of axe.violations) for (const n of v.nodes.slice(0, 5)) {
      found.push({ kind: 'axe', key: `${v.id} ${n.target.join(' ')}`, at: n.target.join(' '), detail: `${v.id} (${v.impact}): ${n.failureSummary.split('\n')[1]?.trim()}`, round });
    }
  } catch (e) {
    note('harness', 'page', e.message.split('\n')[0]);
  }
  if (found.length) {
    const shot = join('shots', `${path.replace(/\W+/g, '-')}--${theme.name}-${width}-${mode}.png`);
    await page.screenshot({ path: join(OUT, shot), fullPage: true }).catch((e) => console.error(`no screenshot for ${path}: ${e.message.split('\n')[0]}`));
    for (const f of found) {
      const id = `${path}|${f.kind}|${f.key}`;
      const hit = failures.get(id) ?? failures.set(id, { page: path, kind: f.kind, key: f.key, at: f.at, detail: f.detail, round: f.round, screenshot: shot, where: new Set() }).get(id);
      hit.where.add(`${width}/${theme.name}${mode === 'normal' ? '' : `/${mode}`}`);
    }
  }
  await context.close();
}

const jobs = pages.flatMap((path) => widths.flatMap((width) => [
  ...themes.map((theme) => ({ path, width, theme, mode: 'normal' })),
  ...['reduced-motion', 'forced-colors'].map((mode) => ({ path, width, theme: themes[0], mode })),
]));
const started = Date.now();
const browser = await chromium.launch();
let next = 0;
await Promise.all(Array.from({ length: Math.min(8, cpus().length) }, async () => { while (next < jobs.length) await run(browser, jobs[next++]); }));
await browser.close();
server?.close();

const rows = [...failures.values()].map((f) => ({ ...f, where: [...f.where].sort() })).sort((a, b) => a.page.localeCompare(b.page) || a.kind.localeCompare(b.kind));
const summary = `${pages.length} pages, ${jobs.length} loads (widths ${widths.join(', ')}; themes ${themes.map((t) => t.name).join(', ')}; plus reduced motion and forced colours), ${ROUNDS} rounds of seeded interaction each.`;
const cell = (s) => String(s).replace(/\|/g, '\\|').replace(/</g, '&lt;').replace(/\s+/g, ' ');
writeFileSync(join(OUT, 'report.json'), JSON.stringify({ summary, failures: rows }, null, 2));
writeFileSync(join(OUT, 'report.md'), [
  '# Layout QA report', '', summary, '',
  'Not checked: text drawn by ::before and ::after, vertical writing modes, canvas, iframes and closed shadow roots.', '',
  rows.length ? `${rows.length} distinct failures.` : 'No failures.', '',
  ...(rows.length ? ['| Page | Kind | Where in the page | Detail | First seen | Seen in | Screenshot |', '|---|---|---|---|---|---|---|',
    ...rows.map((r) => `| ${cell(r.page)} | ${r.kind} | ${cell(r.at)} | ${cell(r.detail)} | ${r.round} | ${r.where.length}: ${r.where.slice(0, 3).join(', ')} | [png](${r.screenshot}) |`), ''] : []),
].join('\n'));
console.log(`${jobs.length} loads in ${Math.round((Date.now() - started) / 1000)}s, ${rows.length} failures. Report: ${join(OUT, 'report.md')}`);
process.exit(rows.length ? 1 : 0);
