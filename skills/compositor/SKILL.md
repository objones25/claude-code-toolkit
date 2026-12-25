---
name: compositor
description: Sets web text the way a book is set, with Knuth-Plass line breaking, TeX hyphenation, hanging punctuation, fewer rivers, ragged-right for standfirsts and clean copy and find-in-page. Use when the user wants better justified text, to fix rivers in their text, book-quality typography, hyphenation, hanging punctuation, Knuth-Plass, or to make an article set like a book.
---

# Compositor

`assets/` holds a finished typesetter: plain ES modules, no dependencies, no build. Copy it into the project and call it. Don't write a new line breaker.

```html
<script type="module">
  import { setProse } from './compositor.js';
  await setProse(document.querySelectorAll('article h1, article p'));
</script>
```

| Call | Effect |
| --- | --- |
| `await setProse(elements, options)` | Sets many, picking a mode for each. Returns `{ set, skipped }`, each skip with its reason |
| `compose(element, options)` | Sets one block element. Returns `{ report, set(), destroy() }` |
| `mode` option | `'auto'`, `'justify'`, `'ragged'` or `'balance'` (`compose` defaults to `'justify'`) |
| `handle.destroy()` | Puts the original DOM back |
| `readLines(element)`, `summarize(paragraphs)` | Measure lines, rivers and looseness, native or set |

The other options, the report and the skip rules are in `references/api.md`. Sources, departures from the paper and measured trade-offs are in `references/research.md`.

## Contents

- Use it
- Which mode, and why
- What makes it work
- Traps already hit
- What it measures
- Check it
- Needs
- Limits

## Use it

1. Copy `assets/` into a folder of its own, for example `vendor/compositor/`, with its `package.json` and `licences/`. The page needs the seven modules `compositor.js`, `items.js`, `linebreak.js`, `hyphen.js`, `protrusion.js`, `patterns-en-us.js` and `patterns-en-gb.js`. The pattern files keep their licence headers; don't strip or minify them away.
2. Set `lang` on the text. It picks British or American hyphenation, and other languages are not hyphenated.
3. Call `setProse` on headings and paragraphs, or `compose` on one element.
4. Read `report.broken` for each. Anything above 0 means the browser broke a line elsewhere than planned.

`index.html` with `demo.js` is a spread that sets one text natively and with compositor, with live counts and a river overlay. Serve the folder (`python3 -m http.server`), because modules don't load from `file://`. It carries its own CSS (nothing from the `atelier` skill) and loads EB Garamond from Google Fonts. Run the `unslop` skill on any finished page, in polish mode.

## Which mode, and why

`auto` (the `setProse` default) decides in this order:

1. `h1` to `h6`: `balance`.
2. A class matching `standfirst`, `dek`, `lede` or `subtitle`: `ragged`, at any size.
3. Type over 1.25 times the body's, or a measure under about 30 characters: `ragged`.
4. Anything else: `justify`.

**Never justify a standfirst.** Large type on a short measure has few word spaces per line, so they open visibly. It was justified at first and read as a mistake. The class rule exists because on a phone the dek shrinks below the 1.25 ratio and size alone misses it.

**`balance` is only CSS `text-wrap: balance`.** A total-fit balancer was written and tested: it chose the same breaks as CSS in all 66 cases (6 headlines at 11 widths), so it was deleted. Don't rebuild it. Pricing short words at line ends harder would have differed (4 such ends instead of 11, lines about 10% less equal).

## What makes it work

Keep these when changing it.

- **The browser still breaks the lines.** Each justified line is filled so nothing more fits; a ragged line is held by an empty 1 px float taking the leftover width; a break inside a word is a soft hyphen (U+00AD). Words are never split into boxes, so find-in-page matches them and the accessibility tree reads them whole. A `copy` handler removes the soft hyphens and stands aside when the page's own handler took the event.
- **Rivers are priced inside the breaker.** Each space carries how deep the column of spaces above it is, and depth 3 costs demerits. This replaced setting, penalising and re-setting: on a 1000-word paragraph, 5 rivers against 27, in less than half the time.
- **Spaces keep four fifths of their width, 3 letters before a hyphen, 12 characters on the last line.** Together these raise rivers on the demo text from 34 to 43 (native: 159). That was chosen on purpose: "an-/other" and words running together are worse faults. Capping negative tracking does nothing for the latter, since word spacing cancels tracking on the space.
- **Non-breaking spaces are unbreakable glue.** CSS `word-spacing` stretches them like any space. Treated as part of a word, lines overflowed.
- **Letter-spaced lines name `liga` and `clig` in `font-feature-settings`.** Chromium drops ligatures from spaced text otherwise, and "fine" prints with a loose f and i. A ligature takes one letter-space, not one per letter.
- **It lives with the page.** It takes back only the style properties it wrote, and only where the page has not changed them since. A MutationObserver follows text edits, including ones made to a text node the page held from before. A removed element is restored and released. The reader's selection survives a re-set.

## Traps already hit

Each of these passed the tests of its day.

| Fault | Why the tests missed it |
| --- | --- |
| A break was allowed at the finishing glue: empty last line, and the real last line justified. 130 of 2000 random paragraphs with no minimum last line. | The brute-force comparison listed breakpoints with `i < items.length - 2`, skipping the very one. A brute force must enumerate every break the code allows, from the code's own rule. |
| Re-setting wrote back the saved `style` attribute, so a paragraph the page had hidden came back. | No test changed a style after composing. |
| `report.broken` skipped overfull and last lines; `broken = 0` passed everything. | Nothing asserted it could be above 0. |
| `destroy()` cleanups could each be deleted with no failure. | No test did anything after destroying. |
| Looseness pruned across line counts and missed them. | Only one hand-made case. |

An independent reviewer given the code, not the builder's conclusions, found all of these after every test passed. Get one after any real change.

Two Chromium behaviours the code works around: a `Range` over the letter after a soft hyphen also returns the hyphen's rectangle on the line above; an empty spacer with a negative margin stays on the previous line, so left hanging is a margin on the text's own span.

## What it measures

Headless Chromium on an M4 Pro, EB Garamond 18 px.

- Justified demo text at 260, 300, 360, 420 and 500 px: 43 rivers against 159 native; loosest line 1.36 to 2.67 against 3.82 to 20.69 (1 is comfortable).
- Ragged against Chromium's own rag, 200 to 600 px, on text the prices were not tuned on. Mean squared shortfall / measure: Emerson 0.0074 against 0.0088, software writing 0.0088 against 0.0106. Lines ending on a short word: 120 against 406, and 18 against 68. Some of the evenness comes from hyphens, which the native rag has none of.
- Time: ten 100-word paragraphs about 16 ms cold; one 1000-word paragraph under 20 ms. The tests allow 50 ms, so a loaded machine can fail them.

## Check it

From the copied folder:

```sh
npm install && npx playwright install chromium
node --test --test-concurrency=1 test/*.test.js
python3 <skill folder>/scripts/mutants.py .
```

The tests take about 20 s. The browser tests load EB Garamond from Google Fonts, so they **need the network**. Run files one at a time: the timing tests fail under load.

After changing the engine, run the mutants: each removes one piece of key logic and must make a test fail. `STALE` means the code moved; update the pattern, don't delete the mutant. Add one for new logic.

Then look at the demo at 300 px and at phone width: no words running together, no river you notice before reading, punctuation hanging at both edges.

## Needs

- Node (tested on 24; older versions not tried), and `npm install`: playwright 1.66.1, axe-core 4.14.1.
- `npx playwright install chromium`.
- Network access for Google Fonts.

## Limits

- Only Chromium was tested, and no real screen reader.
- English hyphenation only. Left to right only. `compose` does not refuse right-to-left or `text-transform` text as `setProse` does.
- `<wbr>`, URL and CJK break points are not modelled; `report.broken` shows it.
- The protrusion table is EB Garamond's. Other fonts get the same fractions, which is approximate.
- A line that starts mid-word does not hang its first letter.
- A font-family change that leaves size and height alike is not noticed; call `set()`.
- `textContent` of a set element holds soft hyphens. Code that reads it should strip U+00AD.
- River avoidance is exact only for pairs of lines. Each paragraph is set alone: no page widows or orphans.
