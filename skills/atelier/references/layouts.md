# Layouts

Files are in `assets/layouts/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [App shell](#app-shell): `app-shell.css`
- [Changelog](#changelog): `changelog.css`, `changelog.js`
- [Docs page](#docs-page): `docs-page.css`, `docs-page.js`
- [Line diagram](#line-diagram): `line-diagram.css`
- [Editorial long-read](#editorial-long-read): `long-read.css`
- [Ops dashboard grid](#ops-dashboard-grid): `ops-grid.css`
- [Record](#record): `record.css`
- [Settings and detail page](#settings-and-detail-page): `settings-page.css`
- [Status page](#status-page): `status-page.css`, `status-page.js`
- [Step figure](#step-figure): `step-figure.css`, `step-figure.js`
- [Step form](#step-form): `step-form.css`, `step-form.js`
- [Wall status board](#wall-status-board): `wall-board.css`

## Using this kit

Twelve layouts: six page skeletons with named regions, and six page or section patterns. Pick one by what the reader does, copy its CSS and markup, then fill the regions.

| Template | The reader is | Files in `assets/layouts/<name>/` |
|---|---|---|
| app-shell | moving between sections of a tool all day | `app-shell.css` |
| ops-grid | watching one thing closely, with context | `ops-grid.css` |
| long-read | reading an argument once, top to bottom | `long-read.css` |
| settings-page | finding and changing one setting or detail | `settings-page.css` |
| docs-page | looking something up | `docs-page.css` |
| wall-board | glancing from across the room | `wall-board.css` |
| step-figure | following a process one state at a time | `step-figure.css`, `.js` |
| step-form | filling in a once-only form, one question per page | `step-form.css`, `.js`, plus form-check and answer-review |
| record | checking a fact about one service, dataset or object | `record.css` |
| status-page | finding out whether a service is down | `status-page.css`, `.js` |
| changelog | seeing what changed in which release | `changelog.css`, `.js` |
| line-diagram | asking where they are in a route or pipeline and what is left | `line-diagram.css` |

### Install a template

1. Pick one. Scripts: `statusPage`, `stepForm` and `changelog` are globals; step-figure is a custom element. If two seem to fit, choose by the reader's main action in the table.
2. Copy its `.css`, and take the markup from its README. Keep the class names; they are the grid areas.
3. Load `tokens.css` and a theme, or map the project's variables onto the tokens (`--bg`, `--surface`, `--ink`, `--line`, `--accent` and so on).
4. Fill regions with the project's real content. Each comment in the snippet names a piece that fits there; copy that piece from its own kit.
5. Check 360px, 768px, 1280px and 1920px wide: no sideways page scroll, and nothing clipped on the wall board.

### Rules

- One template per page. Don't nest a shell inside a dashboard grid.
- Remove a region rather than filling it with a placeholder, and delete its area from the grid.
- The hero region takes one instrument. A second hero means neither is.
- Change widths through the `--<template>-*` properties before editing grid areas.
- Keep DOM order equal to reading order.

## App shell

The frame of a tool people keep open: brand, top bar, side navigation, content, and a slot where a command palette mounts. Use it for an app with several sections. For a single view, use the ops grid or no shell at all. Under 48rem the side navigation becomes a row that scrolls sideways, so no menu button or script is needed. For grouped destinations or a sidebar that collapses, put nav-rail from atelier-components inside `.app-shell__side`; the column follows its width.

### Use

Copy `assets/layouts/app-shell/app-shell.css`. The page needs `tokens.css`, one theme file, and `<meta name="viewport" content="width=device-width,initial-scale=1">`.

```html
<link rel="stylesheet" href="tokens.css">
<link rel="stylesheet" href="app-shell.css">
<div class="app-shell">
  <div class="app-shell__frame">
    <div class="app-shell__brand">Tidewater</div>
    <header class="app-shell__top"><span>Production, eu-west-1</span><button type="button">Search commands</button></header>
    <nav class="app-shell__side" aria-label="Main">
      <ul><li><a href="/deploys" aria-current="page">Deploys <span>3</span></a></li><li><a href="/logs">Logs</a></li></ul>
    </nav>
    <main class="app-shell__main">
      <div class="app-shell__heading"><h1>Deploys</h1><!-- view controls --></div>
      <div class="app-shell__cards">
        <div class="app-shell__card"><!-- kpi tile --></div>
        <div class="app-shell__card"><!-- kpi tile --></div>
      </div>
      <section aria-label="Worker log"><!-- log tail --></section>
    </main>
  </div>
  <div class="app-shell__palette"><!-- pass this element as the command palette's parent --></div>
</div>
```

### Knobs

- `--app-shell-side` (14rem), `--app-shell-pad` (`--space-5`), `--app-shell-card-min` (16rem).
- Mount the command palette in `.app-shell__palette` so it takes the shell's theme.

### Accessibility and motion

Real `header`, `nav` and `main`. The current page is `aria-current="page"`, shown by a bar and weight, not color alone. DOM order equals visual order at every width. Nothing animates.

### Source

[CSS container queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@container).

## Changelog

Releases newest first, with the date in a rail that stays beside its entry, prose for the big change and a tagged list for the small ones. With script it filters by tag. Use a plain list for a feed of one-line notices.

### Use

Copy `changelog.css`, and `changelog.js` if you want the filter. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="changelog.css">
<div class="changelog" id="log">
  <ol class="changelog__list">
    <li class="changelog__entry" id="r-3-2">
      <div class="changelog__rail"><time datetime="2026-12-18">18 Dec 2026</time><span class="changelog__version">3.2.0</span></div>
      <article>
        <h2><a href="#r-3-2">Rollouts can pause</a></h2>
        <p>A rollout now stops at a failing check and waits.</p>
        <ul class="changelog__changes">
          <li data-tag="feature"><span class="changelog__tag">Feature</span><span>Pause on failure</span></li>
          <li data-tag="fix"><span class="changelog__tag">Fix</span><span>Log follow survives restarts</span></li>
        </ul>
      </article>
    </li>
  </ol>
</div>
<script src="changelog.js"></script>
<script>changelog(document.getElementById('log'));</script>
```

`data-tag` is any lowercase word; `feature` and `breaking` have their own look. The entry `id` is its link. Releases with no tagged changes show only under "All". `changelog(root)` returns `{ destroy() }`.

### Knobs

`--changelog-rail` (10rem), `--changelog-top` (sticky offset), `--changelog-dot`.

### Accessibility and motion

An ordered list of articles with headings and `time` elements. Filter buttons are toggle buttons with `aria-pressed`, and the number of matches is announced. Each tag is a word, and "Breaking" also has a double border. A link to a filtered-out release clears the filter. Under 40rem of its own width the date stacks above the entry and no longer sticks. Nothing animates.

### Source

[Linear changelog](https://linear.app/changelog) and [Stripe changelog](https://docs.stripe.com/changelog).

## Docs page

Three columns: site navigation, article, and the headings on this page. Use it for documentation with more than a handful of pages. Under 68rem the page headings move into a box above the article; under 46rem it is one column and the site navigation folds into a `details` element.

### Use

Copy `assets/layouts/docs-page/docs-page.css` and `docs-page.js`. The page needs `tokens.css`, one theme file, and `<meta name="viewport" content="width=device-width,initial-scale=1">`.

```html
<link rel="stylesheet" href="tokens.css">
<link rel="stylesheet" href="docs-page.css">
<div class="docs-page">
  <header class="docs-page__top"><strong>tidectl docs</strong><button type="button">Search</button></header>
  <div class="docs-page__frame">
    <details class="docs-page__nav" open>
      <summary>All pages</summary>
      <nav aria-label="Documentation">
        <span class="docs-page__label">Deploying</span>
        <ul><li><a href="/rollouts" aria-current="page">Rollouts</a></li><li><a href="/rollbacks">Rollbacks</a></li></ul>
      </nav>
    </details>
    <nav class="docs-page__toc" aria-label="On this page">
      <span class="docs-page__label">On this page</span>
      <ul><li><a href="#start">Start a rollout</a></li></ul>
    </nav>
    <main class="docs-page__article">
      <h1>Rollouts</h1>
      <p>A rollout shifts traffic to a new build in steps.</p>
      <h2 id="start">Start a rollout</h2>
      <pre tabindex="0">tidectl rollout api-gateway --build 4f2a91c</pre>
    </main>
  </div>
</div>
<script src="docs-page.js"></script>
<script>
docsPageSpy(document.querySelector('.docs-page'));
const narrow = matchMedia('(max-width: 46rem)');
const sync = () => { document.querySelector('.docs-page__nav').open = !narrow.matches; };
narrow.addEventListener('change', sync);
sync();
</script>
```

### Knobs

- `--docs-page-nav` (14rem), `--docs-page-toc` (13rem), `--docs-page-measure` (44rem).
- `docsPageSpy(root)` marks the section being read in "On this page" with `aria-current="location"` and returns `{ destroy() }`. It assumes the whole page scrolls.
- The inline script closes the navigation on narrow screens. It reads the viewport, so change the query if the page sits in a smaller box.

### Accessibility and motion

Two labelled `nav` landmarks and a `main`. The DOM order is navigation, page headings, article; on wide screens the headings are drawn to the right of the article. Code blocks are focusable so they can be scrolled by keyboard. The current section has a bar and heavier weight. Nothing animates.

### Source

[Container queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@container).

## Line diagram

A route as a list of stops on one line: done, you are here, ahead, skipped and closed. Use it for a release pipeline, an order, onboarding or a real route, where the question is "where am I and what is left". For many runs against time use `marey-chart`; for one state at a time use `step-figure`. It does not draw branches or interchanges; write a change of line in the stop's note.

### Use

Copy `assets/layouts/line-diagram/line-diagram.css`. No script. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="line-diagram.css">
<div class="line-diagram-box">
  <ol class="line-diagram line-diagram--across">
    <li data-state="done"><span class="line-diagram__name">Build</span> <span class="line-diagram__sr">done</span></li>
    <li data-state="skipped"><span class="line-diagram__name">Load test</span> <span class="line-diagram__state">Skipped</span></li>
    <li data-state="current" aria-current="step"><span class="line-diagram__name">Canary</span> <span class="line-diagram__state">You are here</span> <span class="line-diagram__note">5% of requests</span></li>
    <li data-state="closed"><span class="line-diagram__name">Legacy region</span> <span class="line-diagram__state">Closed</span></li>
    <li data-state="next"><span class="line-diagram__name">All regions</span> <span class="line-diagram__sr">ahead</span></li>
  </ol>
</div>
```

Always write the state in words: `__state` shows it, `__sr` keeps it for screen readers where the shape is enough on screen.

### Knobs

- `--line-diagram-color` (accent): the finished line and dots.
- `--line-diagram-dot` (1rem).
- `.line-diagram--across` runs horizontally when the `.line-diagram-box` around it is at least 44rem wide, and vertically below that. Keep it to about seven stops across.

### Accessibility and motion

A plain ordered list, with `aria-current="step"` on the current stop. State is carried by shape and text, not colour: filled disc, double ring, hollow ring, broken ring, crossbar. All are drawn with borders, so forced colours keep them. A linked stop is in the normal tab order. Nothing animates.

### Source

The line strip on a platform panel in [Mijksenaar's metro sign study](https://www.mijksenaar.com/wp-content/uploads/2025/07/ENG_2025-June_-MijksenaarLab_MetroSign-1.pdf) and the station dots on the [KickMap](https://www.kickmap.com/about.html).

## Editorial long-read

A report or article: title block, a text measure, sidenotes in the margin, figures that break out of the measure, and footnotes. Use it for something read once, top to bottom. From 58rem of width, notes move to the margin; below that they sit inline with a rule on the left. Write each sidenote right after the paragraph it belongs to, or it will not share that paragraph's row. A note much taller than its paragraph leaves a gap, so keep notes short.

### Use

Copy `assets/layouts/long-read/long-read.css`. The page needs `tokens.css`, one theme file, and `<meta name="viewport" content="width=device-width,initial-scale=1">`.

```html
<link rel="stylesheet" href="tokens.css">
<link rel="stylesheet" href="long-read.css">
<article class="long-read">
  <header class="long-read__head">
    <h1>Route 14 was late most often after it left the bridge</h1>
    <p class="long-read__standfirst">A year of arrival times shows where the night bus loses its schedule.</p>
    <p class="long-read__byline">Transit desk, 24 December 2026</p>
  </header>
  <div class="long-read__body">
    <p>South of the bridge, barely one bus in two is on time.<sup><a href="#fn1" id="ref1" aria-label="Footnote 1">1</a></sup></p>
    <aside class="long-read__note">On time means no more than three minutes late.</aside>
    <h2>Four stops, one pattern</h2>
    <figure class="long-read__wide"><!-- wider than the text --><figcaption>Minutes late by month.</figcaption></figure>
    <figure class="long-read__full"><!-- edge to edge --><figcaption>Very late runs per day.</figcaption></figure>
  </div>
  <footer class="long-read__foot">
    <ol><li id="fn1">From the on-board log. <a href="#ref1" aria-label="Back to text">&#8617;</a></li></ol>
  </footer>
</article>
```

### Knobs

- `--long-read-measure` (34rem), `--long-read-note` (15rem), `--long-read-gap` (`--space-6`).
- Body children: plain elements take the measure; `__note`, `__wide`, `__full` move out of it.
- For entrance effects and a reading bar, add stagger-in from atelier-motion.

### Accessibility and motion

Notes are `aside` elements in reading order, so they are heard next to their paragraph. Footnotes are linked both ways and the target is tinted. The layout does not animate.

### Source

[Tufte CSS](https://edwardtufte.github.io/tufte-css/) for sidenotes beside the text.

## Ops dashboard grid

A dashboard with a fixed reading order: a KPI row, one hero instrument, one main chart and a side log. Use it when one thing matters most and the rest explains it. If every panel is equally important, use small multiples. At 76rem and up, hero, chart and log sit side by side; from 44rem the chart drops to its own row; below that everything stacks in DOM order.

### Use

Copy `assets/layouts/ops-grid/ops-grid.css`. The page needs `tokens.css`, one theme file, and `<meta name="viewport" content="width=device-width,initial-scale=1">`.

```html
<link rel="stylesheet" href="tokens.css">
<link rel="stylesheet" href="ops-grid.css">
<div class="ops-grid" data-density="compact">
  <div class="ops-grid__areas">
    <header class="ops-grid__head"><h1>Sample storage, Building C</h1><!-- density control --></header>
    <section class="ops-grid__kpis" aria-label="Key figures">
      <div><!-- kpi tile --></div><div><!-- kpi tile --></div><div><!-- kpi tile --></div><div><!-- kpi tile --></div>
    </section>
    <section class="ops-grid__hero" aria-label="Incubator 2"><!-- dial gauge, strip chart --></section>
    <section class="ops-grid__chart"><h2>Compressor load, last 12 hours</h2><!-- horizon chart --></section>
    <section class="ops-grid__log" aria-label="Events"><!-- log tail --></section>
  </div>
</div>
```

### Knobs

- `data-density`: `compact`, `roomy`, or leave empty. Density changes gaps, padding, KPI width, KPI value size and log height.
- `--ops-grid-gap`, `--ops-grid-pad`, `--ops-grid-hero` (18rem), `--ops-grid-log` (23rem), `--ops-grid-kpi-min` (14rem).

### Accessibility and motion

Each region is a labelled section. Order in the DOM is KPIs, hero, chart, log, which is also the stacked order. In the two-column layout the log sits beside the hero, so keyboard order goes hero, chart, log there. Nothing animates.

### Source

[CSS container queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@container).

## Record

One page for one thing: a service, model, dataset, project or catalogue object. An identifier, a title, a short block of key facts, named groups of fields, a permalink and the date the record was last updated. Use it where people arrive to check a fact. It is not a landing page, and a list of many things belongs in a table.

### Use

Copy `assets/layouts/record/record.css`. No script. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="record.css">
<article class="record">
  <header class="record__header">
    <p class="record__id">DS-0042</p>
    <h1 class="record__title">River Ardle stage readings</h1>
    <dl class="record__lead">
      <div><dt>Held by</dt><dd>Hydrology</dd></div>
      <div><dt>Licence</dt><dd></dd></div>
    </dl>
  </header>
  <section class="record__group">
    <h2>Measurement</h2>
    <dl class="record__fields"><div><dt>Sensor</dt><dd>Downward-looking radar</dd></div></dl>
  </section>
  <footer class="record__foot">
    <p>Permalink <a href="https://data.example.org/records/DS-0042">https://data.example.org/records/DS-0042</a></p>
    <p>Record updated <time datetime="2026-12-01">1 December 2026</time>. This dates the description, not the readings.</p>
  </footer>
</article>
```

Each `<div>` in a `dl` holds one `dt` and its `dd`. Leave a `dd` completely empty (no spaces) and it prints "Not recorded".

### Knobs

- `--record-label-width` (11rem), `--record-measure` (46rem).

### Accessibility and motion

Headings and real description lists, so each value is announced with its label. "Not recorded" is CSS generated content, which current browsers include in the accessibility tree; it is not found by in-page search or copied. Labels stack above values when the record is narrower than 34rem. Nothing animates.

### Source

The object pages of the [Getty](https://www.getty.edu/art/collection/object/103RKV) (summary first, full details below, "last updated" explained) and the [V&A](https://collections.vam.ac.uk/item/O78889/strawberry-thief-furnishing-fabric-morris-william/) (record URL and created date).

## Settings and detail page

Sections of labelled rows with an in-page navigation that stays in view. Use it for preferences or for one record's details (a customer, a device). For two or three fields, a plain form is enough. Under 48rem the navigation becomes a sticky strip across the top and each row stacks.

### Use

Copy `assets/layouts/settings-page/settings-page.css`. The page needs `tokens.css`, one theme file, and `<meta name="viewport" content="width=device-width,initial-scale=1">`.

```html
<link rel="stylesheet" href="tokens.css">
<link rel="stylesheet" href="settings-page.css">
<main class="settings-page">
  <div class="settings-page__frame">
    <header class="settings-page__head"><h1>Publishing</h1><p>Changes apply after you save.</p></header>
    <nav class="settings-page__nav" aria-label="On this page">
      <ul><li><a href="#schedule" aria-current="true">Schedule</a></li><li><a href="#review">Review</a></li></ul>
    </nav>
    <div class="settings-page__content">
      <section class="settings-page__section" id="schedule">
        <h2>Schedule</h2>
        <div class="settings-page__row"><div><label for="am">Morning edition</label><p>Queued stories go out together.</p></div><div><input type="time" id="am" value="06:00"></div></div>
      </section>
      <section class="settings-page__section" id="review">
        <h2>Review</h2>
        <div class="settings-page__row"><div><label for="words">Long-read threshold</label><p>Adds the copy desk.</p></div><div><input type="number" id="words" value="1800"></div></div>
        <button type="button" class="settings-page__button">Save publishing settings</button>
      </section>
    </div>
  </div>
</main>
<script>
const links = [...document.querySelectorAll('.settings-page__nav a')];
const spy = () => {
  const end = innerHeight + scrollY >= document.documentElement.scrollHeight - 2;
  const at = end ? links.at(-1) : links.findLast((a) => document.querySelector(a.hash).getBoundingClientRect().top < innerHeight * 0.3) ?? links[0];
  links.forEach((a) => a.setAttribute('aria-current', a === at));
};
addEventListener('scroll', spy, { passive: true });
spy();
</script>
```

### Knobs

- `--settings-page-nav` (13rem), `--settings-page-width` (66rem), `--settings-page-label` (18rem).
- The script only marks the current section. Without it the links still work.

### Accessibility and motion

Plain anchor links and real labels. The current section gets `aria-current`, a bar and weight. The layout does not animate and does not force smooth scrolling.

### Source

[CSS container queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@container).

## Status page

A public service-status page: a banner, disrupted services listed worst first with a reason and an expected end, healthy ones folded into one "N others: operational" line, 90 days of uptime per service and past incidents by day. Use it for a service other people depend on. For history alone use `uptime-strip`; for a fixed board of lamps use `annunciator`.

### Use

Copy `status-page.css` and `status-page.js`. For the uptime strips also copy `viz-core.js`, `viz-core.css`, `uptime-strip.js` and `uptime-strip.css` from `atelier-dataviz`. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="status-page.css">
<section class="status-page" id="board" aria-label="Service status">
  <p class="status-page__banner" data-state="degraded">1 service is degraded</p>
  <p class="status-page__updated">Updated <time datetime="2026-12-25T14:02Z">14:02 UTC</time></p>
  <ul class="status-page__components" aria-label="Services">
    <li class="status-page__component" id="holds">
      <div class="status-page__row"><h3 class="status-page__name">Holds</h3><span class="status-page__state" data-state="degraded">Degraded</span></div>
      <p class="status-page__until">Since 11:20 UTC. Expected back by <time datetime="2026-12-25T16:00Z">16:00 UTC</time></p>
      <details class="status-page__reason"><summary>Reason</summary><p>A notice run is slowing the database.</p></details>
      <div class="status-page__uptime"></div>
    </li>
  </ul>
  <h2 class="status-page__heading">Past incidents</h2>
  <ol class="status-page__days">
    <li class="status-page__day">
      <h3><time datetime="2026-12-25">25 December</time></h3>
      <div><div class="status-page__incident"><h4>Slow holds</h4>
        <ol class="status-page__updates"><li><span><b>Identified</b><time datetime="2026-12-25T11:45Z">11:45 UTC</time></span><p>The notice run is competing with holds.</p></li></ol>
      </div></div>
    </li>
    <li class="status-page__day"><h3><time datetime="2026-12-24">24 December</time></h3><p class="status-page__quiet">No incidents reported</p></li>
  </ol>
</section>
<script src="status-page.js"></script>
<script>const board = statusPage(document.getElementById('board'));</script>
```

A strip goes into each `.status-page__uptime`:

```js
slot.append(atelierViz.uptimeStrip([{ name: 'Holds', days }], { title: 'Holds uptime, 90 days' }));
```

### Knobs

- `statusPage(root)` returns `{ set(id, state, { updated }) }`. `state` is `outage`, `degraded`, `maintenance` or `ok`; `updated` is an ISO time for the "Updated" line.
- `set` changes the word, the order and the banner. It does not write a new reason or end time, so add those yourself for a newly disrupted service. Going back to `ok` removes them.
- Always keep the "Updated" line: a status without its age cannot be trusted.

### Accessibility and motion

Each state is a word, a glyph and a border style as well as a color. Changes made with `set` are announced once through a `role="status"`; loading the page announces nothing. The healthy services and each reason are native `<details>`. Without script every service is listed in the order written, with the banner as authored. Nothing animates.

### Source

[Vercel status](https://www.vercel-status.com/), [TfL severity levels](https://api.tfl.gov.uk/Line/Meta/Severity), [GTFS Realtime reference](https://gtfs.org/documentation/realtime/reference/).

## Step figure

One figure read one state at a time, with Previous, Next and a scrubber. For a rollout, a retry ladder, an algorithm. Nothing plays by itself and the ends do not loop. With `layout="scrolly"` in a box at least 720px wide, the figure sticks while the step text scrolls past it. Do not use it when the states make more sense side by side.

### Use

Copy `step-figure.css` and `step-figure.js`. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="step-figure.css">
<step-figure label="Retries" layout="scrolly">
  <section data-step="First call">
    <svg data-art viewBox="0 0 100 20" role="img" aria-label="One attempt, failed"><text x="4" y="14">x</text></svg>
    <p>The first call fails. The client waits 1 s.</p>
  </section>
  <section data-step="Second call">
    <svg data-art viewBox="0 0 100 20" role="img" aria-label="Two attempts, both failed"><text x="4" y="14">x x</text></svg>
    <p>The second fails. The wait doubles.</p>
  </section>
</step-figure>
<script src="step-figure.js"></script>
```

2 to 30 steps. Each needs `data-step` (its short name) and, as its first child, an element marked `data-art`. Draw each state in full; avoid repeated `id`s across states.

The element has a settable `index` and fires `step` with `detail.index`.

### Knobs

`--step-figure-top` (where the figure sticks, default 22vh), `--step-figure-step` (scroll length of a step, default 60vh), `--step-figure-gap`.

### Accessibility and motion

Two buttons and a native range input. The range reads "2 of 5" and the step's name, and using a control announces the step's text politely. At the ends the buttons are `aria-disabled`, so focus stays on them. Hidden states are removed from the accessibility tree. Without script, and in scrolly layout under reduced motion or in a narrow box, every figure shows in order with its text. The stepper stays a stepper under reduced motion and swaps without a cross-fade. Printing shows all steps.

### Source

[Previous and next step controls at nan.fyi](https://www.nan.fyi/magic-motion), [a scrubbed simulation at samwho.dev](https://samwho.dev/memory-allocation/), and [The Pudding on sticky scrollytelling](https://pudding.cool/process/scrollytelling-sticky/).

## Step form

One question per page, with a back link, a step count and a check-your-answers page at the end. Use it for applications and set-up flows that people do once, on any device. For a form someone fills daily, or two or three fields, use one page with `form-check`. Questions that depend on earlier answers are not handled.

### Use

Copy `step-form.css` and `step-form.js`, plus `form-check.{css,js}` and `answer-review.{css,js}` from the components kit.

```html
<link rel="stylesheet" href="form-check.css">
<link rel="stylesheet" href="answer-review.css">
<link rel="stylesheet" href="step-form.css">
<form class="step-form" id="apply" method="post" action="/apply">
  <section class="step-form__step" id="name-step">
    <h1 class="step-form__question"><label class="form-check__label" for="name">What is your full name?</label></h1>
    <div class="form-check__field"><input class="form-check__control" id="name" name="name" required data-msg-required="Enter your full name"></div>
  </section>
  <section class="step-form__step" id="check-step" data-review hidden>
    <h1 class="step-form__question">Check your answers</h1>
    <dl class="answer-review">
      <div class="answer-review__row" data-for="name"><dt>Name</dt><dd class="answer-review__value"></dd><dd><a class="answer-review__change" href="#name">Change<span class="answer-review__hidden"> name</span></a></dd></div>
    </dl>
  </section>
  <div class="step-form__send"><button class="form-check__submit" type="submit">Send application</button></div>
</form>
<script src="form-check.js"></script>
<script src="answer-review.js"></script>
<script src="step-form.js"></script>
<script>stepForm(document.getElementById('apply'));</script>
```

Listen for `submit` after calling `stepForm`. `event.defaultPrevented` is false only when every question is answered and the reader pressed send.

### Knobs

- `stepForm(form, { rules })`: `rules` is `{ fieldName: (value, form) => message or '' }`, as in `form-check`; a group's rule gets the chosen value (radios) or an array (checkboxes). Returns `{ destroy() }`.
- `--step-form-width` (38rem).

### Where answers live

In the form's own fields, and the step in the URL hash. Nothing is written to storage. With `method="get"`, answers in the query string are read back on load. With `method="post"` a reload empties the fields and returns to the first unanswered step; save on the server between steps if that matters. A link to a later step cannot skip an unanswered question. Do not use `get` for personal or secret data: the URL is kept in history and server logs.

### Accessibility and motion

Each question's heading is its field's label, and takes focus when the step changes. The document title reads "Step 2 of 5: ...", with "Error: " in front while there is a problem. Errors are `form-check`'s summary at the top of the step, focused, with links to the fields and the same words as beside them. Browser Back and Forward move between steps with answers intact. A "Change" link goes to its question, and Continue returns to the same link. Enter continues from a text field. Without script all questions show on one page with one send button and the browser's own validation. No motion.

A radio or checkbox group is one question: `<fieldset class="form-check__group" id="size" data-required data-msg-required="Pick a size">` with a `<legend>`, checked as in `form-check`. Its review row uses `data-for="size"`.

### Source

[GOV.UK Question pages](https://design-system.service.gov.uk/patterns/question-pages/): start with one question per page, label as heading, a back link, do not break the browser's Back, and add a progress indicator only if research shows it helps (this piece shows a text count). [Check answers](https://design-system.service.gov.uk/patterns/check-answers/): return to the review after a change, not through the whole flow again. These are the system's guidance, not published studies.

## Wall status board

One screen for a TV across the room: a heading with a clock, a main board, a side column of big numbers and a bottom strip. No scrolling on a landscape screen, so it holds a fixed, small amount: about four board rows, three numbers and two service strips. Do not use it for anything people need to click. On portrait screens or under 60rem it stacks and scrolls.

### Use

Copy `assets/layouts/wall-board/wall-board.css`. The page needs `tokens.css`, one theme file, and `<meta name="viewport" content="width=device-width,initial-scale=1">`.

```html
<link rel="stylesheet" href="tokens.css">
<link rel="stylesheet" href="wall-board.css">
<main class="wall-board">
  <header class="wall-board__head"><h1>News desk</h1><time class="wall-board__clock">13:47</time></header>
  <section class="wall-board__main" aria-label="Publish queue"><!-- split-flap board, about 30 columns --></section>
  <aside class="wall-board__side" aria-label="Today"><!-- up to three digit readouts --></aside>
  <section class="wall-board__strip" aria-label="Services"><!-- uptime strip --></section>
</main>
```

### Knobs

- `--wall-board-gap` (2.2vmin), `--wall-board-side` (30%).
- Inside the board `--text-xs` to `--text-l`, `--split-flap-size` and `--digit-readout-size` are set in `vmin`, so pieces placed in it grow with the screen.
- Content that does not fit is clipped, so check it at the TV's resolution.

### Accessibility and motion

Sizing is an estimate: on a 55-inch 16:9 screen (about 685 mm tall), `3.4vmin` board text has capitals about 16 mm high, readable from 3 m; `2.5vmin` labels are about 12 mm and take more effort. It was not tested on a television. The layout does not animate.

### Source

Layout is new. Board and digits are pieces from atelier-instruments.
