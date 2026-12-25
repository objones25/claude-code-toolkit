# Fields

Files are in `assets/fields/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [field-contour](#field-contour): `field-contour.js`
- [field-dots](#field-dots): `field-dots.js`
- [field-engrave](#field-engrave): `field-engrave.js`
- [field-flow](#field-flow): `field-flow.js`
- [field-rain](#field-rain): `field-rain.js`
- [field-tide](#field-tide): `field-tide.js`

## Using this kit

Each field is a block element that paints a canvas behind its own children, so wrapping content is the whole integration.

| Element | What it looks like | Data it takes | Best for |
| --- | --- | --- | --- |
| `<field-contour>` | survey-map contour lines | optional `elevation` grid | dashboards, terrain, load by hour and day |
| `<field-flow>` | arrows, double barb when strong | `vectors` grid (required) | wind, current, station panel |
| `<field-rain>` | falling streaks, crosses for failures | `value`, `errors` | live traffic, service list |
| `<field-tide>` | history as ruled water with a threshold | `values` series | capacity tile, section divider |
| `<field-dots>` | dot matrix that spells a `word` | `word` | release hero, stat sign, empty state |
| `<field-engrave>` | banknote engraving (WebGL) | none | certificate, billing card, divider |

Files per piece: `assets/fields/<name>/<name>.js`, plus `field-base.js` and `atelier-foundations/assets/atelier.js` for all.

### Install

1. Copy `atelier.js`, `field-base.js` and the pieces you use into the project's static folder.
2. Load them as classic scripts in that order.
3. Provide the tokens: include `tokens.css`, or define on your root the ones the fields read: `--bg --ink --ink-3 --line-strong --accent --bad --viz-seq-hi --font-display --font-mono --ease-out --dur-3`, mapped to the project's own variables.
4. Wrap content in the element, give it padding and a height, and add `overflow: hidden` if it has rounded corners.

In React or another framework, render the tag after the scripts have loaded. The element prepends its own canvas, so do not let the framework replace all of its children with `innerHTML`.

### Taste rules

- One moving field per view. Repeated cards get `paused`, or no field.
- Motion settles after 5 s on its own. To keep it moving, add `pause-button`; use `endless` only when the page already has a pause control wired to `paused`.
- Prefer a field that shows something real. If nothing about the subject fits, use no field.
- Text belongs where the field is faint: set `--field-mask` to fade it out under headings and copy, or put the text on a solid plate. A line or mark directly behind small text can drop it below 4.5:1. With no mask, keep `--field-intensity` at 0.3 or less and check the darkest theme you ship.
- Recolor only with tokens. One hue per field; `--bad` is for failures and limits.
- Never put a field behind a table or a chart.

## field-contour

Topographic contour lines. With no data it is a slowly shifting backdrop, every fifth line heavier, and the pointer raises a small hill. With `elevation` it maps your own grid (terrain, snow depth, load by hour and weekday): still, tinted by height, index contours labelled with their value. The backdrop shows no real terrain; say so if a reader might think it does.

### Use

Copy `atelier-foundations/assets/atelier.js`, `atelier-fields/field-base.js` and `atelier-fields/pieces/field-contour/field-contour.js`. The page also needs `tokens.css` and a theme.

```html
<script src="atelier.js"></script>
<script src="field-base.js"></script>
<script src="field-contour.js"></script>

<field-contour pause-button style="min-height: 16rem; padding: var(--space-6); --field-mask: linear-gradient(90deg, transparent 20%, black 75%)">
  <h1>Upper Tamarack watershed</h1>
</field-contour>

<field-contour style="height: 16rem" unit="cm" aria-label="Snow depth survey"
  elevation="[[62,70,81,88],[75,97,131,156],[73,94,126,149],[58,69,78,90]]"></field-contour>
```

### Knobs

- `--field-contour-line` (`--line-strong`), `--field-contour-major` (`--accent`), `--field-intensity` 0.6 (1 with data).
- `--field-contour-tint` (`--viz-seq-hi`), `--field-contour-label` (`--ink`), used with data.
- Backdrop: `levels` (16, 3 to 40), `zoom` (230, hill size in CSS px).
- Data: `elevation` (property or JSON attribute; rows of finite numbers, first row at the top, 2x2 up to 40,000 cells; anything else throws), `interval` (contour step, default a 1, 2 or 5 step giving about 12 lines), `unit`, `rows` and `columns` (JSON name lists for the text twin).
- Values between samples are interpolated with a Catmull-Rom spline, so a line can bend slightly past its neighbours. It is a picture of the shape; read exact values from the table.

Shared by every field: `--field-intensity` (canvas opacity), `--field-mask` (any CSS `mask-image`, to clear the area under text), attributes `speed` (default 1), `seed` (default 7), `paused` (also a property), `pause-button`, `endless`. Knobs can be set on the element or on any parent. After a theme change that is not a `data-theme` change, call `el.refresh()`. The element has no height of its own: give it one, or content and padding.

### Accessibility and motion

- The canvas is `aria-hidden`. Your children are ordinary DOM above it.
- It draws one still frame and runs no loop under `prefers-reduced-motion`, with `paused`, with `speed="0"`, or in a theme whose durations are 0 (brutalist). It also stops offscreen and on hidden tabs.
- Motion settles into a still frame after 5 s and wakes on pointer movement (WCAG 2.2.2). `pause-button` adds a Pause/Play control and keeps it moving. `endless` keeps it moving with no control: then the page must offer one, through the `paused` attribute or property.
- Themes whose easing is `steps()` (phosphor, eink) redraw at 4 fps.
- With data, visually hidden text states the size, range and highest point, and a table lists every value up to 600 cells. Above 600 cells only the summary is given, so link the data.
- Axis titles are yours to add in HTML.

### Source

Marching squares over value noise or your grid; written for this kit.

## field-dots

A dot matrix that breathes, and swells around the pointer. Give it a `word` (a version number, a latency, a count) and the matrix spells it in the accent using the theme display face: a release hero or a stat sign with no image. Keep words to a few characters, and keep body text off the letters. Below 40rem, an element with content puts the word in its own band under that content.

### Use

Copy `atelier-foundations/assets/atelier.js`, `atelier-fields/field-base.js` and `atelier-fields/pieces/field-dots/field-dots.js`. The page also needs `tokens.css` and a theme.

```html
<script src="atelier.js"></script>
<script src="field-base.js"></script>
<script src="field-dots.js"></script>

<field-dots pause-button word="4.2" word-align="right" gap="11" style="min-height: 18rem; padding: var(--space-6)">
  <h1>Release 4.2 is live</h1>
</field-dots>
```

### Knobs

- `--field-dots-dot` (`--line-strong`), `--field-dots-hot` (`--accent`), `--field-intensity` 0.7.
- `word`, `word-align` (`left`, `center`, `right`), `gap` (14 px, at least 6).

Shared by every field: `--field-intensity` (canvas opacity), `--field-mask` (any CSS `mask-image`, to clear the area under text), attributes `speed` (default 1), `seed` (default 7), `paused` (also a property), `pause-button`, `endless`. Knobs can be set on the element or on any parent. After a theme change that is not a `data-theme` change, call `el.refresh()`. The element has no height of its own: give it one, or content and padding.

### Accessibility and motion

- The canvas is `aria-hidden`. Your children are ordinary DOM above it.
- It draws one still frame and runs no loop under `prefers-reduced-motion`, with `paused`, with `speed="0"`, or in a theme whose durations are 0 (brutalist). It also stops offscreen and on hidden tabs.
- Motion settles into a still frame after 5 s and wakes on pointer movement (WCAG 2.2.2). `pause-button` adds a Pause/Play control and keeps it moving. `endless` keeps it moving with no control: then the page must offer one, through the `paused` attribute or property.
- Themes whose easing is `steps()` (phosphor, eink) redraw at 4 fps.
- `word` is repeated in visually hidden text. If it needs context ("p95 latency"), add a heading.
- The pointer lens is decoration only and is off in the still state.

### Source

Written for this kit.

## field-engrave

Parallel cut lines that bend and swell over a hidden relief, like the engraving on a banknote. For certificates, membership or billing cards, report covers, and thin section dividers. Put text on a solid plate inside it, or mask it. Not for live dashboards, and keep it to a few per page (each is its own WebGL context).

### Use

Copy `atelier-foundations/assets/atelier.js`, `atelier-fields/field-base.js` and `atelier-fields/pieces/field-engrave/field-engrave.js`. The page also needs `tokens.css` and a theme.

```html
<script src="atelier.js"></script>
<script src="field-base.js"></script>
<script src="field-engrave.js"></script>

<field-engrave pause-button style="padding: var(--space-6)">
  <div style="background: var(--bg); padding: var(--space-6); max-width: 32rem; margin: auto">
    <h1>Certificate of deposit</h1>
    <p>40 seeds of Hidatsa Red bean.</p>
  </div>
</field-engrave>
```

### Knobs

- `--field-engrave-ink` (`--ink`; `--ink-3` in dark themes), `--field-intensity` 0.3 (0.22 in dark themes).
- `spacing` (7 px, at least 3), `angle` (12 degrees), `relief` (70 px of line displacement), `zoom` (260).

Shared by every field: `--field-intensity` (canvas opacity), `--field-mask` (any CSS `mask-image`, to clear the area under text), attributes `speed` (default 1), `seed` (default 7), `paused` (also a property), `pause-button`, `endless`. Knobs can be set on the element or on any parent. After a theme change that is not a `data-theme` change, call `el.refresh()`. The element has no height of its own: give it one, or content and padding.

### Accessibility and motion

- The canvas is `aria-hidden`. Your children are ordinary DOM above it.
- It draws one still frame and runs no loop under `prefers-reduced-motion`, with `paused`, with `speed="0"`, or in a theme whose durations are 0 (brutalist). It also stops offscreen and on hidden tabs.
- Motion settles into a still frame after 5 s and wakes on pointer movement (WCAG 2.2.2). `pause-button` adds a Pause/Play control and keeps it moving. `endless` keeps it moving with no control: then the page must offer one, through the `paused` attribute or property.
- Themes whose easing is `steps()` (phosphor, eink) redraw at 4 fps.
- Needs WebGL. Without it the element throws and your content shows on its plain background.

### Source

Hatching over warped noise, after https://tympanus.net/codrops/2026/12/03/procedural-organic-texture/ (the code here is new GLSL, not a port).

## field-flow

Arrows drawn from a real vector field: wind, current, drift, commuter flow. Longer and heavier means faster; at or above `strong` an arrow gets a second barb and the accent. One station is a 1x1 grid. It draws nothing without data: use another field if you only want texture.

### Use

Copy `atelier-foundations/assets/atelier.js`, `atelier-fields/field-base.js` and `atelier-fields/pieces/field-flow/field-flow.js`. The page also needs `tokens.css` and a theme.

```html
<script src="atelier.js"></script>
<script src="field-base.js"></script>
<script src="field-flow.js"></script>

<field-flow pause-button style="height: 18rem" unit="kn" strong="16" max="22" aria-label="Harbor wind"
  vectors="[[[4,4],[8,5],[11,3]],[[6,6],[12,6],[18,2]]]"></field-flow>
```

### Knobs

- `--field-flow-stroke` (`--ink-3`), `--field-flow-strong` (`--accent`), `--field-intensity` 0.8.
- `vectors` (property or JSON attribute): rows, north first, of `[east, north]` pairs giving where the flow goes, up to 10,000. For a meteorological "wind from `d` degrees at speed `s`", `east = -s * sin(d)`, `north = -s * cos(d)`.
- `max` (speed of a full-length arrow, default the fastest value), `strong`, `unit`, `spacing` (34 px, at least 16).
- As a card backdrop behind text, mask it or set `--field-intensity` to 0.3 or less.

Shared by every field: `--field-intensity` (canvas opacity), `--field-mask` (any CSS `mask-image`, to clear the area under text), attributes `speed` (default 1), `seed` (default 7), `paused` (also a property), `pause-button`, `endless`. Knobs can be set on the element or on any parent. After a theme change that is not a `data-theme` change, call `el.refresh()`. The element has no height of its own: give it one, or content and padding.

### Accessibility and motion

- The canvas is `aria-hidden`. Your children are ordinary DOM above it.
- It draws one still frame and runs no loop under `prefers-reduced-motion`, with `paused`, with `speed="0"`, or in a theme whose durations are 0 (brutalist). It also stops offscreen and on hidden tabs.
- Motion settles into a still frame after 5 s and wakes on pointer movement (WCAG 2.2.2). `pause-button` adds a Pause/Play control and keeps it moving. `endless` keeps it moving with no control: then the page must offer one, through the `paused` attribute or property.
- Themes whose easing is `steps()` (phosphor, eink) redraw at 4 fps.
- Visually hidden text gives the fastest reading with its compass direction, and a table of every vector up to 300.
- Fast arrows differ by a second barb and weight, not only color.

### Source

Written for this kit.

## field-rain

Rain whose density and pace follow a live number, such as requests per second, with failed requests falling as crosses. For a status panel or a service list where one glance should say quiet or busy. It is an impression, so print the number too.

### Use

Copy `atelier-foundations/assets/atelier.js`, `atelier-fields/field-base.js` and `atelier-fields/pieces/field-rain/field-rain.js`. The page also needs `tokens.css` and a theme.

```html
<script src="atelier.js"></script>
<script src="field-base.js"></script>
<script src="field-rain.js"></script>

<field-rain pause-button value="1240" max="3000" errors="0.012" label="Edge requests" unit="req/s" style="min-height: 16rem; padding: var(--space-6); --field-mask: linear-gradient(90deg, transparent 20%, black 75%)">
  <h2>Edge traffic</h2>
  <p>1,240 req/s, 1.2% errors</p>
</field-rain>
```

### Knobs

- `--field-rain-drop` (`--ink-3`), `--field-rain-error` (`--bad`), `--field-intensity` 0.85.
- `value`, `max` (1000; values above it draw as full), `errors` (share 0 to 1), `label`, `unit`. Update the attributes to change the rain.

Shared by every field: `--field-intensity` (canvas opacity), `--field-mask` (any CSS `mask-image`, to clear the area under text), attributes `speed` (default 1), `seed` (default 7), `paused` (also a property), `pause-button`, `endless`. Knobs can be set on the element or on any parent. After a theme change that is not a `data-theme` change, call `el.refresh()`. The element has no height of its own: give it one, or content and padding.

### Accessibility and motion

- The canvas is `aria-hidden`. Your children are ordinary DOM above it.
- It draws one still frame and runs no loop under `prefers-reduced-motion`, with `paused`, with `speed="0"`, or in a theme whose durations are 0 (brutalist). It also stops offscreen and on hidden tabs.
- Motion settles into a still frame after 5 s and wakes on pointer movement (WCAG 2.2.2). `pause-button` adds a Pause/Play control and keeps it moving. `endless` keeps it moving with no control: then the page must offer one, through the `paused` attribute or property.
- Themes whose easing is `steps()` (phosphor, eink) redraw at 4 fps.
- Visually hidden text reads label, value and error percentage. It is not a live region, so frequent updates are not announced.
- Failures differ by shape, not only color.
- The still frame keeps the density and the crosses.

### Source

Written for this kit.

## field-tide

A card or divider whose backdrop is its own history: the series fills from the bottom as ruled water, with an optional dashed threshold and hatching above it. For capacity, storage, budget burn or water level. It is a sketch of the trend with no axis; use a chart when values must be read off.

### Use

Copy `atelier-foundations/assets/atelier.js`, `atelier-fields/field-base.js` and `atelier-fields/pieces/field-tide/field-tide.js`. The page also needs `tokens.css` and a theme.

```html
<script src="atelier.js"></script>
<script src="field-base.js"></script>
<script src="field-tide.js"></script>

<field-tide pause-button values="[52,55,61,60,73,78,84,87]" max="100" threshold="80" label="Disk used" unit="%"
  style="min-height: 17rem; padding: var(--space-5); --field-mask: linear-gradient(transparent 45%, black 75%)">
  <h2>db-primary disk</h2>
  <p>87%</p>
</field-tide>
```

### Knobs

- `--field-tide-water` (`--ink-3`), `--field-tide-over` (`--bad`), `--field-intensity` 0.75.
- `--field-tide-backing` (`--bg`): the solid fill behind each of your direct children, so text never sits on the lines. Set it to your card color, or `transparent` if you mask instead.
- `values` (property or JSON attribute, 2 to 2,000 finite numbers, oldest first), `min` (0), `max` (default the largest value), `threshold`, `label`, `unit`.

Shared by every field: `--field-intensity` (canvas opacity), `--field-mask` (any CSS `mask-image`, to clear the area under text), attributes `speed` (default 1), `seed` (default 7), `paused` (also a property), `pause-button`, `endless`. Knobs can be set on the element or on any parent. After a theme change that is not a `data-theme` change, call `el.refresh()`. The element has no height of its own: give it one, or content and padding.

### Accessibility and motion

- The canvas is `aria-hidden`. Your children are ordinary DOM above it.
- It draws one still frame and runs no loop under `prefers-reduced-motion`, with `paused`, with `speed="0"`, or in a theme whose durations are 0 (brutalist). It also stops offscreen and on hidden tabs.
- Motion settles into a still frame after 5 s and wakes on pointer movement (WCAG 2.2.2). `pause-button` adds a Pause/Play control and keeps it moving. `endless` keeps it moving with no control: then the page must offer one, through the `paused` attribute or property.
- Themes whose easing is `steps()` (phosphor, eink) redraw at 4 fps.
- Visually hidden text gives the latest value, range, count of readings and how many are above the threshold.
- Above the threshold differs by hatching and a dashed line, not only color.
- Only the ruled texture moves; the surface line is data and stays put.

### Source

Written for this kit.
