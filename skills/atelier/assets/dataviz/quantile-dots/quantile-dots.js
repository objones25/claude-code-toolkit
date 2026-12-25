/* quantile dotplot: a distribution drawn as a fixed number of equally likely dots, so chance is counted, not judged.
   Needs viz-core.js.
   atelierViz.quantileDots(samples, {method, dots?, threshold?, title?, unit?, digits?, format?}) -> <figure>
   `method` says where the samples came from. */
(function (g) {
  const v = g.atelierViz;

  v.quantileData = (samples, { method, dots = 20 } = {}) => {
    if (typeof method !== 'string' || !method.trim()) throw new TypeError('quantileDots: `method` is required: say where the samples came from');
    if (!Number.isInteger(dots) || dots < 10 || dots > 100) throw new RangeError('quantileDots: 10 to 100 dots');
    if (!samples?.length || samples.length > 100000 || !samples.every(Number.isFinite)) throw new TypeError('quantileDots: `samples` is 1 to 100000 finite numbers');
    const sorted = [...samples].sort((a, b) => a - b);
    // dot i stands for the i-th 1/dots share of the distribution, at that share's middle
    const values = Array.from({ length: dots }, (_, i) => {
      const at = (sorted.length - 1) * ((i + 0.5) / dots), lo = Math.floor(at);
      return +(sorted[lo] + ((sorted[lo + 1] ?? sorted[lo]) - sorted[lo]) * (at - lo)).toPrecision(12);
    });
    const span = values.at(-1) - values[0];
    const step = v.niceStep((span || Math.abs(values[0]) || 1) / 12);
    const tidy = (x) => +x.toPrecision(12);
    // a column holds (edge, next edge], so "above an edge" is exactly the columns to its right
    const first = Math.ceil(tidy(values[0] / step)) - 1, last = Math.ceil(tidy(values.at(-1) / step));
    const edges = Array.from({ length: last - first + 1 }, (_, i) => tidy((first + i) * step));
    const columns = edges.slice(1).map((hi, i) => values.filter((x) => x > edges[i] && x <= hi));
    return { values, edges, columns, step, method: method.trim(), past: (t) => values.filter((x) => x > t).length };
  };

  v.quantileReadout = (count, total, at) => `${count} in ${total} above ${at}`;

  v.quantileDots = (samples, { method, dots = 20, threshold, title, unit, digits, format } = {}) => {
    const d = v.quantileData(samples, { method, dots });
    const fmt = v.formatter({ unit, digits, format });
    const { edges, columns } = d;
    const n = columns.length;
    const fig = v.figure('quantile-dots', title || `Quantile dot plot, ${dots} dots`, title);
    const readout = v.html('p', { class: 'quantile-dots__readout', 'aria-hidden': 'true' }, fig);
    const stage = v.html('div', { class: 'quantile-dots__stage', role: 'img' }, fig);
    stage.style.setProperty('--quantile-dots-columns', n);
    const stacks = columns.map((col) => {
      const stack = v.html('span', { class: 'quantile-dots__column' }, stage);
      return col.map((value) => ({ value, node: v.html('span', { class: 'quantile-dots__dot' }, stack) }));
    });
    const rule = v.html('span', { class: 'quantile-dots__rule' }, stage);
    const axis = v.html('div', { class: 'quantile-dots__axis', 'aria-hidden': 'true' }, fig);
    // at most six labels, so they never meet on a narrow screen
    const every = Math.ceil(n / 5);
    for (let i = 0; i <= n; i += every) v.html('span', { style: `left:${(i / n) * 100}%`, class: i === 0 ? 'quantile-dots__tick--first' : i === n ? 'quantile-dots__tick--last' : undefined }, axis, fmt(edges[i]));

    const given = threshold === undefined ? edges[Math.round(n * 0.7)] : v.num(threshold, 'threshold');
    let index = Math.max(0, Math.min(n, Math.round((given - edges[0]) / d.step)));
    const label = v.html('label', { class: 'quantile-dots__control viz__sub' }, fig);
    v.html('span', {}, label, 'Threshold');
    const range = v.html('input', { type: 'range', min: 0, max: n, step: 1 }, label);
    range.value = index;

    const draw = () => {
      index = Number(range.value);
      const at = edges[index], count = d.past(at);
      for (const stack of stacks) for (const dot of stack) dot.node.classList.toggle('quantile-dots__dot--past', dot.value > at);
      rule.style.left = `${(index / n) * 100}%`;
      const text = v.quantileReadout(count, dots, fmt(at));
      readout.textContent = text;
      range.setAttribute('aria-valuetext', text);
      stage.setAttribute('aria-label', `${dots} dots, each a 1 in ${dots} chance, from ${fmt(d.values[0])} to ${fmt(d.values.at(-1))}. ${text}.`);
    };
    range.addEventListener('input', draw);
    draw();

    v.html('p', { class: 'quantile-dots__method' }, fig, `Each dot is a 1 in ${dots} chance. ${d.method}`);
    v.table(fig, ['Chance of being at or below', 'Value'], d.values.map((value, i) => [`${+(((i + 0.5) / dots) * 100).toFixed(1)}%`, fmt(value)]));
    return fig;
  };
})(globalThis);
