/* paramList(el, { label, id, params }) -> { open(hash), destroy() }
   params: [{ name, type, required?, default?, description, children? }]. `backticks` in a description become code.
   Each entry gets the anchor #<id>-<name>[.<child>...]; id defaults to the element's own id. */
(function () {
  const DEPTH_MAX = 8;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function paramList(root, { label, id = root.id, params }) {
    if (!label || !id || !Array.isArray(params)) throw new TypeError('paramList: label, params and an id (option or element) are required');
    const abort = new AbortController();

    function list(items, path) {
      if (path.length >= DEPTH_MAX) throw new RangeError(`paramList: nested more than ${DEPTH_MAX} deep`);
      const ul = el('ul', 'param-list__list');
      const seen = new Set();
      for (const p of items) {
        if (!p.name || !p.type) throw new TypeError('paramList: every entry needs a name and a type');
        if (seen.has(p.name)) throw new Error(`paramList: "${p.name}" is listed twice`);
        seen.add(p.name);
        const at = [...path, p.name], dotted = at.join('.');
        const item = el('li', 'param-list__item');
        item.id = `${id}-${dotted}`;
        item.tabIndex = -1;

        const head = el('div', 'param-list__head');
        const need = el('span', 'param-list__need', p.required ? 'required' : 'optional');
        if (p.required) need.dataset.required = '';
        const link = el('a', 'param-list__anchor', '#');
        link.href = `#${encodeURI(item.id)}`;
        link.setAttribute('aria-label', `Link to ${dotted}`);
        const name = el('span');
        name.append(el('code', 'param-list__name', p.name), link); // the anchor wraps with its name
        head.append(name, ' ', el('span', 'param-list__type', p.type), ' ', need);
        if (p.default !== undefined) {
          const def = el('span', 'param-list__default', 'Default ');
          def.append(el('code', 'param-list__code', String(p.default)));
          head.append(' ', def);
        }

        const text = el('p', 'param-list__text');
        String(p.description ?? '').split('`').forEach((part, i) => text.append(i % 2 ? el('code', 'param-list__code', part) : part));
        item.append(head, text);

        if (p.children?.length) {
          const more = el('details', 'param-list__children');
          more.append(el('summary', '', `${p.children.length} ${p.children.length === 1 ? 'field' : 'fields'} in ${p.name}`), list(p.children, at));
          item.append(more);
        }
        ul.append(item);
      }
      return ul;
    }

    const top = list(params, []);
    top.setAttribute('aria-label', label);
    root.classList.add('param-list');
    root.replaceChildren(top);

    function open(hash) {
      // compared both ways rather than decoded: decodeURIComponent throws on a stray "%"
      const item = [...root.querySelectorAll('.param-list__item')].find((li) => hash === `#${li.id}` || hash === `#${encodeURI(li.id)}`);
      for (const old of root.querySelectorAll('[data-current]')) delete old.dataset.current;
      if (!item) return;
      for (let e = item.parentElement; e && e !== root; e = e.parentElement) if (e.tagName === 'DETAILS') e.open = true;
      item.dataset.current = '';
      item.focus({ preventScroll: true });
      item.scrollIntoView({ block: 'nearest' });
    }
    addEventListener('hashchange', () => open(location.hash), { signal: abort.signal });
    if (location.hash) open(location.hash);
    return { open, destroy() { abort.abort(); root.replaceChildren(); } };
  }
  window.paramList = paramList;
})();
