# Trace theater API

## Tracing

`trace(fn, ...args)` returns `{initial, steps, result, snapshot(k)}` and leaves the caller's arguments unchanged. The same object passed twice stays one object.

`compile(source)` builds the function from its text, which gives the source panel and current-line highlight. It cannot see imports or outer variables, and the source must be a single function, so write helpers inside it. `explain(error, fn)` turns a thrown error into one line with the line number.

`createPlayer(element, data, {views, start, label})`: `start` is the step shown first. With focus, left and right step, Home and End jump, space plays.

| Call inside the function | Effect |
| --- | --- |
| `trace.note('text')` | Caption from this step on |
| `trace.mark('i', 3)` | Pointer under index 3 of the first bars or cells view; a third argument picks another array |
| `trace.mark('cur', node)` | Pointer under a node of a linked structure |
| `trace.mark('at', [r, c], grid)` | Outlines a grid cell |
| `trace.mark('prev', null)` | Listed as `prev = ∅`; a string value is listed too |
| `trace.mark('i')` | Removes the mark; marks otherwise stay, even after their function returns |
| `const q = trace.watch('queue', [])` | Traces a local array, object, Map or Set; use the returned value |

- Watching a name again shows the newest, with a menu for earlier ones.
- Marks named `lo` and `hi` fade the cells outside that range.
- A number is always read as an index. Pass a counter as a string.

## Views

One per argument and watched value, chosen from its shape. Override by name with `views: {queue: 'cells', memo: 'hidden'}`.

| Value | View |
| --- | --- |
| Array of finite numbers | `bars` |
| Array of equal-length arrays with no objects inside | `grid` (`'#'` is a wall) |
| Other arrays, and ones that stay empty | `cells` |
| Objects referencing objects or Maps, Maps referencing objects | `graph`, shared by all of them |
| Map of Maps, other objects and Maps | `boxes` |
| Set | `chips` |

An array is judged by its starting contents, or its final ones if it starts empty. A queue of `[row, col]` pairs that starts non-empty looks like a grid and needs `'cells'`. A graph is a row when no node links to more than one other, a tree for `left`/`right`/`children` shapes, otherwise a circle.

## Refused by name

An object with its own getter or setter, a subclass of `Map` or `Set`, a class with private fields, a frozen or read-only object that holds objects (also if frozen during the run), typed arrays, `WeakMap`, promises and other built-ins, generator and async functions.

## Limits

- Proxies do not see local variables: use `mark` and `watch`.
- An object made inside the function is traced once stored in traced data, and only through that data. Writing to it through your own local afterwards throws; `watch` it. A linked list built with a `tail` variable is the usual case.
- Such a local is not `===` to what is read back. `indexOf`, `includes`, `lastIndexOf`, `Set.has` and `Map.get` still find it.
- 50,000 steps, 100,000 stored values, 5,000,000 slots compared by shifting, splicing or sorting; past any of them `trace` throws.
- A panel draws at most 200 items (40 by 40 for a grid) and says how many it left out.
- Reading `length`, `Object.keys` and `in` are not steps.
- Changes to a `Date` or `RegExp`, and non-enumerable or symbol-keyed properties, are not drawn.
- Destructured parameters show as `arg0`, `arg1`.
- The paste panel takes JSON arguments only, so no Map, Set or shared objects.
