// The demo page. Contents: the two columns, the statistics table (ROWS, report), the overlay, controls.
import { compose, readLines, summarize } from './compositor.js';
import { findRivers } from './linebreak.js';

const $ = (selector) => document.querySelector(selector);
$('#unserved').remove();
const native = $('#native .text');
const composed = $('#composed .text');
native.append(...[...composed.children].map((p) => p.cloneNode(true)));

const signed = (v) => v.toFixed(2).replace('-', '\u2212'); // a true minus, as the footnote has
const ROWS = [
  ['rivers', 'Rivers', (v) => v],
  ['worstStretch', 'Loosest line (stretch)', signed],
  ['worstSqueeze', 'Tightest line', signed],
  ['looseLines', 'Lines past 1', (v) => v],
  ['hyphens', 'Hyphens', (v) => v],
  ['lines', 'Lines', (v) => v],
  ['demerits', 'Demerits', (v) => Math.round(v).toLocaleString('en')],
];
const SVG = 'http://www.w3.org/2000/svg';
const shape = (name, attributes) => {
  const el = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, value);
  return el;
};

function overlay(column, paragraphs) {
  column.querySelector('.overlay')?.remove();
  if (!$('#tint').checked) return;
  const svg = shape('svg', { class: 'overlay', 'aria-hidden': 'true' });
  const origin = column.getBoundingClientRect().top;
  for (const { element, lines } of paragraphs) {
    const offset = element.getBoundingClientRect().top - origin;
    for (const line of lines) {
      for (const g of line.gaps) {
        const ratio = (g.x1 - g.x0 - g.natural) / (g.x1 - g.x0 > g.natural ? g.natural / 2 : g.natural / 3);
        svg.append(shape('rect', {
          x: g.x0, y: line.top + offset, width: Math.max(0, g.x1 - g.x0), height: line.bottom - line.top,
          fill: ratio > 0 ? '#c4452f' : '#2f6cc4', 'fill-opacity': Math.min(0.75, 0.08 + Math.abs(ratio) * 0.4),
        }));
      }
    }
    for (const river of findRivers(lines.map((l) => l.gaps))) {
      const points = river.map((g) => `${(g.x0 + g.x1) / 2},${offset + (lines[g.line].top + lines[g.line].bottom) / 2}`);
      svg.append(shape('polyline', {
        points: points.join(' '), fill: 'none', stroke: '#93261a', 'stroke-width': 2.5,
        'stroke-linejoin': 'round', 'stroke-linecap': 'round',
      }));
    }
  }
  column.append(svg);
}

function report() {
  for (const column of [native, composed]) {
    const paragraphs = [...column.querySelectorAll('p')].map((element) => ({ element, lines: readLines(element) }));
    const totals = summarize(paragraphs.map((p) => p.lines));
    column.closest('.page').querySelector('dl').replaceChildren(
      ...ROWS.flatMap(([key, label, show]) => {
        const dt = document.createElement('dt');
        const dd = document.createElement('dd');
        dt.textContent = label;
        dd.textContent = show(totals[key]);
        dd.dataset.metric = key;
        return [dt, dd];
      }),
    );
    overlay(column, paragraphs);
  }
}

let frame;
const later = () => {
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(report);
};

const slider = $('#measure');
// Never wider than the screen leaves room for: a page adds 6.5rem of margin to the measure.
// A page adds its margins to the measure: 6.5rem, or 2.5rem on a phone.
const margins = matchMedia('(max-width: 30rem)').matches ? 60 : 150;
slider.min = Math.min(250, document.documentElement.clientWidth - margins - 60);
slider.max = Math.max(Number(slider.min), Math.min(500, document.documentElement.clientWidth - margins));
slider.value = Math.min(360, Number(slider.max));
const setMeasure = () => {
  document.documentElement.style.setProperty('--measure', `${slider.value}px`);
  $('#measure-out').textContent = `${(slider.value / 18).toFixed(1)} em`;
  later();
};
slider.addEventListener('input', setMeasure);
$('#tint').addEventListener('change', report);
$('#hyphens').addEventListener('change', (event) => {
  $('#native').classList.toggle('browser-hyphens', event.target.checked);
  report();
});
setMeasure();

// Both faces first, so nothing is measured in a fallback.
await Promise.all(['400', '600', 'italic 400'].map((face) => document.fonts.load(`${face} 18px "EB Garamond"`)));
composed.addEventListener('compositor:set', later);
window.compositors = [...composed.querySelectorAll('p')].map((p) => compose(p));
report();
document.body.dataset.ready = '';
