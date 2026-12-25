/* changelog(root) adds tag filtering to a .changelog list. Without it the list reads in full.
   Changes are [data-tag] items inside .changelog__entry. Returns {destroy}. */
(function (g) {
  const changelog = (root) => {
    const list = root.querySelector('.changelog__list');
    const entries = [...list.querySelectorAll(':scope > .changelog__entry')];
    const changes = entries.map((e) => [...e.querySelectorAll('[data-tag]')]);
    const tags = changes.map((c) => c.map((li) => li.dataset.tag));
    const all = [...new Set(tags.flat())];
    if (!all.length) throw new TypeError('changelog: no [data-tag] changes to filter');
    const bar = document.createElement('div');
    bar.className = 'changelog__filter';
    bar.setAttribute('role', 'group');
    bar.setAttribute('aria-label', 'Filter changes by tag');
    const count = document.createElement('p');
    count.className = 'changelog__count';
    count.setAttribute('role', 'status');
    let tag = null;
    const apply = (next) => {
      tag = next;
      const show = changelog.visible(tags, tag);
      entries.forEach((e, i) => {
        e.hidden = !show[i];
        for (const li of changes[i]) li.hidden = tag !== null && li.dataset.tag !== tag;
      });
      for (const b of bar.children) b.setAttribute('aria-pressed', (b.dataset.filter || null) === tag);
      count.textContent = tag === null ? '' : changelog.summary(tags, tag);
    };
    for (const t of [null, ...all]) {
      const b = document.createElement('button');
      b.type = 'button';
      if (t) b.dataset.filter = t;
      b.textContent = t ? t[0].toUpperCase() + t.slice(1) : 'All';
      b.addEventListener('click', () => apply(t));
      bar.append(b);
    }
    list.before(bar, count);
    apply(null);
    // a link to a filtered-out release clears the filter so the link still works
    const reveal = (hash = location.hash) => {
      const target = entries.find((e) => hash && `#${e.id}` === hash);
      if (!target?.hidden) return;
      apply(null);
      target.scrollIntoView({ behavior: 'instant' });
    };
    // a link to the hash already in the address bar fires no hashchange, so clicks are watched too
    const onHash = () => reveal();
    const onClick = (e) => { const a = e.target.closest?.('a[href^="#"]'); if (a) reveal(a.hash); };
    addEventListener('hashchange', onHash);
    document.addEventListener('click', onClick);
    return { destroy() { removeEventListener('hashchange', onHash); document.removeEventListener('click', onClick); apply(null); bar.remove(); count.remove(); } };
  };
  changelog.visible = (tags, tag) => tags.map((t) => tag === null || t.includes(tag));
  changelog.summary = (tags, tag) => {
    const n = tags.flat().filter((t) => t === tag).length;
    return `${n} ${n === 1 ? 'change' : 'changes'} tagged ${tag} in ${changelog.visible(tags, tag).filter(Boolean).length} of ${tags.length} releases`;
  };
  g.changelog = changelog;
})(globalThis);
