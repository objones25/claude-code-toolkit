# Layouts

Files are in `assets/layouts/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [App shell](#app-shell): `app-shell.css`
- [Docs page](#docs-page): `docs-page.css`
- [Editorial long-read](#editorial-long-read): `long-read.css`
- [Ops dashboard grid](#ops-dashboard-grid): `ops-grid.css`
- [Settings and detail page](#settings-and-detail-page): `settings-page.css`
- [Wall status board](#wall-status-board): `wall-board.css`

## Using this kit

Six page skeletons with named regions. Pick one by what the reader does, copy its CSS and markup, then fill the regions.

| Template | The reader is | Files in `assets/layouts/<name>/` |
|---|---|---|
| app-shell | moving between sections of a tool all day | `app-shell.css` |
| ops-grid | watching one thing closely, with context | `ops-grid.css` |
| long-read | reading an argument once, top to bottom | `long-read.css` |
| settings-page | finding and changing one setting or detail | `settings-page.css` |
| docs-page | looking something up | `docs-page.css` |
| wall-board | glancing from across the room | `wall-board.css` |

### Install a template

1. Pick one. If two seem to fit, choose by the reader's main action in the table.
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

## Docs page

Three columns: site navigation, article, and the headings on this page. Use it for documentation with more than a handful of pages. Under 68rem the page headings move into a box above the article; under 46rem it is one column and the site navigation folds into a `details` element.

### Use

Copy `assets/layouts/docs-page/docs-page.css`. The page needs `tokens.css`, one theme file, and `<meta name="viewport" content="width=device-width,initial-scale=1">`.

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
<script>
const narrow = matchMedia('(max-width: 46rem)');
const sync = () => { document.querySelector('.docs-page__nav').open = !narrow.matches; };
narrow.addEventListener('change', sync);
sync();
</script>
```

### Knobs

- `--docs-page-nav` (14rem), `--docs-page-toc` (13rem), `--docs-page-measure` (44rem).
- The script closes the navigation on narrow screens. It reads the viewport, so change the query if the page sits in a smaller box.

### Accessibility and motion

Two labelled `nav` landmarks and a `main`. The DOM order is navigation, page headings, article; on wide screens the headings are drawn to the right of the article. Code blocks are focusable so they can be scrolled by keyboard. Nothing animates.

### Source

[Container queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@container).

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
