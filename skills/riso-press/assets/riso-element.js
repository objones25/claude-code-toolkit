// Contents (approximate line numbers)
//    10  playPulls
//    58  snapshot of an element
//   140  hiding CSS and printElement
// Press a live DOM element into a risograph print, and play the print building up drum by drum.
// The element stays in the page, transparent, on top of the printed canvas: its text is still
// read, selected and clicked as before.
import { DEFAULTS, PAPERS, loadSource, readPixels, runInWorker } from './riso.js';

const PULL_MS_MAX = 1500;

/**
 * Show `frames` (canvases the size of `canvas`, one per drum printed so far) in turn, each sheet
 * feeding down over the one before, slightly late, and ending on the last. With
 * prefers-reduced-motion the last frame is drawn at once. Aborting `signal` stops drawing.
 */
export function playPulls(canvas, frames, { duration_ms = 1200, paper = PAPERS.natural, signal } = {}) {
  if (!frames.length) throw new RangeError('playPulls needs at least one frame');
  if (!(duration_ms > 0 && duration_ms <= PULL_MS_MAX)) throw new RangeError(`duration_ms must be within ${PULL_MS_MAX}, got ${duration_ms}`);
  const ctx = canvas.getContext('2d');
  const last = frames.at(-1);
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
    ctx.drawImage(last, 0, 0);
    return Promise.resolve();
  }
  const { width, height } = canvas;
  const bare = () => { ctx.fillStyle = paper; ctx.fillRect(0, 0, width, height); };
  bare();
  return new Promise((resolve) => {
    let start;
    const tick = (now) => {
      if (signal?.aborted) {
        resolve();
        return;
      }
      start ??= now;
      const at = ((now - start) / duration_ms) * frames.length;
      if (at >= frames.length) {
        ctx.drawImage(last, 0, 0);
        resolve();
        return;
      }
      const i = Math.floor(at), t = Math.min(1, (at - i) / 0.8); // the last fifth of each pull rests
      const eased = 1 - (1 - t) ** 3;
      if (i) ctx.drawImage(frames[i - 1], 0, 0); else bare();
      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, width, height * eased);
      ctx.clip();
      ctx.drawImage(frames[i], 0, -(1 - eased) * height * 0.03);
      ctx.restore();
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
}

// ---------- snapshot ----------
const fontCache = new Map(); // url -> Promise of a data URL

function dataUrl(url) {
  if (!fontCache.has(url)) {
    fontCache.set(url, fetch(url, { signal: AbortSignal.timeout(10000) }).then(async (response) => {
      if (!response.ok) throw new Error(`could not load font ${url}: ${response.status}`);
      const blob = await response.blob();
      return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = () => reject(reader.error);
        reader.readAsDataURL(blob);
      });
    }));
  }
  return fontCache.get(url);
}

const plain = (family) => family.split(',')[0].trim().replace(/^["']|["']$/g, '');

/** @font-face rules, fonts inlined, for the web fonts in `families`: an SVG image can load none. */
async function embeddedFonts(families) {
  await document.fonts.ready;
  const wanted = new Set([...document.fonts].filter((f) => f.status === 'loaded' && families.has(plain(f.family))).map((f) => plain(f.family)));
  const rules = [];
  const embedded = new Set();
  for (const sheet of document.styleSheets) {
    let list;
    try {
      list = sheet.cssRules;
    } catch (error) {
      if (error.name === 'SecurityError') continue; // cross-origin: reported below if it mattered
      throw error;
    }
    for (const rule of list) {
      if (!(rule instanceof CSSFontFaceRule)) continue;
      const family = plain(rule.style.getPropertyValue('font-family'));
      const source = rule.style.getPropertyValue('src').match(/url\("([^"]+)"\)/);
      if (!wanted.has(family) || !source) continue;
      const url = new URL(source[1], sheet.href ?? document.baseURI).href;
      rules.push(rule.cssText.replace(source[0], `url("${await dataUrl(url)}")`));
      embedded.add(family);
    }
  }
  const missing = [...wanted].filter((family) => !embedded.has(family));
  if (missing.length) throw new Error(`cannot press web font ${missing.join(', ')}: its @font-face rule must be same-origin`);
  return rules.join('\n');
}

/** RGBA pixels of the element as it looks now, at `ratio` canvas pixels per CSS pixel. */
async function snapshot(el, ratio) {
  const { width, height } = el.getBoundingClientRect();
  if (!(width > 0 && height > 0)) throw new RangeError('element has no size');
  const nodes = [el, ...el.querySelectorAll('*')];
  const foreign = nodes.find((n) => /^(img|image|video|canvas|iframe)$/i.test(n.localName));
  if (foreign) throw new Error(`cannot press an element containing <${foreign.localName}> yet`);
  const clone = el.cloneNode(true);
  const copies = [clone, ...clone.querySelectorAll('*')];
  const families = new Set();
  nodes.forEach((node, i) => {
    for (const pseudo of ['::before', '::after']) {
      if (!['none', 'normal'].includes(getComputedStyle(node, pseudo).content)) throw new Error(`cannot press ${pseudo} content on <${node.localName}> yet`);
    }
    const style = getComputedStyle(node);
    families.add(plain(style.fontFamily));
    copies[i].setAttribute('style', Array.from(style, (name) => `${name}:${style.getPropertyValue(name)}`).join(';'));
  });
  // fields stay live above the print, so a printed copy would only go stale underneath them
  copies.forEach((copy, i) => { if (nodes[i].matches(FIELDS)) copy.style.visibility = 'hidden'; });
  // the copy is the whole picture, so it must not be offset inside it
  Object.assign(clone.style, { margin: '0', position: 'relative', left: '0', top: '0', transform: 'none' });
  const fonts = await embeddedFonts(families);
  const body = new XMLSerializer().serializeToString(clone);
  const markup = `<svg xmlns="http://www.w3.org/2000/svg" width="${width * ratio}" height="${height * ratio}" viewBox="0 0 ${width} ${height}">`
    + `<foreignObject width="100%" height="100%"><style xmlns="http://www.w3.org/1999/xhtml">${fonts.replaceAll('&', '&amp;').replaceAll('<', '&lt;')}</style>${body}</foreignObject></svg>`;
  const image = readPixels(await loadSource(`data:image/svg+xml;charset=utf-8,${encodeURIComponent(markup)}`));
  // a failed render of the copy comes back white, which would print as an empty sheet
  if (!image.data.some((v) => v < 250)) throw new Error('the snapshot of the element came out blank');
  return image;
}

// ---------- press ----------
// Glyphs are hidden by their fill, not their colour, so currentColor focus rings and carets stay.
// Form fields stay live and unprinted. In forced colours the element is shown as it is.
const FIELDS = 'input, textarea, select, option';
const HIDE = `
@media not (forced-colors: active) {
  .riso-pressed:not(${FIELDS}), .riso-pressed *:not(${FIELDS}) {
    -webkit-text-fill-color: transparent !important; -webkit-text-stroke-color: transparent !important; text-shadow: none !important;
    background: transparent !important; border-color: transparent !important; box-shadow: none !important;
    fill: transparent !important; stroke: transparent !important; text-decoration-color: transparent !important;
  }
  .riso-pressed :is(${FIELDS}) { -webkit-text-fill-color: currentColor !important; }
  .riso-pressed ::marker { color: transparent !important; }
  .riso-pressed::selection, .riso-pressed ::selection { background: rgb(0 120 191 / 0.35) !important; }
}
@media (forced-colors: active) { canvas.riso-sheet { display: none !important; } }`;
const pressedElements = new WeakSet();

function toCanvas({ data, width, height }) {
  const canvas = Object.assign(document.createElement('canvas'), { width, height });
  canvas.getContext('2d').putImageData(new ImageData(data, width, height), 0, 0);
  return canvas;
}

/**
 * Turn an element (HTML, or an <svg>) into a riso print where it stands. Options are those of
 * printRiso, with pixel sizes in CSS pixels, plus pixelRatio, animate (play the pull sequence)
 * and signal. Resolves once the print is showing, to { canvas, played, restore() }: `played`
 * settles when any animation has finished, restore() gives the element back.
 *
 * Not pressed: images, video, canvas, ::before/::after (these throw). The print does not follow
 * later changes or resizes: restore() and press again.
 */
export async function printElement(el, { pixelRatio = devicePixelRatio, animate = false, signal, ...options } = {}) {
  if (pressedElements.has(el)) throw new Error('element is already pressed; restore() it first');
  if (options.margin_px) throw new RangeError('margin_px does not apply: the print is the size of the element');
  pressedElements.add(el);
  try {
    const image = await snapshot(el, pixelRatio);
    const scaled = { ...options };
    for (const name of ['pitch_px', 'grain_px', 'misregistration_px']) scaled[name] = (options[name] ?? DEFAULTS[name]) * pixelRatio;
    const drums = (scaled.inks ?? DEFAULTS.inks).length;
    const frames = [];
    for (let pulls = animate ? 1 : drums; pulls <= drums; pulls++) {
      frames.push(toCanvas(await runInWorker('printPixels', [image, { ...scaled, pulls }], { signal })));
    }
    signal?.throwIfAborted();
    return show(el, frames, options.paper);
  } catch (error) {
    pressedElements.delete(el);
    throw error;
  }
}

function show(el, frames, paper = DEFAULTS.paper) {
  if (!document.getElementById('riso-press')) {
    document.head.append(Object.assign(document.createElement('style'), { id: 'riso-press', textContent: HIDE }));
  }
  const last = frames.at(-1);
  const canvas = Object.assign(document.createElement('canvas'), { className: 'riso-sheet', width: last.width, height: last.height });
  canvas.setAttribute('aria-hidden', 'true');
  const rect = el.getBoundingClientRect();
  const { position, zIndex } = getComputedStyle(el);
  Object.assign(canvas.style, {
    position: 'absolute', left: '0', top: '0', margin: '0', pointerEvents: 'none', zIndex,
    width: `${rect.width}px`, height: `${rect.height}px`,
  });
  // the canvas goes just before the element, which is positioned so that it paints above it
  const inline = el.getAttribute('style');
  if (position === 'static') el.style.position = 'relative';
  el.before(canvas);
  const at = canvas.getBoundingClientRect();
  canvas.style.left = `${rect.left - at.left}px`;
  canvas.style.top = `${rect.top - at.top}px`;
  el.classList.add('riso-pressed');
  const played = playPulls(canvas, frames, { paper: PAPERS[paper] ?? paper });
  return {
    canvas,
    played,
    restore() {
      if (!canvas.isConnected) return;
      canvas.remove();
      el.classList.remove('riso-pressed');
      if (!el.getAttribute('class')) el.removeAttribute('class');
      if (inline === null) el.removeAttribute('style'); else el.setAttribute('style', inline);
      pressedElements.delete(el);
    },
  };
}
