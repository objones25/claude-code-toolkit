/* dataNumerals.align(table): lines up decimal separators down each column after the first.
   CSS has no text-align: ".", so each number is split and the fraction part given the column's widest width.
   Options: separator (default: the table's data-decimal attribute, else "."). Call again after data changes;
   tables with data-align-decimals are aligned on load, font load and theme change. */
(function () {
  function align(table, { separator = table.dataset.decimal || '.' } = {}) {
    const rows = [...table.tBodies].flatMap((b) => [...b.rows]);
    const columns = Math.max(0, ...rows.map((r) => r.cells.length));
    for (let i = 1; i < columns; i++) {
      const parts = [];
      for (const row of rows) {
        const cell = row.cells[i];
        if (!cell) continue;
        let frac = cell.querySelector(':scope > .data-numerals__frac');
        if (!frac) {
          const node = cell.firstChild;
          if (!node || node.nodeType !== 3 || !/\d/.test(node.data)) continue;
          const at = node.data.lastIndexOf(separator);
          frac = document.createElement('span');
          frac.className = 'data-numerals__frac';
          // everything from the separator on (digits, then any unit element) moves into the span
          frac.append(at < 0 ? '' : node.splitText(at));
          while (node.nextSibling) frac.append(node.nextSibling);
          cell.append(frac);
        }
        frac.style.width = '';
        parts.push(frac);
      }
      const width = Math.max(0, ...parts.map((p) => p.getBoundingClientRect().width));
      parts.forEach((p) => { p.style.width = `${width}px`; });
    }
  }
  const all = () => document.querySelectorAll('table[data-align-decimals]').forEach((t) => align(t));
  window.dataNumerals = { align };
  document.fonts.addEventListener('loadingdone', all);
  new MutationObserver(all).observe(document.documentElement, { attributes: true, subtree: true, attributeFilter: ['data-theme'] });
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', all); else all();
  document.fonts.ready.then(all);
})();
