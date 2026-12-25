/* docsPageSpy(root) marks the "On this page" link of the section being read with aria-current="location":
   the last heading above 30% of the viewport, or the last one at all once the page ends.
   For a page that scrolls as a whole. Returns { destroy() }. */
(function () {
  const LINE = 0.3;
  function docsPageSpy(root) {
    const links = [...root.querySelectorAll('.docs-page__toc a[href^="#"]')];
    if (!links.length) throw new Error('docsPageSpy: no .docs-page__toc links to sections');
    const headings = links.map((a) => {
      const h = document.getElementById(a.getAttribute('href').slice(1));
      if (!h) throw new Error(`docsPageSpy: no section "${a.getAttribute('href')}"`);
      return h;
    });
    const mark = () => {
      const page = document.documentElement;
      const end = page.scrollTop > 0 && page.scrollTop + page.clientHeight >= page.scrollHeight - 2;
      const at = end ? links.length - 1 : Math.max(0, headings.findLastIndex((h) => h.getBoundingClientRect().top < innerHeight * LINE));
      links.forEach((a, i) => (i === at ? a.setAttribute('aria-current', 'location') : a.removeAttribute('aria-current')));
    };
    /* the observed area reaches far above the viewport, so a heading changes state exactly when it
       crosses the line, however far one jump scrolls */
    const crossing = new IntersectionObserver(mark, { rootMargin: `1000000px 0px -${(1 - LINE) * 100}% 0px` });
    headings.forEach((h) => crossing.observe(h));
    const sentinel = document.createElement('div');
    sentinel.style.height = '1px';
    root.append(sentinel);
    const ending = new IntersectionObserver(mark, { threshold: 1 });
    ending.observe(sentinel);
    return { destroy() { crossing.disconnect(); ending.disconnect(); sentinel.remove(); } };
  }
  window.docsPageSpy = docsPageSpy;
})();
