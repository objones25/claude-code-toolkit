// Contents: limits; proxy identity; every write replays; seeking; guards; findSwap.
// Limits, proxy identity, every op's replay and the guards: what a changed recorder must not break.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { types } from 'node:util';
import { trace, replayer, findSwap, explain, STEPS_MAX, VALUES_MAX } from '../trace.js';

const ops = (t) => t.steps.map((s) => `${s.op} ${s.method ?? String(s.key)}`);
const node = (state, ref) => state.nodes.get(ref.$ref);
const rootNode = (state, i = 0) => node(state, state.roots[i].value);
const end = (t) => t.snapshot(t.steps.length);

test('the step limit is exactly 50,000', () => {
  const read = (n) => trace((a) => { for (let i = 0; i < n; i++) a[0]; }, [1]);
  assert.equal(read(STEPS_MAX).steps.length, 50_000);
  assert.throws(() => read(STEPS_MAX + 1), /50,000 steps/);
});

test('each size limit holds on its own path', () => {
  const big = /100,000 values/;
  // counted only while copying: symbol keys are never drawn
  assert.throws(() => trace(() => {}, Object.fromEntries(Array.from({ length: VALUES_MAX + 1 }, (_, i) => [Symbol(i), 0]))), big);
  // counted only when registered: holes are not copied one by one
  assert.throws(() => trace(() => {}, new Array(VALUES_MAX + 1)), big);
  assert.throws(() => trace(() => { trace.watch('q', new Array(VALUES_MAX + 1).fill(0)); }), big);
  const chunk = new Array(60_000).fill(0);
  assert.throws(() => trace((a) => { a.push(...chunk); a.push(...chunk); }, []), big);
});

test('repeated sorting of a long array is limited', () => {
  const sorted = Array.from({ length: 99_000 }, (_, i) => i);
  const sortTimes = (n) => trace((a) => { for (let i = 0; i < n; i++) a.sort((x, y) => x - y); }, sorted);
  assert.throws(() => sortTimes(52), /shifting or sorting/);
});

test('after a limit every further write throws, even if the function catches', () => {
  let again = false;
  assert.throws(() => trace((a) => {
    try { trace.watch('q', new Array(VALUES_MAX + 1)); } catch { /* carry on */ }
    try { a[0] = 2; } catch { again = true; }
  }, [1]), /100,000 values/);
  assert.equal(again, true);
});

test('whatever comes out of traced data is still traced', () => {
  const item = () => ({ v: 0 });
  const written = (fn, arg) => trace(fn, arg).steps.filter((s) => s.op === 'set' && s.key === 'v').length;
  assert.equal(written((a) => { a.pop().v = 1; }, [item()]), 1);
  assert.equal(written((a) => { a.shift().v = 1; }, [item()]), 1);
  assert.equal(written((a) => { a.splice(0, 1)[0].v = 1; }, [item()]), 1);
  assert.equal(written((a) => { a.sort()[0].v = 1; }, [item()]), 1);
  assert.equal(written((a) => { a.reverse()[0].v = 1; }, [item()]), 1);
  assert.equal(written((m) => { m.get('k').v = 1; }, new Map([['k', item()]])), 1);
  assert.equal(written((m) => { for (const v of m.values()) v.v = 1; }, new Map([['k', item()]])), 1);
  assert.equal(written((m) => { for (const [, v] of m) v.v = 1; }, new Map([['k', item()]])), 1);
  assert.equal(written((s) => { for (const v of s) v.v = 1; }, new Set([item()])), 1);
  assert.equal(written((m) => { m.forEach((v) => { v.v = 1; }); }, new Map([['k', item()]])), 1);
  assert.deepEqual(ops(trace((m) => { m.forEach((v, k, self) => self.set('j', v)); }, new Map([['k', 1]]))).slice(0, 2), ['get k', 'set j']);
  assert.deepEqual(ops(trace((s) => { s.add(1).add(2); }, new Set())), ['set 1', 'set 2']);
  assert.deepEqual(ops(trace((m) => { m.set(1, 1).set(2, 2); }, new Map())), ['set 1', 'set 2']);
  const sorted = trace((a) => { a.sort((x, y) => x.v - y.v); }, [{ v: 2 }, { v: 1 }]);
  assert.ok(sorted.steps.some((s) => s.op === 'get' && s.key === 'v'), 'the comparator reads are recorded');
});

test('every kind of write replays', () => {
  const t = trace((a, m, s) => {
    delete a[0];
    a.fill({ v: 1 }, 2);
    a.splice(1, 0, { v: 2 });
    m.clear();
    s.clear();
    return [s.delete('nothing'), s.size, m.size];
  }, [1, 2, 3], new Map([[1, 1]]), new Set([1]));
  assert.deepEqual(t.result, [false, 0, 0]);
  const state = end(t), a = rootNode(state).items;
  assert.equal(a.length, 4);
  assert.equal(a[0], undefined);
  assert.equal(node(state, a[1]).type, 'object');
  assert.equal(node(state, a[3]).type, 'object');
  assert.equal(rootNode(state, 1).items.size, 0);
  assert.equal(rootNode(state, 2).items.size, 0);
  assert.deepEqual(ops(t).filter((o) => !o.startsWith('get')), ['delete 0', 'call fill', 'call splice', 'call clear', 'call clear']);
});

test('size, and containers built inside around traced objects, behave as in a plain run', () => {
  assert.deepEqual(trace((m, s) => [m.size, s.size], new Map([[1, 1]]), new Set([1, 2])).result, [1, 2]);
  const t = trace((a) => {
    a.push(new Map([[a[0], 'k']]), new Set([a[0]]));
    return [a[1].get(a[0]), a[2].has(a[0])];
  }, [{ n: 1 }]);
  assert.deepEqual(t.result, ['k', true]);
});

test('only what is part of the data is a read', () => {
  class P {}
  P.prototype.kind = 'x';
  const t = trace((a, o) => { a.length; a.map; o.kind; o.missing; }, [1], new P());
  assert.deepEqual(t.steps, []);
  assert.deepEqual(ops(trace((o) => { delete o.x; delete o.never; }, { x: 1 })), ['delete x']);
});

test('seeking back and forth does not change earlier states', () => {
  const t = trace((a) => {
    trace.mark('i', 0);
    a[0] = 2;
    trace.watch('q', [1]);
    trace.watch('q', [2]);
  }, [1]);
  for (const k of [t.steps.length, 0]) t.snapshot(k);
  const start = t.snapshot(0);
  assert.deepEqual([start.marks.size, start.roots.length, rootNode(start).items[0]], [0, 1, 1]);
  assert.equal(end(t).roots.length, 2);
  assert.equal(start.marks.size, 0);
  for (const [k, same] of [[-5, 0], [NaN, 0], [999, t.steps.length], [1.9, 1]]) assert.deepEqual(t.snapshot(k).marks, t.snapshot(same).marks, String(k));
  assert.equal(rootNode(t.snapshot(999)).items[0], 2);
  assert.equal(rootNode(t.snapshot(NaN)).items[0], 1);
});

test('a local key removed behind the recorder is caught at the end', () => {
  assert.throws(() => trace((a) => { const l = { x: 1 }; a.push(l); delete l.x; }, []), /trace\.watch/);
});

test('guards', () => {
  assert.throws(() => trace(1), /needs a function/);
  assert.throws(() => trace(() => {}, new Uint8Array(2)), /Typed arrays/);
  assert.throws(() => trace(() => ({ then() {} })), /async/);
  assert.equal(explain(Object.create(null)), 'Thrown: a value that cannot be printed');
});

test('nothing handed back is a proxy', () => {
  const r = trace((o) => ({ list: [o.a], map: new Map([[o.a, o.a]]), set: new Set([o.a]), self: o, frozen: Object.freeze([o.a]) }), { a: { n: 1 } }).result;
  const [[key, value]] = r.map, [member] = r.set;
  for (const v of [r, r.list, r.list[0], key, value, member, r.self, r.self.a, r.frozen, r.frozen[0]]) assert.equal(types.isProxy(v), false);
  assert.equal(key, r.list[0]);
  assert.ok(Object.isFrozen(r.frozen));
});

test('marks, notes, paths and names', () => {
  const t = trace((a, b) => { trace.mark('n', { v: 1 }); trace.mark('i', 0, b); trace.note(5); }, [1], [2]);
  assert.equal(end(t).nodes.size, 3);
  assert.equal(t.steps[1].target, t.initial.roots[1].value.$ref);
  assert.equal(t.steps[2].text, '5');
  const deep = Array.from({ length: 40 }).reduce((next) => ({ next }), { next: null });
  const walk = trace((n) => { while (n.next) n = n.next; }, deep);
  assert.ok(walk.steps.at(-1).path.length <= 66 && walk.steps.at(-1).path.startsWith('…'));
  assert.deepEqual(trace(({ x }, [y]) => {}, { x: 1 }, [2]).initial.roots.map((r) => r.name), ['arg0', 'arg1']);
});

test('a finished trace stops recording, and a nested one hands back', () => {
  let keep;
  const t = trace((a) => { keep = a; }, [1]);
  keep[0] = 2;
  keep.push(3);
  assert.equal(t.steps.length, 0);
  const outer = trace(() => { trace(() => trace.note('inner')); trace.note('outer'); });
  assert.deepEqual(outer.steps.map((s) => s.text), ['outer']);
});

test('a swap needs one array, two slots, crossed values and nearby writes', () => {
  const set = (id, key, before, after) => ({ op: 'set', id, key, before, after });
  const gets = (n) => Array.from({ length: n }, () => ({ op: 'get' }));
  const swap = (...steps) => findSwap(steps, steps.length);
  assert.deepEqual(swap(set(1, 0, 'a', 'b'), ...gets(2), set(1, 1, 'b', 'a')), [0, 1]);
  assert.equal(swap(set(2, 0, 'a', 'b'), set(1, 1, 'b', 'a')), null);
  assert.equal(swap(set(1, 1, 'a', 'b'), set(1, 1, 'b', 'a')), null);
  assert.equal(swap(set(1, 0, 'x', 'b'), set(1, 1, 'b', 'a')), null);
  assert.equal(swap(set(1, 0, 'a', 'x'), set(1, 1, 'b', 'a')), null);
  assert.equal(swap(set(1, 0, 'a', 'b'), ...gets(9), set(1, 1, 'b', 'a')), null);
});
