---
name: riso-press
description: Turns a picture, a poster or a live HTML or SVG element into a convincing risograph print in 2 to 4 spot inks, with halftone dots or grain, overprint and press faults. Use when the user wants something to look like a risograph print, asks for a riso effect, a two-colour or duotone print look, a halftone, or to print an image in spot inks, or wants a gig poster or zine style treatment of a page.
---

# Riso press

`assets/` is the finished tool: a dependency-free JS module (`riso.js`, with `riso-worker.js` and `riso-element.js`), a proof-sheet page (`index.html`) and a poster demo (`poster.html`). Copy the whole folder into the project and use or restyle it there. Don't write a new halftone filter: a CSS blend or a threshold pattern has no ink separation and looks like a filter.

Offer it where the print look serves the work (a poster, a cover, a zine page, an image treatment). An effect with no point is not wanted.

## What made it work

- **Separation is solved, not mapped.** Each ink is a multiply filter in linear light. Per colour, box-constrained Levenberg-Marquardt finds coverages whose overprint is closest in OKLab, lightness weighted 1.5x so the drawing survives when the hue cannot. One lookup table per ink set (17 steps per channel, 13 for four inks), interpolated per pixel, so solving costs about 50 ms once.
- **Mean colour error alone picks bad inks.** On the citrus sample it chose sunflower and black: the lowest ΔE, and the limes and oranges collapsed into one hue. `suggestInks` scores `ΔE + 0.15 * hueLoss`, where hueLoss measures how much the print closes up the angles between the image's main hues. Keep the term.
- **Three inks by default on the page.** On the citrus sample, yellow, pink and blue keeps every hue; the best two-ink pair looks washed out. Two inks suit drawings, posters and images with one or two hues.
- **The faults make it a print:** misregistration, uneven stencil dots, edge starving, pinholes, soft drum streaks, paper tooth. All are seeded, so a seed reproduces a pull.
- **Ink hex values are community values** (stencil.wiki), not RISO's official chart and not measured solids. Say so to the user, and never offer the output as a colour proof. Sources: [references/sources.md](references/sources.md).

## Use it

Serve the copied folder, because module imports fail from `file://`: `python3 -m http.server 4173`, then open `/` or `/poster.html`.

```js
import { printRiso, printRisoAsync, loadSource } from './riso.js';
const image = await loadSource('photo.jpg'); // URL, File, SVG element or SVG markup
document.body.append(await printRisoAsync(image, { inks: ['fluorescent-pink', 'blue'], seed: 7 }));
```

| Call | Effect |
| --- | --- |
| `printRiso(source, options)` | A new canvas, on the calling thread |
| `printRisoAsync(source, options, { signal })` | Same pixels from a worker; big sheets use two |
| `loadSource(input)`, `readPixels(source, maxSide_px)` | An image element; `ImageData` |
| `suggestInks(imageData, 2 to 4, { candidates, paper, opacity, toneMap })` | Best three sets: `{ inks, score, deltaE, hueLoss }`, inks in print order |
| `runInWorker(task, args, { signal })` | `printPixels`, `reconstructionError` or `suggestInks` in the worker |
| `separate`, `predict`, `targetColor`, `deltaE`, `reconstructionError` | The colour model, for tests and reports |
| `printElement(el, { animate, pixelRatio, signal, ...options })` (from `riso-element.js`) | Prints an HTML element or `<svg>` where it stands: `{ canvas, played, restore() }` |
| `INKS` (27), `PAPERS`, `DEFAULTS` | Every option and its default, with comments |

Options that matter most: `inks` (2 to 4 ids), `paper` (a `PAPERS` key or `#rrggbb`), `screen` (`'am'` dots or `'grain'`), `pitch_px`, `seed`, `toneMap`, `plate` (one drum's black master), `margin_px`. Bad values throw.

## printElement

It draws a copy of the element, prints that, and lays the canvas behind the live element, whose text stays selectable and in the accessibility tree.

- Glyphs are hidden with `-webkit-text-fill-color`, **not** `color: transparent`. `color` feeds `currentColor`, so hiding with it erased focus rings and any form text that inherits its colour.
- `input`, `textarea` and `select` stay live and are left out of the print. With forced colours on, the print is hidden.
- It throws on `img`, `video`, `canvas`, `iframe`, `::before` or `::after`, and cross-origin web fonts (Google Fonts). Serve fonts yourself, as `poster.html` does.
- Hide a wrapper while it works, never the element: the copy takes the element's styles, and `opacity: 0` prints blank.
- For designs drawn in the ink colours, set `toneMap: 0`, or the shadow lift turns a solid overprint into dots. Keep essential small type out of light inks and off tints.
- The print does not follow resizes: `restore()` and press again.

## Keep when changing it

- **Worker queue:** aborting a running job terminates the worker (the only way to stop a loop), and the next job starts a new one. Anything that can throw between taking a job and posting it must reject that job and pump the next: one uncloneable option once hung every later call.
- **Split rendering:** the nested helper must say hello and acknowledge the job before the parent computes. A nested worker gets nothing while its owner is busy, so without this the halves ran one after the other.
- **Pixel loops in tests:** read `getImageData` once into a variable. Reading it per byte hung the suite.
- **Speed.** On an M4 Pro in headless Chromium at load average 7 to 13, a 2000x1500 four-ink first render took 348 to 394 ms on the calling thread (limit 500) and typically 240 to 250 ms through a fresh worker (limit 450). Bursts of other browser work have pushed the worker past 600 ms and failed the test, so look at what else is running before blaming a change.
- **What keeps it fast:** `lookupInto` and `blend` are separate so each stays under V8's size limit for inlining; the press composites a row one drum at a time; the solver writes its matrix products out. Measure any new per-pixel work, and check that pixels are unchanged when the change is meant to be speed only.
- **`theme.css`** is the few lines of the atelier riso theme the page uses, copied in so the folder stands alone.

Model, limits and measured error: [references/model.md](references/model.md).

## Check it

Needs Node (run with 24), Python 3 and, for the browser tests:

```sh
npm install                      # playwright 1.66.1, axe-core 4.14.1
npx playwright install chromium
npm test                         # node tests, then Chromium tests
python3 -I test/mutants.py       # breaks key behaviour one piece at a time; every line must say "dies"
```

Passing tests were not enough: an independent reviewer, given the code and not the builder's account, found a hung queue, a stuck page, invisible focus rings and tests that passed with the behaviour removed. After a real change, get such a review, and add a mutant for the behaviour you added.

Then look: open both pages at desktop and phone width and view the prints at full size. Run the unslop skill in polish mode on a finished page. Only Chromium was tested, and no real screen reader.
