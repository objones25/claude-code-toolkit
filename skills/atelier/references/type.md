# Type

Files are in `assets/type/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [data-numerals](#data-numerals): `data-numerals.css`, `data-numerals.js`
- [editorial](#editorial): `editorial.css`
- [figure-words](#figure-words): `figure-words.css`, `figure-words.js`
- [fit-headline](#fit-headline): `fit-headline.css`, `fit-headline.js`
- [footnote-pop](#footnote-pop): `footnote-pop.css`, `footnote-pop.js`
- [kinetic-line](#kinetic-line): `kinetic-line.css`, `kinetic-line.js`
- [live-weight](#live-weight): `live-weight.css`, `live-weight.js`
- [type-specimen](#type-specimen): `type-specimen.css`, `type-specimen.js`
- [type-tester](#type-tester): `type-tester.css`, `type-tester.js`

## Using this kit

### Font facts that change what you write
Checked 2026-12-24 in Chromium against the files Google Fonts serves:

- None of the faces tried had oldstyle figures, slashed zero or true small caps, so those CSS properties do nothing or get imitated. Self-host a full font file if the design needs them.
- `tabular-nums` does not work in Fraunces, Instrument Serif or Libre Franklin. Set columns and live values in `--font-mono`.
- A weight can only slide if the font was requested as a range (`wght@300..800`). Single weights step.

| Piece | What it does | Files in `assets/type/<piece>/` |
|---|---|---|
| type-specimen | Measured specimen sheet of any theme | `type-specimen.js`, `.css` |
| fit-headline | One line that fills its container; balanced fluid headings | `fit-headline.js`, `.css` |
| live-weight | Weight follows a live number; hover weight without layout shift | `live-weight.js`, `.css` |
| editorial | Drop cap, small caps, pull quote, captions, sidenotes | `editorial.css` |
| data-numerals | Decimal alignment, units, fractions, figure classes | `data-numerals.js`, `.css` |
| kinetic-line | A sentence that inks in word by word on scroll | `kinetic-line.js`, `.css` |
| figure-words | Words in prose keyed to parts of a figure | `figure-words.js`, `.css` |
| footnote-pop | Footnotes that open beside their marker | `footnote-pop.js`, `.css` |
| type-tester | Try your own words in a loaded face, with size, weight and features | `type-tester.js`, `.css` |

### Install a piece

1. Read the piece's README and copy the files it names.
2. Provide the tokens: include `atelier-foundations/assets/tokens.css` (and a theme), or map the project's variables onto the names the piece reads: `--font-display`, `--font-body`, `--font-mono`, `--weight-display`, `--weight-strong`, `--weight-body`, `--leading`, `--leading-tight`, `--tracking-display`, `--text-xs` to `--text-3xl`, `--ink`, `--ink-2`, `--ink-3`, `--line`, `--line-strong`, `--accent`.
3. Load the fonts. A theme file's first comment has its Google Fonts URL.
4. Look at the result with the real fonts loaded and at a phone width.

### Taste rules

- One display treatment per view: a fitted headline, a drop cap or a kinetic line, not all three.
- Fit short lines only. Two fitted lines in one lockup should differ clearly in size.
- Weight and motion repeat what the number already says. Never make them the only signal.
- Keep running text near 45-90 characters a line; widen margins, not the column.
- Tabular figures for data, proportional figures in sentences.

## data-numerals

Numeral handling for dashboards and reports: a table that lines up decimal points (CSS has no `text-align: "."` that you can rely on), small muted units, built fractions, and tabular or proportional figure classes. Data cells use the mono token, because not every display or body face can set tabular figures.

### Use
Copy `data-numerals.css`, plus `data-numerals.js` for decimal alignment.

```html
<link rel="stylesheet" href="data-numerals.css">
<table class="data-numerals-table" data-align-decimals>
  <thead><tr><th scope="col">Sensor</th><th scope="col">Temperature</th></tr></thead>
  <tbody>
    <tr><td>Freezer B</td><td>-18.4<span class="data-numerals__unit">°C</span></td></tr>
    <tr><td>Incubator</td><td>37.02<span class="data-numerals__unit">°C</span></td></tr>
  </tbody>
</table>
<p>Use <span class="data-numerals__fraction"><sup>3</sup>&#x2044;<sub>4</sub></span> inch ply.</p>
<script src="data-numerals.js"></script>
```

Each number must be the first text in its cell, with any unit in an element after it. After changing values, rewrite the cell's content and call `dataNumerals.align(table)`.

### Knobs
`data-decimal=","` on the table for comma decimals. `--data-numerals-font` (`--font-mono`). Classes: `data-numerals-tabular`, `data-numerals-proportional`, `data-numerals-oldstyle`, `data-numerals-zero`, `data-numerals__unit`, `data-numerals__fraction`. For units and currency from code, use `Intl.NumberFormat` and keep the number as the leading text.

`oldstyle` and `zero` change nothing with the Google Fonts files the themes load (checked 2026-12-24 in Chromium: none of the faces tried had either feature). They work with self-hosted full font files that include `onum` and `zero`.

### Accessibility and motion
If the table can be wider than its container, wrap it in `<div style="overflow-x:auto" tabindex="0" role="region" aria-label="...">` so keyboard users can scroll it. Under 30rem the cells tighten and row names wrap. A normal table; splitting a number into two spans does not change its text. Built fractions are read as superscript, slash, subscript; add words where that would be ambiguous. Nothing animates.

### Source
[MDN font-variant-numeric](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/font-variant-numeric).

## editorial

Long-reading details as one stylesheet: drop cap, small caps for acronyms, a pull quote with its opening mark hung in the margin, numbered figure captions, and sidenotes that sit beside the text when there is room and drop inline when there is not. For articles, incident accounts and annual reports. Not for interface copy or anything scanned.

### Use
Copy `editorial.css`. No script.

```html
<link rel="stylesheet" href="editorial.css">
<article class="editorial">
  <p class="editorial__dropcap">Every autumn a cage at the weir fills with eels, and somebody from <abbr title="Lower Arle Rivers Trust">LART</abbr> counts them.<span class="editorial__ref"></span><span class="editorial__note">The trust has counted here since 1994.</span></p>
  <blockquote class="editorial__quote"><p>You check the scale anyway.</p><footer>Ines Varela, warden</footer></blockquote>
  <figure class="editorial__figure"><img src="weekly.svg" alt="Weekly count, peaking at 41 in week four"><figcaption><b>Figure 1.</b>Eels per week, 2026.</figcaption></figure>
</article>
```

Sidenotes need the article to be at least 50rem wide; give it that room, since the text column itself stays at `--editorial-measure`.

### Knobs
`--editorial-size`, `--editorial-measure` (34em), `--editorial-margin` (13em, sidenote width), `--editorial-gutter` (2.5em), `--editorial-cap-color` (`--accent`: cap, quote marks, note numbers).

### Accessibility and motion
Sidenotes are inline in the source, so they are read where they are cited. The quote marks are generated with empty alternative text. Keep real words in `abbr` in mixed case or capitals; the styling only changes their look. Nothing animates.

### Source
Sidenotes beside the text: [Tufte CSS](https://edwardtufte.github.io/tufte-css/). Measure and line spacing: [Butterick](https://practicaltypography.com/summary-of-key-rules.html).

## figure-words

Words in the prose are keyed to parts of a figure, so the reader never goes to a legend and back. Each key is a colour and a line style, on the word's underline and on the mark. Pointing at or focusing either one thickens it and fades the other lines. Use it for an explanation that walks through a chart or diagram, with four named parts at most; a fifth throws. Do not key every noun.

### Use
Copy `figure-words.js` and `figure-words.css`. Put the same `data-part` on the word and on the mark. A mark is anything with `data-part` inside an `<svg>` or a `[data-figure]` box. Label the lines in the drawing as well, so the key works on paper.

```html
<link rel="stylesheet" href="figure-words.css">
<figure-words>
  <p><span data-part="p95">p95 latency</span> rose while the <span data-part="p50">median</span> held.</p>
  <svg viewBox="0 0 300 80" role="group" aria-label="Latency, 11:00 to 17:00">
    <g data-part="p95" data-label="p95 latency, the solid line, rises from 210 to 376 ms"><path class="figure-words__hit" d="M0 60L150 55L250 15"/><path d="M0 60L150 55L250 15"/></g>
    <g data-part="p50" data-label="Median latency, the dashed line, stays near 93 ms"><path class="figure-words__hit" d="M0 72L250 71"/><path d="M0 72L250 71"/></g>
  </svg>
</figure-words>
<script src="figure-words.js"></script>
```

Give the SVG `role="group"`, not `role="img"`: its marks take focus. `.figure-words__hit` is an optional wide invisible copy of a thin line. The four styles are solid, dashed, dotted and double (dash-dot on lines). Styles for marks cover `path`, `line` and `polyline`; for filled areas add your own pattern.

### Knobs
`--figure-words-dim` (0.35: opacity of the other lines), `--figure-words-mark` (`--accent-soft`: fill behind the active word), `--figure-words-rule` (3px underline). Colours come from `--viz-1` to `--viz-4`.

### Accessibility and motion
Each word is a tab stop described by its mark's `data-label`, so a screen reader hears what the line does. Each mark is a tab stop with the same label. Escape clears the highlight. Words are never dimmed and keep the ink colour. Without script the text and figure read as normal, unkeyed, so keep direct labels in the drawing. The fade is instant under reduced motion. Forced colors keeps the line styles.

### Source
Coloured terms matching the diagram: [Bartosz Ciechanowski, Mechanical Watch](https://ciechanow.ski/mechanical-watch/) and [Red Blob Games, the little things](https://www.redblobgames.com/making-of/little-things/).

## fit-headline

A line of type that fills its container exactly: mastheads, stacked lockups, one-figure cards. Each element is one line, so stack several for a lockup. Not for long headings or anything a reader has to compare across cards, because the size depends on the length of the words; use the `.fit-headline-balance` class for those.

### Use
Copy `fit-headline.js` and `fit-headline.css`.

```html
<link rel="stylesheet" href="fit-headline.css">
<h1><fit-headline>Ferry runs resume</fit-headline></h1>
<fit-headline max="120">412 queued</fit-headline>
<h2 class="fit-headline-balance">A longer heading that balances its lines instead</h2>
<script src="fit-headline.js"></script>
```

### Knobs
Attributes: `max` (px, default 240), `min` (px, default 24; a line that would need less wraps at `min`). CSS: `--fit-headline-font`, `--fit-headline-weight`, `--fit-headline-tracking`, `--fit-headline-leading`. Optical sizing is `auto`, so faces with an `opsz` axis redraw for the fitted size. Without JavaScript the text is a balanced heading sized from the nearest size container or the viewport.

### Accessibility and motion
The text stays ordinary text inside your heading. It refits to the width, so it does not grow with a text-only zoom; page zoom narrows the container and the line follows it. Nothing animates.

### Source
[MDN text-wrap](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/text-wrap) for `balance` and its line limits; [MDN clamp()](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/clamp) for the fallback size.

## footnote-pop

A footnote marker opens its note beside it, so the reader does not jump to the end and back. The end list stays as the record, with its back-links. For long reading with a few notes. If the page has room for margin notes, the sidenotes in `editorial` are better: nothing to open.

### Use
Copy `footnote-pop.js` and `footnote-pop.css`. Write ordinary end notes, mark each reference with `data-footnote` and each back-link with `data-footnote-back` (it is left out of the popover copy).

```html
<link rel="stylesheet" href="footnote-pop.css">
<p>Readings began in 1883.<sup><a data-footnote href="#fn1" id="ref1">1</a></sup></p>
<ol>
  <li id="fn1">The mark was re-cut in 1921. <a data-footnote-back href="#ref1" aria-label="Back to the text, note 1">↩</a></li>
</ol>
<script src="footnote-pop.js"></script>
<script>footnotePop();</script>
```

`footnotePop(root = document)` returns `{ destroy() }`, which puts the links back. A reference to a missing id throws. The note is copied when this runs, so call it after the text is in place.

### Knobs
`--footnote-pop-width` (20rem), `--footnote-pop-color` (`--accent`: markers).

### Accessibility and motion
Each marker becomes a button named "Footnote 1" that reports whether it is expanded. It uses the native `popover` attribute: Enter or Space opens, Escape or a click elsewhere closes, focus stays on the marker and Tab moves into any link in the note. The button keeps the link's id, so the list's back-links still return to it. Without script, or without popover support, the markers stay links to the list. Printing shows the list. Nothing animates.

### Source
Pop-in notes: [Gwern, sidenotes](https://gwern.net/sidenote) and [Tufte CSS](https://edwardtufte.github.io/tufte-css/).

## kinetic-line

One sentence that inks in word by word as the reader scrolls it up the screen. Use it once on a page, for the line you would otherwise set as a pull quote. Not for body text, and not on a line that is already on screen when the page loads near the top of its scroll range.

### Use
Copy `kinetic-line.js` and `kinetic-line.css`.

```html
<link rel="stylesheet" href="kinetic-line.css">
<p data-kinetic>We fixed every one of our <strong>14 mistakes</strong> before breakfast.</p>
<script src="kinetic-line.js"></script>
```

For content added later, call `kineticLine(element)`.

### Knobs
`--kinetic-line-size` (`--text-2xl`), `--kinetic-line-faint` (`--line-strong`, the colour before a word is reached).

### Accessibility and motion
The words stay as real text in order, with the spaces between them and any inline elements kept. The animation is CSS scroll-driven; browsers without `animation-timeline`, reduced-motion users and the brutalist theme get the sentence in full ink. Before a word is reached it uses a colour that may be only 3:1 against the background, which is enough for large text and is why this is for display sizes only.

### Source
No external reference.

## live-weight

A number whose font weight follows its value, so the loaded rows of a fleet table stand out before anyone reads a digit. The second part, `.live-weight-hover`, thickens a nav link on hover, focus and `aria-current` without moving its neighbours. Weight is a weak channel: keep the digits, set `warn` for anything that needs action, and do not use it to compare close values.

### Use
Copy `live-weight.js` and `live-weight.css`. For a smooth axis, load a weight range (`wght@300..800`), not single weights.

```html
<link rel="stylesheet" href="live-weight.css">
<p>Fleet CPU <live-weight id="cpu" value="41" warn="85" suffix="%"></live-weight></p>
<nav><a class="live-weight-hover" href="#alerts" data-text="Alerts"><span>Alerts</span></a></nav>
<script src="live-weight.js"></script>
<script>document.getElementById('cpu').value = 93;</script>
```

### Knobs
Attributes: `value`, `min` (0), `max` (100), `warn` (adds a triangle at or above it), `suffix`, `digits` (decimal places). CSS: `--live-weight-min` (300), `--live-weight-max` (800), `--live-weight-font` (`--font-display`), `--live-weight-color`, `--live-weight-align` (`end`; `start` for a free-standing figure). A value that is not a number, or `max` not above `min`, throws.

The box reserves the width of the longest reading at the heaviest weight, so it holds still even in faces without tabular figures. Faces with single weights step instead of sliding: kinari's display serif, Space Mono and brutalist's system Times. Nocturne switches to its body face because its display serif has one weight.

### Accessibility and motion
Screen readers get the number and suffix as text; the width ghost is `aria-hidden`. The warning triangle is a shape, not only a color, and is read with the value. Add `aria-live` on a wrapper only if changes must be announced. Under reduced motion weight changes at once.

### Source
Variable axes per family: [Google Fonts metadata](https://fonts.google.com/metadata/fonts).

## type-specimen

A specimen sheet of whatever theme the element sits in: the three faces with their loaded weights, the type scale with rendered pixel sizes, the three weight tokens, tabular against proportional figures, and a paragraph at the measure with its characters per line. A Japanese line appears when the theme's fonts declare kana. Use it to choose or present a theme, or to check a project's own font mapping. It is a design tool, not a page component. To try your own words in one face, with size, spacing and OpenType features, use `type-tester`.

The sheet measures, so it tells you when a face cannot line digits up even with `tabular-nums`. In the files Google Fonts served on 2026-12-24 that was so for Fraunces, Instrument Serif and Libre Franklin among the theme faces.

### Use
Copy `type-specimen.js` and `type-specimen.css`. The theme's fonts must already be loaded (each theme file names its Google Fonts URL in its first comment).

```html
<link rel="stylesheet" href="type-specimen.css">
<type-specimen sample="Night shift log"></type-specimen>
<div data-theme="kinari"><type-specimen compact label="kinari"></type-specimen></div>
<script src="type-specimen.js"></script>
```

### Knobs
Attributes: `sample` (scale line), `paragraph` (measure text), `compact` (faces only, one column), `label` (heading of a compact sheet). CSS: `--type-specimen-measure` (31em), `--type-specimen-rule` (2px).

### Accessibility and motion
Real text in sections with `h3` headings. The measured results are written out in words, not signalled by color. Nothing animates.

### Source
Line length of 45-90 characters and line spacing of 120-145% come from [Butterick's summary of key rules](https://practicaltypography.com/summary-of-key-rules.html). Figure variants: [MDN font-variant-numeric](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/font-variant-numeric).

## type-tester

A foundry-style specimen tester: your own words in a face the theme loads, with size, leading, tracking, weight, width and OpenType features. Use it to choose a theme or to check a headline before committing to it. `type-specimen` shows a whole theme's type; this one is for trying a line. It is a design tool, not a page component.

Controls follow the face. Weight and width sliders appear when the loaded font declares a range, a weight list when it ships separate cuts, and a feature toggle only when it changes the width of a test string.

### Use
Copy `type-tester.js` and `type-tester.css`. The fonts must be loaded by the page.

```html
<link rel="stylesheet" href="type-tester.css">
<type-tester label="Headline" size="72">Ferry times change on the 3rd of March</type-tester>
<script src="type-tester.js"></script>
```

### Knobs
Attributes: `label`, `face` (`display`, `body`, `mono`), `size` (px, 12 to 160), `axes` for axes the browser cannot report, as `"opsz 9 144, GRAD -50 100"` (an `opsz` slider shows only if it changes widths in the current face; other declared axes always show), `features` (tags to show even if the width test misses them: `liga dlig kern tnum onum zero frac case ss01`). CSS: `--type-tester-rule` (2px). Initial text is the element's content.

Limits: a feature that redraws a glyph at the same width (many slashed zeros) is missed unless listed. Fonts served by Google Fonts often omit features, so a face may show few toggles. Browsers stop applying ligatures when tracking is not zero.

### Accessibility and motion
The sample is a labelled textarea that grows with its text. All controls are native sliders, selects and checkboxes; slider values are written beside them and announced with their units. A line under the controls names the family and what it offers. Nothing animates. Without script the element shows its text as written.

### Source
Tester blocks: [Pangram Pangram, Neue Montreal](https://pangrampangram.com/products/neue-montreal) and [GT America specimen](https://www.grillitype.com/typeface/gt-america).
