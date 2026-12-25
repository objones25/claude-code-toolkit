import { STEPS_MAX, VALUES_MAX } from './trace.js';

const OPS = new Set(['get', 'set', 'delete', 'call', 'note', 'mark', 'watch']);
const TYPES = new Set(['array', 'object', 'map', 'set']);

/** The pasted code shares a realm with the recorder, so what comes back is treated as untrusted. */
export function checkTrace({ initial, steps }) {
  const need = (ok) => { if (!ok) throw new Error('The trace that came back is malformed; the pasted code interfered with the recorder.'); };
  const index = (n) => Number.isInteger(n) && n >= 0 && n <= VALUES_MAX;
  const born = (list = []) => list.forEach((b) => need(Number.isInteger(b.id) && TYPES.has(b.type) && Array.isArray(b.entries)));
  need(Array.isArray(steps) && steps.length <= STEPS_MAX && Array.isArray(initial?.nodes) && Array.isArray(initial.roots));
  born(initial.nodes);
  for (const s of steps) {
    need(OPS.has(s.op) && (s.id === undefined || Number.isInteger(s.id)) && (s.target === undefined || Number.isInteger(s.target)));
    need((typeof s.key !== 'number' || s.op === 'get' || s.key <= VALUES_MAX) && (s.length === undefined || index(s.length)));
    need((s.key !== 'length' || s.op !== 'set' || index(s.after)) && (s.changes ?? []).every((c) => index(c[0])));
    born(s.born);
  }
  // Every reference anywhere must be a number: ids end up in markup.
  const pending = [initial, steps];
  while (pending.length) {
    const value = pending.pop();
    if (value === null || typeof value !== 'object') continue;
    need(!('$ref' in value) || Number.isInteger(value.$ref));
    for (const inner of Object.values(value)) pending.push(inner);
  }
}

/** Traces source text with JSON-compatible arguments in a Web Worker. Resolves {data, result}. */
export function runInWorker(source, args, { timeout_ms = 3000 } = {}) {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' });
    // Replies come over a private port; anything the pasted code posts on the worker itself is ignored.
    const { port1, port2 } = new MessageChannel();
    const finish = (settle, value) => { clearTimeout(timer); worker.terminate(); port1.close(); settle(value); };
    const timer = setTimeout(() => finish(reject, new Error(`Stopped after ${timeout_ms / 1000} s. The function may be looping without touching the traced data.`)), timeout_ms);
    port1.onmessage = ({ data }) => {
      if (data.error) return finish(reject, new Error(data.error));
      try { checkTrace(data.data); } catch (error) { return finish(reject, error); }
      finish(resolve, data);
    };
    worker.onerror = (e) => finish(reject, new Error(e.message || 'The worker failed to start. Serve the folder over http, not file://.'));
    worker.postMessage({ source, args }, [port2]);
  });
}
