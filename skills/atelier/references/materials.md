# Materials

Files are in `assets/materials/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [CRT screen](#crt-screen): `crt-screen.css`
- [Cut paper](#cut-paper): `cut-paper.css`
- [Drafting sheet](#drafting-sheet): `drafting-sheet.css`
- [Engraving hatch](#engraving-hatch): `engraving-hatch.css`
- [Halftone fill](#halftone-fill): `halftone-fill.css`
- [Hatch patterns for SVG](#hatch-patterns-for-svg): `hatch-patterns-svg.js`
- [Heading overprint](#heading-overprint): `heading-overprint.css`
- [Letterpress deboss](#letterpress-deboss): `letterpress-deboss.css`
- [Paper grain](#paper-grain): `paper-grain.css`
- [Press reveal](#press-reveal): `press-reveal.css`
- [Riso overprint](#riso-overprint): `riso-overprint.css`
- [Tone screen](#tone-screen): `tone-screen.js`

## Using this kit

| Piece | What it does | Files |
| --- | --- | --- |
| paper-grain | Speckle over or under a surface | `assets/materials/paper-grain/paper-grain.css` |
| riso-overprint | Two misregistered inks, type and bars | `assets/materials/riso-overprint/riso-overprint.css` |
| halftone-fill | Dot screen driven by a 0-1 value | `assets/materials/halftone-fill/halftone-fill.css` |
| tone-screen | Photo redrawn as dither, dots or engraved lines | `assets/materials/tone-screen/tone-screen.js` + foundations `atelier.js` |
| engraving-hatch | Six color-free chart patterns, hatched shadow | `assets/materials/engraving-hatch/engraving-hatch.css` |
| hatch-patterns-svg | The same six patterns as SVG fills | `assets/materials/hatch-patterns-svg/hatch-patterns-svg.js` |
| press-reveal | Plates slide into register on scroll | `assets/materials/press-reveal/press-reveal.css` |
| letterpress-deboss | Pressed type, wells and keys | `assets/materials/letterpress-deboss/letterpress-deboss.css` |
| heading-overprint | Second ink behind headings, by theme token | `assets/materials/heading-overprint/heading-overprint.css` |
| cut-paper | Layered cut-outs for heroes and empty states | `assets/materials/cut-paper/cut-paper.css` |
| crt-screen | Scanlines, vignette, bloom | `assets/materials/crt-screen/crt-screen.css` |
| drafting-sheet | Graph, dot, iso, ledger paper and title block | `assets/materials/drafting-sheet/drafting-sheet.css` |

### Install
1. Copy the piece's files into the project. Read its README for the snippet and knobs.
2. Load `assets/foundations/tokens.css` first (and a theme file if wanted). If the project has its own variables, map them instead: `--bg --surface --ink --ink-3 --line --line-strong --accent --bad --viz-2 --viz-seq-hi --grain-opacity --font-mono`, plus `--space-*`, `--radius-m`, `--dur-4`, `--ease-spring` where used.
3. On your own dark theme set `--riso-overprint-blend: screen`.
4. `crt-screen` belongs inside `data-theme="phosphor"` and a real blueprint inside `data-theme="blueprint"`; load those theme files.
5. For a textured page rather than a panel, the drafting-sheet and riso-overprint READMEs give `--backdrop` values.
6. Open the page and look at it at 100% zoom; textures alias differently when scaled.

### Taste rules
- One material per surface, and one loud material per screen.
- Texture goes on large quiet areas. Behind small text, use `paper-grain--under` or none.
- A texture should mean something: halftone for quantity, hatch for category, drafting paper for drawings, CRT for a live machine.
- Numbers stay in real text on a solid chip or beside the fill.
- `::before`/`::after` collide: paper-grain uses after; halftone-fill and the hatch shadow use before; crt-screen and press-reveal use both. Nest elements to combine.

## CRT screen

Scanlines, tube vignette and phosphor bloom on one panel: a terminal, a log tail, a big readout. Use it on a single element in a page, inside `data-theme="phosphor"`: the panel paints itself with that theme's `--bg` and `--ink`, so on a light theme without it you get faint stripes, not a tube. Not on forms or long reading.

### Use
Copy `crt-screen.css` (and `themes/phosphor.css` for the green tube) and load them after `tokens.css`.

```html
<link rel="stylesheet" href="themes/phosphor.css">
<link rel="stylesheet" href="crt-screen.css">
<section class="crt-screen crt-screen--sweep" data-theme="phosphor">
  <pre tabindex="0" aria-label="Deploy queue output">$ deployctl queue
4182  billing-api  ok  live</pre>
</section>
```

### Knobs
- `--crt-screen-scanline: 40%` scanline strength.
- `--crt-screen-vignette: 45%` edge darkening.
- `--crt-screen-bloom` glow strength: 60% in phosphor, 0% elsewhere.
- `.crt-screen--sweep` slow refresh band, `--crt-screen-sweep-time: 7s`.

Uses `::before` and `::after`, and clips overflow.

### Accessibility and motion
Overlays ignore pointer events. There is no flicker. Reduced motion removes the sweep and keeps the still scanlines. More-contrast, print and forced colors remove the overlay and glow.

### Source
CRT overlay technique, without its flicker: https://aleclownes.com/2017/02/01/crt-display.html

## Cut paper

Stacked paper cut-outs: a scene of hills and a disc for a hero, or two loose sheets behind a card for an empty state. Not behind charts or tables.

### Use
Copy `cut-paper.css` and load after `tokens.css`.

```html
<link rel="stylesheet" href="cut-paper.css">
<header class="cut-paper">
  <span class="cut-paper__layer" style="--cut-paper-tone:40%" aria-hidden="true"></span>
  <div style="padding:var(--space-6)"><h1>Valley walks</h1></div>
</header>
<div class="cut-paper-stack"><section><h2>No walks booked yet</h2></section></div>
```

### Knobs
- `--cut-paper-color: var(--accent)`, `--cut-paper-height: 18rem`, `--cut-paper-ground: 8rem` (space reserved under the text for the hills).
- Per layer: `--cut-paper-x`, `--cut-paper-w`, `--cut-paper-h`, `--cut-paper-tone` (share of the color, 0 to 100%). Later layers sit in front.
- `.cut-paper__disc`: `--cut-paper-x`, `--cut-paper-y`, `--cut-paper-w`.
- `.cut-paper-stack` wraps exactly one child, which becomes the top sheet.

Layer heights are lengths (default `6rem`): keep them at or under `--cut-paper-ground`.

### Accessibility and motion
Shapes are decoration: mark them `aria-hidden`. Nothing moves. Forced colors outlines the shapes.

### Source
Layered paper collage as an illustration technique.

## Drafting sheet

Ruled backgrounds from the line tokens: graph paper, dot grid, isometric, lab ledger, plus an inset frame and a drawing title block. Behind diagrams, node editors, specs and notebooks. Not behind dense tables, where the rules fight the row lines. For a real blueprint put `data-theme="blueprint"` on the sheet and load that theme, as below. The sheet sets its own text color from `--ink`.

### Use
Copy `drafting-sheet.css` and load them after `tokens.css`.

```html
<link rel="stylesheet" href="themes/blueprint.css">
<link rel="stylesheet" href="drafting-sheet.css">
<section class="drafting-sheet drafting-sheet--frame" data-theme="blueprint" style="padding:var(--space-6)">
  <h2>Sensor bracket, rev C</h2>
  <dl class="drafting-sheet__title-block"><dt>Part</dt><dd>BR-0413</dd><dt>Material</dt><dd>6061-T6, 3 mm</dd></dl>
</section>
```

### Knobs
- Variants: none (graph), `--dots`, `--iso`, `--ledger`; add `--frame` for the inset border.
- `--drafting-sheet-step: 8px` minor square; major is five steps.
- `--drafting-sheet-ink: var(--line-strong)`, `--drafting-sheet-paper: var(--surface)`.
- `--drafting-sheet-rule: 2rem` ledger line height.

The class sets `background-color` and `background-image`, so another class with a `background` shorthand on the same element can erase it.

### Theme backdrops
The same grid as a page or theme backdrop. `--backdrop` takes a background image and `--backdrop-size` its tile; declare both on the theme selector so the colors resolve there.

```css
[data-theme="blueprint"] {
  --backdrop: linear-gradient(color-mix(in oklch, var(--line-strong) 24%, transparent) 1px, transparent 1px), linear-gradient(90deg, color-mix(in oklch, var(--line-strong) 24%, transparent) 1px, transparent 1px), linear-gradient(color-mix(in oklch, var(--line-strong) 10%, transparent) 1px, transparent 1px), linear-gradient(90deg, color-mix(in oklch, var(--line-strong) 10%, transparent) 1px, transparent 1px);
  --backdrop-size: 40px 40px, 40px 40px, 8px 8px, 8px 8px;
}
```

### Accessibility and motion
Backgrounds are decorative and static. The title block is a real `<dl>`. Give any drawing its own text label.

### Source
Blueprint and technical drawing conventions: https://en.wikipedia.org/wiki/Blueprint and https://en.wikipedia.org/wiki/Technical_lettering

## Engraving hatch

Six ruled patterns that tell chart series apart without color, and a card shadow drawn in strokes instead of blur. For stacked bars, legends, printed reports and e-ink. Past six series, group them.

### Use
Copy `engraving-hatch.css` and load them after `tokens.css`.

```html
<link rel="stylesheet" href="engraving-hatch.css">
<article class="engraving-hatch-shadow" style="background:var(--surface);padding:var(--space-5);margin:var(--space-5)">
  <div style="display:flex;gap:2px;height:2rem" role="img" aria-label="Study 6, Archive 9">
    <span class="engraving-hatch engraving-hatch--1" style="flex:6"></span>
    <span class="engraving-hatch engraving-hatch--2" style="flex:9"></span>
  </div>
  <p>
    <span class="engraving-hatch engraving-hatch--1" style="display:inline-block;width:1.4em;height:1em"></span> Study 6
    <span class="engraving-hatch engraving-hatch--2" style="display:inline-block;width:1.4em;height:1em"></span> Archive 9
  </p>
</article>
```

### Knobs
- `.engraving-hatch--1` to `--6`: diagonal, horizontal, cross, vertical bars, back diagonal, solid.
- `--engraving-hatch-ink: var(--ink)`, `--engraving-hatch-gap: 6px`, `--engraving-hatch-weight: 1.25px`.
- `.engraving-hatch-shadow` with `--engraving-hatch-depth: 10px`. Leave that much room around the card; give the card its own background. Uses `::before`.

HTML elements only: SVG shapes ignore CSS backgrounds and need an SVG `<pattern>`.

### Accessibility and motion
Give the chart an `aria-label` with the numbers and a visible key next to it. Nothing moves. In forced colors the strokes use the system text color.

### Source
Hatched shading as a print convention; the animated etching in https://tympanus.net/codrops/2026/12/03/procedural-organic-texture/ is the heavier shader version.

## Halftone fill

A 45 degree dot screen whose inked area follows a number from 0 to 1. Heatmap cells that survive greyscale, or a hero background that dissolves toward the headline. For photographs use `tone-screen`.

### Use
Copy `halftone-fill.css` and load them after `tokens.css`.

```html
<link rel="stylesheet" href="halftone-fill.css">
<header class="halftone-fill halftone-fill--fade" style="--halftone-fill-cell:11px;--halftone-fill-coverage:.45">
  <h1>Tide tables</h1>
</header>
<span class="halftone-fill" style="--halftone-fill-coverage:.7;display:inline-block;padding:.5em"><b style="background:var(--surface);padding:0 .3em">14</b></span>
```

### Knobs
- `--halftone-fill-coverage: 0.3` share of the area inked, 0 to 1 (approximate near 1, where dots overlap).
- `--halftone-fill-cell: 7px` dot pitch.
- `--halftone-fill-ink: var(--accent)`.
- `.halftone-fill--fade` with `--halftone-fill-angle: 90deg` clears the start 40% for text. Below 40rem wide it runs top to bottom instead and adds bottom padding.

Uses `::before`. Needs CSS `sqrt()` and `mask-composite`.

### Accessibility and motion
Dots are decorative: put the value in text on the cell, on a `--surface` chip so dots don't cross the digits. Nothing moves. Removed in forced colors. Keep text off the dense part of a screen.

### Source
Dot screens with `radial-gradient` and mask: https://jonathanstephens.us/play/riso/

## Hatch patterns for SVG

The six engraving hatches as SVG fills, so bars and areas in an SVG chart stay readable without color. Numbers 1 to 6 match the `.engraving-hatch--N` CSS classes, so an HTML legend can use those. Past six series, group them.

### Use
Copy `hatch-patterns-svg.js` and load after `tokens.css`.

```html
<script src="hatch-patterns-svg.js"></script>
<svg id="c" viewBox="0 0 200 80" width="200" role="img" aria-label="River 40, wells 14">
  <rect id="a" width="60" height="80" stroke="currentColor"/>
  <rect id="b" x="70" y="52" width="60" height="28" stroke="currentColor"/>
</svg>
<script>
  const fill = hatchPatterns(document.getElementById('c'));
  document.getElementById('a').setAttribute('fill', fill(1));
  document.getElementById('b').setAttribute('fill', fill(3));
</script>
```

### Knobs
- `hatchPatterns(svg, { gap: 6, weight: 1.25 })` returns `fill(n)`, `n` from 1 to 6. Sizes are in the SVG's user units, so they scale with the viewBox.
- `--engraving-hatch-ink: var(--ink)`, set on the `svg` or an ancestor.

The defs are added once per `svg` (repeat calls return the same function, and their options are ignored). A pattern takes its colors from where it is defined, so one copy per document would not follow themed sections. If your code clears the `svg` on redraw, create a new `svg` element instead, or the defs go with it. A `preserveAspectRatio="none"` chart stretches the hatches.

### Accessibility and motion
Give the chart an `aria-label` or `<title>` with the numbers, and a key or direct labels. Outline each shape. Theme changes apply without redrawing. Nothing moves.

### Source
SVG `<pattern>` element; same patterns as the `engraving-hatch` piece.

## Heading overprint

A second ink slightly out of register behind a heading, driven by the `--heading-overprint` token so a theme decides whether headings print that way. For h1 and h2; smaller text reads as blurred.

### Use
Copy `heading-overprint.css` (and the riso theme file for the two-ink look) and load after `tokens.css`.

```html
<link rel="stylesheet" href="heading-overprint.css">
<h1 class="heading-overprint--on">Allotment notes</h1>
<section data-theme="riso"><h2 class="heading-overprint">Seed swap</h2></section>
```

### Knobs
- `.heading-overprint` reads `--heading-overprint`, any `text-shadow` value; it shows nothing where the theme leaves it unset.
- `.heading-overprint--on` prints in any theme: `--heading-overprint-x: 0.045em`, `--heading-overprint-y: 0.03em`, `--heading-overprint-ink: var(--viz-2)`.

### Accessibility and motion
It is a text shadow, so screen readers get the heading once. Nothing moves. Removed in print and forced colors.

### Source
Riso misregistration: https://en.wikipedia.org/wiki/Risograph

## Letterpress deboss

Type, wells and toggle keys pressed into the stock, with shadow and highlight derived from the background color. For a masthead, a few big figures, or a row of filter keys. Not for body text: the impression muddies small letters.

### Use
Copy `letterpress-deboss.css` and load after `tokens.css`.

```html
<link rel="stylesheet" href="letterpress-deboss.css">
<h1 class="letterpress-deboss">Seed library</h1>
<div class="letterpress-deboss-well" style="padding:var(--space-4)">2,406 packets</div>
<button type="button" class="letterpress-deboss-key" aria-pressed="true">Herbs</button>
```

### Knobs
- `--letterpress-deboss-stock: var(--bg)` the color being pressed. Set it to `--surface` or `--surface-2` when the element sits on one.
- `--letterpress-deboss-ink: var(--ink)`, `--letterpress-deboss-depth: 0.022em`.
- `.letterpress-deboss--blind` impression without ink.

Needs relative color syntax (`oklch(from ...)`). On very dark stock the effect is subtle, because shadow has little room below the background.

### Accessibility and motion
`--blind` is deliberately low contrast: use it only for decoration and add `aria-hidden`. Keys are real buttons with a focus ring; state the toggle with `aria-pressed`. The sink also shows the pressed state without color. Reduced motion removes the transition. Forced colors removes the shadows.

### Source
Letterpress impression as a print convention.

## Paper grain

Film or paper speckle over (or under) a surface. Use it on covers, heroes and editorial cards to take the flatness off large fills. Skip it on dense tables of small numbers, or use `--under`.

### Use
Copy `paper-grain.css` and load them after `tokens.css`.

```html
<link rel="stylesheet" href="paper-grain.css">
<header class="paper-grain">
  <h1>The ferry runs again Friday</h1>
</header>
<section class="paper-grain paper-grain--under">Grain below the text.</section>
```

### Knobs
- `--grain-opacity` (theme token): 0 turns the effect off, as in swiss.
- `--paper-grain-strength: 1.6` multiplies the token.
- `--paper-grain-color: var(--ink)` speckle color.
- `--paper-grain-size: 180px` noise tile.
- `.paper-grain--tint` heavier accent speckle for covers; on dark themes and e-ink it stays close to plain grain. `--paper-grain-tint-strength: 3.5`.
- `.paper-grain--under` puts the noise behind the content.

It uses `::after`, so don't combine it with another class that uses `::after` on the same element; wrap one in the other.

### Accessibility and motion
The layer is a pseudo-element with no content and `pointer-events: none`. Nothing moves. The default over-content layer lowers text contrast a little; use `--under` for small text or strength above 2.

### Source
SVG `feTurbulence` grain: https://css-tricks.com/grainy-gradients/

## Press reveal

Scroll-driven registration: two color plates slide into place under the black plate as a heading or card scrolls into view. For section openers in a long article or report. Use it on a few landmarks, not on every block.

### Use
Copy `press-reveal.css` and load after `tokens.css`.

```html
<link rel="stylesheet" href="press-reveal.css">
<h2 class="press-reveal" data-text="Who keeps the ferry" style="width:fit-content">Who keeps the ferry</h2>
<article class="press-reveal press-reveal--block" style="background:var(--surface);padding:var(--space-5)">Night shift log.</article>
```

### Knobs
- `--press-reveal-a: var(--viz-1)`, `--press-reveal-b: var(--viz-2)` plate colors.
- `--press-reveal-ease: linear` timing along the scroll; `steps(6, end)` for a ratcheting feel.
- `--press-reveal-distance: 22px` starting offset.
- `--press-reveal-end: cover 35%` where the plates meet, as an `animation-range` end.
- `.press-reveal--block` frames instead of text. `.press-reveal--end` for the last block on a page, which may never scroll as far as `cover 35%`.

Make text elements `width: fit-content` or keep them to one block of text, so the copies wrap the same way. Uses `::before` and `::after`.

### Accessibility and motion
The real text never moves and is always readable; the copies have empty alt text. With reduced motion, or in a browser without `animation-timeline: view()`, the element is simply in register with no plates.

### Source
Plates snapping into register, from https://jonathanstephens.us/play/riso/

## Riso overprint

Two spot-color plates printed slightly out of register, overprinting where they cross. For one headline, a poster block, or a two-series bar comparison (this period against last). Not for body text or for more than two series.

### Use
Copy `riso-overprint.css` and load them after `tokens.css`.

```html
<link rel="stylesheet" href="riso-overprint.css">
<div class="riso-overprint riso-overprint--press">
  <h1><span class="riso-overprint__type" data-text="Night market">Night market</span></h1>
  <div style="display:grid;height:1.6rem;--riso-overprint-x:0px;--riso-overprint-y:.6rem" aria-hidden="true">
    <span class="riso-overprint__plate-a" style="grid-area:1/1;height:1rem;width:90%"></span>
    <span class="riso-overprint__plate-b" style="grid-area:1/1;height:1rem;width:64%"></span>
  </div>
  <p>Food stalls. <span style="color:var(--accent)">&#9632;</span> upper bar, this month: 18.
     <span style="color:var(--viz-2)">&#9632;</span> lower bar, last month: 12.</p>
</div>
```

### Knobs
- `--riso-overprint-a: var(--accent)`, `--riso-overprint-b: var(--viz-2)` the two inks.
- `--riso-overprint-x`, `--riso-overprint-y` misregistration (type: `0.06em 0.04em`; shapes: `3px 2px`).
- `--riso-overprint-blend` `multiply` on light stock, `screen` on dark. Set for the seven themes; set it yourself for your own dark theme.
- `.riso-overprint--press` slides the second plate into place once on load. Toggle the class to replay.

For two series, offset the second plate downward by part of a bar height (as above) so each keeps a solid edge, and key them.

### Theme backdrop
Two misregistered dot screens for the riso theme. The offset is inside the second gradient, so no `background-position` is needed.

```css
[data-theme="riso"] {
  --backdrop: radial-gradient(circle at 3px 3px, color-mix(in oklch, var(--accent) 24%, transparent) 1.2px, transparent 1.8px), radial-gradient(circle at 5px 4px, color-mix(in oklch, var(--viz-2) 18%, transparent) 1.2px, transparent 1.8px);
  --backdrop-size: 10px 10px, 10px 10px;
}
```

### Accessibility and motion
`data-text` must repeat the element's text; the copy has empty alt text so it is not read twice. Plates are decorative, so print the values as text and name the series. Reduced motion shows the resting offset with no slide. The second type plate is hidden in print and forced colors.

### Source
Riso overprint recipe: https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/mix-blend-mode, inks and misregistration https://en.wikipedia.org/wiki/Risograph, drifting plates https://jonathanstephens.us/play/riso/

## Tone screen

`<tone-screen>` redraws a photograph in two token colors as ordered (Bayer 8x8) dither, a halftone dot screen or an engraved line screen whose strokes swell with tone. For article art, thumbnails on low-bandwidth or e-ink views, and heroes that must match the theme. Not for images where color carries information, or for screenshots of text.

### Use
Copy `tone-screen.js` and `atelier-foundations/assets/atelier.js` and load them after `tokens.css`.

```html
<script src="atelier.js"></script>
<script src="tone-screen.js" defer></script>
<tone-screen src="harbour.jpg" screen="lines" cell="6" alt="The harbour at dawn"></tone-screen>
```

### Knobs
- `screen`: `bayer` (default), `dots`, `lines`.
- `cell`: pixel size of one dot or line pitch, 1 to 24 (defaults 2, 7, 6).
- `src`, `alt`. The source must be same-origin, a `data:` URL, or served with CORS headers.
- `--tone-screen-ink: var(--ink)`, `--tone-screen-paper: var(--bg)`.

Marks cover shadows when the ink is dark and highlights when the ink is light, so photos never turn into negatives on dark themes. Redraws on resize and theme change. Drawing width is capped at 1600px.

### Accessibility and motion
The element is `role="img"` labelled by `alt`; the canvas is hidden from assistive tech. If the image cannot load, the alt text is shown and the error is logged. Still image, so there is no motion to reduce. A fine line screen can moire when the page is zoomed or scaled.

### Source
Dithering: https://surma.dev/things/ditherpunk/
