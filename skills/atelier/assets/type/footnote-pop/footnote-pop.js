/* footnotePop(root = document) -> { destroy() }
   Turns each <a data-footnote href="#note-id"> into a button that opens a copy of that note in a popover beside it.
   The list at the foot stays, and so do its back-links: the button keeps the link's id. Without script nothing changes. */
(function (g) {
  const GAP = 6, EDGE = 8;

  /* below the marker, or above when it would not fit; always inside the viewport */
  const place = (anchor, size, view) => {
    const left = Math.round(Math.max(EDGE, Math.min(anchor.left - 16, view.width - size.width - EDGE)));
    const below = anchor.bottom + GAP;
    const top = below + size.height <= view.height - EDGE ? below : Math.max(EDGE, anchor.top - GAP - size.height);
    return { left, top: Math.round(top) };
  };

  let ids = 0;
  g.footnotePop = (root = globalThis.document) => {
    const links = [...root.querySelectorAll('a[data-footnote]')];
    // no popover support: the plain links already work
    if (!('popover' in HTMLElement.prototype)) return { destroy() {} };
    const listening = new AbortController();
    const made = links.map((link) => {
      const id = decodeURIComponent(link.hash.slice(1));
      const note = document.getElementById(id);
      if (!note) throw new Error(`footnote-pop: no note with id "${id}"`);
      const pop = document.createElement('span');
      pop.id = `footnote-pop-${++ids}`;
      pop.className = 'footnote-pop';
      pop.popover = 'auto';
      pop.setAttribute('role', 'note');
      const body = note.cloneNode(true);
      body.querySelectorAll('[data-footnote-back]').forEach((a) => a.remove());
      body.querySelectorAll('[id]').forEach((el) => el.removeAttribute('id'));
      pop.append(...body.childNodes);

      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'footnote-pop__ref';
      button.id = link.id;
      button.setAttribute('popovertarget', pop.id);
      button.setAttribute('aria-label', `Footnote ${link.textContent.trim()}`);
      button.textContent = link.textContent.trim();
      link.replaceWith(button);
      // after the <sup>, so the note does not inherit its small raised type; next in tab order after the button
      (button.closest('sup') ?? button).after(pop);

      const move = () => {
        const { left, top } = place(button.getBoundingClientRect(), pop.getBoundingClientRect(), { width: document.documentElement.clientWidth, height: innerHeight });
        pop.style.left = `${left}px`;
        pop.style.top = `${top}px`;
      };
      // shown and placed in one go: the toggle event comes a frame late, which flashes the note in the corner
      button.addEventListener('click', (e) => { e.preventDefault(); if (pop.togglePopover()) move(); });
      for (const type of ['scroll', 'resize']) addEventListener(type, () => { if (pop.matches(':popover-open')) move(); }, { passive: true, capture: true, signal: listening.signal });
      return { link, button, pop };
    });
    return {
      destroy() {
        listening.abort();
        for (const { link, button, pop } of made) { pop.remove(); button.replaceWith(link); }
      },
    };
  };
  g.footnotePop.place = place;
})(globalThis);
