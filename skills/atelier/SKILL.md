---
name: atelier
description: Drop-in design library for HTML/CSS/JS pages, dashboards and apps. It has twelve themes on one token contract, a theme forge that passes WCAG contrast, and dozens of pieces covering motion, print materials (grain, riso, halftone, dither, CRT), generative canvas backgrounds, small SVG charts, live-state instruments (split-flap, dials, seven-segment, strip chart, receipt log) app components (command palette, toasts, data table, log tail, diff, anchored menus), page layouts (app shell, ops grid, long-read, docs, wall board) and type (specimens, fitted headlines, editorial details, aligned numerals) and views of linked data (neighbourhoods, paths, dependency trees, layer maps, matrices). Use when a page or dashboard needs a color theme or palette, animations, effects, textures, a background, charts or components; when it looks generic or AI-made; or when the user names a piece or theme from this library or asks to see it.
---

# Atelier

Every file in `assets/` reads one set of CSS custom properties, defined in `assets/foundations/tokens.css`. Install that file and a theme, and any piece drops in. Change the theme and every piece changes character with it, including how it moves.

## The look comes from the subject

The user has rejected pages whose look was picked from a menu of styles: a green terminal, paper and ink, a dark instrument panel. A theme here is a contrast-safe starting palette, never the answer.

- Write the direction with the `page-direction` skill first. Then retune the closest theme's accent, type or texture until the page passes page-direction's template test, or forge a theme from the subject.
- Two pages in one session never share a theme unchanged.
- A portfolio or project showcase takes no theme (`project-showcase`). Its pieces sit in a plain frame.
- Per screen: one theme (plus at most one nested for contrast), one moment fed by the project's own data (an instrument, a field or a hero chart), at most one material, and motion for entrances and state changes only. Nothing loops behind text people are reading.

## Install

Copy this checklist and tick it off:

```text
- [ ] 1. Theme: does the project already have CSS variables (Tailwind, shadcn --background, a brand file)?
        no  -> copy assets/foundations/tokens.css and a theme from assets/foundations/themes/ (or forge one)
        yes -> copy tokens.css, then map the project's variables onto the contract in one [data-theme="brand"] block
- [ ] 2. Check the theme file: node scripts/check-theme.mjs <theme.css>
        If any pair fails, change that foreground's lightness and repeat step 2 until it prints "all 23 pairs pass".
- [ ] 3. Add the Google Fonts <link> from the theme file's first comment.
- [ ] 4. Put data-theme="<name>" on <html> or on a section.
- [ ] 5. For each piece: copy the files its section in references/<kit>.md lists, paste its snippet, swap in real data.
- [ ] 6. Load the page in a browser. Zero console errors; then once with reduced motion on.
        If a piece shows paper colors inside a dark theme, a theme file was loaded before tokens.css or a token is missing: go back to step 1.
```

Why each step:

- Step 1: tokens use zero specificity, so load order doesn't matter, and each themed element paints its own ground, ink and text face. Themes nest.
- Step 2: mapped brand colors are where contrast fails. The toolkit's `theme_contrast` hook also runs it after every edit to a theme file and reports failing pairs.
- Step 3: without the link, text falls back to Georgia or the system font, and the theme loses its character.
- Step 5: JS pieces that read colors also need `assets/foundations/atelier.js`, loaded first as a classic `<script>`. Some kits share a core file (`assets/dataviz/viz-core.*`, `assets/fields/field-base.js`, `assets/instruments/instrument.js`, `assets/networks/graph-core.js` with `net-ui.js`). Snippets are defaults: keep their structure and class names, change the content.
- `assets/foundations/base.css` is optional. It adds headings, links, focus rings, and each theme's structure (`--backdrop` grids and scanlines, `--heading-rule`). Panels you build use `border: var(--frame)`, so swiss and kinari drop their boxes while eink and brutalist draw hard ones.

## Themes

| Theme | World | Mode |
|---|---|---|
| paper | editorial ink on warm stock | light |
| phosphor | green CRT terminal; motion in `steps()` | dark |
| blueprint | white linework on drafting blue, yellow pencil, grid backdrop | dark |
| riso | two-drum risograph print, offset shadows, dot backdrop | light |
| swiss | white, black, one red, no boxes, heavy heading rules | light |
| nocturne | instrument panel at night, amber indicator | dark |
| eink | greyscale reading device, hard boxes; motion flashes | light |
| museum | gallery wall and object label, oxblood, slow | light |
| almanac | 1970s annual report: cream, brown, orange, mustard, teal | light |
| kinari | Japanese quiet: unbleached stock, sumi, one vermilion, no boxes | light |
| broadsheet | newspaper: newsprint, double rules, grotesk headlines | light |
| brutalist | browser defaults, link blue, Times; no motion at all | light |

Forge a theme from a seed: `node scripts/forge-cli.mjs --name <name> --seed "<subject>" [--dark] [--pairing editorial|instrument|grotesk|technical|print|terminal|book] > <name>.css`. It fills every token and repairs lightness until all 23 contrast pairs pass. A world with a concept (a print process, a device) is written by hand from the closest theme. Change its `--ease-*` and `--frame` too, because a world is also how it moves and how it draws a panel.

## Pieces

Load only the reference for the kit you need. Each has the snippet, knobs, accessibility notes and files for every piece.

| Kit | Reference | Pieces |
|---|---|---|
| Motion | [references/motion.md](references/motion.md) | change-wake, digit-roll, load-handoff, press-feel, press-registration, rank-shift, saved-confirm, spring-lab, stagger-in, theme-wipe, view-morph |
| Materials | [references/materials.md](references/materials.md) | crt-screen, cut-paper, drafting-sheet, engraving-hatch, halftone-fill, hatch-patterns-svg, heading-overprint, letterpress-deboss, paper-grain, press-reveal, riso-overprint, tone-screen |
| Fields | [references/fields.md](references/fields.md) | field-contour, field-dots, field-engrave, field-flow, field-rain, field-tide |
| Dataviz | [references/dataviz.md](references/dataviz.md) | bullet-chart, calendar-heatmap, chart-notes, date-span, fan-chart, horizon-chart, inline-spark, interval-plot, kpi-tile, line-chart, marey-chart, quantile-dots, quota-meter, ridgeline, scale-bar, slope-chart, small-multiples, sparkline-table, uptime-strip, waffle-chart |
| Instruments | [references/instruments.md](references/instruments.md) | annunciator, departure-list, dial-gauge, digit-readout, flight-strip, level-meter, punch-card, receipt-log, split-flap, strip-chart, tally-counter, ticker-tape |
| Components | [references/components.md](references/components.md) | action-bar, anchor-menu, answer-review, cite-box, code-block, command-palette, compare-ab, compare-table, compare-wipe, data-table, date-phrase, diff-view, file-drop, file-tree, filter-bar, form-check, ghost-tile, history-chain, key-hint, link-peek, log-tail, nav-rail, paint-grid, param-list, range-filter, report-table, scrub-number, shortcut-sheet, status-tag, task-list, timeout-warning, toast-stack, tune-panel, undo-action, undo-history, view-switch |
| Layouts | [references/layouts.md](references/layouts.md) | app-shell, changelog, docs-page, line-diagram, long-read, ops-grid, record, settings-page, status-page, step-figure, step-form, wall-board |
| Type | [references/type.md](references/type.md) | data-numerals, editorial, figure-words, fit-headline, footnote-pop, kinetic-line, live-weight, type-specimen, type-tester |
| Networks | [references/networks.md](references/networks.md) | adjacency-matrix, dependency-tree, layer-map, neighbourhood, path-finder |

For charts, the `dataviz` skill decides the form, and atelier's dataviz pieces draw it in the theme.

## Show the library

When the user wants to see the designs, show them running. Run these from this skill's folder. The gallery header links to the atlas, a map of which pieces depend on which and what each token reaches.

**Local server**, to look and iterate on this machine:

```bash
node scripts/serve.mjs                        # whole gallery, opens the browser
node scripts/serve.mjs --piece split-flap     # one demo; an unknown name lists them all
node scripts/serve.mjs --theme riso           # start in a theme
node scripts/serve.mjs --no-open              # only print the URL
```

Run it in the background, give the user the printed `http://127.0.0.1:<port>/...` URL, and stop it when they are done. It binds to 127.0.0.1 and serves only `assets/`.

**Claude artifact**, to share or view inside Claude:

```bash
node scripts/bundle-gallery.mjs <scratch>/atelier-library.html
```

Publish that one file as a private artifact with the `claude-artifacts` tools: call `guide` first, then `publish_files` with `as: index.html`, titled "Atelier library". Fonts load from Google Fonts and fall back to system fonts offline.

## Rules for pieces you add or change

Each rule keeps a piece working in every theme.

- No color literals in a piece. Use tokens, `color-mix(in oklch, var(--accent) 30%, transparent)` or `oklch(from var(--accent) l c h / 0.5)`. A literal breaks at least one of the twelve themes.
- A knob is a `--<piece>-<knob>` property that defaults to a token. Theme-level tokens for one page would leak into every other piece.
- Read tokens from the element, not `:root`, because themes can wrap one section.
- Two-series charts use `--viz-1` (always the accent hue) and `--viz-2`. Status needs a glyph, word or pattern as well as color, because eink is greyscale.
- Anything that animates has a `prefers-reduced-motion` branch with a static state that still makes sense. `--dur-*` drop to 0 under reduced motion, and brutalist sets them to 0 always.
- Charts and instruments carry a text twin (a hidden table, `aria-label` or SVG `<title>`) with the real numbers, and rate-limit `aria-live` updates.
- Canvas and WebGL pieces pause offscreen and on hidden tabs, cap work per frame, redraw on `atelier.onTheme()` and stop in `disconnectedCallback`.
- Text sits on a field or texture only when the field is dimmed (`--field-intensity`) or a surface is behind the text, because fields drop body text below 4.5:1 in several themes.

## Needs

- Node 20 or later for the scripts (standard library only). Without Node the contrast hook stays silent, so run the check in a browser instead.
- Network access for Google Fonts at page load. Offline projects self-host the families named in the theme file.

| Command (from this skill's folder) | Does |
|---|---|
| `node scripts/forge-cli.mjs --name x --hue 220` or `--seed "text"` | prints a full theme; exits 1 if a pair fails |
| `node scripts/check-theme.mjs file.css` | measures every `[data-theme]` block against the 23 pairs; accepts oklch, hex and rgb, and names any token it can't read |
| `node --test scripts/*.test.mjs` | tests the forge, the checker and every shipped theme |
