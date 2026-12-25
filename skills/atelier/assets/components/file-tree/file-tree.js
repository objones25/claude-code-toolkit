/* fileTree(ul) turns nested lists into a WAI-ARIA tree.
   <ul class="file-tree" aria-label="Repository"><li data-dir data-open>src<ul><li data-status="modified">parser.py</li></ul></li></ul>
   data-status: added | modified | deleted. Enter, Space or click on a file fires 'file-tree:open' { path }. */
(function () {
  const TYPEAHEAD_MS = 500;
  const STATUS = { added: ['+', 'added'], modified: ['~', 'changed'], deleted: ['−', 'deleted'] };
  let serial = 0;
  const el = (cls, text) => {
    const node = document.createElement('span');
    node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function fileTree(root) {
    root.classList.add('file-tree');
    root.setAttribute('role', 'tree');
    const items = [...root.querySelectorAll('li')];
    if (!items.length) throw new TypeError('file-tree: the list is empty');
    // the tree may itself sit in an <li>, which is not one of its folders
    const parent = (li) => { const p = li.parentElement.closest('li'); return root.contains(p) ? p : null; };
    const depth = (li) => { let n = 1; for (let p = parent(li); p; p = parent(p)) n++; return n; };
    for (const li of items) {
      const list = li.querySelector(':scope > ul');
      const nodes = [...li.childNodes].filter((n) => n !== list);
      const name = nodes.map((n) => n.textContent).join('').trim();
      if (!name) throw new TypeError('file-tree: every <li> needs a name');
      const status = li.dataset.status;
      if (status && !STATUS[status]) throw new TypeError(`file-tree: unknown status "${status}"`);
      const row = el('file-tree__row');
      row.id = `file-tree-${++serial}`;
      row.append(el('file-tree__name', name));
      if (status) {
        const mark = el('file-tree__mark');
        const glyph = el('', STATUS[status][0]);
        glyph.setAttribute('aria-hidden', 'true');
        mark.append(glyph, ` ${STATUS[status][1]}`);
        row.append(' ', mark);
      }
      for (const n of nodes) n.remove();
      li.prepend(row);
      // the row is the treeitem, so its name is its own text and not the whole folder's
      li.setAttribute('role', 'none');
      row.setAttribute('role', 'treeitem');
      row.tabIndex = -1;
      const siblings = [...li.parentElement.children];
      row.setAttribute('aria-level', String(depth(li)));
      row.setAttribute('aria-setsize', String(siblings.length));
      row.setAttribute('aria-posinset', String(siblings.indexOf(li) + 1));
      if (list || li.hasAttribute('data-dir')) {
        li.dataset.dir = '';
        const changes = li.querySelectorAll('li[data-status]').length;
        if (changes) row.append(' ', el('file-tree__count', `${changes} ${changes > 1 ? 'changes' : 'change'}`));
        row.setAttribute('aria-expanded', String(li.hasAttribute('data-open')));
        if (list) {
          list.setAttribute('role', 'group');
          list.id = `${row.id}-group`;
          row.setAttribute('aria-owns', list.id);
        }
      } else row.setAttribute('aria-selected', 'false');
    }

    const row = (li) => li.querySelector(':scope > .file-tree__row');
    const name = (li) => row(li).querySelector('.file-tree__name').textContent;
    const visible = () => items.filter((li) => {
      for (let p = parent(li); p; p = parent(p)) if (row(p).getAttribute('aria-expanded') !== 'true') return false;
      return true;
    });
    let current = items[0];
    row(current).tabIndex = 0;
    function focus(li) {
      if (!li) return;
      row(current).tabIndex = -1;
      current = li;
      row(li).tabIndex = 0;
      row(li).focus();
    }
    const open = (li, on) => row(li).setAttribute('aria-expanded', String(on));
    function activate(li) {
      if (row(li).hasAttribute('aria-expanded')) return open(li, row(li).getAttribute('aria-expanded') !== 'true');
      for (const other of items) if (row(other).hasAttribute('aria-selected')) row(other).setAttribute('aria-selected', String(other === li));
      const path = [];
      for (let p = li; p; p = parent(p)) path.unshift(name(p));
      root.dispatchEvent(new CustomEvent('file-tree:open', { bubbles: true, detail: { path: path.join('/') } }));
    }

    let typed = '', typedAt = 0;
    function type(key) {
      const now = Date.now();
      typed = now - typedAt < TYPEAHEAD_MS ? typed + key : key;
      typedAt = now;
      const list = visible(), at = list.indexOf(current);
      // one letter moves on to the next match; a longer string may stay where it is
      const from = typed.length === 1 ? at + 1 : at;
      for (let i = 0; i < list.length; i++) {
        const li = list[(from + i) % list.length];
        if (name(li).toLowerCase().startsWith(typed)) return focus(li);
      }
    }

    function onKey(e) {
      const li = e.target.closest('[role="treeitem"]')?.parentElement;
      if (!li || e.ctrlKey || e.metaKey || e.altKey) return;
      const list = visible(), at = list.indexOf(li), expanded = row(li).getAttribute('aria-expanded');
      if (e.key === 'ArrowDown') focus(list[at + 1]);
      else if (e.key === 'ArrowUp') focus(list[at - 1]);
      else if (e.key === 'Home') focus(list[0]);
      else if (e.key === 'End') focus(list.at(-1));
      else if (e.key === 'ArrowRight') {
        if (expanded === 'false') open(li, true);
        else if (expanded === 'true') focus(li.querySelector('li'));
      } else if (e.key === 'ArrowLeft') {
        if (expanded === 'true') open(li, false);
        else focus(parent(li));
      } else if (e.key === 'Enter' || e.key === ' ') activate(li);
      else if (e.key === '*') { for (const s of li.parentElement.children) if (row(s).hasAttribute('aria-expanded')) open(s, true); }
      else if (e.key.length === 1) type(e.key.toLowerCase());
      else return;
      e.preventDefault();
    }
    function onClick(e) {
      const li = e.target.closest('.file-tree__row')?.parentElement;
      if (!li) return;
      focus(li);
      activate(li);
    }
    root.addEventListener('keydown', onKey);
    root.addEventListener('click', onClick);
    return { destroy() { root.removeEventListener('keydown', onKey); root.removeEventListener('click', onClick); } };
  }
  window.fileTree = fileTree;
})();
