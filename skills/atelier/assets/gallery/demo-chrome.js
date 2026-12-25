/* Shared chrome for every piece demo: loads tokens, base, all themes and their fonts,
   and adds a small theme switcher. Demos include only this one script, in <head>.
   ?theme=name in the URL wins over the saved choice (the checker uses it). */
(function () {
  // set by the single-file bundle: CSS and atelier.js are already inline, and this stands in for the URL query
  const frame = window.ATELIER_FRAME;
  const query = new URLSearchParams(frame ?? location.search);
  const here = document.currentScript.src;
  const noBar = document.currentScript.hasAttribute('data-no-bar');
  const THEMES = ['paper', 'phosphor', 'blueprint', 'riso', 'swiss', 'nocturne', 'eink', 'museum', 'almanac', 'kinari', 'broadsheet', 'brutalist'];
  const FONTS = 'https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400..700&family=Newsreader:opsz,wght@6..72,400..600&family=IBM+Plex+Mono:wght@400;500&family=JetBrains+Mono:wght@400;500;700&family=Space+Grotesk:wght@400;500;700&family=Bricolage+Grotesque:opsz,wght@12..96,400..800&family=Space+Mono:wght@400;700&family=Archivo:wdth,wght@62..125,400..800&family=Geist:wght@400;500;600&family=Geist+Mono:wght@400;500&family=Instrument+Serif:ital@0;1&family=Literata:opsz,wght@7..72,400..700&family=Source+Serif+4:opsz,wght@8..60,400..700&family=Libre+Franklin:wght@400..900&family=Shippori+Mincho:wght@400;500;600;700&family=Zen+Kaku+Gothic+New:wght@400;500;700&family=Schibsted+Grotesk:wght@400..900&family=Courier+Prime:wght@400;700&display=swap';

  const link = (href) => { const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = href; document.head.append(l); };
  if (!frame) {
    const root = new URL('../foundations/', here);
    if (navigator.onLine) link(FONTS); // offline the fallback stacks do, without a failed request in the console
    link(new URL('tokens.css', root));
    link(new URL('base.css', root));
    THEMES.forEach((t) => link(new URL(`themes/${t}.css`, root)));
    // parser-inserted so it runs before any piece script later in the document
    document.write(`<script src="${new URL('atelier.js', root)}"><\/script>`);
  }

  window.ATELIER_THEMES = THEMES;
  const fromUrl = query.get('theme');
  const theme = THEMES.includes(fromUrl) ? fromUrl : (localStorage.getItem('atelier-theme') || 'paper');
  document.documentElement.dataset.theme = theme;

  // ?specimen: show only the piece itself, for gallery thumbnails
  if (query.has('specimen')) {
    addEventListener('DOMContentLoaded', () => {
      // the demo's marked specimen, else its first sizeable canvas, svg, figure, table or custom element
      const pick = document.querySelector('[data-specimen]') ||
        [...document.querySelectorAll('body *')].find((el) => (el.tagName.includes('-') || el.matches('canvas, svg, figure, table')) && el.getBoundingClientRect().height > 40);
      if (!pick) return;
      // keep the pick and its subtree; its ancestors stay only as bare shells; hide everything else
      pick.setAttribute('data-spec-root', '');
      for (let el = pick.parentElement; el && el !== document.body; el = el.parentElement) el.setAttribute('data-spec-path', '');
      const st = document.createElement('style');
      st.textContent = 'body{display:grid;place-items:center;min-height:100vh;padding:24px!important;margin:0!important;max-width:none!important}' +
        'body *:not([data-spec-path], [data-spec-root], [data-spec-root] *, script, style, link){display:none!important}' +
        '[data-spec-path]{display:block!important;margin:0!important;padding:0!important;border:0!important;max-width:none!important;width:100%;box-shadow:none!important;background:transparent!important}' +
        '[data-spec-root]{margin:0!important;max-width:100%}';
      document.head.append(st);
    });
  }

  if (noBar || query.has('bare')) return;
  addEventListener('DOMContentLoaded', () => {
    const bar = document.createElement('nav');
    bar.setAttribute('aria-label', 'Theme');
    bar.style.cssText = 'position:fixed;right:12px;bottom:12px;z-index:9999;display:flex;gap:6px;align-items:center;padding:6px 8px;background:var(--surface);color:var(--ink-2);border:var(--border-w) solid var(--line);border-radius:var(--radius-m);font:500 12px/1 var(--font-mono);box-shadow:var(--shadow-1)';
    const back = document.createElement('a');
    back.href = new URL('index.html', here); back.textContent = '← atelier'; back.style.color = 'inherit';
    const sel = document.createElement('select');
    sel.setAttribute('aria-label', 'Theme');
    sel.style.cssText = 'font:inherit;background:var(--surface-2);color:var(--ink);border:0;padding:4px;border-radius:var(--radius-s)';
    THEMES.forEach((t) => sel.add(new Option(t, t, false, t === theme)));
    sel.onchange = () => { document.documentElement.dataset.theme = sel.value; localStorage.setItem('atelier-theme', sel.value); };
    bar.append(back, sel);
    document.body.append(bar);
  });
})();
