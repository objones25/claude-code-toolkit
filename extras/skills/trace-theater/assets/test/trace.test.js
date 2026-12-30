// Contents: steps and replay; aliases and cycles; watch and marks; caps; the random-ops property test.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { trace, traceWith, compile, replayer, findSwap } from '../trace.js';

const brief = (s) => s.op === 'note' ? ['note', s.text]
  : s.op === 'mark' ? ['mark', s.name, s.value]
  : [s.op, s.key, s.before, s.after];

/** Turns a heap state back into plain data so it can be compared with a mirror. */
export function plain(state, v, seen = new Set()) {
  if (!v || typeof v !== 'object' || !('$ref' in v)) return v;
  if (seen.has(v.$ref)) return '(cycle)';
  seen.add(v.$ref);
  const n = state.nodes.get(v.$ref);
  const p = (x) => plain(state, x, seen);
  const out = n.type === 'array' ? n.items.map(p)
    : n.type === 'set' ? { set: [...n.items.values()].map(([x]) => p(x)) }
    : n.type === 'map' ? { map: [...n.items.values()].map(([k, x]) => [p(k), p(x)]) }
    : Object.fromEntries([...n.items.values()].map(([k, x]) => [k, p(x)]));
  seen.delete(v.$ref);
  return out;
}

test('records the exact steps of a swap', () => {
  const t = trace((a) => {
    trace.mark('i', 1);
    if (a[1] < a[0]) [a[0], a[1]] = [a[1], a[0]];
    trace.note('done');
    return a;
  }, [2, 1]);
  assert.deepEqual(t.steps.map(brief), [
    ['mark', 'i', 1],
    ['get', 1, 1, 1], ['get', 0, 2, 2],
    ['get', 1, 1, 1], ['get', 0, 2, 2],
    ['set', 0, 2, 1], ['set', 1, 1, 2],
    ['note', 'done'],
  ]);
  assert.equal(t.steps[5].path, 'a[0]');
  assert.deepEqual(t.result, [1, 2]);
  assert.deepEqual(findSwap(t.steps, 7), [0, 1]);
  assert.equal(findSwap(t.steps, 6), null);
});

test('does not touch the caller\'s arguments', () => {
  const a = [2, 1];
  trace((x) => x.sort(), a);
  assert.deepEqual(a, [2, 1]);
});

test('array methods are one step each and replay correctly', () => {
  const t = trace((a) => { a.push(4); a.pop(); a.shift(); a.unshift(9); a.splice(1, 1, 7, 8); a.sort((x, y) => x - y); a.reverse(); }, [3, 1, 2]);
  assert.deepEqual(t.steps.map((s) => s.method), ['push', 'pop', 'shift', 'unshift', 'splice', 'sort', 'reverse']);
  assert.deepEqual(plain(t.snapshot(t.steps.length), t.initial.roots[0].value), [9, 8, 7, 2]);
});

test('Map and Set operations', () => {
  const t = trace((m, s) => { m.set('b', 2); m.get('a'); m.delete('a'); s.add(3); s.has(3); s.delete(1); },
    new Map([['a', 1]]), new Set([1]));
  assert.deepEqual(t.steps.map((s) => [s.op, s.key]), [['set', 'b'], ['get', 'a'], ['delete', 'a'], ['set', 3], ['get', 3], ['delete', 1]]);
  const end = t.snapshot(t.steps.length);
  assert.deepEqual(plain(end, end.roots[0].value), { map: [['b', 2]] });
  assert.deepEqual(plain(end, end.roots[1].value), { set: [3] });
});

test('aliased arguments stay one object', () => {
  const shared = { x: 1 };
  const t = trace((a, b) => { a.x = 5; return [a === b, b.x]; }, shared, shared);
  assert.deepEqual(t.result, [true, 5]);
  assert.equal(t.initial.roots[0].value.$ref, t.initial.roots[1].value.$ref);
  assert.equal(t.steps[0].id, t.steps[1].id);
  assert.equal(shared.x, 1);
});

test('cycles are fine', () => {
  const a = { n: 1 }; a.self = a;
  const t = trace((o) => o.self.self.n, a);
  assert.equal(t.result, 1);
  assert.equal(t.snapshot(0).nodes.size, 1);
});

test('an object made inside and linked in is traced', () => {
  const t = trace((root) => { root.left = { v: 2, left: null }; root.left.v = 3; return root; }, { v: 1, left: null });
  assert.equal(t.steps[0].born.length, 1);
  const end = t.snapshot(t.steps.length);
  assert.deepEqual(plain(end, end.roots[0].value), { v: 1, left: { v: 3, left: null } });
  assert.equal(t.snapshot(0).nodes.size, 1);
  assert.deepEqual(t.result, { v: 1, left: { v: 3, left: null } });
});

test('a write the recorder cannot see fails loudly', () => {
  assert.throws(() => trace((a) => { const local = { v: 1 }; a.push(local); local.v = 2; }, []), /trace\.watch/);
});

test('trace.watch makes a local visible', () => {
  const t = trace(() => { const q = trace.watch('queue', []); q.push(1); return q.length; });
  assert.deepEqual(t.steps.map((s) => s.op), ['watch', 'call']);
  assert.equal(t.snapshot(0).roots.length, 0);
  assert.equal(t.snapshot(2).roots[0].name, 'queue');
});

test('marks can hold indexes, nodes, cells and null', () => {
  const t = trace((n, g) => { trace.mark('cur', n); trace.mark('prev', null); trace.mark('at', [1, 0], g); trace.mark('cur'); }, { v: 1 }, [[0], [0]]);
  assert.ok('$ref' in t.steps[0].value);
  assert.deepEqual(t.steps[2].value, [1, 0]);
  assert.ok(t.steps[2].target > 0);
  assert.equal(t.snapshot(3).marks.size, 3);
  assert.equal(t.snapshot(4).marks.has('cur'), false);
});

test('trace.note outside a trace does nothing', () => {
  trace.note('x'); trace.mark('i', 1);
  assert.deepEqual(trace.watch('q', [1]), [1]);
});

test('step cap', () => {
  assert.throws(() => trace((a) => { for (;;) a[0]++; }, [0]), /50,000 steps/);
  assert.throws(() => trace((a) => { for (;;) { try { a[0]++; } catch { return 1; } } }, [0]), /50,000 steps/);
});

test('size cap', () => {
  assert.throws(() => trace(() => {}, new Array(100_001).fill(0)), /100,000 values/);
  assert.throws(() => trace((a) => { a.push(new Array(100_001).fill(0)); }, []), /100,000 values/);
});

test('async functions are rejected', () => {
  assert.throws(() => trace(async () => {}), /async/);
});

test('compiled source gets line numbers', () => {
  const fn = compile('function f(a) {\n  a[0] = 1;\n\n  a[1] = 2;\n}');
  assert.deepEqual(trace(fn, [0, 0]).steps.map((s) => s.line), [2, 4]);
  assert.throws(() => compile('42'), /function/);
});

test('every snapshot equals a direct replay and the real state (random ops)', () => {
  let seed = 7;
  const rand = (n) => (seed = (seed * 48271) % 2147483647) % n;
  for (let run = 0; run < 60; run++) {
    const input = Array.from({ length: rand(5) }, () => rand(20));
    const mirrors = [];
    const t = traceWith({ checkpointEvery: 4 }, (a, o, s) => {
      const m = [...input], mo = {}, ms = new Set();
      for (let i = 0; i < 25; i++) {
        const op = rand(10), v = rand(50), j = m.length ? rand(m.length) : 0;
        if (op === 0) { a.push(v); m.push(v); }
        else if (op === 1) { a.pop(); m.pop(); }
        else if (op === 2) { a[j] = v; m[j] = v; }
        else if (op === 3) { a.splice(j, 1, v, v + 1); m.splice(j, 1, v, v + 1); }
        else if (op === 4) { a.sort((x, y) => x - y); m.sort((x, y) => x - y); }
        else if (op === 5) { o['k' + (v % 4)] = v; mo['k' + (v % 4)] = v; }
        else if (op === 6) { delete o['k' + (v % 4)]; delete mo['k' + (v % 4)]; }
        else if (op === 7) { s.add(v % 6); ms.add(v % 6); }
        else if (op === 8) { s.delete(v % 6); ms.delete(v % 6); }
        else { a.length = j; m.length = j; }
        trace.note(String(mirrors.length));
        mirrors.push(JSON.stringify([m, Object.entries(mo).sort(), [...ms].sort()]));
      }
    }, input, {}, new Set());

    const direct = replayer(t.initial, t.steps, { checkpointEvery: Infinity });
    const show = (st) => {
      const [a, o, s] = st.roots.map((r) => plain(st, r.value));
      return JSON.stringify([a, Object.entries(o).sort(), s.set.sort()]);
    };
    const order = Array.from({ length: t.steps.length + 1 }, (_, k) => k).sort(() => rand(3) - 1);
    for (const k of order) {
      assert.equal(show(t.snapshot(k)), show(direct(k)), `run ${run} step ${k}`);
      const last = t.steps[k - 1];
      if (last?.op === 'note') assert.equal(show(t.snapshot(k)), mirrors[Number(last.text)], `run ${run} step ${k}`);
    }
  }
});
