// Writes sample-graph.js, the made-up import graph every demo in this kit reads.
//   node skills/atelier-networks/assets/make-sample.mjs
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

// A theatre box-office service, top layer first. A folder imports only from folders below it.
const FOLDERS = {
  bin: 'server worker migrate',
  routes: 'bookings checkout events seats tickets refunds accounts admin health webhooks',
  middleware: 'auth rateLimit validate requestId errors idempotency',
  jobs: 'releaseHolds sendReminders settlePayments rebuildSearch purgeSessions exportLedger',
  services: 'checkout refunds orders booking pricing inventory ticketing loyalty accounts notifications reporting search',
  domain: 'order seat hold performance venue show price discount ticket customer payment ledger',
  repos: 'orders seats holds performances venues shows customers tickets payments ledger sessions vouchers',
  integrations: 'stripe postmark sms barcode searchIndex objectStore analytics',
  data: 'db redis queue migrations transaction outbox',
  config: 'env flags limits',
  lib: 'logger errors money time ids result retry crypto',
};
// what a module of each folder usually pulls in
const USES = {
  bin: ['routes', 'middleware', 'jobs', 'data', 'config', 'lib'],
  routes: ['services', 'middleware', 'domain', 'lib'],
  middleware: ['repos', 'config', 'lib', 'data'],
  jobs: ['services', 'repos', 'integrations', 'data', 'lib'],
  services: ['domain', 'repos', 'integrations', 'data', 'config', 'lib'],
  domain: ['lib', 'config'],
  repos: ['data', 'domain', 'lib'],
  integrations: ['config', 'lib'],
  data: ['config', 'lib'],
  config: ['lib'],
  lib: [],
};
// the two knots a codebase like this tends to grow, on purpose
const KNOTS = [
  ['services/orders', 'services/refunds'], ['services/refunds', 'services/orders'],
  ['domain/seat', 'domain/hold'], ['domain/hold', 'domain/performance'], ['domain/performance', 'domain/seat'],
];

export function sample() {
  let seed = 2026;
  const rnd = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  const int = (n) => Math.floor(rnd() * n);
  const nodes = Object.entries(FOLDERS).flatMap(([group, names]) => names.split(' ').map((n) => ({ id: `${group}/${n}`, name: `${group}/${n}`, group, size: 30 + int(380) })));
  const links = new Map();
  const add = (from, to) => { if (from !== to && !links.has(`${from} ${to}`)) links.set(`${from} ${to}`, { from, to, value: 1 + int(int(5) + 1) }); };
  const inGroup = (group) => nodes.filter((n) => n.group === group);
  const stem = (id) => id.split('/')[1].replace(/s$/, '');
  for (const n of nodes) {
    const uses = USES[n.group];
    // its namesake first: routes/refunds reads services/refunds, services/orders reads domain/order
    for (const g of uses.slice(0, 3)) for (const m of inGroup(g)) if (stem(m.id) === stem(n.id)) add(n.id, m.id);
    for (let i = uses.length ? 1 + int(3) : 0; i > 0; i--) {
      const pool = inGroup(uses[int(uses.length)]);
      add(n.id, pool[int(pool.length)].id);
    }
    // the things everybody imports
    if (!['lib', 'domain', 'config'].includes(n.group) && rnd() < 0.55) add(n.id, 'lib/logger');
    if (['services', 'routes', 'repos'].includes(n.group) && rnd() < 0.35) add(n.id, 'lib/errors');
  }
  add('lib/logger', 'lib/time');
  // the entry points wire up everything they serve
  for (const m of inGroup('routes')) add('bin/server', m.id);
  for (const m of inGroup('jobs')) add('bin/worker', m.id);
  // nothing is left unimported: give each orphan an importer from a folder above
  for (const n of nodes) {
    if (n.group === 'bin' || [...links.values()].some((l) => l.to === n.id)) continue;
    const above = nodes.filter((m) => USES[m.group].includes(n.group));
    add(above[int(above.length)].id, n.id);
  }
  // inside a folder only the knots link, so they are the only cycles
  for (const [from, to] of KNOTS) add(from, to);
  return { nodes, links: [...links.values()] };
}

export function source() {
  const { nodes, links } = sample();
  const lines = (list) => list.map((x) => `    ${JSON.stringify(x)},`).join('\n');
  return `/* Sample data, not a real codebase. Written by make-sample.mjs: edit that and run it again. */
globalThis.atelierGraphSample = {
  nodes: [
${lines(nodes)}
  ],
  links: [
${lines(links)}
  ],
};
`;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) writeFileSync(new URL('sample-graph.js', import.meta.url), source());
