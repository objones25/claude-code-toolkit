# Motion

Files are in `assets/motion/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [change-wake](#change-wake): `change-wake.css`, `change-wake.js`
- [digit-roll](#digit-roll): `digit-roll.css`, `digit-roll.js`
- [load-handoff](#load-handoff): `load-handoff.css`, `load-handoff.js`
- [press-feel](#press-feel): `press-feel.css`
- [press-registration](#press-registration): `press-registration.css`
- [rank-shift](#rank-shift): `rank-shift.css`, `rank-shift.js`
- [saved-confirm](#saved-confirm): `saved-confirm.css`, `saved-confirm.js`
- [spring-lab](#spring-lab): `spring-lab.css`, `spring-lab.js`
- [stagger-in](#stagger-in): `stagger-in.css`
- [theme-wipe](#theme-wipe): `theme-wipe.css`, `theme-wipe.js`
- [view-morph](#view-morph): `view-morph.css`, `view-morph.js`

## Using this kit

Motion here answers a question: where did it go, what changed, what just arrived. If it answers none, leave it out.

| Piece | What it does | Files in `assets/motion/<piece>/` |
|---|---|---|
| spring-lab | Physical springs as `linear()` easings, stepped under steps() themes | `spring-lab.js`, `.css` |
| stagger-in | Entrances: `data-stagger` cascade on load, `data-reveal` and reading bar on scroll | `stagger-in.css` |
| view-morph | Reorder and card-to-detail morphs | `view-morph.js`, `.css` |
| digit-roll | `<digit-roll>` KPI odometer | `digit-roll.js`, `.css` |
| change-wake | Fading marks on text that just changed | `change-wake.js`, `.css` |
| rank-shift | Live re-sorting rows that slide and show places moved | `rank-shift.js`, `.css` |
| press-registration | Entrance where two ink plates snap into register | `press-registration.css` |
| theme-wipe | Theme switch as a circle from the clicked button | `theme-wipe.js`, `.css` |
| load-handoff | Skeleton to content without a jump | `load-handoff.js`, `.css` |
| saved-confirm | "Saved" tick on the control that saved, announced politely | `saved-confirm.js`, `.css` |
| press-feel | Hover and press for buttons and cards, per theme | `press-feel.css` |

### Install a piece

1. Read the piece's README and copy the files it names. None needs `atelier.js`.
2. Provide the tokens: include `assets/foundations/tokens.css` (and a theme), or map the project's variables onto the names the piece reads, mainly `--ease-out`, `--ease-in-out`, `--ease-spring`, `--dur-1`, `--dur-3`, `--dur-4`, `--ink`, `--accent`, `--accent-soft`. For example `:root { --accent: var(--brand-primary); --dur-3: 300ms; }`.
3. Zero the `--dur-*` tokens under `prefers-reduced-motion: reduce` if you define your own.
4. Check the result with reduced motion on.

### Taste rules

- One entrance effect per view. Do not stack stagger-in and press-registration on the same element.
- Reordering: rank-shift for data that re-sorts on its own, view-morph for a change the user made.
- Entrances play on first arrival, not on every data refresh. For refreshes use change-wake or digit-roll.
- Springs are for movement. Fade and color use `--ease-out`.
- Do not hardcode curves or durations; the theme sets the motion character, including stepped motion in phosphor and eink.
- Keep interactive feedback under `--dur-2`. Nothing should make the user wait.
- Never loop motion that carries no information.

## change-wake

Whatever text just changed inside a region stays highlighted and underlined, then fades over a few seconds. For live dashboards, logs and config views where "what moved?" is the question. It uses the CSS Custom Highlight API, so your framework's DOM is never wrapped or classed. Not for regions where most text changes every tick.

### Use
Copy `change-wake.js` and `change-wake.css`.

```html
<link rel="stylesheet" href="change-wake.css">
<div class="change-wake" id="board"><p><span id="riders">18402</span> riders today</p></div>
<script src="change-wake.js"></script>
<script>
  changeWake(board);
  setTimeout(() => riders.textContent = '18455', 1000);
</script>
```

### Knobs
`changeWake(root, { life_ms: 2400 })` returns `destroy()`. CSS: `--change-wake-fill` (`--accent-soft`), `--change-wake-line` (`--accent`). A changed run widens to whole words, so a number lights up entire. At most 300 marks; the oldest goes first. A list that re-creates all its nodes on every update will mark all of them.

### Accessibility and motion
The DOM is untouched, so screen readers hear nothing extra and nothing is announced; add your own `aria-live` where needed. The underline is the non-color cue. Under reduced motion the mark does not fade: it holds, then disappears. Where the API is missing it does nothing.

### Source
[CSS Custom Highlight API](https://developer.mozilla.org/en-US/docs/Web/API/CSS_Custom_Highlight_API).

## digit-roll

An odometer for KPI values: digits roll to the new number, units stay aligned when the number grows. Use it for a handful of headline values that change while someone watches. Not for table columns or anything updating more than about once a second.

### Use
Copy `digit-roll.js` and `digit-roll.css`.

```html
<link rel="stylesheet" href="digit-roll.css">
<p>Requests today <digit-roll id="served" value="1284907" locale="en-US"></digit-roll></p>
<script src="digit-roll.js"></script>
<script>served.value = 1290211;</script>
```

### Knobs
Attributes: `value`, `locale`, `format` (`Intl.NumberFormat` options as JSON). CSS: `--digit-roll-cell` (1.25em), `--digit-roll-dur` (`--dur-4`), `--digit-roll-ease` (`--ease-spring`), `--digit-roll-stagger`, `--digit-roll-color`. A non-numeric `value` throws.

### Fit
The number stays on one line and shrinks to the width of its container, so a long value never spills into the next card. It can only do that where the container's width does not depend on the number: a block, a fixed or `minmax(12rem, 1fr)` grid track, a flex item. In a `1fr` track or a table cell the column grows instead; give it `minmax(0, 1fr)` if it must not.

### Accessibility and motion
Screen readers get the formatted number as text; the rolling digits are `aria-hidden`. It is not a live region, so add `aria-live` on a wrapper only if changes must be announced. Under reduced motion digits change at once.

### Source
No external reference.

## load-handoff

The moment a skeleton turns into content: each placeholder bar travels to where its value landed and dissolves, and the box eases to its new height, so nothing jumps. For tiles and cards fed by a request. Not for long lists or tables, where an instant swap is calmer.

### Use
Copy `load-handoff.js` and `load-handoff.css`. It reads `[data-ghost]` marks and `data-state="loading"`, the markup of the ghost-tile piece (components kit), and also works with your own skeleton marked that way.

```html
<link rel="stylesheet" href="load-handoff.css">
<article id="temp" data-state="loading"><span data-ghost style="background:var(--line);color:transparent">0.0 C</span></article>
<script src="load-handoff.js"></script>
<script>
  setTimeout(() => loadHandoff(temp, () => {
    temp.firstElementChild.textContent = '4.2 C';
    temp.firstElementChild.style.cssText = '';
    temp.dataset.state = 'ready';
  }), 800);
</script>
```

With ghost-tile: `loadHandoff(el, () => { fillValues(); tile.set('ready'); })`.

### Knobs
`--load-handoff-dur` (`--dur-3`), `--load-handoff-ease` (`--ease-in-out`), `--load-handoff-bar` (`--line`). Bars are matched to values by order. A value whose height differs from its bar by more than 1.6 times only cross-fades. At most 60 bars. `commit` must leave the loading state within 2 s or the promise rejects. The box gets `position: relative` if it has none.

### Accessibility and motion
The bars are `aria-hidden`; announcing "loaded" is the skeleton's job (ghost-tile does). Under reduced motion, or where `--dur-3` is 0, only `commit` runs.

### Source
No external reference.

## press-feel

Hover and press for buttons and clickable cards. The same class takes on each theme's character through its shadows and motion: soft lift, offset-print press, inversion, stepped frames. Use it on things that do something when clicked, and nothing else.

### Use
Copy `press-feel.css`.

```html
<link rel="stylesheet" href="press-feel.css">
<button class="press-feel">Report a leak</button>
<button class="press-feel press-feel--card"><strong>Seed swap</strong><br>Saturday 10 January, the shed.</button>
```

### Knobs
Theme-level, all optional: `--hover-lift` (-1px), `--press-offset` (unset: press moves 1px down; set to the offset-shadow distance to press into it), `--hover-fill` (`--surface-2`), `--hover-ink` (`--ink`; set with `--hover-fill` to invert). Per element: `--press-feel-bg`, `--press-feel-ink`, `--press-feel-line`. Text inside takes the hover ink.

### Accessibility and motion
Use a real `button` or `a`. Keyboard focus shows a `--focus` outline; disabled controls are dashed and do not react. Under reduced motion there is no lift or transition; color, shadow and press states still change. Hover styles apply only to pointers that can hover.

### Source
No external reference.

## press-registration

Two ink plates arrive out of register and snap together on a spring. An entrance for a headline, a cover number or a few cards, in any theme. Not for body text or tables: the letters are unreadable until the plates meet.

### Use
Copy `press-registration.css`.

```html
<link rel="stylesheet" href="press-registration.css">
<h1 data-register>Winter issue, off the press</h1>
<div data-register="block">4,120 of 5,000 sheets printed</div>
```

### Knobs
`data-register` (text) or `data-register="block"` (cards). `--press-registration-offset` (0.16em for text, `--space-4` for blocks), `--press-registration-a` (`--viz-1`), `--press-registration-b` (`--viz-2`), `--press-registration-dur`, `--press-registration-ease`, `--press-registration-delay`.

With spring-lab's `springLab.apply()` on the page it uses the bouncy spring; without it, `--ease-spring` and `--dur-4`. To replay, remove `data-register`, read `el.offsetWidth`, and set it again. It takes over the element's `animation`, and a block's `box-shadow` while it runs.

### Accessibility and motion
The text is in the DOM once; plates are shadows, so screen readers hear it once. Under reduced motion nothing animates.

### Source
[Riso misregistration](https://jonathanstephens.us/play/riso/).

## rank-shift

Re-sorts a table body, list or grid and slides each row from where it was, then shows how many places it moved. For leaderboards, "slowest first" tables and queues that reorder while people watch. The page stays clickable, unlike view-morph. Not for re-sorts the reader asked for on hundreds of rows, where an instant change is faster to read.

### Use
Copy `rank-shift.js` and `rank-shift.css`.

```html
<link rel="stylesheet" href="rank-shift.css">
<button id="flip">Re-rank</button>
<ol id="board"><li data-key="p"><span>Priya</span></li><li data-key="m"><span>Marek</span></li></ol>
<script src="rank-shift.js"></script>
<script>flip.onclick = () => rankShift(board, () => board.prepend(board.lastElementChild));</script>
```

### Knobs
`rankShift(container, update, { key, hold_ms })`: `update` must change the DOM synchronously; `key` defaults to `data-key`, so re-rendered rows still match; marks clear after `hold_ms` (4000). CSS: `--rank-shift-dur` (`--dur-3`), `--rank-shift-ease` (`--ease-in-out`), `--rank-shift-up`, `--rank-shift-down`. The mark is drawn after each row's first child. Rows past the 200th move without sliding. Vertical movement only.

### Accessibility and motion
The mark is an arrow and a count, with "up 2" or "down 1" as its spoken text. Focus inside a moved row is kept. Nothing is announced; add a live region if it must be. Under reduced motion rows jump and are still marked.

### Source
No external reference (the FLIP technique: measure, change, invert, play).

## saved-confirm

A tick and the word "Saved" appear on the control that was just saved, settle, and leave. For autosaving settings, toggles and editable table rows, where a toast in a corner is too far from the eye. Not for failures (those need to stay, with a way to retry) or for actions that offer undo (use a toast).

### Use
Copy `saved-confirm.js` and `saved-confirm.css`.

```html
<link rel="stylesheet" href="saved-confirm.css">
<label for="clinic">Clinic name</label> <input id="clinic">
<script src="saved-confirm.js"></script>
<script>
  clinic.onchange = async () => {
    await new Promise((done) => setTimeout(done, 250)); // your save
    savedConfirm(clinic);
  };
</script>
```

### Knobs
`savedConfirm(control, { text, label, hold_ms })` (`'Saved'`, the control's label, 1800). Returns `dismiss()`. `control` may be a `tr`, which gets the mark in its last cell. CSS: `--saved-confirm-color` (`--good`), `--saved-confirm-ink`, `--saved-confirm-bg`. The mark is positioned from the control's offsets and does not move other content, except in table cells, where it sits inline.

### Accessibility and motion
One shared `role="status"` region says "Saved: Clinic name"; the visible mark is `aria-hidden`. Focus does not move. The tick shape and word carry the meaning without color. Under reduced motion or zero durations it appears and disappears without animating.

### Source
No external reference.

## spring-lab

Three damped springs (gentle, snappy, bouncy) compiled to CSS `linear()` easings, with a curve explorer. Use it for things that move in space: drawers, toggles, panels, pills. Not for color or opacity, where overshoot does nothing or clips. Under a `steps()` theme (phosphor, eink) the same spring is redrawn as a staircase with the theme's frame count.

### Use
Copy `spring-lab.js` and `spring-lab.css`.

```html
<link rel="stylesheet" href="spring-lab.css">
<div class="spring-snappy" id="drawer" style="translate:-100% 0">Rollout detail</div>
<script src="spring-lab.js"></script>
<script>
  addEventListener('load', () => {
    springLab.apply();
    requestAnimationFrame(() => drawer.style.translate = '0 0');
  });
</script>
```

### Knobs
- Classes `spring-gentle`, `spring-snappy`, `spring-bouncy` transition `translate`, `scale` and `rotate`.
- `springLab.apply(el = <html>, presets)` writes `--spring-<name>` and `--spring-<name>-dur` on `el`, rewrites them on theme change, and returns a stop function.
- `springLab.solve(el, {stiffness, damping, mass})` returns `{easing, duration_ms, settle_s, frames}` for your own spring.
- `solve()` and copied tokens always carry the spring's real duration. `apply()` writes it as `min(<real>, var(--dur-3) * 1000)`, so a page or theme that zeroes `--dur-3` also zeroes the springs.
- Without the JS the classes use the theme's `--ease-spring` and `--dur-*`.

### Accessibility and motion
Under reduced motion the classes declare no transition and `apply()` durations resolve to 0 through `--dur-3`, so elements jump to their end state. If you paste exported tokens into your own transitions, put those behind `prefers-reduced-motion: no-preference`.

### Source
[linear() on MDN](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/easing-function/linear), [spring drawer](https://www.crea-tech.uk/lab/spring-drawer).

## stagger-in

Entrances in two forms. On load, the children of a container arrive one after another. On a long report, blocks rise as they are scrolled into view, rules draw themselves and a bar shows reading progress. Use it once per view, on first load or when a list is replaced. Not on every re-render, and not in dashboards people scan repeatedly.

### Use
Copy `stagger-in.css`.

```html
<link rel="stylesheet" href="stagger-in.css">
<div class="stagger-in__progress" aria-hidden="true"></div>
<ul data-stagger="wipe">
  <li>Harbor dredging contract goes back to council</li>
  <li>Ferry timetable changes from 4 January</li>
</ul>
<hr data-reveal="rule">
<section data-reveal><h2>Rainfall at the dam</h2><p>48 mm from Friday to Sunday.</p></section>
```

### Knobs
`data-stagger`: `rise` (default), `fade`, `wipe`, `stamp`. On the container or a child: `--stagger-in-step` (half of `--dur-1`), `--stagger-in-delay`, `--stagger-in-dur`, `--stagger-in-ease`, `--stagger-in-distance`, `--stagger-in-max` (12), `--stagger-in-stamp-scale`.

`data-reveal` (rise) or `data-reveal="rule"` on an `hr`: `--stagger-in-ease`, `--stagger-in-distance`, `--stagger-in-reveal-end` (`entry 90%`), `--stagger-in-rule`, `--stagger-in-rule-color`. The progress bar takes `--stagger-in-bar` and `--stagger-in-bar-height`; it is `position: sticky`, so make it a direct child of the body or scroll container.

Items past the 13th share the last delay. Without `sibling-index()` support, `:nth-child` rules give the same result and `--stagger-in-max` has no effect. To replay (after replacing a list), remove the `data-stagger` attribute, force a reflow (`el.offsetWidth`), and set it again. Scroll reveals follow the scrollbar, so themes with zero durations still move them; set `--stagger-in-distance: 0` and drop `data-reveal` where nothing should move.

### Accessibility and motion
Under reduced motion no entrance is declared; the progress bar stays because it only moves when the reader scrolls. Content is in the DOM and accessibility tree from the start. Scroll reveals start at 40% opacity, not hidden, and are off in print. Without `animation-timeline` support, blocks are static and the bar is hidden.

### Source
[sibling-index()](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/sibling-index) and [scroll-driven animations](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Scroll-driven_animations) on MDN.

## theme-wipe

Switches `data-theme` and reveals the new theme as a circle spreading from the button that was pressed. For a theme or light/dark control. Not for automatic theme changes (system preference, time of day), which should not draw attention.

### Use
Copy `theme-wipe.js` and `theme-wipe.css`.

```html
<link rel="stylesheet" href="theme-wipe.css">
<button id="dark">Nocturne</button>
<script src="theme-wipe.js"></script>
<script>dark.onclick = (event) => themeWipe('nocturne', { origin: event });</script>
```

### Knobs
`themeWipe(theme, { origin, target })`: `origin` is a click event or element; `target` (default `<html>`) is the element whose `data-theme` changes, so one section can switch alone. `--theme-wipe-dur` and `--theme-wipe-ease` default to the incoming theme's `--dur-4` and `--ease-in-out`, so phosphor opens in steps and eink flashes.

### Accessibility and motion
Under reduced motion, or without View Transitions, the theme swaps instantly. Focus stays on the button. Mark the chosen button with `aria-pressed`. The page does not take clicks while the circle grows.

### Source
[Same-document view transitions](https://developer.chrome.com/docs/web-platform/view-transitions/same-document).

## view-morph

One function that animates any DOM change between keyed elements with the View Transitions API: list reorder, promote to top, card to detail. Use it when the user should be able to follow where a thing went. Not for high-frequency live updates, because the page does not take input while a transition runs.

### Use
Copy `view-morph.js` and `view-morph.css`.

```html
<link rel="stylesheet" href="view-morph.css">
<button id="promote">Promote last</button>
<ul id="queue"><li data-key="billing">billing-worker</li><li data-key="web">web-frontend</li></ul>
<script src="view-morph.js"></script>
<script>
  const rows = () => [...queue.children].map((li) => [li, li.dataset.key]);
  promote.onclick = () => viewMorph(() => queue.prepend(queue.lastElementChild), rows);
</script>
```

### Knobs
`viewMorph(update, before, after = before)`; `before` and `after` return `[element, key]` pairs. For card to detail, return the card in `before` and the detail box in `after` under the same key. `--view-morph-dur` and `--view-morph-ease` on the first keyed element default to `--dur-3` and `--ease-in-out`.

### Accessibility and motion
Without support or under reduced motion the update runs immediately. Move focus yourself after awaiting the returned promise.

### Source
[Same-document view transitions](https://developer.chrome.com/docs/web-platform/view-transitions/same-document).
