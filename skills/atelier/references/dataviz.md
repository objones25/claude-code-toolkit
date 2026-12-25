# Dataviz

Files are in `assets/dataviz/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [Bullet chart](#bullet-chart): `bullet-chart.css`, `bullet-chart.js`
- [Calendar heatmap](#calendar-heatmap): `calendar-heatmap.css`, `calendar-heatmap.js`
- [Chart notes](#chart-notes): `chart-notes.css`, `chart-notes.js`
- [Date span](#date-span): `date-span.css`, `date-span.js`
- [Fan chart](#fan-chart): `fan-chart.css`, `fan-chart.js`
- [Horizon chart](#horizon-chart): `horizon-chart.css`, `horizon-chart.js`
- [inline-spark](#inline-spark): `inline-spark.css`, `inline-spark.js`
- [Interval plot](#interval-plot): `interval-plot.css`, `interval-plot.js`
- [KPI tile with context](#kpi-tile-with-context): `kpi-tile.css`, `kpi-tile.js`
- [Line chart](#line-chart): `line-chart.css`, `line-chart.js`
- [Marey chart](#marey-chart): `marey-chart.css`, `marey-chart.js`
- [quantile-dots](#quantile-dots): `quantile-dots.css`, `quantile-dots.js`
- [Quota meter](#quota-meter): `quota-meter.css`, `quota-meter.js`
- [Ridgeline](#ridgeline): `ridgeline.css`, `ridgeline.js`
- [Scale bar](#scale-bar): `scale-bar.css`, `scale-bar.js`
- [Slope chart](#slope-chart): `slope-chart.css`, `slope-chart.js`
- [Small multiples](#small-multiples): `small-multiples.css`, `small-multiples.js`
- [Sparkline table](#sparkline-table): `sparkline-table.css`, `sparkline-table.js`
- [Uptime strip](#uptime-strip): `uptime-strip.css`, `uptime-strip.js`
- [Waffle chart](#waffle-chart): `waffle-chart.css`, `waffle-chart.js`

## Using this kit

Most pieces are functions on `window.atelierViz` that take plain data and return a `<figure>` holding SVG, HTML labels, tooltips and a data table (chart-notes annotates one; inline-spark and scale-bar are custom elements). They size themselves with percentages and take every color from tokens, so resizing and theme changes need no redraw and there is nothing to destroy. To update data, build a new element and `replaceWith` the old one.

### Pieces

| piece | answers | call |
|---|---|---|
| kpi-tile | what is it now, is that normal | `kpiTile({label, values, previous, good, range})` |
| bullet-chart | are we at target | `bulletChart(rows)` |
| horizon-chart | which of many series is busy, and when | `horizonChart(series)` |
| calendar-heatmap | what is the daily rhythm | `calendarHeatmap(days)` |
| waffle-chart | how much of the whole | `waffleChart({parts, total})` |
| uptime-strip | which days went wrong | `uptimeStrip(services)` |
| small-multiples | how do entities differ over time | `smallMultiples(series)` |
| ridgeline | how are values spread in each group | `ridgeline(rows)` |
| marey-chart | where do runs wait or slow down | `mareyChart(runs, {stages})` |
| interval-plot | is the difference real | `intervalPlot(rows, {interval, baseline})` |
| slope-chart | who moved between two dates | `slopeChart(items, {labels})` |
| sparkline-table | many trends beside their numbers | `sparklineTable(rows, {times})` |
| line-chart | how do several series move, named at the line end | `lineChart(series, {times})` |
| chart-notes | what happened here (notes on line, fan or slope charts) | `chartNotes(figure, notes)` |
| fan-chart | where is it heading, and how sure | `fanChart({history, forecast}, {method})` |
| quantile-dots | what are the chances of missing a threshold | `quantileDots(samples, {method, threshold})` |
| quota-meter | when does the allowance run out | `quotaMeter({label, used, limit, periodStart, periodEnd, asOf})` |
| inline-spark | what shape is the number in this sentence | `<inline-spark>` |
| date-span | when, with dates that are uncertain or open | `dateSpan(rows)` |
| scale-bar | how long is this on a plan or image | `<scale-bar>` |

Each piece is `assets/dataviz/<name>/<name>.js` and `.css`. Signatures and options are in each README.

### Install

1. Copy `assets/dataviz/viz-core.js`, `assets/dataviz/viz-core.css`, and the `.js` and `.css` of the pieces you use. fan-chart also needs `line-chart.{js,css}`. scale-bar needs no core.
2. Load the foundations `tokens.css` (and a theme), or map the project's own variables onto the ones used here:

```css
:root {
  --ink: ...; --ink-2: ...; --ink-3: ...; --bg: ...; --surface: ...;
  --line: ...; --line-strong: ...; --accent: ...; --accent-soft: ...; --focus: ...;
  --good: ...; --warn: ...; --bad: ...;
  --viz-1: ...; --viz-2: ...; --viz-3: ...; --viz-4: ...; --viz-seq-lo: ...; --viz-seq-hi: ...;
  --font-body: ...; --font-display: ...; --font-mono: ...;
  --weight-body: 400; --weight-strong: 600; --weight-display: 500; --tracking-display: -0.01em;
  --text-xs: .75rem; --text-s: .875rem; --text-xl: 1.5rem; --text-2xl: 2rem;
  --space-1: .25rem; --space-2: .5rem; --space-3: .75rem; --space-4: 1rem;
  --radius-s: 3px; --border-w: 1px;
}
```

3. Load `viz-core.js` before any piece, then `append()` the returned element.
4. If a chart sits on something other than `--surface`, set `--viz-surface` to that color on the container. It colors the gaps, rings and texture cuts.

Bad input (NaN, strings, unequal lengths, out of range) throws. Pass `null` for a missing sample; do not send 0 or the previous value.

### Taste rules

- Say which way is good (`good: 'down'` for latency, errors, cost). Name the comparison period.
- Give a normal range or a target whenever one exists. A number alone says little.
- One measure, one scale. Keep shared scales in multiples and horizon rows.
- One accent per tile; history is ink. Status colors only for status, always with a word or glyph.
- Put charts on quiet panels: a border or surface step, no gradients, glows or icons beside the number.
- Show the interval when a decision depends on a difference. Say what kind of interval it is.
- Do not remove the data table or the focus styles to save space.
- Charts sit on `--surface` with a `--frame` border. Do not draw them on the theme `--backdrop`: grids and scanlines read as data.
- Use `--viz-1` to `--viz-6` in order. In the atelier themes neighbouring slots pass a colorblind and normal-vision check, except eink, which is greyscale: its greys cannot meet the lightness and chroma limits, so give every series a label, texture or line style. Keep the waffle chart's textures in every theme.

## Bullet chart

One measure against a target over three qualitative bands, a row each. It replaces gauges and progress bars for budgets, coverage and service objectives. Values start at zero; it does not draw negative measures.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `bullet-chart.js`, `bullet-chart.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="bullet-chart.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="bullet-chart.js"></script>
<script>
document.getElementById('slot').append(atelierViz.bulletChart([
  { label: 'Checkout p95 latency', value: 412, target: 350, bands: [300, 450, 700], unit: 'ms', good: 'down' },
]));
</script>
```

Signature: `atelierViz.bulletChart(rows, { title?, bandNames? }) -> HTMLElement`.

Row: `{ label, value, target, bands: [a, b, max], good?: 'up'|'down', previous?, unit?, digits?, format? }`. `bands` are rising upper edges. `good: 'down'` puts the poor (darkest) band at the high end. `bandNames` defaults to `['poor', 'fair', 'good']`.

### Knobs

CSS: `--bullet-bar`, `--bullet-target`, `--bullet-band`. Under 26rem the bar takes a full row.

### Accessibility and motion

Each row says "meets" or "misses target" with a glyph and the target number; the hollow dot on a bar is the previous value, also written in the row. Bands are shades of one ink. One tab stop; up and down move between rows. A data table is under "Data". Nothing animates, so reduced motion shows the same chart.

### Source

[Few, bullet graph design specification](https://www.perceptualedge.com/articles/misc/Bullet_Graph_Design_Spec.pdf).

## Calendar heatmap

One cell per day, weeks as columns. Shows weekly rhythm and gaps in daily counts such as publishes, runs or incidents. It is poor for reading exact differences; that is what the tooltip and table are for. Values must be 0 or more.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `calendar-heatmap.js`, `calendar-heatmap.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="calendar-heatmap.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="calendar-heatmap.js"></script>
<script>
document.getElementById('slot').append(atelierViz.calendarHeatmap(
  [{ date: '2026-12-01', value: 14 }, { date: '2026-12-02', value: 0 }, { date: '2026-12-03', value: 31 }],
  { title: 'Stories published', noun: 'stories' }));
</script>
```

Signature: `atelierViz.calendarHeatmap(days, options) -> HTMLElement`.

`days`: `[{ date: 'YYYY-MM-DD', value: number|null }]`, spanning up to about three years; dates you leave out are shown as no data. Options: `title`, `noun` (unit word), `steps` (bins, default 5), `max` (top of the last bin; larger values go in it), `weekStart` (0 Sunday, 1 Monday default), `cell` (px, default 12), `digits`, `format`.

### Knobs

CSS: `--calendar-lo`, `--calendar-hi`. A narrow container scrolls the weeks, opens on the latest ones and keeps the weekday names in place.

### Accessibility and motion

The key gives the upper bound of each bin. Zero is an empty outline, no data a dashed one, the peak has a dot. One tab stop; arrows move by day (up, down) and week (left, right). A data table is under "Data". Nothing animates, so reduced motion shows the same chart.

### Source

[D3 calendar](https://observablehq.com/@d3/calendar/2).

## Chart notes

Numbered callouts, shaded ranges and threshold lines on a `line-chart`, `fan-chart` or `slope-chart`. Use them for what the lines cannot say: what happened, what was agreed. Do not annotate the peak a reader can already see. With up to four notes on a chart at least 640px wide, the text sits above the plot with a leader to its mark; otherwise the notes are a numbered list under the chart.

### Use

Copy the files of the chart you annotate, then `chart-notes.js` and `chart-notes.css`.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="line-chart.css">
<link rel="stylesheet" href="chart-notes.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="line-chart.js"></script>
<script src="chart-notes.js"></script>
<script>
const chart = atelierViz.lineChart([{ name: 'web', values: [9.8, 9.6, 8.1] }], { times: ['Oct', 'Nov', 'Dec'], unit: 'min' });
document.getElementById('slot').append(atelierViz.chartNotes(chart, [
  { at: 'Dec', series: 'web', text: 'Cache keyed on the lockfile' },
  { y: 9, text: 'Budget: 9 minutes' },
]));
</script>
```

Signature: `atelierViz.chartNotes(figure, notes, options) -> figure`.

A note has `text` and one of: `{ at, series }` (a point), `{ from, to }` (a shaded time range, line and fan charts), `{ y }` (a threshold line), `{ band: [lo, hi] }` (a shaded value range, cut at the plot edge). Notes are numbered left to right. On a fan chart `series` is `observed` or `central`. For a slope chart, `at` is one of its `labels` and `series` is an item name. A note outside the chart's scale throws.

### Knobs

CSS: `--chart-notes-ink`, `--chart-notes-range`. JS: `collapse_px` (default 640). `figure.destroy()` disconnects the resize observer.

### Accessibility and motion

The notes are a real ordered list, each followed by hidden text saying what it points at. Markers and leaders are hidden from screen readers. Notes add no tab stops. Nothing animates.

### Source

[Datawrapper text annotations](https://www.datawrapper.de/docs/how-to-create-text-annotations) ("Show as key on mobile") and [range highlights](https://www.datawrapper.de/blog/better-more-responsive-annotations-in-datawrapper-data-visualizations).

## Date span

Dated items on one axis where "about", "before", "not sure" and "still going" do not look like exact dates. Use it for collections, roadmaps with soft dates, incident reconstruction or career history. For a plan with exact dates and dependencies use a Gantt tool.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `date-span.js`, `date-span.css`. The page needs `tokens.css` and a theme, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="date-span.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="date-span.js"></script>
<script>
document.getElementById('slot').append(atelierViz.dateSpan([
  { label: 'River chart', date: '1890~' },
  { label: 'Seal', date: '[..1872]' },
  { label: 'Footbridge', date: '1903/..' },
], { title: 'Objects by date' }));
</script>
```

`atelierViz.dateSpan(rows, { title, min, max }) -> HTMLElement`. `rows`: 1 to 100 of `{ label, date }`. `min` and `max` are years.

#### The EDTF subset

| `date` | Printed | Drawn |
| --- | --- | --- |
| `1890`, `1924-03`, `1924-03-09` | 1890, March 1924, 9 March 1924 | square ends |
| `1890~` | c. 1890 | hatched end |
| `1890?` | possibly 1890 | square end with "?" |
| `1890%` | possibly c. 1890 | hatched end with "?" |
| `189X`, `18XX` | 1890s; 1800 to 1899, year not known | dashed outline; as one end of a bar or line, the outline covers the years it could be in |
| `[..1720]`, `[2001..]` | 1720 or before, 2001 or after | thin line with an arrow |
| `1809/1820` | 1809 to 1820 | bar |
| `2001/..`, `../1720` | 2001 onward, up to 1720 | bar running to the edge, arrow |
| `1985/`, `/1720` | 1985 to an unknown date, and the reverse | bar breaking into pieces |
| `""` | date unknown | faint dotted line |

Anything else throws a `RangeError` naming the input: BC and five-digit years, times, seasons, sets such as `[1667,1668]`, qualifiers on one part of a date, `X` in a month, an interval that ends before it starts. `atelierViz.parseDate(s)` and `atelierViz.dateWords(s)` are usable on their own.

### Knobs

- `--date-span-color` (viz-1), `--date-span-text` (15rem, the label column), `--date-span-fuzz` (22px). The hatching is a fixed width that means "about"; it is not a measured error.

### Accessibility and motion

The words are printed beside every mark. One tab stop; up and down move between rows. The "Data" table has the words and the EDTF strings. Kinds differ in shape, so greyscale and forced colours work. Nothing animates.

### Source

Notation: the [Library of Congress EDTF specification](https://www.loc.gov/standards/datetime/). Soft dates in use: [British Library archives](https://searcharchives.bl.uk/?q=map&search_field=all_fields).

## Fan chart

Observed history as a line, then a central forecast inside bands of stated coverage, with up to three named scenarios. For capacity, spend and finish-date forecasts. It will not render without `method`, a sentence saying how the bands were built, which is printed under the chart. If you have no basis for the bands, draw scenario lines in a `line-chart` instead. The chart cannot check that your bands are honest, only that they nest and that you have said where they came from.

### Use

Copy `viz-core.js`, `viz-core.css`, `line-chart.js`, `line-chart.css`, `fan-chart.js` and `fan-chart.css`.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="line-chart.css">
<link rel="stylesheet" href="fan-chart.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="line-chart.js"></script>
<script src="fan-chart.js"></script>
<script>
document.getElementById('slot').append(atelierViz.fanChart({
  history: [{ t: 'Nov', value: 63 }, { t: 'Dec', value: 65 }],
  forecast: [{ t: 'Jan', mid: 67, bands: [[66, 68], [65, 70]] }],
  scenarios: [{ name: 'Launch', values: [74] }],
}, { method: 'Quantiles of one-month errors over the last 24 months.', levels: [50, 90], unit: 'TB' }));
</script>
```

Signature: `atelierViz.fanChart({ history, forecast, scenarios? }, options) -> HTMLElement`.

Each forecast point has `mid` and one `[lo, hi]` per level, innermost first. Options: `method` (required), `levels` (required, 1 to 4 increasing percentages), `title`, `unit`, `digits`, `format`, `height` (px, default 280, grows so all names fit).

### Knobs

CSS: `--fan-chart-ink` (bands and central line), `--fan-chart-history`.

### Accessibility and motion

One tab stop: the plot is a slider whose value reads the observation, or the central forecast, every band and every scenario. A "Data" table lists all of them, and the method is ordinary text. The central line is dashed and history solid, so the split does not rest on color. Nothing animates.

### Source

[OBR on presenting forecast uncertainty](https://obr.uk/box/presenting-uncertainty-in-our-forecasts/) and [Datawrapper confidence intervals](https://www.datawrapper.de/docs/how-to-show-confidence-intervals-in-datawrapper-line-charts).

## Horizon chart

Dozens of time series in 28px rows. The value range is cut into bands that are drawn on top of each other, each stronger than the last, so a row keeps its resolution at a fraction of the height. Use it for load per host or readings per sensor. It needs a short explanation for first-time readers (the key helps); for six series or fewer, use small multiples.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `horizon-chart.js`, `horizon-chart.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="horizon-chart.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="horizon-chart.js"></script>
<script>
document.getElementById('slot').append(atelierViz.horizonChart([
  { name: 'web-1', values: [12, 18, 40, 77, 63] },
  { name: 'web-2', values: [9, 11, null, 35, 30] },
], { times: ['00:00', '00:15', '00:30', '00:45', '01:00'], max: 100, unit: '%' }));
</script>
```

Signature: `atelierViz.horizonChart(series, options) -> HTMLElement`.

`series`: `[{ name, values: (number|null)[] }]`, 1 to 200 rows of equal length, values 0 or more. Options: `times` (string per sample), `max` (scale top, default the largest value, shared by all rows), `bands` (2 to 6, default 4), `rowHeight` (px, default 28), `title`, `unit`, `digits`, `format`.

### Knobs

CSS: `--horizon-lo`, `--horizon-hi`.

### Accessibility and motion

A column at the right shows every series at the cursor time, latest by default. Each row is a slider: left and right move in time, up and down change series. No data is a dashed line, not zero. A data table is under "Data". Nothing animates, so reduced motion shows the same chart.

### Source

[D3 horizon chart](https://observablehq.com/@d3/horizon-chart/2). Drawn as step columns, so a band edge is never invented between samples.

## inline-spark

A sparkline the size of a word, for the sentence or list item that quotes the number. It shows shape and nothing else: no axis, its own vertical scale, the last value dotted. So write the value beside it, and do not put two of them side by side to compare heights. For many series with low, high and change use `sparkline-table`.

### Use
Copy `viz-core.js`, `inline-spark.js` and `inline-spark.css`.

```html
<link rel="stylesheet" href="inline-spark.css">
<p>p95 latency <inline-spark values="262 251 244 - 231 219" label="p95 latency" unit="ms"></inline-spark> ended at 219&nbsp;ms.</p>
<script src="viz-core.js"></script>
<script src="inline-spark.js"></script>
```

Attributes: `values` (1 to 60 numbers, spaces or commas, `-` for a gap), `label` (required), `unit`. Changing them redraws.

### Knobs
`--inline-spark-w` (4em), `--inline-spark-stroke` (the text colour), `--inline-spark-last` (`--accent`).

### Accessibility and motion
The drawing is an image named with the label and the first, last, lowest and highest values, plus how many are missing. Without script the element is empty and the sentence still carries the number. Nothing animates. Forced colors draws it in the text colour.

### Source
Small drawings set in sentences: [Red Blob Games, the little things](https://www.redblobgames.com/making-of/little-things/). Sparklines: [Tufte, sparkline theory](https://www.edwardtufte.com/notebook/sparkline-theory-and-practice-edward-tufte/).

## Interval plot

One estimate and its interval per row, with an optional baseline: experiment results, benchmark timings, evaluation scores. Use it whenever a decision rests on whether a difference is real. Do not use it for counts or totals that have no uncertainty; a bullet chart or bar says those better. The axis need not include zero, since position carries the value.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `interval-plot.js`, `interval-plot.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="interval-plot.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="interval-plot.js"></script>
<script>
document.getElementById('slot').append(atelierViz.intervalPlot([
  { label: 'Shorter signup form', value: 4.1, lo: 2.6, hi: 5.6, n: 18200 },
  { label: 'New onboarding email', value: 0.9, lo: -0.7, hi: 2.5, n: 9100 },
], { interval: '95% CI', baseline: 0, baselineLabel: 'control', unit: '%' }));
</script>
```

Signature: `atelierViz.intervalPlot(rows, options) -> HTMLElement`.

`rows`: `[{ label, value, lo, hi, n? }]`, 1 to 100, with `lo <= value <= hi`. Options: `interval` (required, what the whiskers are: `'95% CI'`, `'min to max'`), `baseline`, `baselineLabel`, `domain` `[a, b]`, `sort` (by value, largest first), `title`, `unit`, `digits`, `format`. The kit does not compute intervals; pass the ones your analysis produced.

"Includes the baseline" describes the drawn interval. It is not a significance test between two rows.

### Knobs

CSS: `--interval-ink`, `--interval-base`. Under 26rem the label takes its own line.

### Accessibility and motion

The note above the chart says what dot, line and dashed rule mean. An interval that includes the baseline gets a hollow dot, and the tooltip and table say above, below or includes in words. One tab stop; up and down move between rows. Nothing animates, so reduced motion shows the same chart.

### Source

Not in the research notes. The form is the common dot-and-whisker (forest) plot.

## KPI tile with context

The current value, the change against a named period, and a sparkline with the normal range, low, high and latest point. Use it for a headline number whose direction and normality matter. For a number with a fixed target, use the bullet chart.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `kpi-tile.js`, `kpi-tile.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="kpi-tile.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="kpi-tile.js"></script>
<script>
const tile = atelierViz.kpiTile({ label: 'Median build time', values: [5.9, 6.4, 7.1, 8.3], unit: 'min', good: 'down', range: [5.5, 8] });
document.getElementById('slot').append(tile);
</script>
```

Signature: `atelierViz.kpiTile(options) -> HTMLElement` (a `<figure>`).

| option | type | meaning |
|---|---|---|
| `label` | string | required |
| `values` | `(number\|null)[]` | required, oldest first; `null` is a gap; up to 5000 |
| `previous` | number | comparison base; default is the first value |
| `period` | string | names the base: "vs {period}" |
| `good` | `'up'` or `'down'` | which direction is better, default `'up'` |
| `range` | `[lo, hi]` | normal band |
| `times` | string[] | one label per value |
| `unit`, `digits`, `format` | | number formatting; with `unit: '%'` the delta is in points |

### Knobs

CSS: `--kpi-stroke`, `--kpi-now`, `--kpi-band`, `--kpi-value-size` (raise it for a hero tile). Below 11rem wide the tile drops the range legend.

### Accessibility and motion

The figure label reads value, normality and delta. The arrow follows the sign of the change; better or worse is written as a word and colored; out of range is written too. The sparkline is a slider: arrow keys move through time and announce each value. While scrubbing, by pointer or keys, the headline shows that point's value and the delta line shows its time; both return on leave. A data table is under "Data". Nothing animates, so reduced motion shows the same chart.

### Source

Sparkline with a normal band: [Tufte, sparkline theory](https://www.edwardtufte.com/notebook/sparkline-theory-and-practice-edward-tufte/).

## Line chart

Several series over the same times, each named at the end of its line, with no legend to look up. Highlight the one or two that matter; the rest are neutral, told apart by shade and dash. Up to 12 series. Use `slope-chart` for two time points and `small-multiples` when the lines cross so often that none can be followed. The vertical scale fits the data and does not start at zero.

### Use

Copy `assets/dataviz/viz-core.js` and `viz-core.css`, `line-chart.js` and `line-chart.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own).

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="line-chart.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="line-chart.js"></script>
<script>
document.getElementById('slot').append(atelierViz.lineChart([
  { name: 'web', values: [9.8, 9.6, 8.1] },
  { name: 'api', values: [6.4, null, 7.2] },
], { times: ['Oct', 'Nov', 'Dec'], highlight: ['web'], unit: 'min', title: 'Build time' }));
</script>
```

Signature: `atelierViz.lineChart(series, options) -> HTMLElement`.

`series`: `[{ name, values }]`. `null` is a gap, but every series needs a value at the last time, where its name sits. Options: `times` (required, one label per value), `highlight`, `title`, `unit`, `digits` (by default two decimals, and two significant digits under 1), `format`, `height` (px, default 260, grows so all names fit).

### Knobs

CSS: `--line-chart-stroke` (highlighted), `--line-chart-muted` (the rest).

### Accessibility and motion

One tab stop. The plot is a slider: left and right (or down and up), Page Up, Page Down, Home and End move a cursor, and each position reads out the time and every series. A "Data" table holds all values. Highlighted lines are thicker and their names bold. Under 26rem the names become numbers with a key below. Nothing animates.

### Source

End-of-line labels as on [Our World in Data](https://ourworldindata.org/grapher/life-expectancy) and the [FT coronavirus tracker](https://ig.ft.com/coronavirus-chart/).

## Marey chart

A train timetable for runs that pass through the same stages in order: CI jobs, batches, orders. x is time, y is the stage, one line per run. Slope is speed and a flat stretch is waiting, so queueing shows as a shape you can see across runs. It does not fit pipelines whose stages run in parallel or out of order; a dashboard with one run has no use for it either.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `marey-chart.js`, `marey-chart.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="marey-chart.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="marey-chart.js"></script>
<script>
document.getElementById('slot').append(atelierViz.mareyChart([
  { name: '#4181', queued: 0, stages: [{ start: 0.5, end: 5 }, { start: 5.5, end: 14 }] },
  { name: '#4182', queued: 3, stages: [{ start: 4, end: 9 }, { start: 21, end: null }] },
], { stages: ['build', 'e2e tests'], stallAfter: 8, now: 24 }));
</script>
```

Signature: `atelierViz.mareyChart(runs, options) -> HTMLElement`.

`runs`: `[{ name, queued?, stages: [{ start, end, status? }] }]`, 1 to 200. Times are numbers in one unit. `stages[i]` belongs to the i-th stage name; a run may stop early. `end: null` on the last stage means still running. `status: 'failed'` marks the end with a cross. Overlapping or backwards times throw.

Options: `stages` (names in order, required), `stallAfter` (waits this long or longer are drawn thick and labelled; waits that coincide at one stage are stacked, five deep, then counted as `+n`), `now` (required if a run is still running), `tick(t)` (formats axis and start times), `unit` (of durations, default `'min'`), `digits`, `title`, `rowHeight` (px, default 56).

### Knobs

CSS: `--marey-line`, `--marey-active`, `--marey-stall`.

### Accessibility and motion

The line above the chart names the longest wait. Stalls are thicker and labelled with the duration, so they do not rest on color; a running stage is dashed with an open end. One tab stop: left and right move between runs, which highlights the run and lists its stages. The data table has every stage with start, run time, wait and state. Nothing animates, so reduced motion shows the same chart.

### Source

[Tufte, graphical timetables](https://www.edwardtufte.com/notebook/graphical-timetables/).

## quantile-dots

A distribution drawn as a fixed number of equally likely dots, with a threshold you can move: "4 in 20 above 300 ms". Readers count instead of judging area under a curve. For the chance of missing a latency target, an arrival time or a finish date. Not for comparing many groups (use `ridgeline`) or a forecast over time (use `fan-chart`).

It will not render without `method`, a sentence saying where the samples came from, which is printed under the plot.

### Use
Copy `viz-core.js`, `viz-core.css`, `quantile-dots.js` and `quantile-dots.css`.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="quantile-dots.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="quantile-dots.js"></script>
<script>
document.getElementById('slot').append(atelierViz.quantileDots(
  [182, 205, 214, 231, 240, 244, 262, 290, 335, 480],
  { method: 'Ten timed requests, 24 December.', unit: 'ms', threshold: 300 },
));
</script>
```

Signature: `atelierViz.quantileDots(samples, options) -> HTMLElement`. Options: `method` (required), `dots` (20; 10 to 100, and above 50 counting stops being quick), `threshold` (moved to the nearest column edge), `title`, `unit`, `digits`, `format`.

Dot `i` of `n` is the sample quantile at `(i + 0.5) / n`, with linear interpolation. Columns are equal steps of 1, 2 or 5 times a power of ten, and hold values above their left edge up to and including their right edge. The count is in dots, so it is a chance rounded to 1 in `n`. Events rarer than that do not show; say so where a tail matters.

### Knobs
`--quantile-dots-color` (`--ink-2`), `--quantile-dots-past` (`--accent`), `--quantile-dots-size` (1.5rem at most per dot).

### Accessibility and motion
The plot is an image named with the range and the current count. The threshold is a native range input whose value reads as the count sentence. Dots past it are hollow as well as recoloured. A "Data" table lists every dot's quantile, and the method is ordinary text. Nothing animates.

### Source
Quantile dot plots: [Wilke, Fundamentals of Data Visualization, visualizing uncertainty](https://clauswilke.com/dataviz/visualizing-uncertainty.html).

## Quota meter

Usage against an allowance, with the date it runs out if the pace holds. It answers "when do we get cut off or start paying". `bullet-chart` answers "are we at target", and `level-meter` shows a live level that jitters.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `quota-meter.js`, `quota-meter.css`. The page needs `tokens.css` and a theme, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="quota-meter.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="quota-meter.js"></script>
<script>
document.getElementById('slot').append(atelierViz.quotaMeter({
  label: 'Build minutes', unit: 'min', used: 2240, limit: 3000,
  periodStart: '2026-12-01', periodEnd: '2027-01-01', asOf: '2026-12-21',
}));
</script>
```

### Knobs

- Options: `label`, `used`, `limit`, `unit`, `digits` (0), `periodStart`, `periodEnd` (the reset), `asOf`, `warnAt` (0.8). Dates are `YYYY-MM-DD`, or a date and time ending in `Z` or an offset such as `+01:00`; a time without a zone or an impossible date throws. They are shown in UTC.
- `atelierViz.quotaProjection(options)` returns `{ state, rate_per_day, atReset, runout }`.
- `state` is `limit` at or over the allowance, `warning` from `warnAt` or when the projection runs out before the reset, else `ok`.
- The projection is a straight line: `used` divided by the days since `periodStart`. With less than a day of data there is none. It does not know about weekends or bursts.
- `--quota-height`, `--quota-fill`, `--quota-warn`, `--quota-limit`.

### Accessibility and motion

The bar is a `role="meter"` whose value text gives the amounts and the state. `aria-valuenow` stops at the limit, so overage is in the text. The state is a glyph and words with a rule beside them, never color alone; projected use and overage are hatched. The method behind the date is written under it. Nothing animates.

### Source

[PostHog pricing](https://posthog.com/pricing), [APG meter pattern](https://www.w3.org/WAI/ARIA/apg/patterns/meter/).

## Ridgeline

Stacked, slightly overlapping histograms that compare how a measure is distributed across groups: latency by endpoint or by hour. Overlap hides some of the row above, so read numbers from the p50 / p95 column. No smoothing is applied.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `ridgeline.js`, `ridgeline.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="ridgeline.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="ridgeline.js"></script>
<script>
document.getElementById('slot').append(atelierViz.ridgeline([
  { name: 'GET /search', samples: [120, 150, 180, 190, 240, 520] },
  { name: 'GET /assets', samples: [30, 35, 44, 45, 60, 90] },
], { unit: 'ms', bins: 24 }));
</script>
```

Signature: `atelierViz.ridgeline(rows, options) -> HTMLElement`.

`rows`: `[{ name, samples: number[] }]`, 1 to 60. Options: `domain` `[lo, hi]` (samples outside it throw), `bins` (4 to 200, default 48), `overlap` (default 1.8), `rowHeight` (px, default 30), `title`, `unit`, `digits`, `format`. Each row is normalised to its own sample count and all rows share one height scale.

### Knobs

CSS: `--ridge-stroke`, `--ridge-fill`, `--ridge-median`. Under 30rem the p50 / p95 column is hidden.

### Accessibility and motion

One tab stop; up and down move between groups and highlight the row. The tooltip and table give n, p50, p95 and max. Nothing animates, so reduced motion shows the same chart.

### Source

[D3 ridgeline plot](https://observablehq.com/@d3/ridgeline-plot).

## Scale bar

A bar with a round length (1, 2 or 5 × 10ⁿ) that stays true while the drawing it measures is resized. Use it under plans, sections, maps, micrographs and screenshots. A written ratio such as "1:100" is wrong as soon as the figure changes size. Do not add one to a picture with no real scale.

### Use

Copy `assets/dataviz/scale-bar/scale-bar.css` and `scale-bar.js`. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="scale-bar.css">
<svg id="plan" viewBox="0 0 800 260" width="100%" role="img" aria-label="Weir section"><path d="M0 200H250L300 70H360L640 200H800" fill="none" stroke="currentColor"/></svg>
<scale-bar for="plan" per-unit="15" unit="mm"></scale-bar>
<script src="scale-bar.js"></script>
```

### Knobs

- `for` with `per-unit`: the id of an `<svg>` with a `viewBox` (real length of one viewBox unit) or an `<img>` (of one natural pixel).
- `per-px`, without `for`: real length of one CSS pixel. Use it for a canvas or a zoomable view and set it when the zoom changes.
- `unit`: printed after the number. No conversion is done, so choose a unit that gives readable numbers.
- `--scale-bar-max` (10rem), `--scale-bar-color`.
- `el.update()` after a CSS transform, which `ResizeObserver` does not report. `scaleBar.pick(units_per_px, max_px)` returns `{ value, px }`.

A drawing stretched unevenly throws, because one bar could not be true both ways. A drawing with no size hides the bar.

### Accessibility and motion

The element is an image named "Scale: this bar is 2,000 mm", with the same length printed under it. It is not announced when it changes. The two segments are borders, so forced colours keep them. Nothing animates.

### Source

[Ordnance Survey guidance on scale](https://docs.os.uk/more-than-maps/geographic-data-visualisation/guide-to-cartography/scale).

## Slope chart

Many items at two points in time: before and after a change, last year and this year. The angle shows who moved and which way, and crossings show changes of rank. Every item keeps its label; crowded labels are spread and led back to their value. Use a table instead for more than 60 items, and a line chart when there are more than two time points.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `slope-chart.js` and `slope-chart.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="slope-chart.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="slope-chart.js"></script>
<script>
document.getElementById('slot').append(atelierViz.slopeChart([
  { name: 'search', before: 480, after: 210 },
  { name: 'publish', before: 390, after: 610 },
  { name: 'feed', before: 215, after: 190 },
], { labels: ['2025', '2026'], unit: 'ms', highlight: ['publish'] }));
</script>
```

Signature: `atelierViz.slopeChart(items, options) -> HTMLElement`.

`items`: `[{ name, before, after }]`, 1 to 60. Options: `labels` (required, the two time points), `highlight` (names drawn in the accent), `height` (px, default 320, grows so all labels fit), `title`, `unit`, `digits`, `format`. The vertical scale runs from the smallest to the largest value and does not start at zero; the note under the chart says so.

### Knobs

CSS: `--slope-line`, `--slope-on` (highlighted items).

### Accessibility and motion

One tab stop; left and right walk the items from the top of the later column, and the tooltip gives both values and the change with an arrow. Highlighted items are thicker and their labels bold, so the emphasis does not rest on color. Long names are cut with an ellipsis on narrow screens; the tooltip and data table have them in full. Nothing animates, so reduced motion shows the same chart.

### Source

Not in the research notes. The form follows Tufte's slopegraph.

## Small multiples

One small line panel per entity on one shared y scale, with the average of all panels dashed behind each. Use it where overlaid lines would tangle. For more than about thirty rows, use the horizon chart.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `small-multiples.js`, `small-multiples.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="small-multiples.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="small-multiples.js"></script>
<script>
document.getElementById('slot').append(atelierViz.smallMultiples([
  { name: 'Wet lab', values: [430, 610, 900, 640] },
  { name: 'Dry lab', values: [420, 480, 520, 500] },
], { times: ['09:00', '12:00', '15:00', '18:00'], unit: 'ppm' }));
</script>
```

Signature: `atelierViz.smallMultiples(series, options) -> HTMLElement`.

`series`: `[{ name, values: (number|null)[] }]`, 1 to 100, equal lengths. Options: `times`, `title`, `unit`, `digits`, `format`, `panelHeight` (px, default 56), `sort` (order panels by latest value). The scale always includes zero.

### Knobs

CSS: `--multiples-stroke`, `--multiples-ghost`, `--multiples-panel` (minimum panel width).

### Accessibility and motion

The shared scale is written above the grid. Each panel is a slider and moves a cursor in all panels; up and down change panel. DOM order equals visual order. A data table is under "Data". Nothing animates, so reduced motion shows the same chart.

### Source

[Datawrapper, small multiple line charts](https://academy.datawrapper.de/article/77-how-to-create-small-multiple-line-charts).

## Sparkline table

A plain sortable table with a trend column: one sparkline per row with low, high and last marked, plus those numbers and the change. Use it to scan many measures or entities where exact values matter as much as shape. It is for reading; for selecting and editing rows use the components kit data table.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `sparkline-table.js` and `sparkline-table.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="sparkline-table.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="sparkline-table.js"></script>
<script>
document.getElementById('slot').append(atelierViz.sparklineTable([
  { name: 'p95 latency', values: [240, 231, 262, 219], unit: 'ms' },
  { name: 'Error rate', values: [3.1, null, 2.4, 2.2], unit: '%' },
], { times: ['Mon', 'Tue', 'Wed', 'Thu'], nameLabel: 'Measure' }));
</script>
```

Signature: `atelierViz.sparklineTable(rows, options) -> HTMLElement`.

`rows`: `[{ name, values: (number|null)[], unit?, digits?, format? }]`, 1 to 200, equal lengths, oldest first. Options: `times`, `shared` (one scale for all rows; default each row has its own, and the caption says which), `nameLabel`, `title`, `unit`, `digits`, `format`, `height` (px, default 28). Change is last minus first; for a `%` column it reads in points (`pts`).

### Knobs

CSS: `--sparktable-stroke`, `--sparktable-last`. Under 34rem the Low and High columns are hidden (the marks stay), and under 24rem Change too.

### Accessibility and motion

A real `<table>` with row and column headers. Headers are buttons that sort and set `aria-sort`. The trend column is one tab stop: up and down move between rows in their sorted order, left and right move through time, and each point is announced. Every value is in the data table below. Nothing animates, so reduced motion shows the same chart.

### Source

Sparklines after [Tufte, sparkline theory](https://www.edwardtufte.com/notebook/sparkline-theory-and-practice-edward-tufte/).

## Uptime strip

One tick per day per service with the uptime percentage. A healthy day is a short tick, so trouble is what stands out. Also fits cron runs and test history. With 90 days, each day is about 3px wide on a phone, so there the incidents are read from the table.

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `uptime-strip.js`, `uptime-strip.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="uptime-strip.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="uptime-strip.js"></script>
<script>
document.getElementById('slot').append(atelierViz.uptimeStrip([{ name: 'Search', days: [
  { date: '2026-12-21', status: 'ok' },
  { date: '2026-12-22', status: 'degraded', downtime_min: 41, note: 'Index rebuild' },
  { date: '2026-12-23', status: 'down', downtime_min: 94 },
] }]));
</script>
```

Signature: `atelierViz.uptimeStrip(services, { title?, formatDate? }) -> HTMLElement`. The dates under each strip read "25 December"; pass `formatDate(date)` for another form, or if `date` is not one `new Date` can read. A `title` over a single service stands in for its name.

`services`: `[{ name, days: [{ date, status: 'ok'|'degraded'|'down'|'none', downtime_min?, note? }] }]`, oldest first, up to 400 days. Uptime is 1 minus downtime divided by the minutes in days that have data, rounded down to two decimals.

### Knobs

CSS: `--uptime-ok`, `--uptime-degraded`, `--uptime-down`.

### Accessibility and motion

Status is carried by height and hatching as well as color, and counted in words above each strip. One tab stop; left and right move by day, up and down by service. Incident days and notes are in the data table. Nothing animates, so reduced motion shows the same chart.

### Source

[Statuspage, historical uptime](https://support.atlassian.com/statuspage/docs/display-historical-uptime-of-components/).

## Waffle chart

A share of a whole as 100 squares a reader can count. Good for test results or quota use. Four parts at most; do not use it to compare several wholes (use bullet rows).

### Use

Copy `assets/dataviz/viz-core.js`, `viz-core.css`, `waffle-chart.js`, `waffle-chart.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own), loaded once, and must be UTF-8.

```html
<link rel="stylesheet" href="viz-core.css">
<link rel="stylesheet" href="waffle-chart.css">
<div id="slot"></div>
<script src="viz-core.js"></script>
<script src="waffle-chart.js"></script>
<script>
document.getElementById('slot').append(atelierViz.waffleChart({
  title: 'Storage quota', total: 500, unit: 'GB', restLabel: 'Free',
  parts: [{ label: 'Model checkpoints', value: 212 }, { label: 'Logs', value: 31 }],
}));
</script>
```

Signature: `atelierViz.waffleChart(options) -> HTMLElement`.

Options: `parts: [{ label, value }]` (1 to 4, values 0 or more), `total` (default the sum; the difference becomes an empty "rest"), `restLabel`, `title`, `unit`, `digits`, `format`, `size` (px, default 168). Squares are assigned by largest remainder.

### Knobs

CSS: `--waffle-1` to `--waffle-4` (default `--viz-1` to `--viz-4`).

### Accessibility and motion

Parts differ by fill texture (solid, hatch, dots, cross) as well as color, and the legend lists value and share for each. A part too small for one square says so. One tab stop; arrows move between parts. A data table is under "Data". Nothing animates, so reduced motion shows the same chart.

### Source

[eagereyes on square pie charts](https://eagereyes.org/blog/2008/engaging-readers-with-square-pie-waffle-charts).
