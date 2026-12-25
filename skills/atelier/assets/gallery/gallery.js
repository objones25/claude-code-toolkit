const THEMES = window.ATELIER_THEMES;
const html = document.documentElement;
const bundle = window.ATELIER_BUNDLE; // set by scripts/bundle-gallery.mjs, where there are no files to fetch
const { kits } = bundle?.manifest ?? await (await fetch('manifest.json')).json();
const total = kits.reduce((n, k) => n + k.pieces.length, 0);
document.querySelector('[data-count]').textContent = `${total} specimens in ${kits.filter((x) => x.pieces.length).length} kits`;

// theme picker: each button wears its own theme, so it previews itself
const grid = document.querySelector('.themes__grid');
for (const t of THEMES) {
  const b = document.createElement('button');
  b.type = 'button'; b.dataset.theme = t; b.className = 'swatch';
  b.setAttribute('aria-pressed', String(html.dataset.theme === t));
  b.innerHTML = `<span class="swatch__chip" aria-hidden="true"><i></i><i></i><i></i></span><span class="swatch__name">${t}</span>`;
  b.onclick = () => setTheme(t);
  grid.append(b);
}

function frameSrc(p) { return `../${p.demo}?bare&specimen&theme=${html.dataset.theme}`; }
function preview(f) {
  if (bundle) bundle.show(f, f._piece, html.dataset.theme);
  else f.src = frameSrc(f._piece);
}
function setTheme(t) {
  const swap = () => {
    html.dataset.theme = t;
    localStorage.setItem('atelier-theme', t);
    grid.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.theme === t)));
    // inside the swap: a view transition runs it later, so reloading outside would use the old theme
    document.querySelectorAll('.spec iframe').forEach((f) => preview(f));
  };
  if (document.startViewTransition && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    /* picking another theme mid-transition skips this one; the swap still runs */
    document.startViewTransition(swap).ready.catch((e) => { if (e.name !== 'AbortError') throw e; });
  } else swap();
}

const BLURBS = {
  'atelier-foundations': 'The token contract every piece reads, twelve themes on it, and a forge that makes a thirteenth from a seed.',
  'atelier-motion': 'Springs, entrances, view transitions and number rolls that move the way the theme moves: glide, step or flash.',
  'atelier-materials': 'Print and screen surfaces to lay over a card or hero: grain, riso plates, halftone, dither, scanlines, drafting paper.',
  'atelier-fields': 'Canvas and WebGL backdrops quiet enough to put text on, some steered by live data.',
  'atelier-dataviz': 'Small SVG charts for dense dashboards, each with a text twin holding the real numbers.',
  'atelier-instruments': 'Physical objects for live state: departure boards, dials, segment readouts, strip charts, receipts.',
  'atelier-components': 'The everyday app parts, keyboard-complete: palette, toasts, log tail, diff, menus, switches.',
  'atelier-layouts': 'Whole-page skeletons, filled with real pieces to prove they carry real content.',
  'atelier-type': 'Typography as material: specimens, fitted headlines, editorial details, numerals for data.',
};
const firstSentence = (t) => (t.match(/^.+?[.!?](\s|$)/)?.[0] ?? t).trim();
const nav = document.querySelector('.index');
const main = document.querySelector('.kits');
const tpl = document.getElementById('t-card');
for (const k of kits.filter((x) => x.pieces.length)) {
  const a = document.createElement('a');
  a.href = `#${k.kit}`;
  a.innerHTML = `<span>${k.letter}</span>${k.title}<small>${k.pieces.length}</small>`;
  nav.append(a);

  const sec = document.createElement('section');
  sec.className = 'kit'; sec.id = k.kit;
  sec.innerHTML = `<header class="kit__head"><p class="kit__letter" aria-hidden="true">${k.letter}</p><div><h2>${k.title}</h2><p>${BLURBS[k.kit] ?? firstSentence(k.description)}</p>${k.docs === false ? '' : `<p class="kit__skill"><a href="../skills/${k.kit}/SKILL.md">SKILL.md</a> · skill <code>${k.kit}</code></p>`}</div></header>`;
  const list = document.createElement('div');
  list.className = 'kit__grid';
  for (const p of k.pieces) {
    const card = tpl.content.firstElementChild.cloneNode(true);
    const f = card.querySelector('iframe');
    f._piece = p; preview(f); f.title = `${p.title} preview`;
    card.querySelector('.spec__view').href = `../${p.demo}`;
    card.querySelector('.spec__id').textContent = p.id;
    card.querySelector('.spec__ver').textContent = p.versions ? `v${p.versions + 1} · ${p.versions} earlier kept` : '';
    const link = card.querySelector('.spec__link');
    link.href = `../${p.demo}`; link.textContent = p.title;
    card.querySelector('.spec__sum').textContent = firstSentence(p.summary);
    card.querySelector('.spec__files').innerHTML = p.files.map((x) => `<code>${x}</code>`).join(' ');
    if (p.readme) card.querySelector('.spec__readme').href = `../${p.readme}`;
    else card.querySelector('.spec__more').remove();
    list.append(card);
  }
  sec.append(list);
  main.append(sec);
}

// previews render at 1280px wide; scale each to its card
const ro = new ResizeObserver((entries) => entries.forEach((e) => e.target.style.setProperty('--spec-scale', e.contentRect.width / 640)));
document.querySelectorAll('.spec__frame').forEach((f) => ro.observe(f));
