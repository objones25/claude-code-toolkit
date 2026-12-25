// Code that runs inside the page. Playwright serialises each function, so none may use anything outside itself.
export function inspect() {
  const out = [];
  const name = (el) => {
    const one = (e) => e.tagName.toLowerCase() + (e.id ? `#${e.id}` : '') + (typeof e.className === 'string' && e.className.trim() ? '.' + e.className.trim().split(/\s+/)[0] : '');
    return (el.parentElement && el.parentElement !== document.body ? one(el.parentElement) + ' > ' : '') + one(el);
  };
  const key = (el) => el.id ? `#${el.id}` : name(el);
  const add = (kind, el, detail) => out.push({ kind, key: el === document.body ? 'body' : key(el), at: name(el), detail });
  const style = new Map();
  const cs = (el) => style.get(el) || style.set(el, getComputedStyle(el)).get(el);
  const rect = new Map();
  const box = (el) => rect.get(el) || rect.set(el, el.getBoundingClientRect()).get(el);
  const up = (el) => el.parentElement || el.getRootNode().host || null;
  const roots = [document.body];
  const all = [];
  for (let r = 0; r < roots.length && r < 500; r++) for (const el of roots[r].querySelectorAll('*')) { all.push(el); if (el.shadowRoot) roots.push(el.shadowRoot); }

  /* an exclusion says why: in the attribute's value, or in a comment just before the element */
  for (const el of all) for (const mark of ['data-qa-overlap', 'data-qa-clip', 'data-qa-overflow']) {
    if (!el.hasAttribute(mark) || el.getAttribute(mark).trim()) continue;
    let before = el.previousSibling;
    while (before?.nodeType === 3 && !before.data.trim()) before = before.previousSibling;
    if (before?.nodeType !== 8) add('unexplained', el, `${mark} gives no reason`);
  }
  if (roots.length >= 500) add('harness', document.body, 'over 500 shadow roots, the rest were not checked');

  const vw = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth > vw + 1) add('page-overflow', document.body, `page is ${document.documentElement.scrollWidth}px wide in a ${vw}px viewport`);

  /* visually-hidden text (the 1px or clipped-away pattern) and anything not rendered */
  const hidden = (el) => {
    for (let e = el; e; e = up(e)) {
      const s = cs(e);
      if ((s.position === 'absolute' && box(e).width <= 1) || s.clipPath === 'inset(50%)' || s.opacity === '0') return true;
    }
    return !el.checkVisibility({ visibilityProperty: true });
  };

  /* content wider than its box, where nothing scrolls or clips it */
  const wide = all.filter((el) => el instanceof HTMLElement && el.clientWidth > 1 && el.scrollWidth > el.clientWidth + 1 &&
    cs(el).overflowX === 'visible' && !/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && !el.closest('[data-qa-overflow]') && !hidden(el));
  /* scrollWidth also counts decorative pseudo-elements (offset shadows, misregistered print plates),
     so report only when a real element or run of text sticks out. */
  const sticksOut = (el) => {
    const edge = box(el).right - parseFloat(cs(el).borderRightWidth) + 1;
    const inside = [el, ...el.querySelectorAll('*')].filter((c) => c === el || (!c.closest('[data-qa-overflow]') && !hidden(c)));
    return inside.some((c) => (c !== el && box(c).width > 1 && box(c).right > edge) || [...c.childNodes].some((n) => {
      if (n.nodeType !== 3 || !n.data.trim()) return false;
      const range = document.createRange(); range.selectNodeContents(n);
      return [...range.getClientRects()].some((r) => r.right > edge);
    }));
  };
  for (const el of wide) if (!wide.some((o) => o !== el && el.contains(o)) && sticksOut(el)) add('overflow', el, `content ${el.scrollWidth}px in a ${el.clientWidth}px box`);

  /* a field's own value cut off inside it. Fields the harness typed into (data-qa-typed) hold its words, not the page's */
  for (const el of all) {
    if (el.tagName === 'INPUT' && /^(text|email|url|tel|search|number|password)$/.test(el.type) && el.value && !el.dataset.qaTyped &&
      el.scrollWidth > el.clientWidth + 1 && !el.closest('[data-qa-clip]') && !hidden(el)) add('clipped', el, `"${el.value.slice(0, 40)}" needs ${el.scrollWidth}px in a ${el.clientWidth}px field`);
  }

  /* text boxes, cut down to what the ancestors let through */
  const texts = [];
  for (const root of roots) {
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let node; (node = walk.nextNode()) && texts.length < 4000;) {
      const el = node.parentElement;
      if (!el || !node.data.trim() || /^(SCRIPT|STYLE|OPTION|TITLE|DESC|NOSCRIPT)$/i.test(el.tagName) || hidden(el)) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      /* a drop cap's content area is far taller than its ink, so leave that one letter out */
      if (el.firstChild === node && node.length > 1) {
        const first = getComputedStyle(el, '::first-letter');
        if ((first.initialLetter && first.initialLetter !== 'normal') || first.fontSize !== cs(el).fontSize) range.setStart(node, 1);
      }
      for (const r of range.getClientRects()) {
        if (r.width < 1 || r.height < 1) continue;
        let { left, top, right, bottom } = r;
        let cutX = 0, cutY = 0, clipper = null, scrolled = false;
        for (let e = el; e && e !== document.documentElement && e !== document.body; e = up(e)) {
          const s = cs(e);
          const clipX = s.overflowX !== 'visible' || s.clipPath.startsWith('inset'), clipY = s.overflowY !== 'visible' || s.clipPath.startsWith('inset');
          if (!clipX && !clipY) continue;
          const b = box(e);
          /* a scroller hides text on purpose; only hard clipping counts as cut */
          const faded = s.maskImage !== 'none'; /* a soft fade is a deliberate crop */
          const hardX = !/auto|scroll/.test(s.overflowX) && s.textOverflow !== 'ellipsis' && !scrolled && !faded;
          const hardY = !/auto|scroll/.test(s.overflowY) && s.webkitLineClamp === 'none' && !scrolled && !faded;
          if (clipX) { const l = Math.max(left, b.left), rr = Math.min(right, b.right); if (hardX && right - left - (rr - l) > cutX) { cutX = right - left - Math.max(0, rr - l); clipper = e; } left = l; right = rr; }
          if (clipY) { const t = Math.max(top, b.top), bb = Math.min(bottom, b.bottom); if (hardY && bottom - top - (bb - t) > cutY) { cutY = bottom - top - Math.max(0, bb - t); clipper = e; } top = t; bottom = bb; }
          if (/auto|scroll/.test(s.overflowX + s.overflowY)) scrolled = true;
        }
        /* wholly hidden, or only the font-box sliver of a neighbouring line poking into a window: off-window on purpose */
        if (right - left < 1 || bottom - top < Math.max(1, r.height * 0.3)) continue;
        /* a range rect is the font's content area, often taller than the line; collide on the line box */
        const spare = Math.max(0, r.height - (parseFloat(cs(el).lineHeight) || r.height)) / 2;
        top = Math.max(top, r.top + spare); bottom = Math.min(bottom, r.bottom - spare);
        /* font boxes are taller than the ink, so only a deep vertical cut counts */
        if ((cutX > 2 || cutY > r.height * 0.3) && !el.closest('[data-qa-clip]')) add('clipped', el, `"${node.data.trim().slice(0, 40)}" cut by ${name(clipper)} (${Math.round(cutX)}px x, ${Math.round(cutY)}px y)`);
        texts.push({ el, node, left, top, right, bottom });
      }
    }
  }

  if (texts.length >= 4000) add('harness', document.body, 'over 4000 text boxes, the rest were not checked');

  /* a box on its own opaque layer (dialog, toast, popover, sticky header) covers text on purpose */
  const layer = (el) => {
    for (let e = el; e; e = up(e)) {
      const s = cs(e);
      if (/absolute|fixed|sticky/.test(s.position) && !/(^rgba\(.*,|\/) 0\)$/.test(s.backgroundColor)) return e;
      if (e.tagName === 'DIALOG' || e.matches(':popover-open')) return e;
    }
    return null;
  };
  texts.sort((a, b) => a.top - b.top);
  for (let i = 0; i < texts.length; i++) {
    const a = texts[i];
    for (let j = i + 1; j < texts.length && texts[j].top < a.bottom; j++) {
      const b = texts[j];
      if (a.node === b.node) continue;
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      /* neighbouring lines at tight leading share a few px of font box; that is not a collision */
      if (w <= 2 || h <= 0.35 * Math.min(a.bottom - a.top, b.bottom - b.top)) continue;
      if (a.el.closest('[data-qa-overlap]') || b.el.closest('[data-qa-overlap]') || layer(a.el) !== layer(b.el)) continue;
      add('overlap', a.el, `"${a.node.data.trim().slice(0, 30)}" over "${b.node.data.trim().slice(0, 30)}" (${name(b.el)}) by ${Math.round(w)}x${Math.round(h)}px`);
    }
  }

  /* a short button label on two lines is a squeezed control; long labels may wrap */
  const tops = (node, from, to) => { const r = document.createRange(); r.setStart(node, from); r.setEnd(node, to); return [...r.getClientRects()].filter((b) => b.width > 0); };
  const sameLine = (a, b) => a.top < b.bottom - 2 && b.top < a.bottom - 2;
  const nodes = [...new Set(texts.map((t) => t.node))];
  for (const node of nodes) {
    const el = node.parentElement, label = node.data.trim();
    const button = el.closest('button, [role=button], [role=tab]');
    /* a button holding several runs of text is a tile, which may wrap like a card */
    if (!button || label.length > 24 || nodes.filter((n) => button.contains(n)).length > 1) continue;
    const lines = tops(node, 0, node.length);
    if (lines.some((b) => !sameLine(lines[0], b))) add('wrap', el, `button label "${label}" wraps`);
  }

  /* a unit must stay on its number's line, whether it is in the same text node or the next one */
  const UNIT = '(?:°[CF]?|%|ms|s|min|h|[kMG]?B|[kMG]?Hz|k?Pa|bar|V|A|k?W|rpm|req/s|[mk]?m|kg|g|L)(?![\\p{L}\\d])';
  const inside = new RegExp(`\\d([ \\n\\t]*)${UNIT}`, 'gu'), leading = new RegExp(`^\\s*${UNIT}`, 'u');
  nodes.forEach((node, i) => {
    /* only short text is a readout; a sentence may wrap anywhere */
    for (const m of node.data.trim().length > 24 ? [] : node.data.matchAll(inside)) {
      const unitAt = m.index + 1 + m[1].length;
      const [num] = tops(node, m.index, m.index + 1), [unit] = tops(node, unitAt, unitAt + 1);
      if (num && unit && !sameLine(num, unit)) add('unit-split', node.parentElement, `"${m[0].trim()}" breaks between number and unit`);
    }
    const prev = nodes[i - 1];
    if (!prev || !leading.test(node.data) || !/\d\s*$/.test(prev.data)) return;
    /* only when they read as one value: the same element, or siblings, and not stacked block labels */
    const a = prev.parentElement, b = node.parentElement;
    if (!(a === b || a.parentElement === b || b.parentElement === a || (a.parentElement === b.parentElement && cs(a).display.startsWith('inline') && cs(b).display.startsWith('inline')))) return;
    const num = tops(prev, prev.data.trimEnd().length - 1, prev.data.trimEnd().length).at(-1), unit = tops(node, node.data.search(/\S/), node.data.search(/\S/) + 1)[0];
    if (num && unit && !sameLine(num, unit) && unit.top > num.top) add('unit-split', b, `"${node.data.trim()}" dropped below "${prev.data.trim().slice(-12)}"`);
  });

  /* a box that scrolls must be reachable by keyboard and say what it is (WCAG 2.1.1, 4.1.2) */
  for (const el of all) {
    const s = cs(el);
    const scrolls = (/auto|scroll/.test(s.overflowX) && el.scrollWidth > el.clientWidth + 1) || (/auto|scroll/.test(s.overflowY) && el.scrollHeight > el.clientHeight + 1);
    if (!scrolls || el === document.body || el === document.documentElement || hidden(el) || el.matches('textarea, select, input')) continue;
    if (el.querySelector('a[href], button, input, select, textarea, [tabindex="0"]')) continue;
    if (!el.hasAttribute('tabindex')) add('scroller', el, 'scrolls but has no tabindex and nothing focusable inside');
    else if (/^(DIV|PRE|UL|OL)$/.test(el.tagName) && !el.matches('[aria-label], [aria-labelledby], pre')) add('scroller', el, 'focusable scroller has no label');
  }

  /* web fonts in use must have loaded; a named face that nobody provides is a fallback too.
     Not document.fonts.check(): the CJK families declare overlapping unicode-range slices, and check()
     answers false while an unused slice is unloaded even though a loaded one drew the text. */
  const faces = new Map();
  for (const f of document.fonts) { const k = f.family.replace(/"/g, ''); (faces.get(k) || faces.set(k, []).get(k)).push(f); }
  const covers = (f, n) => f.unicodeRange.split(',').some((part) => {
    const [a, b] = part.trim().slice(2).split('-');
    return n >= parseInt(a.replace(/\?/g, '0'), 16) && n <= parseInt((b || a).replace(/\?/g, 'F'), 16);
  });
  const hasWeight = (f, w) => { const [lo, hi] = f.weight.split(' ').map(Number); return w >= lo && w <= (hi || lo); };
  const system = /^(serif|sans-serif|monospace|system-ui|ui-monospace|ui-serif|Georgia|Times New Roman|Times|Courier New|Courier|Helvetica Neue|Helvetica|Arial|inherit)$/;
  for (const t of texts) {
    const s = cs(t.el);
    const family = s.fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, '');
    const set = faces.get(family);
    if (!set) { if (!system.test(family)) add('font', t.el, `"${family}" is neither a loaded web font nor a system face`); continue; }
    const style = set.filter((f) => f.style === s.fontStyle);
    let pool = (style.length ? style : set).filter((f) => hasWeight(f, Number(s.fontWeight)));
    if (!pool.length) pool = set; /* no face declares this weight: the browser takes the nearest */
    const missing = [...new Set(t.node.data)].find((c) => { const hit = pool.filter((f) => covers(f, c.codePointAt(0))); return c.trim() && hit.length && !hit.some((f) => f.status === 'loaded'); });
    if (missing) add('font', t.el, `${family} ${s.fontWeight} not loaded for "${missing}"`);
  }

  /* a later font shorthand silently resets tabular figures that a rule asked for */
  const sheets = [...document.styleSheets, ...roots.slice(1).flatMap((r) => [...r.styleSheets, ...r.adoptedStyleSheets])];
  const rules = (rs) => [...rs].flatMap((r) => r.selectorText ? [r] : r.cssRules ? rules(r.cssRules) : []);
  for (const sheet of sheets) {
    let found;
    try { found = rules(sheet.cssRules); } catch (e) { if (e.name === 'SecurityError') continue; throw e; } /* a cross-origin sheet cannot be read */
    for (const r of found) {
      if (!r.style.fontVariantNumeric.includes('tabular-nums') || r.selectorText.includes('::')) continue;
      for (const el of document.querySelectorAll(r.selectorText)) {
        if (/\d/.test(el.textContent) && !cs(el).fontVariantNumeric.includes('tabular-nums')) add('numerals', el, `${r.selectorText} asks for tabular-nums but it computes to ${cs(el).fontVariantNumeric}`);
      }
    }
  }
  return out;
}

/* one round of use: seeded, so a failure replays */
export function interact({ seed, max }) {
  let s = seed >>> 0 || 1;
  const rnd = () => ((s = (Math.imul(s, 48271) >>> 0) % 2147483647) / 2147483647);
  const els = [];
  const collect = (root) => {
    els.push(...root.querySelectorAll('button, [role=button], [role=tab], [role=switch], [role=option], [role=menuitem], summary, input:not([type=file]), select, textarea, a[href^="#"], [tabindex="0"]'));
    for (const el of root.querySelectorAll('*')) if (el.shadowRoot) collect(el.shadowRoot);
  };
  collect(document);
  for (let i = els.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [els[i], els[j]] = [els[j], els[i]]; }
  const words = ['deploy', 'Quarterly capacity review for eu-central', 'a', 'Ada Lovelace', '42', 'zzzz no such thing', ''];
  const pick = (a) => a[Math.floor(rnd() * a.length)];
  const fire = (el, type) => el.dispatchEvent(new Event(type, { bubbles: true }));
  for (const el of els.slice(0, max)) {
    if (!el.isConnected || el.disabled) continue;
    el.focus?.();
    if (/^(INPUT|TEXTAREA)$/.test(el.tagName)) el.dataset.qaTyped = '1';
    if (el.tagName === 'SELECT') { el.selectedIndex = Math.floor(rnd() * el.options.length); fire(el, 'input'); fire(el, 'change'); }
    else if (el.tagName === 'TEXTAREA' || (el.tagName === 'INPUT' && /^(text|search|email|url|tel|password)$/.test(el.type))) { el.value = pick(words); fire(el, 'input'); fire(el, 'change'); }
    else if (el.tagName === 'INPUT' && /^(range|number)$/.test(el.type)) { const lo = Number(el.min || 0), hi = Number(el.max || 100); el.value = String(lo + rnd() * (hi - lo)); fire(el, 'input'); fire(el, 'change'); }
    else {
      const at = el.getBoundingClientRect();
      const init = { bubbles: true, composed: true, clientX: at.x + at.width / 2, clientY: at.y + at.height / 2, button: 0, pointerId: 1, isPrimary: true };
      el.dispatchEvent(new PointerEvent('pointerdown', init));
      el.dispatchEvent(new PointerEvent('pointerup', init));
      el.click?.();
    }
  }
}
export const settle = () => new Promise((done) => {
  /* jump finite animations to their end so a half-rolled digit is not reported */
  const finish = () => { for (const a of document.getAnimations()) { if (a.effect?.getTiming().iterations !== Infinity) { try { a.finish(); } catch { /* scroll timelines cannot finish */ } } } };
  setTimeout(() => { finish(); requestAnimationFrame(() => requestAnimationFrame(async () => { finish(); await document.fonts.ready; requestAnimationFrame(() => done()); })); }, 120);
});
