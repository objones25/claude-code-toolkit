// The atlas page: text on one side, the brain on the other. Every page is an address after #, and the text says
// everything the canvas shows.
import { makeBrain } from './brain.js';
import { makeMoves } from './moves.js';

const inBundle = window.ATELIER_ATLAS; // set by scripts/bundle-gallery.mjs, where there are no files to fetch
const atlas = inBundle ?? await (await fetch('atlas.json')).json();
const root = document.documentElement;
const $ = (s) => document.querySelector(s);
const [stage, canvas, labelBox, tip, movesBox, search, status, found, page] = ['.atlas__stage', 'canvas', '.atlas__labels', '.atlas__tip', '.atlas__moves', '#atlas-search', '.atlas__status', '.atlas__found', '.atlas__page'].map($);

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const byId = new Map(atlas.nodes.map((n) => [n.id, n]));
const kits = [...new Set(atlas.nodes.map((n) => n.area))];
const kitName = (area) => area.replace('atelier-', '');
const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const readers = (token) => atlas.nodes.filter((n) => n.tokens.includes(token) || n.viaCore.includes(token));
const neighbours = (id) => atlas.links.flatMap((l) => l.src === id ? [l.dst] : l.dst === id ? [l.src] : []);
// an area or topic has a spot on the brain only if something other than a star lives there
const placed = (key, value) => atlas.nodes.some((n) => !n.basis && n[key] === value);

const href = {
  item: (id) => `#item/${id}`, token: (t) => `#token/${t}`,
  kit: (area) => `#kit/${kitName(area)}`, topic: (t) => `#topic/${encodeURIComponent(t)}`,
};
function nameOf(l) {
  if (l.idea) return { text: esc(byId.get(l.idea).title), href: href.item(l.idea) };
  if (l.topic !== undefined) return { text: esc(atlas.topics[l.topic]), href: href.topic(l.topic) };
  return { text: esc(kitName(l.area)), href: href.kit(l.area) };
}
const a = (to, text) => `<a href="${to}">${esc(text)}</a>`;
const itemList = (items) => `<ul class="atlas__list">${items.map(({ id, note = '' }) => `<li>${a(href.item(id), byId.get(id).title)}<small>${esc(note)}</small></li>`).join('')}</ul>`;
const tokenList = (tokens) => `<ul class="atlas__tokens">${tokens.map((t) => `<li><a href="${href.token(t)}"><code>${t}</code></a></li>`).join('')}</ul>`;

const moves = makeMoves(movesBox, nameOf);
const brain = makeBrain(canvas, labelBox, atlas.nodes, atlas.links, {
  pick: (id) => { location.hash = id ? `item/${id}` : ''; },
  hover: (id, at) => {
    tip.hidden = !id;
    if (!id) return;
    tip.textContent = byId.get(id).title;
    const x = Math.min(at[0] + 12, stage.clientWidth - tip.offsetWidth - 4);
    tip.style.transform = `translate(${x}px,${at[1] - 30}px)`;
  },
  name: nameOf, moved: moves.moved, controls: moves.box,
});
const names = (list) => brain.labels(list.map((l) => ({ ...l, ...nameOf(l) })));
const areaNames = () => kits.filter((k) => placed('area', k)).map((area) => ({ area }));

const WHY = { loads: 'loads its file', uses: 'calls it in JS', needs: 'README asks for it' };
function edges(id, from, to) {
  return atlas.links.filter((l) => l[from] === id).map((l) => ({ id: l[to], note: l.kinds.map((k) => WHY[k]).join(', ') }));
}

const views = {
  start() {
    const uses = new Map();
    atlas.links.forEach((l) => uses.set(l.dst, (uses.get(l.dst) ?? 0) + 1));
    const top = [...uses].sort((x, y) => y[1] - x[1] || x[0].localeCompare(y[0])).slice(0, 6);
    const alone = atlas.nodes.filter((n) => !neighbours(n.id).length);
    brain.look(null);
    names(areaNames());
    return `<h2 tabindex="-1">${atlas.nodes.length} pieces, ${atlas.links.length} dependencies</h2>
      <p>Each dot is a piece, and each line is one piece loading, calling or asking for another. A star is a layout, drawn between the pieces its demo is built from.</p>
      <h3>What a token change reaches</h3>
      <label for="atlas-token">Token</label>
      <select id="atlas-token"><option value="">Pick a token</option>${atlas.tokens.map((t) => `<option value="${t}">${t} (${readers(t).length})</option>`).join('')}</select>
      <h3>Kits</h3>
      <ul class="atlas__list">${kits.map((k) => `<li>${a(href.kit(k), kitName(k))}<small>${atlas.nodes.filter((n) => n.area === k).length}</small></li>`).join('')}</ul>
      <h3>Most depended on</h3>
      ${itemList(top.map(([id, n]) => ({ id, note: `used by ${n}` })))}
      <details><summary>${count(alone.length, 'piece')} with no link to another</summary>${itemList(alone.map((n) => ({ id: n.id, note: kitName(n.area) })))}</details>`;
  },
  item(id) {
    const n = byId.get(id);
    if (!n) return null;
    const uses = edges(id, 'src', 'dst'), usedBy = edges(id, 'dst', 'src');
    names([{ idea: id }, ...neighbours(id).map((idea) => ({ idea }))]);
    brain.focus(id, neighbours(id));
    return `<p class="atlas__path">${a(href.kit(n.area), kitName(n.area))} / ${a(href.topic(n.topic), atlas.topics[n.topic])}</p>
      <h2 tabindex="-1">${esc(n.title)}</h2>
      <p>${esc(n.summary)}</p>
      <p><a data-demo="${esc(n.demo)}" href="../${esc(n.demo)}">Open the demo</a></p>
      <h3>Uses</h3>${uses.length ? itemList(uses) : '<p>No other piece.</p>'}
      <h3>Used by</h3>${usedBy.length ? itemList(usedBy) : '<p>No other piece.</p>'}
      <h3>Tokens it reads</h3>${n.tokens.length ? tokenList(n.tokens) : '<p>None in its own files.</p>'}
      ${n.viaCore.length ? `<h3>Through shared kit code</h3>${tokenList(n.viaCore)}` : ''}`;
  },
  token(token) {
    if (!atlas.tokens.includes(token)) return null;
    const all = readers(token), own = all.filter((n) => n.tokens.includes(token)).length;
    names([]);
    brain.look(null);
    brain.light(all.map((n) => n.id));
    return `<h2 tabindex="-1"><code>${token}</code> is read by ${count(all.length, 'piece')}</h2>
      ${own === all.length ? '' : `<p>${own} in their own files, ${all.length - own} only through shared kit code.</p>`}
      ${all.length ? '' : '<p>Only the foundations or the themes use it.</p>'}
      ${kits.map((k) => {
        const mine = all.filter((n) => n.area === k);
        return mine.length ? `<h3>${esc(kitName(k))}, ${mine.length}</h3>${itemList(mine.map((n) => ({ id: n.id, note: n.tokens.includes(token) ? '' : 'through kit code' })))}` : '';
      }).join('')}`;
  },
  kit(name) {
    const area = `atelier-${name}`;
    if (!kits.includes(area)) return null;
    const mine = atlas.nodes.filter((n) => n.area === area);
    const topics = [...new Set(mine.map((n) => n.topic))];
    names([...topics.filter((t) => placed('topic', t)).map((topic) => ({ topic })), ...mine.map((n) => ({ idea: n.id }))]);
    brain.look(placed('area', area) ? { area, close: true } : null);
    return `<p class="atlas__path">${a('#', 'All kits')}</p><h2 tabindex="-1">${esc(name)}, ${count(mine.length, 'piece')}</h2>
      ${topics.map((t) => `<h3>${a(href.topic(t), atlas.topics[t])}</h3>${itemList(mine.filter((n) => n.topic === t).map((n) => ({ id: n.id, note: n.basis ? 'star' : '' })))}`).join('')}`;
  },
  topic(topic) {
    const mine = atlas.nodes.filter((n) => n.topic === topic);
    if (!mine.length) return null;
    const { area } = mine[0];
    names(mine.map((n) => ({ idea: n.id })));
    brain.look(placed('topic', topic) ? { area, topic, close: true } : null);
    return `<p class="atlas__path">${a(href.kit(area), kitName(area))}</p><h2 tabindex="-1">${esc(atlas.topics[topic])}</h2>${itemList(mine.map((n) => ({ id: n.id })))}`;
  },
};

function route() {
  const [, kind = 'start', rest = ''] = location.hash.match(/^#(\w+)\/(.*)$/) ?? [];
  clearSearch();
  brain.light([]);
  const html = Object.hasOwn(views, kind) ? views[kind](decodeURIComponent(rest)) : null;
  if (html === null) { names(areaNames()); brain.look(null); }
  page.innerHTML = html ?? `<h2 tabindex="-1">Nothing here</h2><p>No page at <code>${esc(location.hash)}</code>. ${a('#', 'Back to the whole library')}.</p>`;
  tip.hidden = true;
  // the link that was followed is gone with the old page, so the keyboard goes to the new heading
  if (route.done) {
    if (document.activeElement === document.body) page.querySelector('h2').focus({ preventScroll: matchMedia('(min-width: 50rem)').matches });
    $('.atlas__text').scrollTop = 0;
  }
  route.done = true;
}

function clearSearch() {
  search.value = status.textContent = '';
  found.hidden = true;
  page.hidden = false;
}
search.oninput = () => {
  const q = search.value.trim().toLowerCase();
  if (!q) { clearSearch(); brain.light([]); if (location.hash.startsWith('#token/')) route(); return; }
  const hits = atlas.nodes.filter((n) => n.id.includes(q) || n.title.toLowerCase().includes(q));
  status.textContent = hits.length ? count(hits.length, 'piece') : 'No piece has that name';
  found.innerHTML = hits.map((n) => `<li>${a(href.item(n.id), n.title)}<small>${esc(kitName(n.area))}</small></li>`).join('');
  found.hidden = false;
  page.hidden = true;
  brain.light(hits.map((n) => n.id));
};
search.onkeydown = (e) => {
  if (e.key === 'Enter') found.querySelector('a')?.click();
  if (e.key === 'Escape') { search.value = ''; search.oninput(); }
};
// a result that is already the open page changes no address, so the list is put away here
found.onclick = (e) => { if (e.target.closest('a')?.hash === location.hash) { clearSearch(); route(); } };
page.onchange = (e) => { if (e.target.id === 'atlas-token' && e.target.value) location.hash = `token/${e.target.value}`; };
page.onclick = (e) => {
  const demo = e.target.closest('a[data-demo]');
  // inside the single-file bundle there is no file to go to; the gallery around this frame opens it
  if (demo && inBundle) { e.preventDefault(); window.parent.ATELIER_BUNDLE.open(demo.dataset.demo); }
};

// theme picker: the gallery's swatches, each wearing its own theme
const grid = $('.themes__grid');
function setTheme(t) {
  root.dataset.theme = t;
  localStorage.setItem('atelier-theme', t);
  $('[data-theme-name]').textContent = t;
  grid.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.theme === t)));
  brain.repaint();
  document.fonts.ready.then(() => brain.repaint());
}
for (const t of window.ATELIER_THEMES) {
  const b = document.createElement('button');
  b.type = 'button'; b.dataset.theme = t; b.className = 'swatch';
  b.innerHTML = `<span class="swatch__chip" aria-hidden="true"><i></i><i></i><i></i></span><span class="swatch__name">${t}</span>`;
  b.onclick = () => setTheme(t);
  grid.append(b);
}

moves.start(brain, route);
setTheme(root.dataset.theme);
addEventListener('load', () => document.fonts.ready.then(() => brain.repaint()));
