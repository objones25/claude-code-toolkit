// Contents: watched names; traced equals plain; unseen writes and frozen data; forged traces; messages; Map of Maps.
// Regressions for the findings of the independent review.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { trace } from '../trace.js';
import { analyze, renderPanel, watchedIds } from '../views/index.js';

const values = (html) => [...html.matchAll(/data-value="([^"]*)"/g)].map((m) => m[1]);

test('B1: a panel shows the latest array watched under a name, and keeps the older ones', () => {
  const t = trace(() => {
    for (const v of [1, 2, 3]) {
      const part = trace.watch('part', [v]);
      part.push(v * 10);
    }
  });
  const meta = analyze(t);
  const panel = meta.panels[0], end = t.snapshot(t.steps.length);
  assert.equal(meta.panels.length, 1);
  assert.deepEqual(values(renderPanel(panel, end, meta, null)), ['3', '30']);
  const ids = watchedIds(panel, end);
  assert.equal(ids.length, 3);
  assert.deepEqual(values(renderPanel(panel, end, meta, null, ids[0])), ['1', '10']);
  // Highlight and pointers follow the array being drawn.
  const marked = trace(() => {
    trace.watch('part', [1, 2]);
    const b = trace.watch('part', [3, 4]);
    trace.mark('i', 1);
    b[1] = 9;
  });
  const m = analyze(marked), html = renderPanel(m.panels[0], marked.snapshot(marked.steps.length), m, { id: marked.steps.at(-1).id, keys: new Set(['number:1']), kind: 'write' });
  assert.match(html, /is-write/);
  assert.match(html, /class="pointer"/);
});

// ---------- B2: a traced run computes what a plain run computes ----------

const sym = Symbol('s');
class Stack extends Array { top() { return this[this.length - 1]; } }
class Loud extends Array { push(...x) { return super.push(...x.map((v) => v.toUpperCase())); } }
class Point { constructor() { this.x = 2; } double() { return this.x * 2; } }

const SAME = {
  'symbol keys': [() => ({ [sym]: { n: 1 }, a: 1 }), (o) => [o[sym].n, Object.getOwnPropertySymbols(o).length]],
  'a symbol and a string key on one object': [() => { const c = { n: 1 }; return { a: c, [sym]: c }; }, (o) => o[sym] === o.a],
  'frozen stays frozen': [() => Object.freeze({ n: 1 }), (o) => Object.isFrozen(o)],
  'a frozen array stays frozen': [() => Object.freeze([1, 2]), (a) => Object.isFrozen(a)],
  'sealed stays sealed': [() => Object.seal({ n: 1 }), (o) => [Object.isSealed(o), Object.isFrozen(o)]],
  'holes': [() => [1, , 3], (a) => [1 in a, a.length, Object.keys(a)]],
  'array subclass': [() => Stack.from([1, 2]), (a) => [a instanceof Stack, a.top()]],
  'overridden array method': [() => new Loud(), (a) => { a.push('x'); return [...a]; }],
  'class instance': [() => new Point(), (p) => [p instanceof Point, p.double()]],
  'own __proto__ key': [() => JSON.parse('{"__proto__":{"a":1}}'), (o) => [Object.keys(o), o.a, Object.getPrototypeOf(o) === Object.prototype]],
  'non-enumerable property': [() => Object.defineProperty({}, 'h', { value: 5, writable: true }), (o) => { o.h++; return [o.h, Object.keys(o)]; }],
  'read-only property': [() => Object.defineProperty({}, 'k', { value: 1, enumerable: true }), (o) => { try { o.k = 2; return 'written'; } catch { return o.k; } }],
  'Date': [() => new Date(0), (d) => { d.setTime(5); return d.getTime(); }],
  'RegExp': [() => /a/g, (r) => [r.test('aa'), r.lastIndex]],
  'indexOf and includes of a local': [() => [], (a) => { const n = { v: 1 }; a.push(n); return [a.indexOf(n), a.includes(n), a.lastIndexOf(n)]; }],
  'returned Map of one object': [() => ({ k: [1] }), (o) => { const m = new Map([[o.k, [o.k]]]); const [[k, v]] = m; return k === v[0]; }],
  'returned Map of one object, checked outside': [() => ({ k: [1] }), (o) => new Map([[o.k, [o.k]]]), (m) => { const [[k, v]] = m; return k === v[0]; }],
  'returned frozen array': [() => ({ k: [1] }), (o) => Object.freeze([o.k]), (r) => [Object.isFrozen(r), r[0][0]]],
};

for (const [name, [make, fn, check = (x) => x]] of Object.entries(SAME)) {
  test(`B2: ${name}`, () => {
    assert.deepEqual(check(trace(fn, make()).result), check(fn(make())));
  });
}

test('B2: what cannot be traced is refused by name', () => {
  const refuses = (arg, pattern, fn = () => {}) => assert.throws(() => trace(fn, arg), (e) => e.name === 'TraceError' && pattern.test(e.message));
  refuses({ set v(x) {}, get v() { return 1; } }, /getter or setter "v"/);
  refuses(new (class M extends Map {})(), /subclass of Map/);
  refuses(new (class S extends Set {})(), /subclass of Set/);
  refuses(new WeakMap(), /WeakMap/);
  refuses(new (class P { #n = 1; get() { return this.#n; } })(), /private fields/);
  refuses(Object.freeze({ inner: { n: 1 } }), /frozen/);
  refuses([], /generator/, function* () {});
});

test('B2: showcase functions give equal results traced and plain (random inputs)', async () => {
  const { EXAMPLES } = await import('../examples.js');
  let seed = 11;
  const rand = (n) => (seed = (seed * 48271) % 2147483647) % n;
  const ints = () => Array.from({ length: rand(9) + 1 }, () => rand(30));
  const tree = () => ({ val: 25, left: null, right: null });
  const list = () => ints().reduceRight((next, val) => ({ val, next }), null);
  const inputs = {
    insertion: () => [ints()],
    quick: () => [ints()],
    bfs: () => { const g = Array.from({ length: rand(4) + 1 }, () => []); const w = rand(4) + 1; for (const r of g) for (let c = 0; c < w; c++) r.push(rand(4) ? 0 : '#'); g[0][0] = 0; return [g, []]; },
    reverse: () => [list()],
    bst: () => [tree(), ints()],
    window: () => [Array.from({ length: rand(10) }, () => 'abcd'[rand(4)]), new Set()],
  };
  for (const { id, fn } of EXAMPLES) {
    for (let run = 0; run < 40; run++) {
      const before = seed, plainArgs = inputs[id]();
      seed = before;
      const tracedArgs = inputs[id]();
      assert.deepEqual(trace(fn, ...tracedArgs).result, fn(...plainArgs), `${id} ${JSON.stringify(plainArgs)}`);
    }
  }
});

// ---------- S2 to S5 ----------

test('S2: legal writes are not reported as unseen', () => {
  const end = (fn, ...args) => { const t = trace(fn, ...args); return t; };
  assert.deepEqual(end((a) => { a[3] = 1; return a.length; }, [0]).result, 4);
  assert.equal(end((a) => { a.length = 1; a.length = 3; return a.length; }, [1, 2, 3]).result, 3);
  assert.equal(end(() => { const d = trace.watch('d', []); d[3] = 2; return d.length; }).result, 4);
  class Temp { constructor() { this.c = 0; } get f() { return this.c * 2; } set f(x) { this.c = x / 2; } }
  const t = end((o) => { o.f = 10; return o.f; }, new Temp());
  assert.equal(t.result, 10);
  assert.deepEqual(t.steps.filter((s) => s.op === 'set').map((s) => s.key), ['c']);
  const d = end((o) => { Object.defineProperty(o, 'k', { value: 2 }); Object.defineProperty(o, 'n', { value: 3, enumerable: true, writable: true, configurable: true }); return o.k + o.n; }, { k: 1 });
  assert.equal(d.result, 5);
  assert.deepEqual(d.steps.filter((s) => s.op === 'set').map((s) => [s.key, s.after]), [['k', 2], ['n', 3]]);
  assert.throws(() => trace((o) => Object.defineProperty(o, 'g', { get: () => 1 }), {}), /getter or setter "g"/);
});

test('S3: a read that disagrees with the recorded history fails at once', () => {
  const stale = (fn) => assert.throws(() => trace(fn, []), /trace\.watch/);
  stale((a) => { const l = { v: 1 }; a.push(l); l.v = 2; const x = a[0].v; a[0].v = 3; return x; });
  stale((a) => { const l = { v: 1 }; a.push(l); l.extra = 2; const x = a[0].extra; delete a[0].extra; return x; });
  stale((a) => { const s = new Set(); a.push(s); s.add(1); const had = a[0].has(1); a[0].delete(1); return had; });
  stale((a) => { const m = new Map(); a.push(m); m.set(1, 2); const x = a[0].get(1); a[0].delete(1); return x; });
});

test('S4: freezing data during the run is reported clearly', () => {
  const clear = (fn, ...args) => assert.throws(() => trace(fn, ...args), (e) => e.name === 'TraceError' && /frozen/.test(e.message));
  clear((a) => { Object.freeze(a[0]); return a[0].b.c; }, [{ b: { c: 1 } }]);
  clear((a) => { a.push(Object.freeze({ b: { c: 1 } })); return a[0].b.c; }, []);
  clear((a) => { a.push(Object.freeze({ b: a })); }, []);
});

test('B2: the caller\'s Date and RegExp are left alone', () => {
  const d = new Date(0), r = /a/g;
  trace((x, y) => { x.setTime(9); y.test('a'); }, d, r);
  assert.deepEqual([d.getTime(), r.lastIndex], [0, 0]);
});

test('S2: a huge sparse index is refused instead of hanging', () => {
  assert.throws(() => trace((a) => { a[1e9] = 1; }, []), /100,000 values/);
  assert.throws(() => trace((a) => { a.length = 1e9; }, []), /100,000 values/);
});

test('S1: a trace from the worker is checked before it is drawn', async () => {
  const { checkTrace } = await import('../run.js');
  const good = trace((a) => { a.push({ v: 1 }); trace.mark('m', a[0]); }, []);
  const data = structuredClone({ initial: good.initial, steps: good.steps });
  assert.doesNotThrow(() => checkTrace(data));
  const bad = (edit) => { const copy = structuredClone(data); edit(copy); assert.throws(() => checkTrace(copy), /malformed/); };
  bad((d) => { d.initial.nodes[0].id = '1"><img>'; });
  bad((d) => { d.initial.roots[0].value.$ref = 'x'; });
  bad((d) => { d.steps[0].born[0].id = 'x'; });
  bad((d) => { d.steps[0].id = 'x'; });
  bad((d) => { d.steps.at(-1).value = { $ref: '"' }; });
  bad((d) => { d.steps[0].op = 'evil'; });
  bad((d) => { d.steps.length = 50_001; });
});

// ---------- S11: messages and limits ----------

test('S11: error messages are readable and carry the line', async () => {
  const { compile, explain } = await import('../trace.js');
  const said = (source, ...args) => {
    let fn;
    try { fn = compile(source); trace(fn, ...args); } catch (e) { return explain(e, fn); }
    assert.fail('should have thrown');
  };
  assert.equal(said('function f() { throw "boom"; }'), 'Thrown: boom');
  assert.equal(said('function f() {\n  throw null;\n}'), 'Thrown: null');
  assert.equal(said('function f(a) {\n  a.push(1);\n  a.nope.x = 1;\n}', []), "TypeError: Cannot set properties of undefined (setting 'x') (line 3)");
  assert.match(said('function f(a) {\n  for (;;) a[0]++;\n}', [0]), /50,000 steps.*\(line 2\)$/);
  assert.match(said('function helper() {}\nfunction main() {}'), /^SyntaxError: .*Paste one function; put helpers inside it\.$/);
  assert.match(said('f(a) { return a; }'), /Paste one function/);
  assert.match(said('42'), /single function/);
  const P = 'function f() { class P { #n = 1; get() { return this.#n; } } const p = trace.watch("p", new P()); return p.get(); }';
  assert.match(said(P), /private fields/);
});

test('S11: huge panels draw a bounded number of items', async () => {
  const { DRAWN_MAX } = await import('../views/index.js');
  const t = trace((a, g, s, m, list) => { a[0] = 1; }, new Array(5000).fill(1), Array.from({ length: 100 }, () => new Array(100).fill(0)), new Set(Array.from({ length: 5000 }, (_, i) => i)), new Map(Array.from({ length: 5000 }, (_, i) => [i, i])),
    Array.from({ length: 1000 }).reduce((next, _, val) => ({ val, next }), null));
  const meta = analyze(t);
  for (const panel of meta.panels) {
    const html = renderPanel(panel, t.snapshot(1), meta, null);
    const drawn = html.match(/data-value=/g).length;
    assert.ok(drawn <= (panel.kind === 'grid' ? 40 * 40 : DRAWN_MAX), `${panel.name} drew ${drawn}`);
    assert.match(html, /more not drawn/, panel.name);
  }
});

// ---------- S6 to S8 ----------

test('S6: mark and note do not record reads of their own', () => {
  const t = trace((q, a) => { const first = q[0]; trace.mark('at', first); trace.note(a); }, [[1, 2]], [5, 6]);
  assert.deepEqual(t.steps.map((s) => s.op), ['get', 'mark', 'note']);
  assert.deepEqual(t.steps[1].value, [1, 2]);
  assert.equal(t.steps[2].text, '5,6');
});

test('S7: a Map of Maps shows its neighbours and weights', () => {
  const t = trace(() => {}, new Map([['A', new Map([['B', 4], ['C', 1]])], ['B', new Map([['D', 2]])]]));
  const meta = analyze(t);
  assert.deepEqual(meta.panels.map((p) => p.kind), ['boxes']);
  assert.deepEqual(values(renderPanel(meta.panels[0], t.snapshot(0), meta, null)), ['B: 4, C: 1', 'D: 2']);
});

test('S8: a node that exists only in the middle of the run is drawn then', () => {
  const t = trace((h) => { h.next = { val: 2, next: null }; h.next = null; }, { val: 1, next: null });
  const meta = analyze(t);
  assert.deepEqual(meta.panels.map((p) => p.kind), ['graph']);
  const html = renderPanel(meta.panels[0], t.snapshot(1), meta, null);
  assert.deepEqual(values(html), ['1', '2']);
  assert.match(html, /class="edge/);
});

test('S3: an unseen write that the run then overwrites is still caught', () => {
  const stale = (fn) => assert.throws(() => trace(fn, []), /trace\.watch/);
  stale((a) => { const l = { v: 1 }; a.push(l); l.v = 2; a[0].v = 3; });
  stale((a) => { const l = { v: 1 }; a.push(l); l.v = 2; delete a[0].v; });
  stale((a) => { const m = new Map([[1, 1]]); a.push(m); m.set(1, 2); a[0].set(1, 3); });
  assert.deepEqual(trace((a) => { Array.prototype.push.call(a, 1); Array.prototype.pop.call(a); a[2] = 1; a.length = 0; return a.length; }, []).result, 0);
});
