#!/usr/bin/env node
// Serves the atelier gallery and demos on this machine and opens a browser.
//   node scripts/serve.mjs [--piece <name>] [--theme <name>] [--no-open]
import http from 'node:http';
import { readFileSync, readdirSync, realpathSync, statSync, existsSync } from 'node:fs';
import { extname, join, sep } from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2',
};

export function createServer(root) {
  const realRoot = realpathSync(root);
  return http.createServer((req, res) => {
    const send = (status, body, headers = {}) => { res.writeHead(status, { 'x-content-type-options': 'nosniff', 'cache-control': 'no-store', ...headers }); res.end(body); };
    // a page on another site can point its own name at 127.0.0.1 (DNS rebinding); its requests carry that name
    const port = req.socket.localPort;
    if (![`127.0.0.1:${port}`, `localhost:${port}`].includes(req.headers.host)) return send(421, 'misdirected request');
    if (req.method !== 'GET' && req.method !== 'HEAD') return send(405, 'method not allowed');
    const [raw, ...query] = req.url.split('?');
    let path;
    try { path = decodeURIComponent(raw); } catch (e) { if (e instanceof URIError) return send(400, 'bad request'); throw e; }
    if (path.includes('\0')) return send(400, 'bad request');
    if (path === '/') return send(302, '', { location: `/gallery/index.html${query.length ? `?${query.join('?')}` : ''}` });
    let file, body;
    try {
      file = realpathSync(join(realRoot, path)); // resolves .. and symlinks before the containment check
      if (!file.startsWith(realRoot + sep)) return send(404, 'not found'); // the same answer as a missing file
      if (!statSync(file).isFile()) return send(404, 'not found');
      body = readFileSync(file);
    } catch (e) {
      if (['ENOENT', 'ENOTDIR', 'ENAMETOOLONG', 'ELOOP'].includes(e.code)) return send(404, 'not found');
      console.error(e);
      return send(500, 'cannot read file');
    }
    send(200, req.method === 'HEAD' ? undefined : body, { 'content-type': TYPES[extname(file)] ?? 'application/octet-stream' });
  });
}

export function piecePath(root, name) {
  const pieces = readdirSync(root, { withFileTypes: true }).filter((kit) => kit.isDirectory())
    .flatMap((kit) => readdirSync(join(root, kit.name)).filter((p) => existsSync(join(root, kit.name, p, 'demo.html'))).map((p) => [p, `/${kit.name}/${p}/demo.html`]));
  const found = pieces.find(([p]) => p === name);
  if (!found) throw new Error(`no piece "${name}". Pieces: ${pieces.map(([p]) => p).sort().join(', ')}`);
  return found[1];
}

function openBrowser(url) {
  const [cmd, args] = process.platform === 'darwin' ? ['open', [url]] : process.platform === 'win32' ? ['cmd', ['/c', 'start', '""', url]] : ['xdg-open', [url]];
  const child = spawn(cmd, args, { stdio: 'ignore', detached: true });
  child.on('error', (e) => console.error(`could not open a browser (${e.message}); open ${url} yourself`));
  child.unref();
}

if (process.argv[1] && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const { parseArgs } = await import('node:util');
  const { values } = parseArgs({ options: { piece: { type: 'string' }, theme: { type: 'string' }, 'no-open': { type: 'boolean' } } });
  const root = fileURLToPath(new URL('../assets/', import.meta.url));
  if (!existsSync(join(root, 'gallery', 'index.html'))) throw new Error(`no gallery at ${root}. Run the copy of this script inside the exported atelier skill.`);
  const themes = readdirSync(join(root, 'foundations', 'themes')).map((f) => f.replace('.css', ''));
  if (values.theme && !themes.includes(values.theme)) throw new Error(`no theme "${values.theme}". Themes: ${themes.join(', ')}`);
  let page = '/gallery/index.html';
  if (values.piece) {
    try { page = piecePath(root, values.piece); } catch (e) { console.error(e.message); process.exit(2); }
  }
  const path = page + (values.theme ? `?theme=${values.theme}` : '');
  const server = createServer(root);
  server.listen(0, '127.0.0.1', () => {
    const url = `http://127.0.0.1:${server.address().port}${path}`;
    console.log(`${url}\nCtrl-C to stop.`);
    if (!values['no-open']) openBrowser(url);
  });
}
