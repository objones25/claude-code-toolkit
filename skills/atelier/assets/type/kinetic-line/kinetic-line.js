/* kineticLine(el): wraps each word in a span, keeping the text, spaces and inline elements as they were.
   Elements marked data-kinetic are wrapped on load. */
(function () {
  function kineticLine(el) {
    if (el.hasAttribute('data-kinetic-ready')) return;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const texts = [];
    while (walker.nextNode()) texts.push(walker.currentNode);
    let count = 0;
    for (const text of texts) {
      const parts = text.data.split(/(\s+)/).filter(Boolean).map((part) => {
        if (/^\s+$/.test(part)) return part;
        const word = document.createElement('span');
        word.className = 'kinetic-line__word';
        word.style.setProperty('--i', count++);
        word.textContent = part;
        return word;
      });
      text.replaceWith(...parts);
    }
    el.style.setProperty('--n', Math.max(1, count));
    el.classList.add('kinetic-line');
    el.setAttribute('data-kinetic-ready', '');
  }
  window.kineticLine = kineticLine;
  const all = () => document.querySelectorAll('[data-kinetic]').forEach(kineticLine);
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', all); else all();
})();
