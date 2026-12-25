/* hatch-patterns-svg: the six engraving hatches as SVG fills.
   const fill = hatchPatterns(svg);  rect.setAttribute('fill', fill(2));
   Defs go into each chart's own <svg>: a pattern takes its colors from where it is defined,
   not where it is used, so one shared copy would ignore themed sections. */
(function () {
  if (window.hatchPatterns) return;
  const NS = 'http://www.w3.org/2000/svg';
  const made = new WeakMap();
  let serial = 0;

  window.hatchPatterns = function (svg, { gap = 6, weight = 1.25 } = {}) {
    if (!(svg instanceof SVGSVGElement)) throw new TypeError('hatchPatterns: pass an <svg> element');
    if (!(gap > 0 && weight > 0)) throw new RangeError('hatchPatterns: gap and weight must be positive');
    if (made.has(svg)) return made.get(svg);

    const id = `hatch-patterns-svg-${++serial}`;
    const add = (parent, tag, attrs) => {
      const el = parent.appendChild(document.createElementNS(NS, tag));
      for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
      return el;
    };
    const defs = add(svg, 'defs', {});
    const bar = (w, h) => ({ width: w, height: h, style: 'fill: var(--engraving-hatch-ink, var(--ink))' });
    const flat = bar(gap, weight), upright = bar(weight, gap);
    /* same order as the CSS classes: \ , horizontal, cross, heavy vertical, / , solid */
    [
      [45, [flat]],
      [0, [flat]],
      [45, [flat, upright]],
      [0, [bar(Math.min(gap, weight * 2.4), gap)]],
      [-45, [flat]],
      [0, [bar(gap, gap)]],
    ].forEach(([angle, bars], i) => {
      const pattern = add(defs, 'pattern', {
        id: `${id}-${i + 1}`, width: gap, height: gap,
        patternUnits: 'userSpaceOnUse', patternTransform: `rotate(${angle})`,
      });
      bars.forEach((b) => add(pattern, 'rect', b));
    });

    const fill = (n) => {
      if (!Number.isInteger(n) || n < 1 || n > 6) throw new RangeError('hatchPatterns: pattern number is 1 to 6');
      return `url(#${id}-${n})`;
    };
    made.set(svg, fill);
    return fill;
  };
})();
