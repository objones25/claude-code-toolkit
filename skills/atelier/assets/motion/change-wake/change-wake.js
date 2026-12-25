/* changeWake(root, { life_ms }) leaves a fading wake on text that just changed inside root,
   painted with the CSS Custom Highlight API: no wrappers, no classes, the DOM is never touched.
   Returns destroy(). A no-op where the API is missing. */
(function () {
  const LEVELS = 4, RANGES_MAX = 300;
  let levels;

  /* [start, end) of the part of `next` that differs from `prev`; widened to whole words */
  function changed(prev, next) {
    if (prev === next) return null;
    let a = 0, b = 0;
    while (a < next.length && prev[a] === next[a]) a++;
    while (b < next.length - a && b < prev.length - a && prev[prev.length - 1 - b] === next[next.length - 1 - b]) b++;
    let end = next.length - b;
    /* whole words were cut: the ones left behind did not change */
    if (end === a && /^\s|\s$/.test(prev.slice(a, prev.length - b))) return null;
    while (a > 0 && /\S/.test(next[a - 1])) a--;
    while (end < next.length && /\S/.test(next[end])) end++;
    return end > a ? [a, end] : null;
  }

  function changeWake(root, { life_ms = 2400 } = {}) {
    if (!window.Highlight || !CSS.highlights) return () => {};
    levels ??= Array.from({ length: LEVELS }, (_, i) => {
      const h = new Highlight();
      h.priority = LEVELS - i;
      CSS.highlights.set(`change-wake-${i}`, h);
      return h;
    });
    const still = matchMedia('(prefers-reduced-motion: reduce)');
    const live = new Map(); /* range -> { level, born, node } */
    let timer = 0;

    const drop = (range) => { levels[live.get(range).level].delete(range); live.delete(range); };
    const age = () => {
      timer = 0;
      const now = performance.now();
      for (const [range, mark] of live) {
        /* reduced motion: no fade, the mark holds at one strength and then goes */
        const level = still.matches ? 0 : Math.floor((now - mark.born) / (life_ms / LEVELS));
        if (now - mark.born >= life_ms || !mark.node.isConnected) drop(range);
        else if (level !== mark.level) {
          levels[mark.level].delete(range);
          levels[level].add(range);
          mark.level = level;
        }
      }
      if (live.size) timer = setTimeout(age, life_ms / LEVELS);
    };
    const mark = (node, start, end) => {
      for (const [range, m] of live) if (m.node === node) drop(range);
      if (live.size >= RANGES_MAX) drop(live.keys().next().value);
      const range = new Range();
      range.setStart(node, start);
      range.setEnd(node, end);
      live.set(range, { level: 0, born: performance.now(), node });
      levels[0].add(range);
      timer ||= setTimeout(age, life_ms / LEVELS);
    };
    const texts = (node) => {
      if (node.nodeType === Node.TEXT_NODE) return [node];
      const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT), out = [];
      while (out.length < RANGES_MAX && walker.nextNode()) out.push(walker.currentNode);
      return out;
    };

    const observer = new MutationObserver((records) => {
      for (const r of records) {
        if (r.type === 'characterData') {
          const span = changed(r.oldValue, r.target.data);
          if (span) mark(r.target, ...span);
          continue;
        }
        /* textContent = "..." swaps one text node for another: diff the pair */
        const removed = [...r.removedNodes].flatMap(texts);
        [...r.addedNodes].flatMap(texts).forEach((node, i) => {
          if (!node.isConnected || !node.data.trim()) return;
          const span = changed(removed[i]?.data ?? '', node.data);
          if (span) mark(node, ...span);
        });
      }
    });
    observer.observe(root, { subtree: true, childList: true, characterData: true, characterDataOldValue: true });

    return () => {
      observer.disconnect();
      clearTimeout(timer);
      for (const range of [...live.keys()]) drop(range);
    };
  }
  changeWake.changed = changed;
  window.changeWake = changeWake;
})();
