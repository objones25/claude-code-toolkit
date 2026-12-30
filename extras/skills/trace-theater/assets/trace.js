// Contents: limits and clone(); Recorder (register, access, proxy traps, verify); replay; findSwap; trace(), note, mark, watch; compile() and explain().
// Recorder and replayer. No dependencies; runs in Node, a page or a worker.

export const STEPS_MAX = 50_000;
export const VALUES_MAX = 100_000;
const WATCHED_MAX = 200; // earlier arrays kept per watch name
const WORK_MAX = 5_000_000; // entries compared across all shift/splice/sort calls
const PATH_CHARS_MAX = 60;
const SOURCE_NAME = 'trace-user.js';
const SEARCHES = ['indexOf', 'includes', 'lastIndexOf'];
const MUTATORS = ['push', 'pop', 'shift', 'unshift', 'splice', 'sort', 'reverse', 'fill', 'copyWithin'];

export class TraceError extends Error { name = 'TraceError'; }

let current = null;

const isObject = (v) => v !== null && typeof v === 'object';
const tagOf = (v) => Object.prototype.toString.call(v).slice(8, -1);
const isIndex = (key) => /^(0|[1-9]\d*)$/.test(key);
const locked = (d) => d && !d.configurable && !d.writable;
const refuse = (what) => new TraceError(`Cannot trace ${what}.`);
const FROZEN = 'a frozen or read-only object that holds other objects (a Proxy cannot wrap them). Pass an unfrozen copy';
function kindOf(v) {
  if (!isObject(v)) return null;
  if (Array.isArray(v)) return 'array';
  if (v instanceof Map) return 'map';
  if (v instanceof Set) return 'set';
  if (ArrayBuffer.isView(v)) throw new TraceError('Typed arrays are not supported; pass a plain array (Array.from).');
  return tagOf(v) === 'Object' ? 'object' : null; // Date, RegExp... stay opaque
}
const entriesOf = (v, kind) => kind === 'array' ? Array.from(v.keys(), (i) => [i, v[i]])
  : kind === 'map' ? [...v] : kind === 'set' ? [...v].map((x) => [x, x]) : Object.entries(v);
export const token = (v) => isObject(v) && '$ref' in v ? `#${v.$ref}` : `${typeof v}:${isObject(v) ? JSON.stringify(v) : String(v)}`;

// Copies the arguments so the caller's data is left alone. Aliases, cycles, prototypes, symbol keys,
// holes and frozenness survive; anything that cannot be copied faithfully is refused by name.
function clone(root) {
  const copies = new Map(), queue = [];
  let count = 0;
  const copy = (v) => {
    if (!isObject(v)) return v;
    if (copies.has(v)) return copies.get(v);
    const kind = kindOf(v), proto = Object.getPrototypeOf(v);
    let c;
    if (kind === 'array') {
      c = new Array(v.length);
      if (proto !== Array.prototype) Object.setPrototypeOf(c, proto);
    } else if (kind === 'map' || kind === 'set') {
      const Base = kind === 'map' ? Map : Set;
      if (proto !== Base.prototype || Reflect.ownKeys(v).length) throw refuse(`a subclass of ${Base.name}, or one with extra properties`);
      c = new Base();
    } else if (kind === 'object') {
      for (let p = proto; p && p !== Object.prototype; p = Object.getPrototypeOf(p)) {
        if (/(^|[\s;{.])#[A-Za-z_$]/.test(String(p.constructor))) throw refuse(`a class with private fields (${p.constructor.name})`);
      }
      c = Object.create(proto);
    } else if (tagOf(v) === 'Date') c = Object.setPrototypeOf(new Date(v.getTime()), proto);
    else if (tagOf(v) === 'RegExp') c = Object.assign(Object.setPrototypeOf(new RegExp(v), proto), { lastIndex: v.lastIndex });
    else throw refuse(`a ${tagOf(v)} argument`);
    copies.set(v, c);
    if (kind) queue.push([v, c, kind]);
    return c;
  };
  const out = copy(root);
  for (let i = 0; i < queue.length; i++) {
    const [v, c, kind] = queue[i];
    const keys = kind === 'array' || kind === 'object' ? Reflect.ownKeys(v) : [...v.keys()];
    if ((count += keys.length) > VALUES_MAX) throw tooBig();
    if (kind === 'map') for (const [k, x] of v) c.set(copy(k), copy(x));
    else if (kind === 'set') for (const x of v) c.add(copy(x));
    else for (const key of keys) {
      if (kind === 'array' && key === 'length') continue;
      const d = Object.getOwnPropertyDescriptor(v, key);
      if (d.get || d.set) throw refuse(`an object with its own getter or setter "${String(key)}"`);
      if (locked(d) && kindOf(d.value)) throw refuse(FROZEN);
      Object.defineProperty(c, key, { ...d, value: copy(d.value) });
    }
  }
  for (const [v, c] of copies) {
    if (Object.isFrozen(v)) Object.freeze(c);
    else if (Object.isSealed(v)) Object.seal(c);
    else if (!Object.isExtensible(v)) Object.preventExtensions(c);
  }
  return out;
}
const tooBig = () => new TraceError('More than 100,000 values in the traced data. Use a smaller input.');

class Recorder {
  steps = [];
  ids = new Map(); // raw -> id
  raws = []; // [raw, id, kind]
  paths = new Map(); // id -> path
  proxies = new Map(); // raw -> proxy
  rawOfProxy = new WeakMap();
  count = 0;
  work = 0;
  done = false;
  quiet = false; // set while the recorder itself is reading
  failure = null;

  unwrap = (v) => this.rawOfProxy.get(v) ?? v;

  encode = (v) => {
    v = this.unwrap(v);
    if (isObject(v)) return this.ids.has(v) ? { $ref: this.ids.get(v) } : { $opaque: String(v) };
    if (typeof v === 'function') return { $opaque: `ƒ ${v.name}` };
    return typeof v === 'symbol' ? { $opaque: String(v) } : v;
  };

  fail(message) {
    this.failure = new TraceError(message);
    throw this.failure;
  }

  /** Gives ids to every object reachable from value that has none; returns their nodes. */
  register(value, path) {
    value = this.unwrap(value);
    const born = [], queue = [];
    const visit = (v, p) => {
      const kind = kindOf(v);
      if (!kind || this.ids.has(v)) return;
      const id = this.raws.length + 1;
      this.ids.set(v, id);
      this.raws.push([v, id, kind]);
      this.paths.set(id, p.length > PATH_CHARS_MAX ? `…${p.slice(-PATH_CHARS_MAX)}` : p);
      queue.push([v, id, kind]);
    };
    visit(value, path);
    for (let i = 0; i < queue.length; i++) {
      const [raw, id, kind] = queue[i];
      this.dropProxies(raw, kind);
      if (kind === 'array' || kind === 'object') {
        for (const key of Object.keys(raw)) {
          const d = Object.getOwnPropertyDescriptor(raw, key);
          if (d.get || d.set) this.fail(`Cannot trace an object with its own getter or setter "${key}".`);
          if (locked(d) && kindOf(d.value)) this.fail(`Cannot trace ${FROZEN}.`);
        }
      }
      const entries = entriesOf(raw, kind);
      if ((this.count += entries.length) > VALUES_MAX) this.fail(tooBig().message);
      for (const [k, v] of entries) {
        if (kind === 'map') visit(k, `${path}<key>`);
        visit(v, this.childPath(id, k, kind));
      }
      born.push({ id, type: kind, entries: entries.map(([k, v]) => [this.encode(k), this.encode(v)]) });
    }
    return born;
  }

  // Objects built inside the traced function may hold proxies; store the real objects instead.
  dropProxies(raw, kind) {
    const un = this.unwrap, isProxy = (x) => this.rawOfProxy.has(x);
    if (kind === 'map') {
      if ([...raw].some(([k, v]) => isProxy(k) || isProxy(v))) {
        const entries = [...raw];
        raw.clear();
        entries.forEach(([k, v]) => raw.set(un(k), un(v)));
      }
    } else if (kind === 'set') {
      const items = [...raw];
      if (items.some(isProxy)) { raw.clear(); items.forEach((x) => raw.add(un(x))); }
    } else {
      for (const key of Object.keys(raw)) {
        const d = Object.getOwnPropertyDescriptor(raw, key);
        if (!isProxy(d.value)) continue;
        if (!d.writable) this.fail(`Cannot trace ${FROZEN}.`);
        raw[key] = un(d.value);
      }
    }
  }

  /** The return value with every proxy swapped back for its object; frozen holders are rebuilt. */
  clean(result) {
    const { unwrap } = this;
    const inside = (v) => v instanceof Map ? [...v].flat() : v instanceof Set ? [...v]
      : Reflect.ownKeys(v).map((k) => Object.getOwnPropertyDescriptor(v, k)).filter((d) => 'value' in d).map((d) => d.value);
    const all = new Set([unwrap(result)].filter(isObject));
    for (const v of all) for (const x of inside(v)) if (isObject(x)) all.add(unwrap(x));
    const rebuilt = new Map();
    const final = (x) => rebuilt.get(unwrap(x)) ?? unwrap(x);
    for (let again = true; again;) {
      again = false;
      for (const v of all) {
        if (rebuilt.has(v) || !kindOf(v) || !Object.isFrozen(v) || v instanceof Map || v instanceof Set) continue;
        if (inside(v).every((x) => final(x) === x)) continue;
        rebuilt.set(v, Object.setPrototypeOf(Array.isArray(v) ? new Array(v.length) : {}, Object.getPrototypeOf(v)));
        again = true;
      }
    }
    for (const v of all) {
      if (!kindOf(v)) continue;
      if (v instanceof Map || v instanceof Set) {
        if (inside(v).every((x) => final(x) === x)) continue;
        const entries = [...v];
        v.clear();
        entries.forEach((e) => (v instanceof Map ? v.set(final(e[0]), final(e[1])) : v.add(final(e))));
        continue;
      }
      const target = rebuilt.get(v) ?? v;
      for (const key of Reflect.ownKeys(v)) {
        const d = Object.getOwnPropertyDescriptor(v, key);
        if (key === 'length' && Array.isArray(v)) continue;
        if (!('value' in d)) { if (target !== v) Object.defineProperty(target, key, d); }
        else if (target !== v || final(d.value) !== d.value) Object.defineProperty(target, key, { ...d, value: final(d.value) });
      }
      if (target !== v) Object.freeze(target);
    }
    return final(result);
  }

  childPath(id, key, kind) {
    const base = this.paths.get(id);
    if (kind === 'set') return `${base}{}`;
    if (kind === 'array') return `${base}[${key}]`;
    const k = this.unwrap(key);
    if (kind === 'map') return `${base}.get(${isObject(k) ? '…' : JSON.stringify(k)})`;
    return `${base}.${String(k)}`;
  }

  record(step) {
    if (this.done) return;
    if (this.failure) throw this.failure;
    if (this.steps.length >= STEPS_MAX) this.fail('More than 50,000 steps recorded. Use a smaller input; an endless loop also ends here.');
    const line = this.lineNow?.();
    if (line) step.line = line;
    this.steps.push(step);
    apply(this.live, step);
  }

  // Compares what is about to be read with the recorded history: a difference means an unseen write.
  stale(raw, key) {
    const node = this.live.nodes.get(this.ids.get(raw));
    const same = (a, b) => token(a) === token(this.encode(b));
    if (node.type === 'array') return !same(node.items[key], raw[key]);
    const at = token(this.encode(key));
    const has = node.type === 'object' ? Object.prototype.propertyIsEnumerable.call(raw, key) : raw.has(key);
    if (node.items.has(at) !== has) return true;
    if (!has || node.type === 'set') return false;
    return !same(node.items.get(at)[1], node.type === 'map' ? raw.get(key) : raw[key]);
  }

  /** Before a read or a write, the object must still hold what the history says it holds. */
  expect(raw, key) {
    if (!this.done && this.stale(raw, key)) this.fail(this.unseen(this.ids.get(raw)));
  }

  unseen(id) {
    return `${this.paths.get(id)} was changed through a reference the recorder cannot see. Create it with trace.watch(name, value).`;
  }

  access(op, raw, key, before, after, born) {
    if (op === 'get' && this.quiet) return;
    const id = this.ids.get(raw);
    if (op === 'get') this.expect(raw, key);
    const step = { op, id, path: this.childPath(id, key, this.raws[id - 1][2]), key: this.encode(key), before: this.encode(before), after: this.encode(after) };
    if (born?.length) step.born = born;
    this.record(step);
  }

  call(raw, method, changes, born) {
    const id = this.ids.get(raw);
    const step = { op: 'call', id, path: this.paths.get(id), method, changes, length: raw.length ?? raw.size };
    if (born?.length) step.born = born;
    this.record(step);
  }

  wrap = (v) => {
    if (!isObject(v) || !this.ids.has(v)) return v;
    let p = this.proxies.get(v);
    if (!p) {
      const kind = this.raws[this.ids.get(v) - 1][2];
      p = new Proxy(v, kind === 'map' || kind === 'set' ? this.collectionTraps() : this.objectTraps());
      this.proxies.set(v, p);
      this.rawOfProxy.set(p, v);
    }
    return p;
  };

  objectTraps() {
    // Keys that are part of the drawing: array indexes, and own enumerable data properties.
    const shown = (raw, key, d) => typeof key === 'string' && (Array.isArray(raw) ? isIndex(key) : d?.enumerable);
    const give = (raw, key, value) => {
      const wrapped = this.wrap(value);
      if (wrapped !== value && locked(Object.getOwnPropertyDescriptor(raw, key))) this.fail(`Cannot trace ${FROZEN}.`);
      return wrapped;
    };
    return {
      get: (raw, key, receiver) => {
        if (Array.isArray(raw) && typeof key === 'string' && raw[key] === Array.prototype[key]) {
          if (MUTATORS.includes(key)) return this.mutator(raw, key);
          // A local object stored in traced data must still be found by identity.
          if (SEARCHES.includes(key)) return (x, ...from) => raw[key].call(receiver, this.wrap(this.unwrap(x)), ...from);
        }
        const value = Reflect.get(raw, key, receiver);
        const d = Object.getOwnPropertyDescriptor(raw, key);
        if (d && 'value' in d && typeof value !== 'function' && shown(raw, key, d)) this.access('get', raw, asKey(raw, key), value, value);
        return give(raw, key, value);
      },
      // Assignments arrive here too (a set on a proxy ends by defining on it), so setters are not
      // recorded themselves, only the fields they write.
      defineProperty: (raw, key, descriptor) => {
        if ('get' in descriptor || 'set' in descriptor) this.fail(`Cannot trace a getter or setter "${String(key)}" added during the run.`);
        if (!('value' in descriptor)) return Reflect.defineProperty(raw, key, descriptor);
        const value = this.unwrap(descriptor.value);
        const old = Object.getOwnPropertyDescriptor(raw, key);
        const isLength = key === 'length' && Array.isArray(raw);
        const record = isLength || shown(raw, key, { enumerable: descriptor.enumerable ?? old?.enumerable });
        if (Array.isArray(raw) && (isLength ? value : isIndex(key) ? Number(key) : 0) > VALUES_MAX) this.fail(tooBig().message);
        const id = this.ids.get(raw);
        const born = record ? this.register(value, this.childPath(id, asKey(raw, key), this.raws[id - 1][2])) : [];
        if (record) this.expect(raw, asKey(raw, key));
        if (!Reflect.defineProperty(raw, key, { ...descriptor, value })) return false;
        if (record) this.access('set', raw, asKey(raw, key), old?.value, value, born);
        return true;
      },
      deleteProperty: (raw, key) => {
        const d = Object.getOwnPropertyDescriptor(raw, key);
        if (!d) return true;
        const record = shown(raw, key, d);
        if (record) this.expect(raw, asKey(raw, key));
        if (!Reflect.deleteProperty(raw, key)) return false;
        if (record) this.access('delete', raw, asKey(raw, key), d.value, undefined);
        return true;
      },
    };
  }

  mutator(raw, method) {
    return (...args) => {
      const { wrap, unwrap } = this;
      args = args.map(unwrap);
      if (method === 'sort' && args[0]) {
        const compare = args[0];
        args = [(x, y) => compare(wrap(x), wrap(y))];
      }
      const inserted = method === 'push' || method === 'unshift' ? args : method === 'splice' ? args.slice(2) : method === 'fill' ? args.slice(0, 1) : [];
      const id = this.ids.get(raw);
      const born = inserted.flatMap((v) => this.register(v, `${this.paths.get(id)}[]`));
      const enc = this.encode;
      const length = raw.length;
      // push and pop are O(1); the rest compare the whole array, within a budget.
      const cheap = method === 'push' || method === 'pop';
      if (!cheap && (this.work += length + args.length) > WORK_MAX) this.fail('Too much array shifting or sorting to record. Use a smaller input.');
      const before = cheap ? null : raw.slice();
      const last = method === 'pop' ? raw[length - 1] : undefined;
      const result = Array.prototype[method].apply(raw, args);
      const changes = [];
      if (method === 'push') args.forEach((v, i) => changes.push([length + i, undefined, enc(v)]));
      else if (method === 'pop') { if (length) changes.push([length - 1, enc(last), undefined]); }
      else for (let i = 0; i < Math.max(before.length, raw.length); i++) {
        if (!Object.is(before[i], raw[i]) || i >= raw.length || i >= before.length) changes.push([i, enc(before[i]), enc(raw[i])]);
      }
      this.count += Math.max(0, raw.length - length);
      if (this.count > VALUES_MAX) this.fail(tooBig().message);
      this.call(raw, method, changes, born);
      if (result === raw) return wrap(raw);
      return method === 'splice' ? result.map(wrap) : wrap(result);
    };
  }

  collectionTraps() {
    const rec = this;
    const { wrap, unwrap } = this;
    function* iterate(raw, mode) {
      for (const [k, v] of raw.entries()) {
        rec.access('get', raw, k, v, v);
        yield mode === 'keys' ? wrap(k) : mode === 'values' ? wrap(v) : [wrap(k), wrap(v)];
      }
    }
    const methods = (raw, self) => {
      const isMap = raw instanceof Map;
      return {
        get: isMap && ((k) => { k = unwrap(k); const v = raw.get(k); rec.access('get', raw, k, v, v); return wrap(v); }),
        set: isMap && ((k, v) => {
          k = unwrap(k); v = unwrap(v);
          const path = rec.childPath(rec.ids.get(raw), k, 'map');
          const born = [...rec.register(k, path), ...rec.register(v, path)];
          rec.expect(raw, k);
          const before = raw.get(k);
          raw.set(k, v);
          rec.access('set', raw, k, before, v, born);
          return self;
        }),
        add: !isMap && ((v) => {
          v = unwrap(v);
          const born = rec.register(v, `${rec.paths.get(rec.ids.get(raw))}{}`);
          const before = raw.has(v) ? v : undefined;
          raw.add(v);
          rec.access('set', raw, v, before, v, born);
          return self;
        }),
        has: (k) => { k = unwrap(k); const found = raw.has(k); rec.access('get', raw, k, found, found); return found; },
        delete: (k) => {
          k = unwrap(k);
          if (!raw.has(k)) return false;
          const before = isMap ? raw.get(k) : k;
          raw.delete(k);
          rec.access('delete', raw, k, before, undefined);
          return true;
        },
        clear: () => { raw.clear(); rec.call(raw, 'clear', []); },
        forEach: (cb, thisArg) => { for (const [k, v] of iterate(raw, 'entries')) cb.call(thisArg, v, k, self); },
        entries: () => iterate(raw, 'entries'),
        keys: () => iterate(raw, 'keys'),
        values: () => iterate(raw, 'values'),
        [Symbol.iterator]: () => iterate(raw, isMap ? 'entries' : 'values'),
      };
    };
    return {
      get: (raw, key, self) => {
        if (key === 'size') return raw.size;
        const own = methods(raw, self);
        if (Object.hasOwn(own, key) && own[key]) return own[key];
        const value = Reflect.get(raw, key);
        return typeof value === 'function' ? value.bind(raw) : value;
      },
    };
  }

  // Catches writes made through a plain reference and never read again.
  verify() {
    for (const [raw, id, kind] of this.raws) {
      const node = this.live.nodes.get(id);
      if (!node) continue;
      const sig = (list) => list.map(([k, v]) => `${token(k)}=${token(v)}`);
      const want = sig(entriesOf(raw, kind).map(([k, v]) => [this.encode(k), this.encode(v)]));
      // Array.from, not map: a hole in the replayed array still counts as a slot.
      const have = new Set(sig(kind === 'array' ? Array.from(node.items, (v, i) => [i, v]) : [...node.items.values()]));
      if (want.length !== have.size || want.some((s) => !have.has(s))) throw new TraceError(this.unseen(id));
    }
  }
}

const asKey = (raw, key) => Array.isArray(raw) && isIndex(key) ? Number(key) : key;

// ---------- replay ----------

function makeNode({ id, type, entries }) {
  const items = type === 'array' ? entries.map(([, v]) => v) : new Map(entries.map(([k, v]) => [token(k), [k, v]]));
  return { id, type, items };
}

function fork(state) {
  return { nodes: new Map(state.nodes), roots: state.roots.slice(), marks: new Map(state.marks), note: state.note, owned: new Set() };
}

// Copy-on-write: a node is copied the first time a forked state changes it.
function own(state, id) {
  let node = state.nodes.get(id);
  if (!state.owned.has(id)) {
    node = { ...node, items: node.type === 'array' ? node.items.slice() : new Map(node.items) };
    state.nodes.set(id, node);
    state.owned.add(id);
  }
  return node;
}

function apply(state, step) {
  for (const born of step.born ?? []) {
    state.nodes.set(born.id, makeNode(born));
    state.owned.add(born.id);
  }
  switch (step.op) {
    case 'note': state.note = step.text; break;
    case 'mark':
      if (step.value === undefined) state.marks.delete(step.name);
      else state.marks.set(step.name, { value: step.value, target: step.target });
      break;
    case 'watch': {
      // Every array watched under this name is kept, so earlier calls stay reachable.
      const at = state.roots.findIndex((r) => r.name === step.name);
      const earlier = at < 0 ? [] : state.roots[at].ids ?? [state.roots[at].value.$ref];
      const ids = earlier.includes(step.id) ? earlier : [...earlier.slice(1 - WATCHED_MAX), step.id];
      state.roots[at < 0 ? state.roots.length : at] = { name: step.name, value: { $ref: step.id }, ids };
      break;
    }
    case 'set': {
      const node = own(state, step.id);
      if (node.type !== 'array') node.items.set(token(step.key), [step.key, step.after]);
      else if (step.key === 'length') node.items.length = step.after;
      else node.items[step.key] = step.after;
      break;
    }
    case 'delete': {
      const node = own(state, step.id);
      if (node.type === 'array') node.items[step.key] = undefined;
      else node.items.delete(token(step.key));
      break;
    }
    case 'call': {
      const node = own(state, step.id);
      if (step.method === 'clear') node.items.clear();
      else {
        for (const [i, , after] of step.changes) node.items[i] = after;
        node.items.length = step.length;
      }
      break;
    }
  }
}

/**
 * Returns at(k): the state after the first k steps. Checkpoints are built lazily, so a
 * seek costs at most checkpointEvery steps. Returned states share nodes: do not mutate them.
 */
export function replayer(initial, steps, { checkpointEvery = 500 } = {}) {
  const start = { nodes: new Map(initial.nodes.map((n) => [n.id, makeNode(n)])), roots: initial.roots, marks: new Map(), note: null };
  const checkpoints = [start];
  return (k) => {
    k = Math.max(0, Math.min(steps.length, Math.trunc(k) || 0));
    const nearest = Number.isFinite(checkpointEvery) ? Math.floor(k / checkpointEvery) : 0;
    while (checkpoints.length <= nearest) {
      const i = checkpoints.length - 1;
      const next = fork(checkpoints[i]);
      for (let j = i * checkpointEvery; j < (i + 1) * checkpointEvery; j++) apply(next, steps[j]);
      checkpoints.push(next);
    }
    const state = fork(checkpoints[nearest]);
    for (let j = nearest ? nearest * checkpointEvery : 0; j < k; j++) apply(state, steps[j]);
    return state;
  };
}

/** Calls visit(state, step) after each step on one state that is updated in place. */
export function walk(initial, steps, visit) {
  const state = fork(replayer(initial, [])(0));
  for (const step of steps) {
    apply(state, step);
    visit(state, step);
  }
}

/** If step k (1-based) completes an exchange of two array slots, returns their indexes. */
export function findSwap(steps, k) {
  const s = steps[k - 1];
  if (s?.op !== 'set' || typeof s.key !== 'number' || token(s.before) === token(s.after)) return null;
  for (let i = k - 2; i >= 0 && i >= k - 8; i--) {
    const p = steps[i];
    if (p.op === 'get' || p.op === 'note' || p.op === 'mark') continue;
    const pairs = p.op === 'set' && p.id === s.id && p.key !== s.key && token(p.after) === token(s.before) && token(p.before) === token(s.after);
    return pairs ? [p.key, s.key] : null;
  }
  return null;
}

// ---------- entry points ----------

function paramNames(fn) {
  const src = String(fn);
  const list = src.match(/^[^(=]*\(([^)]*)\)/)?.[1] ?? src.match(/^\s*(?:async\s+)?([\w$]+)\s*=>/)?.[1] ?? '';
  return list.split(',').map((p) => p.split('=')[0].trim());
}

export function traceWith({ checkpointEvery } = {}, fn, ...args) {
  if (typeof fn !== 'function') throw new TraceError('trace needs a function.');
  if (/Generator/.test(fn.constructor.name)) throw new TraceError('Cannot trace a generator function: its body runs after the trace ends.');
  if (fn.constructor.name === 'AsyncFunction') throw new TraceError('async functions are not supported.');
  const rec = new Recorder();
  const names = paramNames(fn);
  const copies = clone(args);
  const born = [], roots = [];
  copies.forEach((arg, i) => {
    const name = /^[A-Za-z_$][\w$]*$/.test(names[i] ?? '') ? names[i] : `arg${i}`;
    born.push(...rec.register(arg, name));
    roots.push({ name, value: rec.encode(arg) });
  });
  const initial = { nodes: born, roots };
  rec.live = replayer(initial, [])(0);
  if (fn.traceSource) rec.lineNow = lineReader(fn.lineOffset);

  const outer = current;
  const limit = Error.stackTraceLimit;
  current = rec;
  Error.stackTraceLimit = 30;
  let result;
  try {
    result = fn(...copies.map(rec.wrap));
    if (typeof result?.then === 'function') throw new TraceError('async functions are not supported.');
  } catch (error) {
    if (!isPrivate(error)) throw error;
    const refused = refuse('a class with private fields');
    refused.stack = error.stack;
    throw refused;
  } finally {
    current = outer;
    rec.done = true;
    Error.stackTraceLimit = limit;
  }
  if (rec.failure) throw rec.failure;
  rec.verify();

  result = rec.clean(result);
  return { initial, steps: rec.steps, result, source: fn.traceSource, snapshot: replayer(initial, rec.steps, { checkpointEvery }) };
}

export const trace = (fn, ...args) => traceWith({}, fn, ...args);

trace.note = (text) => {
  const rec = current;
  if (!rec) return;
  rec.quiet = true;
  try { text = String(text); } finally { rec.quiet = false; }
  rec.record({ op: 'note', text });
};

/** Names a pointer: an index, a traced object, a [row, col] cell or null. Omit value to remove it. */
trace.mark = (name, value, target) => {
  const rec = current;
  if (!rec) return;
  const step = { op: 'mark', name: String(name) };
  value = rec.unwrap(value);
  if (Array.isArray(value) && value.length === 2 && value.every(Number.isFinite)) step.value = [...value];
  else if (value !== undefined) {
    const born = rec.register(value, step.name);
    if (born.length) step.born = born;
    step.value = rec.encode(value);
  }
  if (target !== undefined) step.target = rec.encode(target)?.$ref;
  rec.record(step);
};

/** Makes a local variable visible. Use the returned value in place of the original. */
trace.watch = (name, value) => {
  const rec = current;
  if (!rec) return value;
  const born = rec.register(value, String(name));
  const id = rec.ids.get(rec.unwrap(value));
  if (!id) throw new TraceError(`trace.watch("${name}") needs an array, object, Map or Set.`);
  rec.record({ op: 'watch', name: String(name), id, born });
  return rec.wrap(rec.unwrap(value));
};

// ---------- source with line numbers ----------

const evaluate = (source, api) => new Function('trace', `return (\n${source}\n)\n//# sourceURL=${SOURCE_NAME}`)(api);
const reportedLine = (stack) => Number(stack?.match(new RegExp(`${SOURCE_NAME.replace('.', '\\.')}:(\\d+):\\d+`))?.[1]) || 0;
const lineReader = (offset) => () => {
  const line = reportedLine(new Error().stack) - offset;
  return line > 0 ? line : undefined;
};

/** Builds a function from source text so that its steps carry line numbers into that text. */
export function compile(source) {
  const fn = evaluate(source, trace);
  if (typeof fn !== 'function') throw new TraceError('The source must be a single function.');
  fn.traceSource = source;
  fn.lineOffset = reportedLine(evaluate('new Error().stack', trace)) - 1;
  return fn;
}

const isPrivate = (error) => error instanceof TypeError && /private (member|field|name|method)/i.test(error.message);

/** A message for whoever wrote the traced function, with the line in its source when the stack has one. */
export function explain(error, fn) {
  let said;
  try {
    said = error instanceof Error ? `${error.name}: ${error.message}` : `Thrown: ${String(error)}`;
  } catch {
    said = 'Thrown: a value that cannot be printed';
  }
  if (!fn && error instanceof SyntaxError) return `${said}. Paste one function; put helpers inside it.`;
  const line = fn?.traceSource && reportedLine(error?.stack) - fn.lineOffset;
  return line > 0 ? `${said} (line ${line})` : said;
}
