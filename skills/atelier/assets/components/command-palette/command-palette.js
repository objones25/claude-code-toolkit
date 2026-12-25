/* commandPalette({ commands, parent, hotkey, placeholder }) -> { open(), close(), destroy() }
   commands: [{ title, group?, hint?, keys?, keywords?, run() }]
     keys ("Mod+p") shows as the hint when there is none. Entries without run are skipped, so one list
     can also feed shortcut-sheet, which binds the keys.
   hotkey: letter pressed with Command/Ctrl (default "k"; pass null for none).
   commandPalette.match(query, text) -> { score, at: [indexes] } or null. */
(function () {
  const BOUNDARY = /[\s\-_/.:]/;
  const LIMIT = 50;

  // Subsequence match. Tries each place the first letter occurs, then takes the next-best letters greedily,
  // preferring an adjacent letter, then a word start, then anything.
  function match(query, text) {
    const q = query.toLowerCase().replace(/\s+/g, '');
    const t = text.toLowerCase();
    if (!q) return { score: 0, at: [] };
    let best = null;
    for (let start = t.indexOf(q[0]); start !== -1; start = t.indexOf(q[0], start + 1)) {
      const at = [start];
      for (let i = 1; i < q.length; i++) {
        const prev = at[i - 1];
        if (t[prev + 1] === q[i]) { at.push(prev + 1); continue; }
        let found = -1;
        for (let j = t.indexOf(q[i], prev + 1); j !== -1; j = t.indexOf(q[i], j + 1)) {
          if (found === -1) found = j;
          if (BOUNDARY.test(t[j - 1])) { found = j; break; }
        }
        if (found === -1) break;
        at.push(found);
      }
      if (at.length !== q.length) continue;
      let score = -t.length * 0.05 - start * 0.1;
      at.forEach((p, i) => {
        if (p === 0 || BOUNDARY.test(t[p - 1])) score += 6;
        if (i && p === at[i - 1] + 1) score += 5;
        else if (i) score -= Math.min(p - at[i - 1], 8) * 0.3;
      });
      if (!best || score > best.score) best = { score, at };
    }
    return best;
  }

  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const marked = (text, at) => {
    const hit = new Set(at);
    const out = el('span');
    for (let i = 0; i < text.length;) {
      let j = i;
      while (j < text.length && hit.has(j) === hit.has(i)) j++;
      const part = text.slice(i, j);
      out.append(hit.has(i) ? el('mark', 'command-palette__match', part) : part);
      i = j;
    }
    return out;
  };

  let uid = 0;
  function commandPalette({ commands, parent = document.body, hotkey = 'k', placeholder = 'Type a command' }) {
    if (!Array.isArray(commands)) throw new TypeError('commandPalette: commands must be an array');
    const id = `command-palette-${++uid}`;
    const dialog = el('dialog', 'command-palette');
    dialog.setAttribute('aria-label', 'Command palette');
    const input = el('input', 'command-palette__input');
    Object.assign(input, { type: 'text', placeholder, autocomplete: 'off', spellcheck: false });
    for (const [k, v] of Object.entries({ role: 'combobox', 'aria-expanded': 'true', 'aria-controls': id, 'aria-autocomplete': 'list', 'aria-label': 'Search commands' })) input.setAttribute(k, v);
    const list = el('div', 'command-palette__list');
    list.id = id;
    list.tabIndex = -1; // a scroller is a Tab stop by default, and arrows do nothing there
    list.setAttribute('role', 'listbox');
    list.setAttribute('aria-label', 'Commands');
    const foot = el('div', 'command-palette__foot');
    const count = el('span');
    count.setAttribute('role', 'status');
    foot.append(count, el('span', '', '↑↓ move  ↵ run  esc close'));
    dialog.append(input, list, foot);
    parent.append(dialog);

    let options = [], active = 0;
    const select = (i) => {
      options[active]?.node.setAttribute('aria-selected', 'false');
      active = options.length ? (i + options.length) % options.length : 0;
      const cur = options[active];
      if (!cur) { input.removeAttribute('aria-activedescendant'); return; }
      cur.node.setAttribute('aria-selected', 'true');
      input.setAttribute('aria-activedescendant', cur.node.id);
      cur.node.scrollIntoView({ block: 'nearest' });
    };
    const run = (cmd) => { dialog.close(); cmd.run?.(); };

    function option({ cmd, at }, n) {
      const node = el('div', 'command-palette__option');
      node.id = `${id}-${n}`;
      node.setAttribute('role', 'option');
      node.setAttribute('aria-selected', 'false');
      node.append(marked(cmd.title, at));
      const hint = cmd.hint || (cmd.keys && (window.keyHint?.label(cmd.keys) ?? cmd.keys));
      if (hint) node.append(el('span', 'command-palette__hint', hint));
      node.addEventListener('pointermove', () => { const i = options.findIndex((o) => o.node === node); if (i !== active) select(i); });
      node.addEventListener('click', () => run(cmd));
      options.push({ cmd, node });
      return node;
    }

    function render() {
      const query = input.value.trim();
      const hits = [];
      const runnable = commands.filter((cmd) => cmd.run);
      for (const cmd of runnable) {
        const title = match(query, cmd.title);
        const extra = title ? null : match(query, `${cmd.group || ''} ${cmd.keywords || ''}`);
        if (title) hits.push({ cmd, at: title.at, score: title.score });
        else if (extra) hits.push({ cmd, at: [], score: extra.score - 100 });
      }
      options = [];
      let nodes = [];
      if (query) {
        hits.sort((a, b) => b.score - a.score);
        nodes = hits.slice(0, LIMIT).map(option);
      } else {
        const groups = new Map();
        for (const h of hits) groups.set(h.cmd.group || '', [...(groups.get(h.cmd.group || '') || []), h]);
        let n = 0;
        for (const [name, members] of groups) {
          const box = el('div');
          box.setAttribute('role', 'group');
          if (name) {
            const head = el('div', 'command-palette__group-name', name);
            head.setAttribute('aria-hidden', 'true');
            box.setAttribute('aria-label', name);
            box.append(head);
          }
          for (const h of members) box.append(option(h, n++));
          nodes.push(box);
        }
      }
      if (!nodes.length) nodes = [el('div', 'command-palette__none', `No command matches “${query}”. Try fewer letters.`)];
      list.replaceChildren(...nodes);
      count.textContent = `${options.length} of ${runnable.length}`;
      active = 0;
      select(0);
    }

    input.addEventListener('input', render);
    input.addEventListener('keydown', (e) => {
      if (e.isComposing) return;
      if (e.key === 'ArrowDown') select(active + 1);
      else if (e.key === 'ArrowUp') select(active - 1);
      else if (e.key === 'Enter') { if (options[active]) run(options[active].cmd); }
      else return;
      e.preventDefault();
    });
    // A click that lands on the dialog itself is a click on the backdrop.
    dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close(); });

    const open = () => {
      if (dialog.open) return;
      input.value = '';
      dialog.showModal();
      render();
      input.focus();
    };
    const onHotkey = (e) => {
      if (!hotkey || !(e.metaKey || e.ctrlKey) || e.key.toLowerCase() !== hotkey) return;
      e.preventDefault();
      if (dialog.open) dialog.close(); else open();
    };
    addEventListener('keydown', onHotkey);
    return {
      open,
      close: () => dialog.close(),
      destroy() { removeEventListener('keydown', onHotkey); dialog.remove(); },
    };
  }
  commandPalette.match = match;
  window.commandPalette = commandPalette;
})();
