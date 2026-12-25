/* linkPeek(root, { registry, delay_ms }) -> { destroy() }
   A card for every <a data-peek> under root. data-peek (or the href when empty) is a key in
   registry { key: { title, text, meta? } } or a same-page #id whose heading and first paragraph are shown.
   Nothing is fetched and everything is written as text. */
(function () {
  const HEADING = 'h1, h2, h3, h4, h5, h6';
  const LEAVE_MS = 200;
  let serial = 0;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function linkPeek(root = document.body, { registry = {}, delay_ms = 400 } = {}) {
    const abort = new AbortController(), { signal } = abort;
    const card = el('div', 'link-peek');
    card.id = `link-peek-${++serial}`;
    card.popover = 'manual';
    card.setAttribute('role', 'tooltip');
    let link = null, timer = 0;

    function resolve(a) {
      const key = a.dataset.peek || a.getAttribute('href') || '';
      if (Object.hasOwn(registry, key) && registry[key].title) return registry[key];
      const node = key.startsWith('#') && document.getElementById(key.slice(1));
      if (node) {
        const heading = node.matches(HEADING) ? node : node.querySelector(HEADING);
        const para = node === heading ? (node.nextElementSibling?.matches('p') && node.nextElementSibling) : node.matches('p') ? node : node.querySelector('p');
        if (para) return { title: (heading || a).textContent.trim(), text: para.textContent.trim() };
      }
      throw new Error(`linkPeek: nothing to show for "${key}" (add it to the registry, or give the target a paragraph)`);
    }

    function close() {
      clearTimeout(timer);
      if (!link) return;
      link.removeAttribute('aria-describedby');
      link = null;
      if (card.matches(':popover-open')) card.hidePopover();
    }
    function place() {
      const at = link.getClientRects()[0];
      if (!at) return close();
      const gap = 8, width = document.documentElement.clientWidth;
      const below = at.bottom + gap, above = at.top - gap - card.offsetHeight;
      card.style.top = `${below + card.offsetHeight > innerHeight && above >= 0 ? above : below}px`;
      card.style.left = `${Math.max(gap, Math.min(at.left, width - card.offsetWidth - gap))}px`;
    }
    function open(a) {
      close();
      const { title, text, meta } = resolve(a);
      card.replaceChildren(el('b', 'link-peek__title', title));
      if (meta) card.append(el('span', 'link-peek__meta', meta));
      card.append(el('span', 'link-peek__text', text));
      // inside the link's theme, so the card wears it, and inside its dialog, since a modal makes the rest inert
      const host = a.closest('dialog, [data-theme]');
      (host && host !== document.documentElement ? host : document.body).append(card);
      card.showPopover();
      link = a;
      a.setAttribute('aria-describedby', card.id);
      place();
    }
    const after = (ms, run) => { clearTimeout(timer); timer = setTimeout(run, ms); };
    const linkOf = (e) => e.target.closest?.('a[data-peek]');

    for (const a of root.querySelectorAll('a[data-peek]')) { resolve(a); a.classList.add('link-peek__link'); }
    root.addEventListener('pointerover', (e) => {
      const a = linkOf(e);
      if (!a || e.pointerType === 'touch' || a.contains(e.relatedTarget)) return;
      if (a === link) clearTimeout(timer);
      else after(delay_ms, () => a.isConnected && open(a));
    }, { signal });
    root.addEventListener('pointerout', (e) => {
      const a = linkOf(e);
      if (a && !a.contains(e.relatedTarget)) after(LEAVE_MS, () => { if (link !== document.activeElement) close(); });
    }, { signal });
    root.addEventListener('focusin', (e) => { const a = linkOf(e); if (a?.matches(':focus-visible')) open(a); }, { signal });
    root.addEventListener('focusout', (e) => { if (linkOf(e) === link) close(); }, { signal });
    root.addEventListener('click', (e) => { if (linkOf(e)) close(); }, { signal });
    card.addEventListener('pointerenter', () => clearTimeout(timer), { signal });
    card.addEventListener('pointerleave', () => after(LEAVE_MS, close), { signal });
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape' || !link) return;
      e.preventDefault();
      close();
    }, { signal });
    for (const type of ['scroll', 'resize']) addEventListener(type, () => link && place(), { capture: true, passive: true, signal });

    return { destroy() { close(); abort.abort(); card.remove(); for (const a of root.querySelectorAll('.link-peek__link')) a.classList.remove('link-peek__link'); } };
  }
  window.linkPeek = linkPeek;
})();
