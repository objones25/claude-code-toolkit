# compose, setProse and their options

```js
import { compose, setProse } from './compositor.js';

await document.fonts.ready;
const setting = compose(element, options);   // one block element
const { set, skipped } = await setProse(elements, options);   // waits for the fonts itself
```

`compose` returns `{ report, set(), destroy() }`. `set()` sets again, for example after a font-family
change. `destroy()` puts the original DOM back. Composing an element again replaces its earlier setting.
The element must hold only text, `<br>` and inline elements, and have a width of its own (a block, not
shrink-to-fit). `text-indent`, padding, and inline padding such as around `<code>` are honoured.

It sets again, 100 ms debounced, when the width changes, a font finishes loading, the element's font
changes size or its text is edited, and fires `compositor:set` (bubbles) each time.

## Options

| Option | Default | Meaning |
| --- | --- | --- |
| `mode` | `'justify'` (`setProse`: `'auto'`) | `justify`, `ragged`, `balance` or `auto` |
| `hyphenate` | `true` | British patterns where `lang` is `en-GB`, American for any other `en` |
| `protrusion` | `true` | Hang punctuation and round letters into the margins |
| `expansion` | `0.02` | Largest letter-spacing, as a fraction of a line's glyph width; `0` turns it off |
| `minLastChars` | `12` | Fewest characters on a paragraph's last line (spaces not counted) |
| `looseness` | `0` | Ask for this many lines more or fewer than the best setting |
| `tolerance` | `10` | Largest stretch ratio tried before giving up on limits |
| `riverDemerits` | `200000` | Price of a space that sits under two others; `0` turns river avoidance off |

The other costs, including the four that shape a rag, are in `DEFAULTS` in `linebreak.js`.

## report

`{ mode, lines, broken, uneven, demerits, rivers, hyphens, tracked, overfull, ratios }`, or `{ mode }`
for `balance`, or `null` while the element is hidden, detached or narrower than 5 em.

- `broken` counts lines the browser broke somewhere other than planned. It should be 0.
- `uneven` lists lines (from 0) whose height differs from `line-height` by more than 1 px, usually a
  superscript. The page's CSS is left alone. With `line-height: normal` the median line is the measure.

## What setProse leaves alone

Each is listed in `skipped` as `{ element, reason }`:

| Left alone | `reason` |
| --- | --- |
| Inside `[data-compositor="off"]` | `opted out` |
| `<address>`, or a class or `rel` with `byline`, `dateline`, `author`, `kicker`, `credit` or `meta` as a whole name or a `-`/`_` part | `byline` |
| Right-to-left, the element or anything in it | `right-to-left` |
| `white-space: pre`, `pre-wrap`, `pre-line`, `break-spaces` | `preformatted` |
| `text-transform`, on the element or anything in it | `text-transform` |
| A monospace font | `monospace` |
| `text-align` `left`, `right`, `center` or `end`, unless it is to be balanced | `aligned by the author` |
| An image or other non-inline content inside | the error message |

`setProse` cannot tell an author's `text-align: start` from the initial value, so it sets those. An
element narrower than 5 em (screen-reader text) is returned in `set` but not touched until it has room.

## Other exports

- `readLines(element)` returns the lines as the browser drew them, native or composed:
  `{ gaps, ratio, hyphenated, top, bottom }`.
- `summarize(paragraphs)` totals them: `{ lines, rivers, hyphens, worstStretch, worstSqueeze,
  looseLines, demerits }`.
- `Unsupported` is what `compose` throws for content it cannot measure.
- `linebreak.js` (`breakLines`, `setParagraph`, `findRivers`, `evaluate`), `items.js` (`buildItems`) and
  `hyphen.js` run in Node without a DOM.
