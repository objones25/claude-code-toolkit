# Components

Files are in `assets/components/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [Anchor menu and tooltip](#anchor-menu-and-tooltip): `anchor-menu.css`, `anchor-menu.js`
- [Command palette](#command-palette): `command-palette.css`, `command-palette.js`
- [Data table](#data-table): `data-table.css`, `data-table.js`
- [Diff view](#diff-view): `diff-view.css`, `diff-view.js`
- [File drop](#file-drop): `file-drop.css`, `file-drop.js`
- [Form check](#form-check): `form-check.css`, `form-check.js`
- [Ghost tile: loading, empty and failed](#ghost-tile-loading-empty-and-failed): `ghost-tile.css`, `ghost-tile.js`
- [Key hint](#key-hint): `key-hint.css`, `key-hint.js`
- [Live log tail](#live-log-tail): `log-tail.css`, `log-tail.js`
- [Nav rail](#nav-rail): `nav-rail.css`, `nav-rail.js`
- [Shortcut sheet](#shortcut-sheet): `shortcut-sheet.css`, `shortcut-sheet.js`
- [Toast stack](#toast-stack): `toast-stack.css`, `toast-stack.js`
- [Undo instead of confirm](#undo-instead-of-confirm): `undo-action.css`, `undo-action.js`
- [View switch: segmented control and tabs](#view-switch-segmented-control-and-tabs): `view-switch.css`, `view-switch.js`

## Using this kit

Fourteen pieces for the parts of an app people touch all day. No build step, no dependencies. Each takes its character from the theme around it: swiss is hard edges and red, riso offset shadows, nocturne soft depth, phosphor a terminal.

### Pieces

| Piece | What it does | Files in `assets/components/<name>/` |
|---|---|---|
| command-palette | Fuzzy-ranked actions on a `<dialog>` | `command-palette.css`, `.js` |
| key-hint | Keycaps that sink while the real key is held | `key-hint.css`, `.js` |
| toast-stack | Popover toasts that also write a history | `toast-stack.css`, `.js` |
| log-tail | Follows new lines, pauses on scroll-up, counts the missed | `log-tail.css`, `.js` |
| diff-view | Side by side, unified when narrow | `diff-view.css`, `.js` |
| anchor-menu | Menu and tooltip on CSS anchor positioning, with fallback | `anchor-menu.css`, `.js` |
| view-switch | Segmented control and tabs with a sliding marker | `view-switch.css`, `.js` |
| data-table | Sort, keyboard row selection, shift-range, inline edit, sticky header | `data-table.css`, `.js` |
| undo-action | Acts at once with Undo in a toast; hold-to-confirm for the irreversible | `undo-action.css`, `.js` and toast-stack |
| form-check | Validates after leaving a field, summary with links on submit | `form-check.css`, `.js` |
| nav-rail | Folding sidebar groups, current page, collapsed rail of short labels | `nav-rail.css`, `.js` |
| shortcut-sheet | "?" overlay that lists and binds the palette's actions | `shortcut-sheet.css`, `.js` and key-hint |
| file-drop | Upload with progress, cancel, retry and a stated reason for refusal | `file-drop.css`, `.js` |
| ghost-tile | Loading, empty and failed states shaped by the tile's own markup | `ghost-tile.css`, `.js` |

### Install a piece

1. Read the piece's section (its README in the lab), then copy its current `.css` and `.js` into the project.
2. Load `atelier-foundations/assets/tokens.css` and one file from `themes/`, and set `data-theme` on `<html>` or a section. If the project has its own variables, map them instead, for example `:root { --bg: var(--app-background); --ink: var(--app-text); --accent: var(--app-brand); }`. Every token the piece's CSS reads must be defined, and text on `--accent` must reach 4.5:1 as `--accent-ink`.
3. Scripts are classic scripts that set one global each (`commandPalette`, `keyHint`, `toastStack`, `logTail`, `diffView`, `anchorMenu`/`anchorTip`, `viewTabs`, `ghostTile`, `dataTable`, `undoActions`/`holdAction`, `formCheck`, `navRail`, `shortcutSheet`, `fileDrop`). Load them before the code that calls them.
4. Feed them the project's real data and verbs. Call `destroy()` when a framework unmounts the element.

### Taste rules

- One accent fill per region: the primary button, the selected row, the marker.
- Reversible actions get Undo, never a confirm dialog. Keep hold-to-confirm for what can't be undone.
- Keep one action list and give it to both command-palette and shortcut-sheet.
- Name the action on the control: "Roll back production", not "Confirm".
- Errors say what happened and what to do next, and they stay on screen.
- No open animation on anything used many times an hour.
- Shadows and radii come from the theme. Don't add your own.
- Status is a word or shape first; colour only repeats it.
- Put key hints next to actions people repeat, nowhere else.

### Check

## Anchor menu and tooltip

A dropdown menu and a tooltip placed with CSS anchor positioning, with measured coordinates where the browser lacks it. Use the menu for row actions and the tooltip for one sentence of why. Never put anything interactive in the tooltip.

### Use

Copy `anchor-menu.css` and `anchor-menu.js`.

```html
<link rel="stylesheet" href="anchor-menu.css">
<button type="button" popovertarget="actions">Actions</button>
<div id="actions" popover role="menu" aria-label="Deploy actions">
  <button type="button" role="menuitem">Deploy now <span class="anchor-menu__hint">D</span></button>
  <button type="button" role="menuitem">Cancel build</button>
</div>
<button type="button" id="why">Why is it waiting?</button>
<script src="anchor-menu.js"></script>
<script>
  anchorMenu(document.getElementById('actions'));
  anchorTip(document.getElementById('why'), 'One production deploy runs at a time.');
</script>
```

### Knobs

- CSS: `--anchor-menu-width` (15rem), `--anchor-menu-gap`.
- `anchorMenu(menu, { fallback })` and `anchorTip(trigger, text, { fallback })`; `fallback: true` forces the script path for testing.
- Items are read when the menu is wired. `aria-disabled="true"` items stay focusable and do nothing.
- Menu hints are labels only; bind the keys yourself.

### Accessibility and motion

Menu button pattern: Down or Up opens at the first or last item, arrows wrap, Home, End and first-letter jump, Esc and Tab close and return to the button. The tooltip opens on hover and focus, stays while the pointer is on it, closes on Esc and is linked with `aria-describedby`. Reduced motion removes the fade.

### Source

[`position-area`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/position-area) and [`anchor-name`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/anchor-name) (MDN lists these as newly available since January 2026, as of 2026-12-24, which is why there is a fallback), [Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API).

## Command palette

A searchable list of every action, on a native `<dialog>`. Reach for it when an app has more actions than fit in its toolbar, especially ones used by keyboard. Skip it for under about eight actions, where buttons are faster.

### Use

Copy `command-palette.css` and `command-palette.js`.

```html
<link rel="stylesheet" href="command-palette.css">
<button type="button" id="search">Search commands</button>
<script src="command-palette.js"></script>
<script>
  const palette = commandPalette({ commands: [
    { group: 'Deploys', title: 'Roll back production', hint: 'to 4f2a91c', keywords: 'revert undo', run: () => console.log('rollback') },
    { group: 'Logs', title: 'Tail api-gateway logs', run: () => console.log('tail') },
  ] });
  document.getElementById('search').onclick = palette.open;
</script>
```

### Knobs

- CSS: `--command-palette-width` (36rem), `--command-palette-top` (12vh).
- Commands: `title`, and optionally `group`, `hint`, `keys`, `keywords`, `run`. `keys` shows as the hint; entries without `run` are left out. The same list drives `shortcut-sheet`, which binds the keys.
- Options: `commands`, `parent` (mount point, which also picks the theme), `hotkey` (letter used with Command or Ctrl, default `k`, `null` for none), `placeholder`.
- `commandPalette.match(query, text)` returns `{ score, at }` or `null`.
- Results are capped at 50 while searching.

### Accessibility and motion

Combobox input plus listbox, with `aria-activedescendant`, so focus stays in the input. Up and Down wrap, Enter runs, Esc closes and focus returns to the opener. Home and End move the text caret. A status line announces the result count. The selected row is a filled block, and matched letters are underlined and bold, so neither relies on hue. It opens with no animation, so reduced motion needs no branch.

### Source

[APG combobox](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/), [Rauno on command menus](https://rauno.me/craft/interaction-design), [`<dialog>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog).

## Data table

A sortable table with keyboard row selection and inline edit. Use for queues and inventories people act on. A table that is only read should be a plain `<table>`, which is simpler for screen readers than a grid.

### Use

Copy `data-table.css` and `data-table.js`.

```html
<link rel="stylesheet" href="data-table.css">
<div id="queue"></div>
<script src="data-table.js"></script>
<script>
  const table = dataTable(document.getElementById('queue'), {
    label: 'Deploy queue',
    columns: [{ key: 'build', label: 'Build' }, { key: 'note', label: 'Release note', editable: true }, { key: 'seconds', label: 'Build (s)', numeric: true }],
    rows: [{ id: 1, build: 'b07de44', note: 'Retry on card timeouts', seconds: 120 }, { id: 2, build: 'b07fd33', note: 'Cache warm-up', seconds: 173 }],
    onSelect: (ids) => console.log(ids),
    onEdit: (change) => console.log(change),
  });
</script>
```

### Knobs

- CSS: `--data-table-height` (24rem), `--data-table-row-pad`, `--data-table-selected`.
- `data-density="compact"` on the root element, at any time. The demo drives it with the `view-switch` piece.
- Options: `label`, `columns` (`key`, `label`, `numeric`, `editable`, `validate(string)`), `rows`, `rowKey` (`id`), `onSelect(keys)`, `onEdit({ key, column, value, previous })`.
- `selected()`, `setRows(rows)` (keeps the selection of rows that remain, clears the sort), `destroy()`.
- Every row is rendered, which suits up to a few thousand. `onEdit` is told after the cell changes; if the save fails, call `setRows` with the old value and say so.

### Accessibility and motion

`role="grid"` with one tab stop. Arrows move by cell, Home and End to the row ends (with Ctrl or Command, to the first or last row), Page Up and Down by ten. Space toggles the row, Shift with Space or arrows selects a range, Ctrl or Command with A selects all, Escape clears. Enter on a header sorts; Enter or F2 on a dotted cell edits, Enter saves, Escape cancels. Sorting sets `aria-sort` and is announced, as are saves and rejected values. A value left invalid when focus moves away is discarded and announced. Selection shows as checkbox and fill. No animation.

### Source

[APG grid pattern](https://www.w3.org/WAI/ARIA/apg/patterns/grid/).

## Diff view

Side-by-side comparison that turns unified when its container is narrow. Use for config changes, prompt revisions and copy corrections. It diffs by line and marks one changed span per line pair; for code review with syntax colour or files over 2000 lines, use a dedicated library such as diff2html.

### Use

Copy `diff-view.css` and `diff-view.js`.

```html
<link rel="stylesheet" href="diff-view.css">
<div id="diff"></div>
<script src="diff-view.js"></script>
<script>
  diffView(document.getElementById('diff'), { name: 'deploy.yaml', before: 'replicas: 3', after: 'replicas: 5', labels: ['Running', 'Proposed'] });
</script>
```

### Knobs

- CSS: `--diff-view-add`, `--diff-view-del`.
- Options: `name`, `before`, `after`, `labels`, `context` (3 unchanged lines around a change), `split_width_px` (640).
- `diffView.rows(before, after)` returns the paired rows. Inputs over 2000 lines throw.
- The LCS table takes memory proportional to the product of the line counts.

### Accessibility and motion

A real table with column headers and a summary label. Changes carry `<del>` and `<ins>`, a minus or plus column, and strike or underline on the changed span. Collapsed context is a button. No animation.

### Source

[diff2html](https://diff2html.xyz/) for the side-by-side and unified layouts.

## File drop

A drop zone that is also a real file input, with progress, cancel and retry per file, and a refusal that says why. Use for any upload. It does not split large files or resume them.

### Use

Copy `file-drop.css` and `file-drop.js`. You supply `upload`.

```html
<link rel="stylesheet" href="file-drop.css">
<div id="files"></div>
<script src="file-drop.js"></script>
<script>
  fileDrop(document.getElementById('files'), {
    label: 'Add readings', accept: '.csv', max_bytes: 5e6,
    async upload(file, { signal }) {
      const res = await fetch('/upload', { method: 'PUT', body: file, signal: AbortSignal.any([signal, AbortSignal.timeout(60000)]) });
      if (!res.ok) throw new Error(`the server answered ${res.status}`);
    },
  });
</script>
```

### Knobs

- Options: `label`, `upload(file, { signal, progress(fraction) })`, `accept`, `max_bytes`, `parallel` (3).
- `progress` needs a transport that reports it, such as `XMLHttpRequest`'s `upload.onprogress`; `fetch` does not, so the bar stays at 0% until done.
- `add(files)`, `destroy()` (aborts what is running). The list holds 100 files.
- The type and size checks are a courtesy. Check both again on the server, and never trust the file name.

### Accessibility and motion

The zone is the label of a native file input, so Tab, Enter and Space open the chooser. Each file has a labelled `<progress>` and one button named for its file: Cancel, Retry or Remove. Results and refusals are announced; progress ticks are not. Refused and failed rows have a heavier border and say so in words. No animation.

### Source

[File drag and drop](https://developer.mozilla.org/en-US/docs/Web/API/HTML_Drag_and_Drop_API/File_drag_and_drop), [`<input type="file">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/file).

## Form check

Inline validation with timing people don't hate, plus an error summary. A field complains only after you change it and leave, clears as soon as it is fixed, and submit lists everything wrong with links. Use for any form over two fields.

### Use

Copy `form-check.css` and `form-check.js`. Each control needs the `form-check__control` class, a `name`, a `<label>` and a `form-check__field` wrapper.

```html
<link rel="stylesheet" href="form-check.css">
<form id="probe">
  <div class="form-check__field">
    <label class="form-check__label" for="name">Probe name</label>
    <input class="form-check__control" id="name" name="name" required data-msg-required="Name the probe">
  </div>
  <button class="form-check__submit" type="submit">Pair probe</button>
</form>
<script src="form-check.js"></script>
<script>
  formCheck(document.getElementById('probe'), {
    rules: { name: (v) => (v.includes(' ') ? 'No spaces' : '') },
    async onSubmit(data) { console.log(data.get('name')); },
  });
</script>
```

### Knobs

- CSS: `--form-check-tone` (`--bad`).
- `rules`: `{ name: (value, form) => message or '' }`, on top of native `required`, `type`, `pattern`, `min`.
- `data-msg-required`, `data-msg-type`, `data-msg-pattern` replace the browser's wording.
- `onSubmit(FormData)` may resolve to `{ name: message }` for errors only the server knows. If it throws, the summary says the form was not saved, entries stay, and the error goes to `reportError`.
- Repeat submits are ignored while one is running. Radio groups and checkbox groups are not handled.

### Accessibility and motion

Errors are tied to their control with `aria-describedby` and `aria-invalid`, and marked with a symbol and weight as well as colour. On a failed submit focus goes to the summary, whose links focus the field. The submit button is never disabled, so it keeps focus. Pressing it keeps focus in the current field until the click lands, so an appearing error can't move the button away. No animation.

### Source

[Client-side form validation](https://developer.mozilla.org/en-US/docs/Web/Learn_web_development/Extensions/Forms/Form_validation), [Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation).

## Ghost tile: loading, empty and failed

A dashboard tile whose skeleton and empty-state example are its own markup, ghosted. The loading shape can't drift from the content, and an empty tile shows what will appear before saying how to get it. Use for any tile fed by a request. Not for waits over about 10 s, which need a `<progress>` estimate.

### Use

Copy `ghost-tile.css` and `ghost-tile.js`. Put example values in the markup, mark each text run or graphic with `data-ghost`, and replace them with real values before `set('ready')`.

```html
<link rel="stylesheet" href="ghost-tile.css">
<article class="ghost-tile" id="deploys" data-state="loading">
  <div class="ghost-tile__content">
    <h3><span data-ghost>Deploys this week</span></h3>
    <p><span data-ghost>23</span></p>
  </div>
  <div class="ghost-tile__note" data-for="empty">
    <p><strong>No deploys yet</strong>Push to main and builds land here. The faded figures above are an example.</p>
    <button type="button" class="ghost-tile__action">Connect a repository</button>
  </div>
  <div class="ghost-tile__note" data-for="failed">
    <p><strong>Deploy history did not load</strong>The CI server timed out.</p>
    <button type="button" class="ghost-tile__action">Try again</button>
  </div>
</article>
<script src="ghost-tile.js"></script>
<script>
  const tile = ghostTile(document.getElementById('deploys'));
  tile.set('empty');
</script>
```

### Knobs

- CSS: `--ghost-tile-bar`, `--ghost-tile-delay` (200ms; keep `SHOW_ms` in the script in step), `--ghost-tile-example` (height of the empty-state example).
- `set('loading'|'ready'|'empty'|'failed')`. A skeleton that has appeared stays at least 400 ms.
- Wire the buttons yourself.

### Accessibility and motion

In every state but `ready` the content is `inert` and `aria-hidden`, so example numbers are never read as data. A status region announces the state. Nothing shows for the first 200 ms of loading. Reduced motion keeps the bars still.

### Source

[NN/g skeletons](https://www.nngroup.com/articles/skeleton-screens/), [NN/g empty states](https://www.nngroup.com/articles/empty-state-interface-design/), [Roselli on accessible skeletons](https://adrianroselli.com/2020/11/more-accessible-skeletons.html).

## Key hint

Keycaps that sink and light while the real key is held, so reading a shortcut doubles as trying it. Use in shortcut sheets, footers, empty states and menus. Don't decorate every button with one.

### Use

Copy `key-hint.css` and `key-hint.js`.

```html
<link rel="stylesheet" href="key-hint.css">
<p>Search <kbd class="key-hint" data-keys="Mod+k"></kbd></p>
<script src="key-hint.js"></script>
<script>keyHint();</script>
```

### Knobs

- `data-keys`: `KeyboardEvent.key` names joined by `+`, plus `Mod` (Command on Apple platforms, Ctrl elsewhere). The plus key itself can't be written this way.
- CSS: `--key-hint-bg`, `--key-hint-edge`.
- `keyHint.label('Mod+k')` gives the keys as plain text.
- `keyHint(root)` returns `{ destroy() }`. Call it again after adding chips, after destroying the previous one.

### Accessibility and motion

Real nested `<kbd>` elements with the key name as text. Symbol caps carry the word in `title`. Only the display changes on key press; no shortcut is bound. Reduced motion swaps state with no travel.

### Source

[`<kbd>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/kbd), [command menu entry in the research notes](https://rauno.me/craft/interaction-design).

## Live log tail

A bounded log that follows the newest line until the reader scrolls up, then holds their place and counts what arrived. Use for build output, workers and sensor streams. For searching a large history, use a real log tool.

### Use

Copy `log-tail.css` and `log-tail.js`.

```html
<link rel="stylesheet" href="log-tail.css">
<div id="log"></div>
<script src="log-tail.js"></script>
<script>
  const tail = logTail(document.getElementById('log'), { name: 'billing-worker' });
  tail.append({ time: '09:00:12', level: 'error', text: 'missing VAT id, parked for review' });
</script>
```

### Knobs

- CSS: `--log-tail-height` (20rem).
- Options: `name`, `max_lines` (500), `announce_ms` (5000).
- `append(line or line[])`; `level` is `info`, `warn` or `error` and anything else throws. Batch fast streams into one call.
- `following` (read-only), `destroy()`.

### Accessibility and motion

A `role="log"` wrapper around an ordered list, with `aria-live="off"`; a status region names the log and its new errors every few seconds instead; quiet lines are not announced. Pause holds arriving lines (the newest `max_lines`) until Resume. The scroller is focusable, so arrows and Page Up pause it. Filters are native checkboxes. Levels are written out, and errors are also bold. Reduced motion removes the jump button's slide.

### Source

[MDN log role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/log_role).

## Nav rail

Sidebar navigation with folding groups that collapses to a narrow rail of short labels, with no icon font. Use it in the side column of an app. For under six destinations, a plain row of links is enough.

### Use

Copy `nav-rail.css` and `nav-rail.js`. It drops into the `app-shell__side` slot of the app-shell layout, or any `<nav>`.

```html
<link rel="stylesheet" href="nav-rail.css">
<nav aria-label="Main">
  <div class="nav-rail" id="rail">
    <ul class="nav-rail__list">
      <li><details class="nav-rail__group" open><summary>Delivery</summary><ul class="nav-rail__items">
        <li><a class="nav-rail__link" href="#deploys" aria-current="page"><span class="nav-rail__label">Deploys</span><span class="nav-rail__count">3</span></a></li>
        <li><a class="nav-rail__link" href="#services"><span class="nav-rail__label">Services</span></a></li>
      </ul></details></li>
    </ul>
  </div>
</nav>
<script src="nav-rail.js"></script>
<script>navRail(document.getElementById('rail'));</script>
```

### Knobs

- CSS: `--nav-rail-collapsed` (4.5rem), `--nav-rail-current`. Inside app-shell the side column follows the rail at 4.5rem.
- Options: `collapsed`, `onToggle(collapsed)` (save the choice there). `toggle(force)`, `destroy()`.
- The rail label is the initials, or the first two letters of a one-word label. Set `data-short` when two collide.
- The page sets `aria-current="page"`; the group holding it starts open.

### Accessibility and motion

Links and native `<details>` groups, so Tab, Enter and Space work unaided. Up and Down, Home and End move among links and headings; Left folds the group, Right opens it. Collapsed, the full label stays the accessible name and shows as a tooltip, every link is visible, and the group headings leave the Tab order. The current page has a fill, a border and heavier type. Reduced motion stops the chevron's turn.

### Source

[`<details>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details).

## Shortcut sheet

The "?" overlay: every shortcut, grouped and filterable. It reads the command-palette action list and binds the keys itself, so the sheet, the palette hints and what the keys do can't disagree.

### Use

Needs `key-hint`. Copy `key-hint.css`, `key-hint.js`, `shortcut-sheet.css` and `shortcut-sheet.js`; add `command-palette` to search the same list.

```html
<link rel="stylesheet" href="key-hint.css">
<link rel="stylesheet" href="shortcut-sheet.css">
<button type="button" id="help">Keyboard shortcuts</button>
<script src="key-hint.js"></script>
<script src="shortcut-sheet.js"></script>
<script>
  const commands = [
    { group: 'Deploys', title: 'Next deploy', keys: 'j', run: () => console.log('next') },
    { group: 'In lists', title: 'Close any panel', keys: 'Escape' },
  ];
  const sheet = shortcutSheet({ commands });
  document.getElementById('help').onclick = sheet.open;
</script>
```

### Knobs

- CSS: `--shortcut-sheet-width` (44rem).
- `keys`: `KeyboardEvent.key` names joined by `+`, with `Mod`, `Shift`, `Alt`. Binding two commands to one combination, or any to `?`, throws.
- An entry without `run` is listed only, for keys another piece already handles (`Mod+k` for the palette).
- Options: `parent`, `single_keys` (true), `onSingleKeys(on)` to save the choice.
- Add commands before opening; the list is rebuilt each time. Sequences such as "g then d" are not supported.

### Accessibility and motion

A labelled modal dialog; Esc closes and focus returns. Single-character keys are ignored while typing and can be switched off in the sheet (WCAG 2.1.4). Enter and Space are left to the focused control, and nothing fires while a modal dialog is open. No motion of its own; the key chips follow key-hint.

### Source

[WCAG 2.1.4 character key shortcuts](https://www.w3.org/WAI/WCAG22/Understanding/character-key-shortcuts.html).

## Toast stack

Passive confirmations in a `popover` stack, each also written to a history list. Use for "saved", "published", "restored". Don't use it as the only place for an error the person must act on, or the only route to an action.

### Use

Copy `toast-stack.css` and `toast-stack.js`.

```html
<link rel="stylesheet" href="toast-stack.css">
<ul class="toast-stack__history" id="history"></ul>
<script src="toast-stack.js"></script>
<script>
  const toasts = toastStack({ history: document.getElementById('history') });
  toasts.push({ kind: 'good', title: 'Story is live', body: 'Pushed to web and app.' });
</script>
```

### Knobs

- CSS: `--toast-stack-width` (23rem), `--toast-stack-inset`.
- Options: `parent`, `history`, `max` (4), `duration_ms` (6000).
- `push({ title, body, kind: 'info'|'good'|'warn'|'bad', action: { label, run }, duration_ms, onClose })`, which returns `{ node, dismiss() }`. `onClose` runs once, however the toast goes.
- `bad` toasts and toasts with an action stay until dismissed and are never evicted by `max`. The history keeps the last 100.
- The stack takes its place in the top layer when it opens. A popover or dialog opened while toasts are showing sits above them.

### Accessibility and motion

Messages go to a `role="status"` region that exists before the first one. Each kind has its own icon shape and spoken word. Hover or focus pauses every timer. Dismissing a focused toast moves focus to another, or after the last one back to where it came from. Reduced motion shows and removes toasts with no slide.

### Source

[Roselli on toasts](https://adrianroselli.com/2020/01/defining-toast-messages.html), [NN/g notifications](https://www.nngroup.com/articles/indicators-validations-notifications/), [Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API).

## Undo instead of confirm

Destructive buttons without "Are you sure?". `undoActions` acts at once and offers Undo in a toast. `holdAction` is for what can't be reversed: it fires only after the button is held. Prefer undo whenever the delete can be soft.

### Use

Needs the `toast-stack` piece. Copy `toast-stack.css`, `toast-stack.js`, `undo-action.css` and `undo-action.js`.

```html
<link rel="stylesheet" href="toast-stack.css">
<link rel="stylesheet" href="undo-action.css">
<p id="draft">Harbor dredging <button type="button" class="undo-action" id="remove">Remove</button></p>
<button type="button" id="purge">Delete all readings</button>
<script src="toast-stack.js"></script>
<script src="undo-action.js"></script>
<script>
  const undoable = undoActions(toastStack());
  const draft = document.getElementById('draft');
  const remove = document.getElementById('remove');
  remove.onclick = () => undoable.run({
    trigger: remove,
    title: (n) => (n === 1 ? 'Draft removed' : `${n} drafts removed`),
    act: () => { draft.hidden = true; return () => { draft.hidden = false; return remove; }; },
  });
  holdAction(document.getElementById('purge'), () => console.log('purged'));
</script>
```

### Knobs

- CSS: `--undo-action-tone` (`--bad`).
- `run({ act, title, trigger })`: `act()` returns its reverse; the reverse may return the element to focus. `trigger` matters only when the action removes it.
- Repeated actions share one toast with "Undo all", newest reversed first, up to 50. Dismissing the toast gives up the undo.
- `undo()` reverses everything pending. `holdAction(button, run, { hold_ms })` defaults to 1200 ms.

### Accessibility and motion

The undo toast never times out. Ctrl or Command with Z undoes, except inside a text field. If the pressed button disappears, focus moves to Undo. Hold works with pointer, Space and Enter; letting go, leaving or Escape cancels. A screen reader's activation can't hold, so it takes two activations within 5 seconds, and a description says so. With reduced motion or a theme with zero durations there is no sweeping fill, only the "Keep holding" label.

### Source

Project idea; no external source. [`<button>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button).

## View switch: segmented control and tabs

One sliding marker for two jobs. The segmented control picks a value (time range, density) and is plain radio buttons. Tabs swap panels. Use the segmented control for two to four short options; past that use a `<select>`.

### Use

Copy `view-switch.css`, and `view-switch.js` for tabs.

```html
<link rel="stylesheet" href="view-switch.css">
<fieldset class="view-switch view-switch--segmented">
  <legend class="view-switch__legend">Time range</legend>
  <label class="view-switch__option"><input type="radio" name="range" value="1h"><span>1 hour</span></label>
  <label class="view-switch__option"><input type="radio" name="range" value="24h" checked><span>24 hours</span></label>
</fieldset>

<div class="view-switch view-switch--tabs" role="tablist" aria-label="Build" id="tabs">
  <button type="button" class="view-switch__tab" role="tab" id="t1" aria-controls="p1">Summary</button>
  <button type="button" class="view-switch__tab" role="tab" id="t2" aria-controls="p2">Tests</button>
</div>
<div class="view-switch__panel" role="tabpanel" tabindex="0" id="p1" aria-labelledby="t1">Built in 3 min.</div>
<div class="view-switch__panel" role="tabpanel" tabindex="0" id="p2" aria-labelledby="t2">412 passed.</div>
<script src="view-switch.js"></script>
<script>viewTabs(document.getElementById('tabs'));</script>
```

### Knobs

- CSS: `--view-switch-marker`, `--view-switch-marker-ink`.
- Tabs emit a `view-switch` event with the panel id.
- The sliding marker needs `anchor-scope`. Without it the selected option is filled in place, which works the same. I did not check which browsers have it.

### Accessibility and motion

Segmented control: native radio group with a hidden legend, so arrows and forms work with no script. Tabs: roving tabindex with arrows, Home and End, activating on focus. Reduced motion moves the marker instantly.

### Source

[`anchor-name`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/anchor-name).
