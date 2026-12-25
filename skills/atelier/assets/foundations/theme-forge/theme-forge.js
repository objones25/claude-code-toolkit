// theme-forge UI: mountForge(root) wires the controls inside root to forgeTheme() and paints the preview.
import { forgeTheme, hueFromText, PAIRINGS, css } from './forge.js';

export function mountForge(root) {
  const $ = (s) => root.querySelector(s);
  const style = document.createElement('style');
  const fonts = document.createElement('link');
  fonts.rel = 'stylesheet';
  document.head.append(style, fonts);

  const pairingSel = $('[name=pairing]');
  for (const k of Object.keys(PAIRINGS)) pairingSel.add(new Option(k, k));

  function read() {
    return {
      name: ($('[name=name]').value.trim().toLowerCase().replace(/[^a-z0-9-]+/g, '-') || 'forge'),
      hue: +$('[name=hue]').value, chroma: +$('[name=chroma]').value, accentHue: +$('[name=accent]').value,
      dark: $('[name=mode]:checked').value === 'dark', pairing: pairingSel.value, radius: $('[name=radius]').value,
    };
  }

  function render() {
    const opts = read();
    const { css: themeCss, report, adjusted, fontsUrl, tokens } = forgeTheme(opts);
    // the preview always carries data-theme="forge"; the exported css uses the chosen name
    style.textContent = themeCss.replace(`[data-theme="${opts.name}"]`, '[data-theme="forge"]');
    // offline, a font request only logs an error; the fallback stacks are already in use
    if (navigator.onLine && fonts.href !== fontsUrl) fonts.href = fontsUrl;
    for (const k of ['hue', 'chroma', 'accent']) $(`output[for=${k}]`).value = $(`[name=${k}]`).value;
    $(".forge__css").textContent = themeCss;
    const fails = report.filter((r) => r.ratio < r.min).length;
    $('.forge__summary').textContent = `${report.length - fails} of ${report.length} pairs pass WCAG 2. ${adjusted.length ? 'Repaired: ' + adjusted.join(', ') + '.' : 'No repairs needed.'}`;
    $('.forge__report tbody').replaceChildren(...report.map((r) => {
      const tr = document.createElement('tr');
      tr.innerHTML = `<td><span class="forge__swatch" style="background:${css(tokens[r.fg])}"></span>${r.fg}</td><td>${r.bg}</td><td>${r.ratio.toFixed(2)}</td><td>${r.ratio >= r.min ? 'pass' : 'FAIL'} ≥${r.min}</td>`;
      return tr;
    }));
    root.dataset.tokens = Object.keys(tokens).length;
  }

  $('[name=seedtext]').addEventListener('input', (e) => {
    if (!e.target.value) return;
    const h = hueFromText(e.target.value);
    $('[name=hue]').value = h;
    $('[name=accent]').value = (h + 20) % 360;
    $('[name=name]').value = e.target.value;
    render();
  });
  root.addEventListener('input', (e) => { if (e.target.name !== 'seedtext') render(); });
  $('.forge__copy').addEventListener('click', async (e) => {
    const button = e.target;
    try {
      await navigator.clipboard.writeText($('.forge__css').textContent);
      button.textContent = 'Copied';
    } catch (error) {
      if (error.name !== 'NotAllowedError') throw error;
      button.textContent = 'Copy blocked: select the text'; // the browser or an embedding page refused
    }
    setTimeout(() => (button.textContent = 'Copy CSS'), 2400);
  });
  render();
}
