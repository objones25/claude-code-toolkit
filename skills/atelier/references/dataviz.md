# Dataviz

Files are in `assets/dataviz/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [Bullet chart](#bullet-chart): `bullet-chart.css`, `bullet-chart.js`
- [Calendar heatmap](#calendar-heatmap): `calendar-heatmap.css`, `calendar-heatmap.js`
- [Horizon chart](#horizon-chart): `horizon-chart.css`, `horizon-chart.js`
- [Interval plot](#interval-plot): `interval-plot.css`, `interval-plot.js`
- [KPI tile with context](#kpi-tile-with-context): `kpi-tile.css`, `kpi-tile.js`
- [Marey chart](#marey-chart): `marey-chart.css`, `marey-chart.js`
- [Ridgeline](#ridgeline): `ridgeline.css`, `ridgeline.js`
- [Slope chart](#slope-chart): `slope-chart.css`, `slope-chart.js`
- [Small multiples](#small-multiples): `small-multiples.css`, `small-multiples.js`
- [Sparkline table](#sparkline-table): `sparkline-table.css`, `sparkline-table.js`
- [Uptime strip](#uptime-strip): `uptime-strip.css`, `uptime-strip.js`
- [Waffle chart](#waffle-chart): `waffle-chart.css`, `waffle-chart.js`

## Using this kit

Each piece is a function on `window.atelierViz` that takes plain data and returns a `<figure>` holding SVG, HTML labels, tooltips and a data table. They size themselves with percentages and take every color from tokens, so resizing and theme changes need no redraw and there is nothing to destroy. To update data, build a new element and `replaceWith` the old one.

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

Each piece is `assets/dataviz/<name>/<name>.js` and `.css`. Signatures and options are in each README.

### Install

1. Copy `assets/dataviz/viz-core.js`, `assets/dataviz/viz-core.css`, and the `.js` and `.css` of the pieces you use.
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

The figure label reads value, normality and delta. The arrow follows the sign of the change; better or worse is written as a word and colored; out of range is written too. The sparkline is a slider: arrow keys move through time and announce each value. A data table is under "Data". Nothing animates, so reduced motion shows the same chart.

### Source

Sparkline with a normal band: [Tufte, sparkline theory](https://www.edwardtufte.com/notebook/sparkline-theory-and-practice-edward-tufte/).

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

Options: `stages` (names in order, required), `stallAfter` (waits this long or longer are drawn thick and labelled), `now` (required if a run is still running), `tick(t)` (formats axis and start times), `unit` (of durations, default `'min'`), `digits`, `title`, `rowHeight` (px, default 56).

### Knobs

CSS: `--marey-line`, `--marey-active`, `--marey-stall`.

### Accessibility and motion

The line above the chart names the longest wait. Stalls are thicker and labelled with the duration, so they do not rest on color; a running stage is dashed with an open end. One tab stop: left and right move between runs, which highlights the run and lists its stages. The data table has every stage with start, run time, wait and state. Nothing animates, so reduced motion shows the same chart.

### Source

[Tufte, graphical timetables](https://www.edwardtufte.com/notebook/graphical-timetables/).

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

`rows`: `[{ name, values: (number|null)[], unit?, digits?, format? }]`, 1 to 200, equal lengths, oldest first. Options: `times`, `shared` (one scale for all rows; default each row has its own, and the caption says which), `nameLabel`, `title`, `unit`, `digits`, `format`, `height` (px, default 28). Change is last minus first.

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

Signature: `atelierViz.uptimeStrip(services, { title? }) -> HTMLElement`.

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
