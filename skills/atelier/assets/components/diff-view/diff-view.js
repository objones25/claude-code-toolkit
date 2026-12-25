/* diffView(el, { name, before, after, labels, context, split_width_px }) -> { destroy() }
   Side by side when el is at least split_width_px wide, unified below that.
   diffView.rows(before, after) -> [{ type: 'same'|'change', a?, b?, ai?, bi? }] */
(function () {
  const LINES_MAX = 2000;

  function rows(before, after) {
    const A = before.split('\n'), B = after.split('\n');
    if (A.length > LINES_MAX || B.length > LINES_MAX) throw new RangeError(`diffView: more than ${LINES_MAX} lines`);
    // shortcut: full LCS table, O(n*m) memory, fine to LINES_MAX lines; switch to Myers for larger files
    const L = Array.from({ length: A.length + 1 }, () => new Uint16Array(B.length + 1));
    for (let i = A.length - 1; i >= 0; i--) {
      for (let j = B.length - 1; j >= 0; j--) L[i][j] = A[i] === B[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
    }
    const out = [];
    let i = 0, j = 0, dels = [], adds = [];
    const flush = () => {
      for (let k = 0; k < Math.max(dels.length, adds.length); k++) {
        const d = dels[k], a = adds[k];
        out.push({ type: 'change', a: d === undefined ? undefined : A[d], ai: d, b: a === undefined ? undefined : B[a], bi: a });
      }
      dels = []; adds = [];
    };
    while (i < A.length || j < B.length) {
      if (i < A.length && j < B.length && A[i] === B[j]) { flush(); out.push({ type: 'same', a: A[i], b: B[j], ai: i++, bi: j++ }); }
      else if (i < A.length && (j >= B.length || L[i + 1][j] >= L[i][j + 1])) dels.push(i++);
      else adds.push(j++);
    }
    flush();
    return out;
  }

  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  // The part of `text` that differs from `other`, found by trimming the shared start and end.
  function code(text, other, tag) {
    const cell = el('td', 'diff-view__code');
    if (!tag) { cell.textContent = text; return cell; }
    const box = el(tag);
    cell.append(box);
    if (other === undefined) { box.textContent = text; return cell; }
    let p = 0, s = 0;
    const max = Math.min(text.length, other.length);
    while (p < max && text[p] === other[p]) p++;
    while (s < max - p && text[text.length - 1 - s] === other[other.length - 1 - s]) s++;
    box.append(text.slice(0, p), el('span', 'diff-view__word', text.slice(p, text.length - s)), text.slice(text.length - s));
    return cell;
  }

  function side(row, key) {
    const text = row[key], n = row[`${key}i`];
    if (text === undefined) {
      return [0, 1, 2].map(() => el('td', 'diff-view__blank'));
    }
    const changed = row.type === 'change';
    const kind = key === 'a' ? 'del' : 'add';
    const cells = [
      el('td', 'diff-view__num', n + 1),
      el('td', 'diff-view__sign', changed ? (key === 'a' ? '−' : '+') : ''),
      code(text, changed ? row[key === 'a' ? 'b' : 'a'] : undefined, changed ? (key === 'a' ? 'del' : 'ins') : null),
    ];
    if (changed) cells.forEach((c) => c.classList.add(`diff-view__${kind}`));
    return cells;
  }

  function diffView(root, { name = 'Changes', before, after, labels = ['Before', 'After'], context = 3, split_width_px = 640 }) {
    if (typeof before !== 'string' || typeof after !== 'string') throw new TypeError('diffView: before and after must be strings');
    const all = rows(before, after);
    const open = new Set(); // start index of each expanded gap
    const changed = all.filter((r) => r.type === 'change');
    const added = changed.filter((r) => r.b !== undefined).length;
    const removed = changed.filter((r) => r.a !== undefined).length;
    const near = all.map(() => false);
    all.forEach((r, i) => { if (r.type === 'change') for (let k = Math.max(0, i - context); k <= Math.min(all.length - 1, i + context); k++) near[k] = true; });
    let split = null;

    function render() {
      root.classList.add('diff-view');
      const head = el('div', 'diff-view__head');
      head.append(el('span', 'diff-view__name', name), el('span', 'diff-view__stat', `+${added} added  −${removed} removed`));
      const table = el('table', split ? 'diff-view__table diff-view__split' : 'diff-view__table');
      table.setAttribute('aria-label', `${name}: ${added} lines added, ${removed} removed`);
      const cols = el('colgroup');
      for (const w of split ? ['4ch', '3ch', '', '4ch', '3ch', ''] : ['4ch', '4ch', '3ch', '']) {
        const col = el('col');
        if (w) col.style.width = `calc(${w} + var(--space-4))`;
        cols.append(col);
      }
      const thead = el('thead'), htr = el('tr');
      for (const [text, span] of split ? [[labels[0], 3], [labels[1], 3]] : [[`${labels[0]} → ${labels[1]}`, 4]]) {
        const th = el('th', '', text);
        th.colSpan = span;
        th.scope = 'col';
        htr.append(th);
      }
      thead.append(htr);
      const body = el('tbody');
      const line = (...cells) => { const tr = el('tr'); tr.append(...cells); body.append(tr); };
      let held = [];
      // Unified view lists a whole run of removals before its additions.
      const release = () => { held.forEach((cells) => line(...cells)); held = []; };
      for (let i = 0; i < all.length; i++) {
        const r = all[i];
        if (!near[i]) {
          let end = i;
          while (end < all.length && !near[end]) end++;
          if (end - i > 1 && !open.has(i)) { // a button that hides one line saves nothing
            release();
            const td = el('td'), b = el('button', '', `Show ${end - i} unchanged lines`);
            const start = i;
            b.type = 'button';
            td.colSpan = split ? 6 : 4;
            td.append(b);
            b.addEventListener('click', () => {
              open.add(start);
              render();
              const region = root.querySelector('table');
              region.tabIndex = -1;
              region.focus({ preventScroll: true });
            });
            const tr = el('tr', 'diff-view__gap');
            tr.append(td);
            body.append(tr);
            i = end - 1;
            continue;
          }
          for (; i < end; i++) near[i] = true;
          i--;
          continue;
        }
        if (split) { line(...side(r, 'a'), ...side(r, 'b')); continue; }
        if (r.type === 'same') {
          release();
          line(el('td', 'diff-view__num', r.ai + 1), el('td', 'diff-view__num', r.bi + 1), el('td', 'diff-view__sign'), code(r.a));
          continue;
        }
        for (const key of ['a', 'b']) {
          if (r[key] === undefined) continue;
          const [num, sign, text] = side(r, key);
          const blank = el('td', `diff-view__num diff-view__${key === 'a' ? 'del' : 'add'}`);
          const cells = key === 'a' ? [num, blank, sign, text] : [blank, num, sign, text];
          if (key === 'a') line(...cells); else held.push(cells);
        }
      }
      release();
      table.append(cols, thead, body);
      root.replaceChildren(head, table);
    }

    const ro = new ResizeObserver(([entry]) => {
      const next = entry.contentRect.width >= split_width_px;
      if (next !== split) { split = next; render(); }
    });
    ro.observe(root);
    split = root.clientWidth >= split_width_px;
    render();
    return { destroy() { ro.disconnect(); root.replaceChildren(); } };
  }
  diffView.rows = rows;
  window.diffView = diffView;
})();
