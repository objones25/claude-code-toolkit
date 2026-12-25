/* shortcutSheet({ commands, parent, single_keys, onSingleKeys }) -> { open(), close(), destroy() }
   commands: the command-palette list. Every entry with `keys` ("Mod+Shift+p", "j", "?") is listed, and
   bound if it has run(). "?" opens the sheet. Needs key-hint. */
(function () {
  let uid = 0;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const parse = (keys) => {
    const parts = keys.split('+').filter(Boolean);
    const key = parts.pop().toLowerCase();
    const mods = new Set(parts);
    return { key: key === 'space' ? ' ' : key, mod: mods.has('Mod') || mods.has('Meta') || mods.has('Control'), shift: mods.has('Shift'), alt: mods.has('Alt') };
  };
  const hits = (want, e) => e.key.toLowerCase() === want.key
    && want.mod === (e.metaKey || e.ctrlKey) && want.alt === e.altKey
    // "?" and friends already imply Shift on most layouts, so only letters and named keys check it.
    && (want.shift === e.shiftKey || (!want.shift && want.key.length === 1 && !/[a-z]/.test(want.key)));
  const typing = (node) => !!node.closest?.('input, textarea, select, [contenteditable]');

  function shortcutSheet({ commands, parent = document.body, single_keys = true, onSingleKeys }) {
    if (!window.keyHint) throw new Error('shortcutSheet: load key-hint.js first');
    const seen = new Map();
    for (const c of commands.filter((x) => x.keys)) {
      const id = JSON.stringify(parse(c.keys));
      if (seen.has(id) || c.keys === '?') throw new Error(`shortcutSheet: "${c.keys}" is bound twice (${c.title})`);
      seen.set(id, c);
    }
    const id = `shortcut-sheet-${++uid}`;
    const dialog = el('dialog', 'shortcut-sheet');
    dialog.setAttribute('aria-labelledby', id);
    const head = el('div', 'shortcut-sheet__head');
    const title = el('h2', 'shortcut-sheet__title', 'Keyboard shortcuts');
    title.id = id;
    const search = el('input', 'shortcut-sheet__search');
    Object.assign(search, { type: 'search', placeholder: 'Filter', autocomplete: 'off' });
    search.setAttribute('aria-label', 'Filter shortcuts');
    const close = el('button', 'shortcut-sheet__close', 'Close');
    close.type = 'button';
    head.append(title, search, close);
    const body = el('div', 'shortcut-sheet__body');
    body.tabIndex = 0;
    const foot = el('div', 'shortcut-sheet__foot');
    const toggle = el('label');
    const box = el('input');
    box.type = 'checkbox';
    box.checked = single_keys;
    toggle.append(box, 'Single-key shortcuts');
    const count = el('span');
    count.setAttribute('role', 'status');
    foot.append(toggle, count);
    dialog.append(head, body, foot);
    parent.append(dialog);

    let chips = null, enabled = single_keys;
    function build() {
      const groups = new Map();
      for (const c of commands.filter((x) => x.keys)) groups.set(c.group || 'General', [...(groups.get(c.group || 'General') || []), c]);
      groups.set('Help', [...(groups.get('Help') || []), { title: 'Show this sheet', keys: '?' }]);
      body.replaceChildren(...[...groups].map(([name, list]) => {
        const section = el('section', 'shortcut-sheet__group');
        const dl = el('dl');
        for (const c of list) {
          const row = el('div', 'shortcut-sheet__row');
          row.dataset.search = `${name} ${c.title} ${c.keywords || ''} ${c.keys} ${keyHint.label(c.keys)}`.toLowerCase();
          const dd = el('dd');
          const chip = el('kbd', 'key-hint');
          chip.dataset.keys = c.keys;
          dd.append(chip);
          row.append(el('dt', '', c.title), dd);
          dl.append(row);
        }
        section.append(el('h3', '', name), dl);
        return section;
      }), el('p', 'shortcut-sheet__none', 'No shortcut matches. Try the action’s name or a key.'));
      chips?.destroy();
      chips = keyHint(dialog);
    }
    function filter() {
      const words = search.value.toLowerCase().split(/\s+/).filter(Boolean);
      let shown = 0;
      for (const section of body.querySelectorAll('section')) {
        let any = false;
        for (const row of section.querySelectorAll('.shortcut-sheet__row')) {
          row.hidden = !words.every((w) => row.dataset.search.includes(w));
          if (!row.hidden) { any = true; shown++; }
        }
        section.hidden = !any;
      }
      body.querySelector('.shortcut-sheet__none').hidden = shown > 0;
      count.textContent = `${shown} ${shown === 1 ? 'shortcut' : 'shortcuts'}`;
    }
    function open() {
      if (dialog.open) return;
      search.value = '';
      build();
      dialog.showModal();
      filter();
      search.focus();
    }

    function onKey(e) {
      if (e.defaultPrevented || e.repeat || e.isComposing) return;
      // Any open modal, this sheet or the palette, owns the keyboard.
      if (document.querySelector('dialog:modal')) return;
      const modified = e.metaKey || e.ctrlKey || e.altKey;
      if (!modified && (typing(e.target) || !enabled)) return;
      if (!modified && e.key === '?') { e.preventDefault(); open(); return; }
      // Enter and Space belong to whatever control has focus.
      if (!modified && (e.key === 'Enter' || e.key === ' ') && e.target.closest?.('button, a, summary, [role]')) return;
      for (const c of commands) {
        if (c.keys && c.run && hits(parse(c.keys), e)) { e.preventDefault(); c.run(); return; }
      }
    }
    addEventListener('keydown', onKey);
    search.addEventListener('input', filter);
    close.addEventListener('click', () => dialog.close());
    box.addEventListener('change', () => { enabled = box.checked; onSingleKeys?.(enabled); });
    dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close(); });
    return {
      open,
      close: () => dialog.close(),
      destroy() { removeEventListener('keydown', onKey); chips?.destroy(); dialog.remove(); },
    };
  }
  window.shortcutSheet = shortcutSheet;
})();
