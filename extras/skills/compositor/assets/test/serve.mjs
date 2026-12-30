// A static server for the browser tests and screenshots, bound to this machine only.
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(fileURLToPath(new URL('..', import.meta.url)));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript' };

export async function serve() {
  const server = createServer(async (request, response) => {
    const path = resolve(root, `.${new URL(request.url, 'http://x').pathname}`);
    const body = path.startsWith(root + sep) && (await readFile(path).catch(() => null));
    if (!body) return response.writeHead(404).end();
    response.writeHead(200, { 'content-type': `${TYPES[extname(path)] ?? 'text/plain'}; charset=utf-8` }).end(body);
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  return { url: `http://127.0.0.1:${server.address().port}/`, close: () => server.close() };
}
