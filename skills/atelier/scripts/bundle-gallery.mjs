#!/usr/bin/env node
// Packs the atelier gallery for a Claude artifact.
//   node scripts/bundle-gallery.mjs <out.html>    one self-contained page
//   node scripts/bundle-gallery.mjs --manifest    publish_files batches of {as, path}, printed as JSON
// Fonts: a Google Fonts stylesheet, requested only when online; offline the theme's fallback stacks are used.
import { readFileSync, readdirSync, writeFileSync, existsSync, realpathSync } from 'node:fs';
import { join, posix } from 'node:path';
import { fileURLToPath } from 'node:url';

const BATCH_MAX = 256; // publish_files limit per call
const DEPTH_MAX = 8;

function read(root, path) {
  if (!existsSync(join(root, path))) throw new Error(`missing file: ${path}`);
  return readFileSync(join(root, path), 'utf8');
}

// Inline ES modules: neither srcdoc nor file:// can import a sibling file. Handles `import {..} from './x.js'`
// and `export <declaration>`, the only forms the library uses; anything else fails the build.
export function flattenModules(code, from, root, seen = new Set(), depth = 0) {
  if (depth > DEPTH_MAX) throw new Error(`cannot inline ${from}: imports nest deeper than ${DEPTH_MAX}`);
  let deps = '';
  const body = code.replace(/^[ \t]*import\s*\{[^}]*\}\s*from\s*(['"])(\.[^'"]+)\1;?[ \t]*$/gm, (_, q, ref) => {
    const path = posix.join(posix.dirname(from), ref);
    if (!seen.has(path)) { seen.add(path); deps += flattenModules(read(root, path), path, root, seen, depth + 1) + '\n'; }
    return '';
  }).replace(/^export (?=(async |function|const|let|class))/gm, '');
  if (/^\s*(import|export)\b/m.test(body)) throw new Error(`cannot inline ${from}: unsupported import or export form`);
  return deps + body;
}

// Runs in the browser (serialized into the bundle): turns a page plus the shared files into one srcdoc.
export function compose(data, page, query) {
  const at = (ref) => new URL(ref, `http://x/${page}`).pathname.slice(1);
  const inline = (s) => s.replace(/<\/(script|style)/gi, '<\\/$1');
  const style = (path) => `<style>${inline(data.files[path])}</style>`;
  const script = (code, attrs = '') => `<script${attrs}>${inline(code)}</scr` + 'ipt>';
  // srcdoc resolves #anchors against the parent page without this base, and other links would navigate away
  const guard = "addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href]');if(a&&!e.defaultPrevented&&!/^(#|https?:)/.test(a.getAttribute('href')))e.preventDefault();});";
  // decided here: a srcdoc frame can report itself online when the page around it is not
  const font = (href) => navigator.onLine ? `<link rel="stylesheet" href="${href.replace(/"/g, '&quot;')}">` : '';
  return data.pages[page]
    .replace(/<link\b[^>]*>/g, (tag) => {
      const href = tag.match(/\bhref="([^"]+)"/)?.[1];
      if (!href || !/rel="stylesheet"/.test(tag)) return tag;
      return /^https:/.test(href) ? font(href) : style(at(href));
    })
    .replace(/<script\b([^>]*?)\ssrc="([^"]+)"([^>]*)><\/script>/g, (_, before, src, after) => {
      const path = at(src);
      if (path !== 'gallery/demo-chrome.js') return script(data.files[path], before + after);
      return '<base href="about:srcdoc">' + data.shared.map(style).join('') + font(data.fonts)
        + script(`window.ATELIER_FRAME=${JSON.stringify(query)};` + guard)
        + script(data.files['foundations/atelier.js']) + script(data.files[path], before + after);
    });
}

// Runs in the browser: the gallery page itself.
function shell(data, compose) {
  const html = document.documentElement;
  // artifact frames may refuse storage; the theme choice then lasts for this visit only
  try { window.localStorage.getItem('atelier-theme'); } catch {
    const kept = new Map();
    Object.defineProperty(window, 'localStorage', { value: { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, String(v)) } });
  }
  const saved = localStorage.getItem('atelier-theme');
  let theme = data.themes.includes(saved) ? saved : 'paper';
  html.dataset.theme = theme;
  window.ATELIER_THEMES = data.themes;
  // the artifact viewer writes data-theme="light"/"dark" on <html>; put the chosen atelier theme back
  new MutationObserver(() => {
    if (data.themes.includes(html.dataset.theme)) theme = html.dataset.theme;
    else html.dataset.theme = theme;
  }).observe(html, { attributes: true, attributeFilter: ['data-theme'] });

  const load = (f) => { f.srcdoc = compose(data, f._page, `?bare&specimen&theme=${f._theme}`); };
  const near = new IntersectionObserver((entries) => entries.forEach((e) => {
    e.target._near = e.isIntersecting;
    if (e.isIntersecting && e.target._shown !== e.target._theme) { e.target._shown = e.target._theme; load(e.target); }
    // unload far-off previews: dozens of running animations and canvases would stall the page
    else if (!e.isIntersecting && e.target._shown) { e.target._shown = null; e.target.srcdoc = ''; }
  }), { rootMargin: '600px' });
  window.ATELIER_BUNDLE = {
    manifest: data.manifest,
    open(page) { if (!data.pages[page]) throw new Error(`no page ${page} in the bundle`); open(page); }, // for the atlas, from inside its frame
    show(frame, piece, t) {
      Object.assign(frame, { _page: piece.demo, _theme: t });
      if (frame._near && frame._shown !== t) { frame._shown = t; load(frame); }
      near.observe(frame);
    },
  };

  const dialog = document.querySelector('.viewer');
  const view = dialog.querySelector('iframe');
  const pick = dialog.querySelector('select');
  data.themes.forEach((t) => pick.add(new Option(t, t)));
  const open = (page) => {
    pick.value = theme;
    dialog.querySelector('strong').textContent = page.replace(/\/demo\.html$/, '').replace(/^gallery\/|\.html$/g, '');
    view._page = page;
    view.srcdoc = compose(data, page, `?bare&theme=${theme}`);
    if (!dialog.open) dialog.showModal();
  };
  dialog.querySelector('button').onclick = () => dialog.close();
  // the close event can arrive after the next demo has opened
  dialog.onclose = () => { if (!dialog.open) view.srcdoc = ''; };
  pick.onchange = () => {
    document.querySelector(`.swatch[data-theme="${pick.value}"]`).click();
    theme = pick.value;
    open(view._page);
  };
  document.addEventListener('click', (e) => {
    const href = e.target.closest('a[href]')?.getAttribute('href');
    if (!href || /^(#|https?:)/.test(href)) return;
    e.preventDefault();
    const page = new URL(href, 'http://x/gallery/index.html').pathname.slice(1);
    if (data.pages[page]) open(page);
  });
}

export function buildBundle(root) {
  const chrome = read(root, 'gallery/demo-chrome.js');
  const list = chrome.match(/const THEMES = \[([^\]]*)\]/)?.[1];
  const fonts = chrome.match(/const FONTS = '([^']+)'/)?.[1];
  if (!list || !fonts) throw new Error('demo-chrome.js: THEMES or FONTS not found');
  const themes = [...list.matchAll(/'([^']+)'/g)].map((m) => m[1]);
  const manifest = JSON.parse(read(root, 'gallery/manifest.json'));
  const shared = ['foundations/tokens.css', 'foundations/base.css', ...themes.map((t) => `foundations/themes/${t}.css`)];
  const files = {};
  const add = (path) => { files[path] ??= read(root, path); };
  [...shared, 'foundations/atelier.js', 'gallery/demo-chrome.js'].forEach(add);
  const pages = {};
  const atlasPage = 'gallery/atlas.html';
  const extra = ['gallery/dialects.html', ...(existsSync(join(root, atlasPage)) ? [atlasPage] : [])];
  for (const page of [...manifest.kits.flatMap((k) => k.pieces.map((p) => p.demo)), ...extra]) {
    const dir = posix.dirname(page);
    let html = read(root, page)
      .replace(/(<script type="module">)([\s\S]*?)(<\/script>)/g, (_, a, code, z) => a + flattenModules(code, page, root) + z)
      // a module loaded by src cannot import from a srcdoc frame either
      .replace(/<script type="module" src="([^"]+)"><\/script>/g, (_, src) => {
        const path = posix.join(dir, src);
        return `<script type="module">${flattenModules(read(root, path), path, root).replace(/<\/(script)/gi, '<\\/$1')}</script>`;
      });
    if (page === atlasPage) { // there is no file to fetch, so the data goes in the page
      const data = JSON.stringify(JSON.parse(read(root, 'gallery/atlas.json'))).replace(/</g, '\\u003c');
      html = html.replace('<script type="module">', () => `<script>window.ATELIER_ATLAS=${data};</script><script type="module">`);
    }
    for (const [, ref] of html.matchAll(/<(?:script|link)\b[^>]*?\s(?:src|href)="(?!https:|data:|#)([^"]+)"/g)) add(posix.join(dir, ref));
    pages[page] = html;
  }
  const data = { themes, fonts, shared, manifest, files, pages };
  const json = JSON.stringify(data).replace(/</g, '\\u003c');

  const index = read(root, 'gallery/index.html');
  const body = index.match(/<body>([\s\S]*)<\/body>/)?.[1].replace(/<script\b[^>]*src="gallery\.js"[^>]*><\/script>/, '');
  if (!body) throw new Error('gallery/index.html: no <body>');
  const css = [...shared, 'gallery/gallery.css'].map((p) => read(root, p)).join('\n');
  const inline = (s) => s.replace(/<\/(script|style)/gi, '<\\/$1');
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Atelier library</title>
<meta name="claude:search" content="A catalogue of reusable web design pieces on a shared set of color and type themes: motion, print textures, backgrounds, charts, instruments, app components, layouts and type. Browse live specimens, switch themes and open any demo full size. Also known as a design system gallery or component library.">
<style>${inline(css)}
.viewer { width: 96vw; height: 92vh; max-width: none; max-height: none; padding: 0; border: var(--border-w) solid var(--line-strong); border-radius: var(--radius-m); background: var(--bg); color: var(--ink); flex-direction: column; }
.viewer[open] { display: flex; }
.viewer header { display: flex; gap: var(--space-3); align-items: center; padding: var(--space-2) var(--space-3); border-bottom: var(--border-w) solid var(--line); }
.viewer strong { margin-right: auto; }
.viewer iframe { flex: 1; border: 0; width: 100%; }
</style>
</head>
<body>
${body}
<dialog class="viewer" aria-label="Demo"><header><strong></strong><select id="viewer-theme" aria-label="Theme"></select><button type="button" id="viewer-close">Close</button></header><iframe title="Demo"></iframe></dialog>
<script type="application/json" id="bundle">${json}</script>
<script>if (navigator.onLine) document.head.insertAdjacentHTML('beforeend', '<link rel="stylesheet" href="${fonts}">');</script>
<script>
const data = JSON.parse(document.getElementById('bundle').textContent);
(${inline(shell.toString())})(data, ${inline(compose.toString())});
</script>
<script type="module">${inline(read(root, 'gallery/gallery.js'))}</script>
</body>
</html>
`;
}

export function fileBatches(root) {
  const all = readdirSync(root, { recursive: true, withFileTypes: true }).filter((f) => f.isFile())
    .map((f) => join(f.parentPath, f.name)).sort()
    .map((path) => ({ as: path.slice(join(root, '/').length).split('\\').join('/'), path }))
    .filter((f) => f.as !== 'index.html' && !f.as.split('/').some((part) => part.startsWith('.')));
  const entry = join(root, 'index.html');
  const files = [{ as: 'index.html', path: entry }, ...all]; // a new artifact's first call must carry index.html
  return Array.from({ length: Math.ceil(files.length / BATCH_MAX) }, (_, i) => files.slice(i * BATCH_MAX, (i + 1) * BATCH_MAX));
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const root = fileURLToPath(new URL('../assets/', import.meta.url));
  const out = process.argv[2];
  if (!out) { console.error('usage: node scripts/bundle-gallery.mjs <out.html> | --manifest'); process.exit(2); }
  if (out === '--manifest') console.log(JSON.stringify(fileBatches(root)));
  else {
    const html = buildBundle(root);
    writeFileSync(out, html);
    console.log(`${out}: ${(Buffer.byteLength(html) / 1024 / 1024).toFixed(2)} MiB`);
  }
}
