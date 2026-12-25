---
name: trace-theater
description: Records a real run of a JavaScript function and plays it back as a textbook figure that can be scrubbed step by step, with arrays, grids, sets, maps, linked lists, trees and graphs. Use when the user wants to visualize an algorithm, step through what a function does, animate a sort, show how data changes as code runs, explain an algorithm visually, or let readers paste their own code and watch it.
---

# Trace theater

`assets/` holds the finished tool: plain ES modules, no dependencies, no build. Copy the whole folder into the project and change it there. Don't hand-write animation frames or rewrite the recorder: the pictures are true because they come from a run, and the recorder's traps below are easy to reintroduce.

The paste panel ("Trace your own") is **not a sandbox**. Pasted code can use the network and the origin's storage; the worker and its 3 s stop only end endless loops. Never host it on an origin that holds anything of value, keep the page's warning beside the button, and delete the form if the page only needs fixed figures.

## Use it

Serve the folder over http (`python3 -m http.server`) and open `index.html`; modules and the worker do not load from `file://`. For one figure in another page, the page needs `theater.css`, `trace.js`, `player.js` and `views/`:

```html
<link rel="stylesheet" href="theater.css">
<div id="stage"></div>
<script type="module">
  import { compile, trace } from './trace.js';
  import { createPlayer } from './player.js';
  function bubble(a) { /* plain code, with trace.mark and trace.note */ }
  createPlayer(document.querySelector('#stage'), trace(compile(bubble.toString()), [5, 1, 4, 2]));
</script>
```

The calls, view rules, limits and what cannot be traced are in [references/api.md](references/api.md). Read it before writing a function to trace. `theater.css` carries its own colour and font tokens, so nothing else is needed.

## Keep when changing it

The recorder rules come from bugs an independent reviewer found while all 31 tests of the time passed.

| Rule | Why |
| --- | --- |
| A panel resolves its array from the state's watched names at every render (`currentId` in `views/index.js`). | Watching a name again, as recursion does, left the panel on the first array, showing stale data. |
| `clone()` copies property descriptors and keeps symbol keys, holes, frozen and sealed state, subclasses and `__proto__` keys; what it cannot copy it refuses by name. | Copying by assignment made the traced run return a different answer from the plain run. |
| Replies from the worker come over a private `MessageChannel` port bound before the pasted code compiles; `checkTrace` in `run.js` requires numeric ids and bounded sizes; values are escaped with `esc`. | A pasted function posted a forged trace whose node id ran script in the page. |
| `verify()` walks replayed arrays with `Array.from`, and only own data fields are recorded, not setters. | Legal writes (`d[3] = 2`, prototype setters) threw "cannot see". |
| Every read and write first compares the object with the recorded history (`expect`). | A local written after it was stored gave a diagram that silently disagreed with the run. |
| Frozen or read-only objects holding objects are refused with a `TraceError`. | A Proxy cannot wrap them; the user got a raw Proxy error. |
| Proxies are removed from Map keys as well as values, inside the run and from the result; array searches compare the real objects. | `key !== value` for the same object, and `indexOf` returned -1. |
| `mark` and `note` record no reads of their own. | Labelling a step added steps to it. |
| A Map of Maps is drawn as boxes (`B: 4, C: 1`), not a graph. | As a graph it showed unnamed nodes and no weights. |

The look, after a design pass with the unslop skill:

- Vermilion (`--accent`) belongs to the recorded operation. A solid fill or tall minimap tick means a write. A read gets only a pale wash and outline, and so does the current source line. Don't use it for decoration.
- Italics are for names taken from the code (variables, pointers, field keys), nothing else.
- DOM order is drawing, note, controls, source, so a phone and a screen reader meet the picture first. Wide screens move the source beside it with CSS only.
- A wide SVG scrolls sideways and never scales below one pixel per unit, so labels stay at 11px or more.

After restyling or adding a page, run the unslop skill on it in polish mode.

## Check it

From the copied folder:

```
node --test test/*.test.js
```

### Needs

The browser tests need Playwright with Chromium, and axe-core:

```
npm install --no-save playwright@1.66.1 axe-core@4.14.1
npx playwright install chromium
```

Without them, run the other four test files by name.

- Keep the property test ("every snapshot equals a direct replay and the real state" in `test/trace.test.js`): scrubbing is only right if `snapshot(k)` equals a full replay. It covers arrays, one object and one Set; extend its random operations when you add a recorded operation.
- A changed recorder also needs "B2: showcase functions give equal results traced and plain".
- Passing tests are not enough. Break the logic you touched in a scratch copy and see a test fail. Each of these is caught by the Node tests: drop `own()`'s copy on write; share `marks` in `fork`; remove the `expect` call for reads; copy by assignment in `clone`; keep proxied Map keys; `items.map` in `verify()`; return `panel.id` from `currentId`; accept non-numeric `$ref` in `checkTrace`. The private port is only checked by the browser tests.
- Look at it in both colour schemes and at 400px wide, and step through a swap.
- Call the old player's `pause()` before `createPlayer` on the same element, or its timer keeps drawing into the new one.

Only Chromium has been tested, and no real screen reader. The endless-loop test has a time limit (under 2 s for a 0.5 s stop, set on headless Chromium on an M4 Pro) and could fail on a loaded machine.
