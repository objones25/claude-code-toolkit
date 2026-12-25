# Instruments

Files are in `assets/instruments/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [Annunciator panel](#annunciator-panel): `annunciator.css`, `annunciator.js`
- [Departure list](#departure-list): `departure-list.css`, `departure-list.js`
- [Dial gauge](#dial-gauge): `dial-gauge.css`, `dial-gauge.js`
- [Digit readout](#digit-readout): `digit-readout.css`, `digit-readout.js`
- [Flight-strip queue](#flight-strip-queue): `flight-strip.css`, `flight-strip.js`
- [Level meter](#level-meter): `level-meter.css`, `level-meter.js`
- [Punch-card flags](#punch-card-flags): `punch-card.css`, `punch-card.js`
- [Receipt-printer run log](#receipt-printer-run-log): `receipt-log.css`, `receipt-log.js`
- [Split-flap board](#split-flap-board): `split-flap.css`, `split-flap.js`
- [Strip-chart recorder](#strip-chart-recorder): `strip-chart.css`, `strip-chart.js`
- [Tally counter](#tally-counter): `tally-counter.css`, `tally-counter.js`
- [Ticker tape](#ticker-tape): `ticker-tape.css`, `ticker-tape.js`

## Using this kit

Custom elements with no dependencies and no build step. They read only atelier tokens, so they look like brass and glass in nocturne, green on black in phosphor and ink on paper in paper.

| Piece | Use it for | API | Files |
|---|---|---|---|
| split-flap | a few status rows that change rarely | `el.value = [rows]` | `assets/instruments/split-flap/` |
| digit-readout | one number read from across the room | `el.value = 42` | `assets/instruments/digit-readout/` |
| dial-gauge | a bounded value with named zones | `el.value = 37.2` | `assets/instruments/dial-gauge/` |
| strip-chart | a live signal and what happened when | `el.push(v)`, `el.mark(text)` | `assets/instruments/strip-chart/` |
| receipt-log | a run itemized with a total | `el.push({text, right, kind})` | `assets/instruments/receipt-log/` |
| punch-card | booleans in two dimensions | `el.value`, `change` event | `assets/instruments/punch-card/` |
| flight-strip | a job queue with bays and reordering | `el.jobs`, `el.move(id, bay)` | `assets/instruments/flight-strip/` |
| ticker-tape | ambient events or prices | `el.items`, `el.push(item)` | `assets/instruments/ticker-tape/` |
| annunciator | alarms that latch until acknowledged (`<annunciator-panel>`) | `el.set(id, on)` | `assets/instruments/annunciator/` |
| level-meter | jittery levels with a held peak | `el.value = [..]` | `assets/instruments/level-meter/` |
| tally-counter | a count that goes up | `el.increment()` | `assets/instruments/tally-counter/` |
| departure-list | what leaves next, with delays and countdown | `<departure-list>` | `assets/instruments/departure-list/` |

### Install

1. Copy `assets/instruments/instrument.js` and the chosen piece's `.js` and `.css` into the project.
2. Provide the tokens: include atelier foundations `tokens.css`, or define the tokens the piece's CSS and JS read (`grep -o 'var(--[a-z0-9-]*' <piece>.css`; strip-chart and dial-gauge also need `--frame`, `--ease-out`, `--dur-2`, `--font-mono`, `--accent`) from the project's own variables, e.g. `--accent: var(--brand)`. Set `color-scheme: dark` on dark surfaces, because several pieces use `light-dark()`.
3. Load `instrument.js` before the piece script, then feed it real data through the API. Each piece README has a paste-ready snippet.
4. In frameworks, set properties on the element ref; `push()` works only once the element is in the document.

### Taste rules

- One hero instrument per screen. A wall of dials is noise; use charts for comparison.
- Match the object to the data: flaps for rare changes, pen and paper for continuous signals, receipt for a sequence with a sum.
- Always label with units, and name zones with words.
- Do not add glow or chrome gradients. The only sound is the tally counter's opt-in click. The material comes from the theme.
- Never fake liveness: no random jitter on a needle or pen to look busy.

## Annunciator panel

A grid of labelled warning lamps that latch until someone acknowledges them, so an alarm that came and went is still seen. For a fixed, known set of conditions, roughly 4 to 30. For open-ended events use a log; do not use it for ordinary status.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/annunciator/annunciator.js` and `assets/instruments/annunciator/annunciator.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="annunciator.css">
<annunciator-panel id="room" label="Cold room 3" lamps="temp:Temperature high,door:Door open:warn"></annunciator-panel>
<script src="instrument.js"></script>
<script src="annunciator.js"></script>
<script>
  const room = document.getElementById('room');
  room.set('door', true);   // the condition is present
  room.set('door', false);  // gone, but the lamp waits to be seen
  room.addEventListener('acknowledge', (e) => console.log(e.detail.ids));
</script>
```

### Knobs

- `lamps`: comma-separated `id:Name:tone`, tone `bad` (default) or `warn`. Read once on connect.
- `el.set(id, active)`, `el.acknowledge(id?)`, `el.state` (`normal`, `new`, `acked`, `cleared`). Unknown ids throw.
- The `acknowledge` event fires for clicks only. State lives in the element: persist it yourself if it must survive a reload.
- `--annunciator-min`, `--annunciator-flash`.

### Accessibility and motion

Each lamp is a button whose name and visible text carry the state. New alarms and clears are announced politely; for safety alarms also use a channel that does not depend on this page. Lamps flash below 3 times a second; under reduced motion an unacknowledged lamp has a double border instead. Themes with no motion (brutalist) are treated like reduced motion.

### Source

[Annunciator panel](https://en.wikipedia.org/wiki/Annunciator_panel).

## Departure list

A real table of what is leaving next: scheduled time, expected time or delay, destination, platform, status and a countdown. Use it for buses, release windows or a job queue with due times, where columns, long names and "late by how much" matter. `split-flap` is one fixed-width string per row for rare changes, `ticker-tape` is for things nobody must read, and `flight-strip` is a queue that people reorder.

### Use

Copy `assets/instruments/instrument.js`, `departure-list.js` and `departure-list.css`. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="departure-list.css">
<departure-list id="stop">
  <table>
    <caption>Buses</caption>
    <thead><tr><th>Due</th><th>Expected</th><th>To</th><th>Platform</th><th>Status</th><th>In</th></tr></thead>
    <tbody>
      <tr data-id="14" data-delay="6">
        <td><time datetime="2026-12-25T18:12:00">18:12</time></td><td data-col="expected">18:18 +6</td>
        <th scope="row">14 Osier Farm</th><td data-col="platform">C</td><td data-col="status">Held at depot</td><td data-col="due"></td>
      </tr>
    </tbody>
  </table>
</departure-list>
<script src="instrument.js"></script>
<script src="departure-list.js"></script>
<script>document.getElementById('stop').update('14', { delay_min: 9, platform: 'A' });</script>
```

Keep the column order above; the narrow layout places the first cell as the time. Write the Expected cell too, so the page is right without script.

### Knobs

- `data-delay`: whole minutes. `0` prints "on time", a positive or negative number prints the new time and the difference, no attribute prints "no live data" and counts down to the timetable.
- `el.update(id, { delay_min, platform, status })`: `delay_min: null` means unknown. An unknown id or a fractional delay throws.
- `now`: an ISO date and time to start the clock at, for demos and replays.
- `--departure-list-late` (warn): the underline on a late time.

### Accessibility and motion

A table with a caption and column headers; rows become two lines when the list is narrower than 36rem, with table roles set so it is still read as a table. The countdown is not in a live region. Changes made through `update` are announced, at most once every 4 s. The timer runs every 10 s, stops while the tab is hidden or the element is removed, and catches up on return. Rows leave one minute after their expected time, unless focus is inside one. Nothing animates.

### Source

Column set from [search.ch departures](https://search.ch/timetable/Z%C3%BCrich%20HB) and the scheduled and updated times of [flight information displays](https://en.wikipedia.org/wiki/Flight_information_display_system).

## Dial gauge

An analog meter with a damped needle and labelled zones, for one bounded value where "which band is it in" matters more than the digits. For many values side by side, a bullet chart is denser; for progress or unbounded counts, use something else.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/dial-gauge/dial-gauge.js` and `assets/instruments/dial-gauge/dial-gauge.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="dial-gauge.css">
<dial-gauge id="inc" min="30" max="45" value="37" unit="°C" label="Incubator 2"
  zones="30:warn:cold,36.5:good:ok,37.5:warn:warm,39:bad:too hot"></dial-gauge>
<script src="instrument.js"></script>
<script src="dial-gauge.js"></script>
<script>document.getElementById('inc').value = 38.2;</script>
```

### Knobs

- `el.value`, attributes `min`, `max`, `unit`, `label`.
- `zones`: ascending `from:tone:word` entries, tone `good|warn|bad`. A bad entry throws.
- `--dial-gauge-size`, `--dial-gauge-rim`, `--dial-gauge-face`, `--dial-gauge-needle`.

### Accessibility and motion

`role="meter"` with `aria-valuetext` such as "41 °C, too hot". Only a change of zone is announced. Zones differ by stroke weight and dashing as well as colour, and the zone word sits under the dial. The needle has spring physics and a stop pin, steps in 3 degree jumps in phosphor and eink, and jumps straight to the value under reduced motion. Themes with no motion (brutalist) are treated like reduced motion.

### Source

[MDN meter role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/meter_role).

## Digit readout

One number that should be read from across the room: a build clock, queue depth, p95. `segment` draws seven-segment digits with the unlit segments faintly visible; `nixie` draws glass tubes with every digit stacked and one lit. Do not use it for prose or for a table of many numbers.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/digit-readout/digit-readout.js` and `assets/instruments/digit-readout/digit-readout.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="digit-readout.css">
<digit-readout id="p95" digits="4" value="218" unit="ms" label="p95 latency"></digit-readout>
<digit-readout kind="nixie" digits="4" value="04:12" label="Build time"></digit-readout>
<script src="instrument.js"></script>
<script src="digit-readout.js"></script>
<script>document.getElementById('p95').value = 231;</script>
```

### Knobs

- `el.value`: finite number or a string of digits, space, `-`, `.`, `:`. Anything else throws `RangeError`. Format decimals before assigning.
- `digits`: tube count (a `-` takes one). A value that does not fit shows dashes.
- `kind`: `segment` (default) or `nixie`. `unit`, `label`, `announce-ms` (default 5000).
- `--digit-readout-size`, `--digit-readout-lit`, `--digit-readout-unlit`, `--digit-readout-glow` (off in light themes).

### Accessibility and motion

Glyphs are `aria-hidden`; label, value and unit are real hidden text, announced on change at most every 5 s. An overflow is read as "over range" with the true value. Digits fade briefly; under reduced motion they swap.

### Source

[Seven-segment display](https://en.wikipedia.org/wiki/Seven-segment_display), [Nixie tube](https://en.wikipedia.org/wiki/Nixie_tube). Segments are drawn here as SVG, so no font is needed.

## Flight-strip queue

A job queue drawn as racked flight strips: narrow rows with fixed fields that move between bays. Denser than a kanban board, for queues where id, owner and time matter. Not for cards with long descriptions.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/flight-strip/flight-strip.js` and `assets/instruments/flight-strip/flight-strip.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="flight-strip.css">
<flight-strip id="q" label="Render jobs" bays="queued,running,held,done"></flight-strip>
<script src="instrument.js"></script>
<script src="flight-strip.js"></script>
<script>
  const q = document.getElementById('q');
  q.jobs = [{ id: 'R-1041', title: 'Trailer shot 12', owner: 'mira', eta: '14:20', bay: 'queued' }];
  q.addEventListener('move', (e) => console.log(e.detail)); // {id, from, to, index}
  q.move('R-1041', 'running');
</script>
```

### Knobs

- `el.jobs`: `[{id, title, owner, eta, bay}]`, in rack order. Ids must be unique and bays known, or it throws.
- `el.move(id, bay, index)`, `el.remove(id)`. The `move` event fires only for moves the person makes; if saving fails, call `move` to put the strip back and show the error.
- `bays`, `label`. Bays named `running`, `held` and `done` get their own edge styles.
- `--flight-strip-paper`, `--flight-strip-rail`, `--flight-strip-bay-min`.

### Accessibility and motion

Bays are headed lists with counts. Each strip is a button named with all its fields; Shift with arrows reorders or changes bay, and a native select on the strip does the same for touch and screen readers. Dragging works with a mouse. Moves are announced. Strips glide with view transitions where the browser has them; under reduced motion, or without support, they jump. Themes with no motion (brutalist) are treated like reduced motion.

### Source

[Flight progress strip](https://en.wikipedia.org/wiki/Flight_progress_strip).

## Level meter

Bars with fast attack, slow release and a held peak, for levels that jitter: audio, CPU, GPU, IO. The peak marker shows a spike that was too short to see. For a value that changes rarely, use a plain meter or the dial gauge. It is a display of numbers you give it, not an audio analyser or a calibrated VU meter.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/level-meter/level-meter.js` and `assets/instruments/level-meter/level-meter.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="level-meter.css">
<level-meter id="host" label="gpu-node-3" channels="CPU,GPU" warn="70" bad="90" unit="%"></level-meter>
<script src="instrument.js"></script>
<script src="level-meter.js"></script>
<script>document.getElementById('host').value = [38, 93];</script>
```

### Knobs

- `el.value`: one number per channel (a bare number for one channel). Anything else throws.
- `channels` (comma-separated names), `min` (0), `max` (100), `warn`, `bad` (thresholds), `unit`, `label`.
- `--level-meter-height`, `--level-meter-fill`.
- Ballistics: attack time constant 20 ms, release 300 ms, peak held 1.5 s and then falling a third of the range per second.

### Accessibility and motion

Each channel is `role="meter"` with a value text that includes the peak; the number and the word "high" or "over" are visible. Only crossing into the bad zone is announced, at most every 5 s. The warn zone is a narrow stripe and the bad zone a full bar, so they differ without colour. Under reduced motion, or in a theme with no motion, there are no ballistics: the bar shows the latest value, repainted at most twice a second, with the highest value so far as the peak. If your feed updates continuously, give people a way to pause it ([WCAG 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html)).

### Source

[VU meter](https://en.wikipedia.org/wiki/VU_meter), [Peak programme meter](https://en.wikipedia.org/wiki/Peak_programme_meter).

## Punch-card flags

A boolean matrix drawn as a punch card: feature flags by environment, tests by platform, permissions. A punched hole is on; an unpunched one shows its printed column number. Not for tri-state or percentage rollouts.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/punch-card/punch-card.js` and `assets/instruments/punch-card/punch-card.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="punch-card.css">
<punch-card id="flags" label="Storefront flags" rows="new-checkout,gift-wrap" columns="dev,staging,prod"></punch-card>
<script src="instrument.js"></script>
<script src="punch-card.js"></script>
<script>
  const card = document.getElementById('flags');
  card.value = { 'gift-wrap': { prod: true } };
  card.addEventListener('change', (e) => console.log(e.detail)); // {row, column, on}
</script>
```

### Knobs

- `rows`, `columns`: comma-separated names (required), read once when the element connects.
- `el.value`: `{row: {column: boolean}}`. Setting is partial and fires no `change`; an unknown name throws.
- `readonly`, `label`.
- `--punch-card-stock`, `--punch-card-hole`, `--punch-card-cut`.
- Treat a click as a request: if your save fails, set `value` back and show the error.

### Accessibility and motion

Native checkboxes in a `role="grid"` table with row and column headers, each named "flag in environment". The card is one tab stop: arrows move by hole, Home and End go to the row ends (with Ctrl or Command, to the first or last row), Space toggles. Programmatic changes are announced. On/off differs by fill and by the printed digit. The press dip is removed under reduced motion.

### Source

[masswerk virtual keypunch](https://www.masswerk.at/keypunch/).

## Receipt-printer run log

A run log that prints like a till receipt: steps, durations, costs and a total, with paper feeding up out of a slot. Good for agent runs, eval jobs and publish logs. For high-volume logs or searching, use a real log view.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/receipt-log/receipt-log.js` and `assets/instruments/receipt-log/receipt-log.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="receipt-log.css">
<receipt-log id="run" heading="NIGHTLY EVAL #214"></receipt-log>
<script src="instrument.js"></script>
<script src="receipt-log.js"></script>
<script>
  const run = document.getElementById('run');
  run.push({ text: 'build image', right: '1:52' });
  run.push({ text: 'TOTAL', right: '$3.62', kind: 'total' });
</script>
```

### Knobs

- `el.push(string | {text, right, kind})`, kind `item` (default), `note`, `rule`, `total`, `warn`, `bad`; `el.clear()`.
- `heading`, `max` (lines kept, default 200, oldest dropped).
- `--receipt-log-width`, `--receipt-log-height`, `--receipt-log-paper`, `--receipt-log-ink`.
- Printing the page prints the receipt 72 mm wide at full length. Hide your other page content in your own print CSS.

### Accessibility and motion

An ordered list in a focusable, scrollable group. New lines are announced at most every 3 s as a count plus the latest. Warnings carry a triangle, failures the word FAIL and inverted paper. Lines print left to right in steps; under reduced motion they appear at once. It follows the newest line unless you have scrolled up.

### Source

[receiptline](https://github.com/receiptline/receiptline), for layout conventions.

## Split-flap board

A departure board for a few rows of status that change rarely: deploys, departures, an embargo line. The flip pulls the eye to the cell that changed. Do not use it for values that change every few seconds or for long text.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/split-flap/split-flap.js` and `assets/instruments/split-flap/split-flap.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="split-flap.css">
<split-flap id="board" cols="24" label="Deploy queue" value="14:02 API  BOARDING|14:10 WEB  QUEUED"></split-flap>
<script src="instrument.js"></script>
<script src="split-flap.js"></script>
<script>document.getElementById('board').value = ['14:02 API  DEPARTED', '14:10 WEB  BOARDING'];</script>
```

### Knobs

- `el.value`: array of row strings, or one string split on newlines. In the attribute, rows are split on `|`. Text is uppercased on the board.
- `cols`: cells per row (default: longest row). When the parent is narrower, tiles shrink to fit, down to 8.5px type; below that an entry wraps onto indented lines. The text twin keeps it whole. Give the board a parent with a definite width.
- `label`: group name.
- `--split-flap-size`, `--split-flap-speed` (ms per flip, unitless), `--split-flap-tile`, `--split-flap-ink`.
- A change runs at most 7 flips per cell.

### Accessibility and motion

The tiles are `aria-hidden`; the rows are real hidden text, and changed rows are announced at most every 3 s. Under reduced motion, or while offscreen, cells jump to the new text. Status is written as words. Themes with no motion (brutalist) are treated like reduced motion.

### Source

Idea from [Clicktorelease split-flap](https://www.clicktorelease.com/blog/split-flap-display/); code is new.

## Strip-chart recorder

A pen writing a live signal onto paper that keeps moving, with dated annotations. Better than a redrawing line chart for "what just happened": the moment a door opened or a deploy landed stays on the paper. Not for long history or comparing several series.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/strip-chart/strip-chart.js` and `assets/instruments/strip-chart/strip-chart.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="strip-chart.css">
<strip-chart id="fridge" label="Fridge 2 probe" unit="°C" min="0" max="12" seconds="60"></strip-chart>
<script src="instrument.js"></script>
<script src="strip-chart.js"></script>
<script>
  const chart = document.getElementById('fridge');
  setInterval(() => chart.push(4 + Math.random()), 500); // your real reading here
  chart.mark('door open');
</script>
```

### Knobs

- `el.push(value, at_ms?)`, `el.mark(text, at_ms?)`. Times are `performance.now()` milliseconds, in ascending order. A non-finite value throws.
- `min`, `max` (fixed scale; values outside sit on the edge), `seconds` (paper width, default 60), `unit`, `label`.
- `--strip-chart-ink`, `--strip-chart-height`, `--strip-chart-paper`.
- Keeps 3000 samples and 40 marks; raise `SAMPLES_MAX` if `seconds` times your sample rate exceeds it.
- Add `atelier.js` to redraw immediately on a theme change while paused.

### Accessibility and motion

The canvas is `aria-hidden`. The latest value is visible text; a live region speaks changes at most every 10 s. A "Readings" disclosure under the paper gives the window as a table of low, high and marks. "Pause paper" holds the trace, the value and the announcements while samples keep recording. The paper stops drawing offscreen. Under reduced motion it redraws once a second; in phosphor and eink it advances in quarter-second ticks. Themes with no motion (brutalist) are treated like reduced motion.

### Source

[Chart recorder](https://en.wikipedia.org/wiki/Chart_recorder).

## Tally counter

A mechanical counter whose wheels roll over with a carry, for a count that people like watching go up: visitors, deploys, days since. For rates or large changing values, use a readout.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/tally-counter/tally-counter.js` and `assets/instruments/tally-counter/tally-counter.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="tally-counter.css">
<tally-counter id="door" label="Visitors today" digits="4" value="197" button="Count a visitor" sound></tally-counter>
<script src="instrument.js"></script>
<script src="tally-counter.js"></script>
<script>
  const door = document.getElementById('door');
  door.increment();
  door.addEventListener('change', (e) => console.log(e.detail.value));
</script>
```

### Knobs

- `el.value` (integer), `el.increment(n)`. A value that is negative, fractional or too big for the wheels throws `RangeError`.
- `digits` (4), `label`, `button` (adds a press-to-count button with that text), `sound` (an audible click on `increment`, off by default).
- `--tally-counter-size`, `--tally-counter-wheel`, `--tally-counter-ink`.
- The `change` event fires for button presses only. The count is not persisted.

### Accessibility and motion

The wheels are `aria-hidden`; the label and number are real hidden text, announced at most every 3 s. Under reduced motion, or in a theme with no motion, digits change in place and there is no dip and no click. Browsers block sound until the person has interacted with the page.

### Source

[Tally counter](https://en.wikipedia.org/wiki/Tally_counter).

## Ticker tape

A slow horizontal tape of short events or prices, for ambient awareness in a header or on a wall screen. Do not put anything there that must be read: use a list or an alarm.

### Use

Copy `assets/instruments/instrument.js`, `assets/instruments/ticker-tape/ticker-tape.js` and `assets/instruments/ticker-tape/ticker-tape.css`. The page needs `tokens.css`.

```html
<link rel="stylesheet" href="ticker-tape.css">
<ticker-tape id="tape" label="Deploy events"></ticker-tape>
<script src="instrument.js"></script>
<script src="ticker-tape.js"></script>
<script>
  const tape = document.getElementById('tape');
  tape.items = [{ text: '13:02 api shipped', value: '41f2' }];
  tape.push({ text: '13:10 billing rolled back', tone: 'down' });
</script>
```

### Knobs

- `el.items` (replaces), `el.push({text, value, tone})`, tone `up`, `down` or `warn`.
- `speed` (pixels per second, default 35), `max` (items kept, default 30), `label`.
- `--ticker-tape-paper`, `--ticker-tape-gap`.
- The tape moves only when its items are wider than its box.

### Accessibility and motion

The items are a real list; the looping copy is `aria-hidden`. Hover or focus pauses the tape, and a Pause button holds it for touch users ([WCAG 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html)). Pushed items are announced at most every 8 s, latest wins. Tone is a glyph with a name, plus colour. Under reduced motion the tape is a wrapped static list. Themes with no motion (brutalist) are treated like reduced motion.

### Source

[Ticker tape](https://en.wikipedia.org/wiki/Ticker_tape).
