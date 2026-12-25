import { test } from 'node:test';
import assert from 'node:assert/strict';
import { trace, token } from '../trace.js';
import { analyze, renderPanel, highlight, layoutGraph } from '../views/index.js';

const kinds = (t, views) => analyze(t, views).panels.map((p) => p.kind);

test('the shape of a value picks its view', () => {
  const t = trace(() => {}, [3, 1], ['a', 'b'], [[0, 1], [1, 0]], { x: 1 }, new Set([1]), new Map([['a', 1]]), { val: 1, next: { val: 2, next: null } });
  assert.deepEqual(kinds(t), ['bars', 'cells', 'grid', 'boxes', 'chips', 'boxes', 'graph']);
});

test('the author can override or hide a view', () => {
  const t = trace((a, b) => {}, [1], [[0, 1]]);
  assert.deepEqual(kinds(t, { a: 'cells', b: 'hidden' }), ['cells']);
  assert.throws(() => kinds(t, { a: 'piechart' }), /piechart/);
});

test('an array that starts empty is judged by what it ends with', () => {
  const t = trace((q) => q.push('x'), []);
  assert.deepEqual(kinds(t), ['cells']);
});

test('linked lists lay out in a row, trees tidily', () => {
  const list = trace(() => {}, { val: 1, next: { val: 2, next: { val: 3, next: null } } });
  const l = layoutGraph(list.snapshot(0), analyze(list).graph);
  assert.equal(analyze(list).graph.shape, 'list');
  assert.equal(new Set([...l.pos.values()].map((p) => p.y)).size, 1);

  const leaf = (val) => ({ val, left: null, right: null });
  const root = leaf(5);
  root.left = leaf(3); root.right = leaf(8); root.left.right = leaf(4); root.right.left = leaf(7); root.right.right = leaf(9);
  const t = trace(() => {}, root);
  const g = analyze(t).graph, s = t.snapshot(0);
  assert.equal(g.shape, 'tree');
  const { pos, edges } = layoutGraph(s, g);
  const at = [...pos.values()];
  assert.equal(new Set(at.map((p) => `${p.x},${p.y}`)).size, at.length, 'no two nodes overlap');
  assert.equal(edges.length, 5, 'six nodes, five links');
  for (const e of edges) {
    assert.ok(pos.get(e.to).y > pos.get(e.from).y, 'children sit below');
    assert.equal(pos.get(e.to).x < pos.get(e.from).x, e.key === 'left', 'left goes left, right goes right');
  }
});

test('rendering escapes values and flashes the step just taken', () => {
  const t = trace((a) => { a[0] = a[1]; }, ['<img onerror=x>', 'ok']);
  const meta = analyze(t);
  const html = renderPanel(meta.panels[0], t.snapshot(2), meta, highlight(t.steps[1]));
  assert.ok(!html.includes('<img'));
  assert.match(html, /is-write/);
  assert.match(renderPanel(meta.panels[0], t.snapshot(1), meta, highlight(t.steps[0])), /is-read/);
  assert.equal(highlight({ op: 'note' }), null);
  assert.ok(highlight(t.steps[1]).keys.has(token(0)));
});
