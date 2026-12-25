# Components

Files are in `assets/components/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [Action bar](#action-bar): `action-bar.css`, `action-bar.js`
- [Anchor menu and tooltip](#anchor-menu-and-tooltip): `anchor-menu.css`, `anchor-menu.js`
- [Answer review](#answer-review): `answer-review.css`, `answer-review.js`
- [Cite box](#cite-box): `cite-box.css`, `cite-box.js`
- [Code block](#code-block): `code-block.css`, `code-block.js`
- [Command palette](#command-palette): `command-palette.css`, `command-palette.js`
- [Compare A and B](#compare-a-and-b): `compare-ab.css`, `compare-ab.js`
- [Compare table](#compare-table): `compare-table.css`, `compare-table.js`
- [Compare wipe](#compare-wipe): `compare-wipe.css`, `compare-wipe.js`
- [Data table](#data-table): `data-table.css`, `data-table.js`
- [Date phrase](#date-phrase): `date-phrase.css`, `date-phrase.js`
- [Diff view](#diff-view): `diff-view.css`, `diff-view.js`
- [File drop](#file-drop): `file-drop.css`, `file-drop.js`
- [File tree](#file-tree): `file-tree.css`, `file-tree.js`
- [Filter bar](#filter-bar): `filter-bar.css`, `filter-bar.js`
- [Form check](#form-check): `form-check.css`, `form-check.js`
- [Ghost tile: loading, empty and failed](#ghost-tile-loading-empty-and-failed): `ghost-tile.css`, `ghost-tile.js`
- [History chain](#history-chain): `history-chain.css`
- [Key hint](#key-hint): `key-hint.css`, `key-hint.js`
- [Link peek](#link-peek): `link-peek.css`, `link-peek.js`
- [Live log tail](#live-log-tail): `log-tail.css`, `log-tail.js`
- [Nav rail](#nav-rail): `nav-rail.css`, `nav-rail.js`
- [Paint grid](#paint-grid): `paint-grid.css`, `paint-grid.js`
- [Param list](#param-list): `param-list.css`, `param-list.js`
- [Range filter](#range-filter): `range-filter.css`, `range-filter.js`
- [report-table](#report-table): `report-table.css`
- [Scrub number](#scrub-number): `scrub-number.css`, `scrub-number.js`
- [Shortcut sheet](#shortcut-sheet): `shortcut-sheet.css`, `shortcut-sheet.js`
- [Status tag](#status-tag): `status-tag.css`
- [Task list](#task-list): `task-list.css`, `task-list.js`
- [Timeout warning](#timeout-warning): `timeout-warning.css`, `timeout-warning.js`
- [Toast stack](#toast-stack): `toast-stack.css`, `toast-stack.js`
- [Tune panel](#tune-panel): `tune-panel.css`, `tune-panel.js`
- [Undo instead of confirm](#undo-instead-of-confirm): `undo-action.css`, `undo-action.js`
- [Undo history](#undo-history): `undo-history.css`, `undo-history.js`
- [View switch: segmented control and tabs](#view-switch-segmented-control-and-tabs): `view-switch.css`, `view-switch.js`

## Using this kit

Thirty-six pieces for the parts of an app people touch all day. No build step, no dependencies. Each takes its character from the theme around it: swiss is hard edges and red, riso offset shadows, nocturne soft depth, phosphor a terminal.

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
| action-bar | Bulk actions for the rows selected in a table or list | `action-bar.css`, `.js` |
| answer-review | "Check your answers" list with a Change link per row | `answer-review.css`, `.js` |
| cite-box | Citations or credit lines you write, each with a copy button | `cite-box.css`, `.js` |
| code-block | Code with filename, copy button and synced language tabs | `code-block.css`, `.js` |
| compare-ab | Two states of one form: switch, copy across, list the differences | `compare-ab.css`, `.js` and view-switch css |
| compare-table | Plans or options side by side, one feature per row | `compare-table.css`, `.js` |
| compare-wipe | Before and after images with a draggable divider | `compare-wipe.css`, `.js` |
| date-phrase | "3 days ago" with the exact date on focus, for feeds and logs | `date-phrase.css`, `.js` |
| file-tree | Editor-style folding tree with change words per file | `file-tree.css`, `.js` |
| filter-bar | Search and facet chips to narrow a table or list | `filter-bar.css`, `.js` |
| history-chain | Who held something and when, gaps shown as rows | `history-chain.css` |
| link-peek | Preview card for in-site links on hover or focus | `link-peek.css`, `.js` |
| paint-grid | Drag to paint quiet hours or maintenance windows | `paint-grid.css`, `.js` |
| param-list | API fields or props with types, defaults, nesting and anchors | `param-list.css`, `.js` |
| range-filter | Two-thumb range over a histogram that counts the rows kept | `range-filter.css`, `.js` |
| report-table | Read-only report table with units in headers and pinned row names | `report-table.css` |
| scrub-number | A number in a sentence the reader drags to recompute others | `scrub-number.css`, `.js` |
| status-tag | State label with a shape per state | `status-tag.css` |
| task-list | Tasks with statuses, done in any order over several visits | `task-list.css`, `.js` and status-tag |
| timeout-warning | Modal before a server session ends, offering to keep it | `timeout-warning.css`, `.js` |
| tune-panel | Dense inspector of draggable values with reset and copy | `tune-panel.css`, `.js` and scrub-number |
| undo-history | List of changes; pick one to go back or forward to it | `undo-history.css`, `.js` |

### Install a piece

1. Read the piece's section (its README in the lab), then copy its current `.css` and `.js` into the project.
2. Load `atelier-foundations/assets/tokens.css` and one file from `themes/`, and set `data-theme` on `<html>` or a section. If the project has its own variables, map them instead, for example `:root { --bg: var(--app-background); --ink: var(--app-text); --accent: var(--app-brand); }`. Every token the piece's CSS reads must be defined, and text on `--accent` must reach 4.5:1 as `--accent-ink`.
3. Scripts are classic scripts that set one global each (`commandPalette`, `keyHint`, `toastStack`, `logTail`, `diffView`, `anchorMenu`/`anchorTip`, `viewTabs`, `ghostTile`, `dataTable`, `undoActions`/`holdAction`, `formCheck`, `navRail`, `shortcutSheet`, `fileDrop`, `actionBar`, `answerReview`, `citeBox`, `codeBlock`, `compareTable`, `compareWipe`, `datePhrase`, `fileTree`, `filterBar`, `linkPeek`, `paramList`, `taskList`, `undoHistory`). compare-ab, paint-grid, range-filter, scrub-number, timeout-warning and tune-panel are custom elements. Load them before the code that calls them.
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

## Action bar

Bulk actions for whatever is selected in a table or list. It appears under the list, stays at the bottom of the screen while the list scrolls, says how many are selected and clears on Escape. Use it where selecting rows should lead to doing something. For one action on one row, put a button or menu on the row.

### Use

Copy `action-bar.css`, `action-bar.js`, `data-table.css` and `data-table.js`.

```html
<link rel="stylesheet" href="data-table.css">
<link rel="stylesheet" href="action-bar.css">
<div id="samples"></div>
<div id="actions"></div>
<script src="data-table.js"></script>
<script src="action-bar.js"></script>
<script>
  const rows = [{ id: 'FB-2041' }, { id: 'FB-2048' }, { id: 'FB-2055' }];
  const el = document.getElementById('samples');
  const table = dataTable(el, { label: 'Samples', columns: [{ key: 'id', label: 'Sample' }], rows, onSelect: (keys) => bar.update(keys) });
  const bar = actionBar(document.getElementById('actions'), {
    target: el,
    noun: ['sample', 'samples'],
    actions: [{ label: 'Print labels', run: (keys) => console.log(keys) }],
    onClear: () => table.clear(),
  });
</script>
```

Any list works: call `update(keys)` when its selection changes and empty it in `onClear`.

### Knobs

- Options: `target` (the list's element, used for Escape and for returning focus), `noun` (`['row', 'rows']`), `actions` (`label`, `run(keys)`, `danger`), `onClear()`.
- `update(keys)`, `clear()`, `destroy()`. `data-table` calls `onSelect` when `setRows` drops selected rows, so the bar follows on its own.
- CSS: `--action-bar-inset` (distance from the bottom), `--action-bar-bg`.

### Accessibility and motion

A `toolbar` with one tab stop; Left, Right, Home and End move between actions. It never takes focus by appearing. The count is announced politely when it changes, and clearing says so. Escape clears from the bar, the list or an unfocused page, and leaves open dialogs and menus to close first. If the bar goes away while it has focus, focus returns to the list. `danger` adds a heavier border, so name the action plainly ("Discard") and make it undoable. It slides in; reduced motion just shows it. Toasts share the bottom corner: raise them with `--toast-stack-inset-block`.

### Source

"Take actions on selected issues" in [Linear's docs](https://linear.app/docs/creating-issues).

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
- `anchorMenu(menu, { fallback })` and `anchorTip(trigger, text, { fallback, delay_ms })` (hover waits `delay_ms`, default 400; focus, or moving straight from another tip, opens at once); `fallback: true` forces the script path for testing.
- Items are read when the menu is wired. `aria-disabled="true"` items stay focusable and do nothing.
- Menu hints are labels only; bind the keys yourself.

### Accessibility and motion

Menu button pattern: Down or Up opens at the first or last item, arrows wrap, Home, End and first-letter jump, Esc and Tab close and return to the button. The tooltip opens on hover and focus, stays while the pointer is on it, closes on Esc and is linked with `aria-describedby`. Reduced motion removes the fade.

### Source

[`position-area`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/position-area) and [`anchor-name`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/anchor-name) (MDN lists these as newly available since January 2026, as of 2026-12-24, which is why there is a fallback), [Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API).

## Answer review

A ruled list of questions and answers, each with a "Change" link that goes to the exact field and back. It is the "check your answers" step before sending a form, and also works for a record's details. For tabular comparison use `compare-table`; for a change to a file use `diff-view`.

### Use

Copy `answer-review.css` and `answer-review.js`. Each editable row names its field's id in `data-for`; for checkboxes or radios, the id of their `<fieldset>`.

```html
<link rel="stylesheet" href="answer-review.css">
<label for="boat">Boat name</label> <input id="boat" value="Kittiwake">
<dl class="answer-review" id="check">
  <div class="answer-review__row" data-for="boat">
    <dt>Boat name</dt>
    <dd class="answer-review__value">Kittiwake</dd>
    <dd><a class="answer-review__change" href="#boat">Change<span class="answer-review__hidden"> boat name</span></a></dd>
  </div>
</dl>
<script src="answer-review.js"></script>
<script>answerReview(document.getElementById('check'));</script>
```

End the page with one submit button that says what it does ("Send booking request").

### Knobs

- `--answer-review-key` (11rem): width of the question column. Under 28rem of list width the row stacks.
- `answerReview(list)` returns `{ refresh(), destroy() }`; call `refresh()` if fields change from code, and `destroy()` before starting it on the same list again.
- Event `answer-review:change` (bubbles, cancelable), detail `{ field, link }`. Call `preventDefault()` to run the journey yourself, as `step-form` does.

Shown values: the option text of a `<select>`, the labels of ticked boxes, "Yes" or "No" for a single checkbox, a date written out in the page's `lang`, file names, "Entered" for a password, and "Not provided" when empty. A `data-for` that matches nothing throws. A row without `data-for` stays as written.

### Accessibility and motion

A description list. Each "Change" link has hidden words naming its answer. Following one focuses the field and adds a "Back to your answers" button after it; that button, or Enter in the field (not in a textarea), returns focus to the same link with the new answer. Without script the links are plain anchors and the values are whatever the server wrote. No motion.

### Source

[GOV.UK Summary list](https://design-system.service.gov.uk/components/summary-list/) and [Check answers](https://design-system.service.gov.uk/patterns/check-answers/). The pattern page says it raises confidence and reduces errors by giving a second chance to notice them; it gives no figures. It also asks that "Not provided" be shown for skipped questions.

## Cite box

Ready-made citations or credit lines in the formats the author chooses, each with a copy button. Use it on datasets, reports, benchmark results, docs versions and pictures that people will quote. It does not generate citations from metadata: the Library of Congress says its generated ones may be wrong, and the string on [the item checked](https://www.loc.gov/item/2017762891/) reads "1936. March." and repeats place names because it joins raw catalogue fields. Write each one and put the version or date in it.

### Use

Copy `cite-box.css` and `cite-box.js` from `assets/components/cite-box/`. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="cite-box.css">
<cite-box label="Cite this dataset">
  <p data-format="APA">Ardle Catchment Trust. (2026). <i>River Ardle stage readings</i> (Version 3) [Data set]. https://data.example.org/records/DS-0042/v3</p>
  <pre data-format="BibTeX">@misc{ardle_stage_v3,
  title = {River Ardle stage readings},
  version = {3}
}</pre>
</cite-box>
<script src="cite-box.js"></script>
```

A `<p>` is copied as it reads, with source line breaks collapsed. A `<pre>` keeps its lines. The copy is plain text, so italics are not carried into a word processor.

### Knobs

- `label`: group name. `--cite-box-bg`.
- `citeBox.text(entry)` returns what the button copies.

`code-block`'s `copyText` is not reused: it keeps source line breaks, which is right for code and wrong for a sentence.

### Accessibility and motion

Each button is named for its format ("Copy APA citation") and a copy is announced. If the clipboard is unavailable, the citation is selected and a visible line says to press Ctrl+C or ⌘C. Without script every format is shown under its name. A missing `data-format` or an empty citation throws. Nothing animates.

### Source

"Cite This Item" on the [Library of Congress](https://www.loc.gov/item/2017762891/) and [Wikipedia's cite page](https://en.wikipedia.org/w/index.php?title=Special:CiteThisPage&page=Catalogue_raisonn%C3%A9&id=1240000000&wpFormIdentifier=titleform), which points each citation at a fixed revision.

## Code block

Code with a filename header, a copy button that confirms in place, and language tabs that stay in step across the page. Use for install commands, API examples and config files in docs. It does not highlight syntax by itself and is not an editor; for two versions of a file use `diff-view`.

### Use

Copy `code-block.css` and `code-block.js`.

```html
<link rel="stylesheet" href="code-block.css">
<code-block filename="Install" tabs-key="os">
<pre data-lang="macOS" data-prompt="$"><code>$ brew install gaugelog
<samp>Installed gaugelog</samp></code></pre>
<pre data-lang="Linux" data-prompt="$"><code>$ sudo apt install gaugelog</code></pre>
</code-block>
<script src="code-block.js"></script>
```

- `data-prompt` names the shell prompt (`$`, `>`, `PS>`). A prompt followed by a space at the start of a line is dimmed and left out of the copy and of a hand selection. Without the attribute nothing is stripped.
- Wrap command output in `<samp>`. It is shown and never copied. Lines that are not in `<samp>` are all copied, prompt or not, so unmarked output goes to the clipboard.
- A `<` or `&` in the code must be written `&lt;` and `&amp;`, as in any HTML.

### Knobs

- Attributes: `filename`, `tabs-key` (blocks with the same key switch together and remember the choice in `localStorage`; without it a block is on its own). A block that lacks the chosen language keeps its current one.
- CSS: `--code-block-bg`, `--code-block-gutter` (prompt colour).
- Syntax colour is opt-in: you or a build step wrap tokens in `code-block__k` (keyword), `__s` (string), `__n` (number) or `__c` (comment). Colours: `--code-block-keyword`, `--code-block-string`, `--code-block-number`, `--code-block-comment`.
- `codeBlock.copyText(pre, prompt)` returns what the button copies.

### Accessibility and motion

The block is a group named by its filename. Tabs follow the ARIA tabs pattern: one tab stop, Left, Right, Home and End switch at once. Each code panel is focusable so long lines can be scrolled from the keyboard. A copy is announced; if the clipboard is unavailable (plain http, or permission refused) the code is selected and a visible line says to press Ctrl+C or ⌘C. Switching tabs keeps the block you used at the same place on screen. Nothing animates.

### Source

The command block on [Stripe's testing page](https://docs.stripe.com/testing) and the copy button on [benji.org](https://www.benji.org/liveline).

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

## Compare A and B

Two states of one form. Switch between them, copy the one on screen onto the other, reset it, and read a list of what differs. For alert thresholds, chart settings and estimates where a change is weighed before it is saved. It does not save; read `get(side)` when the user does. Not for file or password fields, which it ignores, along with hidden fields and `<output>`.

### Use

Copy `compare-ab.css`, `compare-ab.js` and `view-switch.css` from the `view-switch` piece.

```html
<link rel="stylesheet" href="view-switch.css">
<link rel="stylesheet" href="compare-ab.css">
<compare-ab id="alert" label="Latency alert"><form>
  <label>p99 limit, ms <input type="number" name="p99" value="250" data-unit="ms"></label>
  <label><input type="checkbox" name="night" checked> Also at night</label>
</form></compare-ab>
<script src="compare-ab.js"></script>
<script>
  document.getElementById('alert').set('b', { p99: '400' });
</script>
```

Load the script after the markup. Each field needs a `name` and a label; a radio or checkbox group takes its name in the list from its `<legend>`. `data-unit` is printed after the value.

### Knobs

- `label` names the group.
- `active`, `use(side)`, `copy()`, `reset()`, `get(side)`, `set(side, values)`, `differences`. `set` with an unknown name throws.
- Values are strings, a boolean for a single checkbox, and an array for a checkbox group or multiple select.
- Switching and reset fire `input` and `change` on every control that changes, so your preview code needs no special case. The element fires `compare-ab` with `{ active, differences }`.
- CSS: the A and B control takes `--view-switch-marker`.

### Accessibility and motion

A and B are native radios, so arrows switch. The buttons name what they will do ("Copy A to B"). Switching, copying and resetting are announced with the number of differences. The differences are a description list in text. No animation of its own.

### Source

[Device A/B comparison in Ableton Live](https://www.ableton.com/en/live-manual/12/working-with-instruments-and-effects/).

## Compare table

Plans or options side by side, one feature per row, with the plan names pinned while you scroll. Use it when limits need comparing on one line. For rows people act on use `data-table`.

### Use

Copy `compare-table.css` and `compare-table.js`. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="compare-table.css">
<div class="compare-table" id="plans">
  <table>
    <caption>What each plan includes</caption>
    <thead><tr><th scope="col">Feature</th><th scope="col">Free</th><th scope="col" data-highlight>Survey<small>Your plan</small></th><th scope="col">Reserve</th></tr></thead>
    <tbody>
      <tr><th scope="colgroup" colspan="4">Recording</th></tr>
      <tr><th scope="row">Sites</th><td data-state="limited">2 sites</td><td data-state="limited">15 sites</td><td data-state="yes">Unlimited</td></tr>
      <tr><th scope="row">API access</th><td data-state="no">Not included</td><td data-state="no">Not included</td><td data-state="yes">Included</td></tr>
    </tbody>
  </table>
</div>
<script src="compare-table.js"></script>
<script>compareTable(document.getElementById('plans'));</script>
```

A group title is a row with one cell. A header's first text is the plan name in the pickers; `data-name` overrides it.

### Knobs

- `--compare-table-top` (0): where the header sticks, for pages with their own fixed bar.
- `--compare-table-bg` (`--bg`): the header's fill; set it to `--surface` inside a panel.
- `--compare-table-highlight` (`--accent-soft`).
- `compareTable(el)` returns `{ destroy() }`.

### Accessibility and motion

A real table with column and row headers. Each cell says "Included", "Not included" or its limit in words; the symbol beside it is drawn by CSS with empty alternative text. The highlighted header has `aria-current="true"`, a top rule and a fill, and should also say why in words ("Your plan"). Under 40rem, with three or more plans, two labelled selects choose which two to show. "Only differences" hides rows where every plan matches and announces the count. The header cannot stick inside an ancestor that clips or scrolls (`overflow` other than `visible`). Nothing animates.

### Source

[Are.na, compare plans](https://www.are.na/about).

## Compare wipe

Before and after on top of each other with a divider you drag, or both in full side by side. Use it for redesigns, visual regressions and retouched pictures that line up. For text changes use `diff-view`; if the two do not share a layout, show them side by side.

### Use

Copy `compare-wipe.css` and `compare-wipe.js`. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="compare-wipe.css">
<figure class="compare-wipe" id="sign">
  <div class="compare-wipe__stage">
    <div data-compare="before"><img src="sign-old.png" alt="Old sign: six lines of text"></div>
    <div data-compare="after"><img src="sign-new.png" alt="New sign: three destinations with arrows"></div>
  </div>
  <figcaption>Old sign left of the divider, new sign right of it.</figcaption>
</figure>
<script src="compare-wipe.js"></script>
<script>compareWipe(document.getElementById('sign'), { label: 'Station sign' });</script>
```

The layers can be any elements. Give both the same size, and put "Before" and "After" in words on the layers or in the caption.

### Knobs

- `compareWipe(figure, { label, start = 50 })` returns `{ destroy() }`.
- `--compare-wipe-at`: the divider position, kept current by the script.
- `--compare-wipe-line` (`--accent`), `--compare-wipe-min` (16rem): the width under which the side by side view stacks.
- The stage covers its layers with the slider, so links or buttons inside them work only side by side.

### Accessibility and motion

The divider is a native range input: a slider named "label: divider", moved by arrows, Home, End and Page keys (10 at a time), with value text such as "60% before, 40% after". "Side by side" is a toggle button that shows both without the overlap. Both layers are always read by screen readers. Without script they are side by side. Nothing moves by itself.

### Source

[Emil Kowalski, The Magic of Clip Path](https://emilkowal.ski/ui/the-magic-of-clip-path), [APG slider pattern](https://www.w3.org/WAI/ARIA/apg/patterns/slider/).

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
- Options: `label`, `columns` (`key`, `label`, `numeric`, `editable`, `validate(string)`), `rows`, `rowKey` (`id`), `empty` (text shown with no rows, "No rows."), `onSelect(keys)`, `onEdit({ key, column, value, previous })`.
- `selected()`, `clear()` (empties the selection), `setRows(rows)` (keeps the sort and the selection of rows that remain), `destroy()`. `onSelect` fires whenever the selection changes, including when `clear` or `setRows` drops selected rows.
- Every row is rendered, which suits up to a few thousand. `onEdit` is told after the cell changes; if the save fails, call `setRows` with the old value and say so.

### Accessibility and motion

`role="grid"` with one tab stop. Arrows move by cell, Home and End to the row ends (with Ctrl or Command, to the first or last row), Page Up and Down by ten. Space toggles the row, Shift with Space or arrows selects a range, Ctrl or Command with A selects all, Escape clears. Enter on a header sorts; Enter or F2 on a dotted cell edits, Enter saves, Escape cancels. Sorting sets `aria-sort` and is announced, as are saves and rejected values. A value left invalid when focus moves away is discarded and announced. Selection shows as checkbox and fill. No animation.

### Source

[APG grid pattern](https://www.w3.org/WAI/ARIA/apg/patterns/grid/).

## Date phrase

"3 days ago" in place of a date, with the exact date on focus or hover. Use it in feeds and logs where age matters more than the day. Keep the plain date where people quote or compare it: invoices, contracts, release notes.

### Use

Copy `date-phrase.css` and `date-phrase.js`. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="date-phrase.css">
<p>Merged <date-phrase><time datetime="2026-12-22T09:14:00Z">22 December 2026</time></date-phrase></p>
<script src="date-phrase.js"></script>
```

### Knobs

- `datetime`: an ISO date and time with a zone, or a bare date, which counts as a calendar day where the reader is.
- Language follows the nearest `lang` attribute.
- `--date-phrase-underline`, `--date-phrase-tip-bg`, `--date-phrase-tip-ink`.
- `datePhrase.phrase(datetime, now_ms, locale)` returns the string.
- Do not put it inside a link or button: it is focusable itself.

### Accessibility and motion

The `<time>` is a tab stop described by its tooltip, so the exact date is read with the phrase. The tooltip can be hovered and Escape closes it. There is no live region: a ticking date is never announced. One timer serves the whole page, stops while the tab is hidden and catches up when it returns; dates over an hour old refresh every 15 minutes. Without script the authored date shows. Nothing animates.

### Source

[MDN, Intl.RelativeTimeFormat](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/RelativeTimeFormat).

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

## File tree

A folding tree of files or pages that works like the one in an editor: arrows, type-ahead, and a word on each added, changed or deleted file. Use it to browse a repository or a set of docs. For a short, static listing in prose, plain nested `<details>` needs no script and no tree semantics.

### Use

Copy `file-tree.css` and `file-tree.js`. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="file-tree.css">
<ul class="file-tree" id="repo" aria-label="Files changed">
  <li data-dir data-open>readers<ul>
    <li data-status="added">bubbler.py</li>
    <li data-status="modified">pressure.py</li></ul></li>
  <li>README.md</li>
</ul>
<script src="file-tree.js"></script>
<script>
  const repo = document.getElementById('repo');
  fileTree(repo);
  repo.addEventListener('file-tree:open', (e) => console.log(e.detail.path));
</script>
```

### Knobs

- Markup: `data-dir` marks a folder (needed only for an empty one), `data-open` starts it open, `data-status` is `added`, `modified` or `deleted`. A name is plain text.
- `--file-tree-indent`, `--file-tree-guide`, `--file-tree-selected`, `--file-tree-mark`.
- `fileTree(ul)` returns `{ destroy() }`, which removes the listeners. Every item is in the DOM, which suits hundreds of files, not tens of thousands.

### Accessibility and motion

The WAI-ARIA tree pattern with one tab stop. Up and Down move between visible items; Right opens a folder, then enters it; Left closes it, or goes to the parent; Home and End jump; typing goes to the next name that starts with those letters; `*` opens all folders at this level; Enter or Space opens a file or folds a folder. Marks are words with a symbol and a border style. A folder says how many changes it holds, so closing it hides nothing important. Without script it is a readable nested list. Nothing animates.

### Source

[APG tree view pattern](https://www.w3.org/WAI/ARIA/apg/patterns/treeview/).

## Filter bar

A search field and facet chips that show what each one is filtering by, for narrowing a table or list. Use it when people return to the same list with different questions. A short list needs only a search field, and running actions belongs in `command-palette`.

### Use

Copy `filter-bar.css` and `filter-bar.js`.

```html
<link rel="stylesheet" href="filter-bar.css">
<div id="filter"></div>
<ul id="deploys"></ul>
<script src="filter-bar.js"></script>
<script>
  const rows = [{ service: 'web', status: 'Live' }, { service: 'mailer', status: 'Failed' }];
  const show = (list) => document.getElementById('deploys').replaceChildren(...list.map((r) => Object.assign(document.createElement('li'), { textContent: `${r.service}: ${r.status}` })));
  const bar = filterBar(document.getElementById('filter'), {
    label: 'deploys',
    facets: [{ key: 'status', label: 'Status', options: ['Live', 'Failed'] }],
    onChange: (state) => {
      const hits = rows.filter((r) => filterBar.match(r, state));
      show(hits);
      bar.setCount(hits.length, rows.length);
    },
  });
  bar.set({});
</script>
```

With `data-table`, call `table.setRows(hits)` in `onChange`. The table keeps its sort, rows filtered away drop out of the selection and `onSelect` reports it. Pass the table's `empty` option for the "nothing matches" line.

### Knobs

- Options: `label` (used in "Search <label>"), `facets` (`key`, `label`, `options` as strings), `onChange(state)`, `hotkey` (`/`; `false` turns it off, and only one bar on a page should have it).
- `state()` and `set(state)` with `{ query, facets: { key: [values] } }`. `set` calls `onChange`.
- `setCount(shown, total)`, `destroy()`.
- `filterBar.match(item, state, searchKeys)`: every query word must appear somewhere in the searched keys (all keys by default); each facet matches any of its chosen values.
- CSS: `--filter-bar-height`, `--filter-bar-search` (field basis), `--filter-bar-active`, `--filter-bar-idle-border`.

### Accessibility and motion

A `search` landmark. `/` focuses the field and is ignored while typing elsewhere. Escape empties the field; Backspace in the empty field drops the last facet in use. Chips open on Enter, Space or Down, focus the first checkbox, move with arrows, Home and End, and close on Escape back to the chip. Each active chip has its own clear button. An active chip differs by border, weight and value text as well as fill. The count is a status region. Nothing animates.

### Source

The filter row on [Stripe's changelog](https://docs.stripe.com/changelog).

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
- Repeat submits are ignored while one is running.
- A radio or checkbox group is one field: `<fieldset class="form-check__group" data-required data-msg-required="Pick a size">` with a `<legend>` and inputs sharing a `name`. It gets one error and one summary link, to its first input. Its rule gets the chosen value (radios) or an array of values (checkboxes).
- `summaryLabels: false` lists each field's message alone, for messages that already name the field.
- `errorTitle: true` prefixes `document.title` with "Error: " while the summary shows.
- The first argument may be any container inside a `<form>`, such as a `<section>` for one step. Its submit does not reach the container, so call `check()` yourself and pass a no-op `onSubmit`; rules receive the container, so read other fields through `container.closest('form')`.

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

## History chain

Who held something, from when to when, and how it passed on, as a ruled list. Gaps in the record are rows of their own that say so. Use it for provenance, service ownership, dataset lineage or custody during an incident. It is not an activity feed; for releases use `changelog`.

### Use

Copy `assets/components/history-chain/history-chain.css`. No script. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="history-chain.css">
<ol class="history-chain">
  <li><span class="history-chain__when"><time datetime="1901">1901</time>–<time datetime="1919">1919</time></span><span class="history-chain__who">Parish of St Brannoc</span><span class="history-chain__how">Given when the ferry stopped running</span></li>
  <li class="history-chain__gap">No record 1919–1946</li>
  <li><span class="history-chain__when">by <time datetime="1946">1946</time></span><span class="history-chain__who"><s>was J. Orr</s> Margaret Orr</span><span class="history-chain__how">Name corrected from her will</span></li>
</ol>
```

- Write gaps out with their dates. The list does not work them out.
- "by 1946" says the start is only the latest it can have been.
- For a corrected entry keep the old value in `<s>` and put "was" in the text: screen readers mostly do not announce strikethrough.

### Knobs

- `--history-chain-when` (9rem): width of the date column.

### Accessibility and motion

An ordered list; each row reads date, holder, how. A gap is text, with dashed rules as a second sign. The columns stack when the list is narrower than 34rem. Nothing animates.

### Source

The provenance list on a [Getty object page](https://www.getty.edu/art/collection/object/103RKV).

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

## Link peek

A small card that shows where an in-site link goes, on hover or keyboard focus: a title, a line of metadata and the first few lines. Use it in docs, incident reports and changelogs where readers check a reference without losing their place. Don't put it on navigation or on every link, and never put anything in it that the target page does not also have, since touch readers get no card.

### Use

Copy `link-peek.css` and `link-peek.js`.

```html
<link rel="stylesheet" href="link-peek.css">
<main>
  <p>The <a data-peek href="#cause">expired certificate</a> was rotated with the <a data-peek="rotate" href="/runbooks/rotate">runbook</a>.</p>
  <section id="cause"><h2>The cause</h2><p>The broker's certificate expired at 02:14 UTC.</p></section>
</main>
<script src="link-peek.js"></script>
<script>
  linkPeek(document.querySelector('main'), {
    registry: { rotate: { title: 'Rotate an internal certificate', meta: 'Runbook', text: 'Issue the new certificate, then revoke the old one.' } },
  });
</script>
```

`data-peek` holds a registry key; when empty the `href` is used. An `#id` that is not in the registry is read from the page: its heading and first paragraph. A link with nothing to show throws when the piece starts.

### Knobs

- Options: `registry` (`{ key: { title, text, meta } }`), `delay_ms` (400, hover only). `destroy()`.
- CSS: `--link-peek-width` (20rem), `--link-peek-lines` (4).
- Links added after the call get the card but not the dotted underline; add the class `link-peek__link`.

### Accessibility and motion

The card is a `tooltip` that describes its link while open. Keyboard focus opens it at once; a resting pointer opens it after the delay; the pointer can move onto it; Escape, leaving or clicking closes it. Touch opens nothing and the link just works. Everything is written as text and nothing is fetched. It fades in; reduced motion shows it at once.

### Source

The annotated-link popups on [gwern.net](https://gwern.net/design) and details on demand in [Distill](https://distill.pub/2020/communicating-with-interactive-articles/).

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

## Paint grid

An on/off grid of rows by slots that you paint by dragging: quiet hours, maintenance windows, on-call cover, a step sequencer. It states the selection in words underneath. For named flags that are not contiguous, such as features by environment, use `punch-card`.

### Use

Copy `paint-grid.css` and `paint-grid.js`.

```html
<link rel="stylesheet" href="paint-grid.css">
<paint-grid id="quiet" label="Quiet hours" rows="Mon,Tue" columns="20:00,21:00,22:00,23:00" end="24:00"></paint-grid>
<script src="paint-grid.js"></script>
<script>
  const grid = document.getElementById('quiet');
  grid.value = { Mon: ['22:00', '23:00'] };
  grid.addEventListener('change', () => console.log(grid.value));
</script>
```

### Knobs

- Attributes: `label`, `rows`, `columns` (comma-separated, required), `end` (the time after the last column; with it the summary reads "09:00 to 17:00", without it "1, 3 to 5"), `tick` (print every nth column heading).
- `value`: `{ row: [columns that are on] }`. Setting replaces the rows you name, fires nothing, and throws on an unknown row or column.
- `change` fires once per key press or drag that altered something.
- CSS: `--paint-grid-on` (`--accent`), `--paint-grid-cell` (1.5rem; keep it at least 24px for touch), `--paint-grid-surface` (`--surface`, the backing of the sticky row headings; set it to whatever the grid sits on).

### Accessibility and motion

`role="grid"` with one tab stop. Arrows move, Home and End go to the row ends (with Ctrl or Command, to the grid's corners), Space toggles, and Shift with a movement key paints the current cell's state across everything it passes, so start on a filled cell to fill and on an empty one to clear. Cells are named "Mon, 09:00" with `aria-selected`. On is filled, off is outlined. A wide grid scrolls sideways; on touch, dragging on cells paints, so scroll by the headings. No animation.

### Source

[APG grid pattern](https://www.w3.org/WAI/ARIA/apg/patterns/grid/), [Learning Music's beat grid](https://learningmusic.ableton.com/make-beats/make-beats.html) and the [OP-1 pattern sequencer](https://teenage.engineering/guides/op-1/original/sequencers).

## Param list

Documents the fields of an API request or the props of a component: name, type, whether it is required, default and description, with nested fields behind a disclosure and a link for every field. Use it once descriptions run past a line or objects nest. A flat list of short values is better as a plain table.

### Use

Copy `param-list.css` and `param-list.js`.

```html
<link rel="stylesheet" href="param-list.css">
<div id="refund"></div>
<script src="param-list.js"></script>
<script>
  paramList(document.getElementById('refund'), {
    label: 'Refund parameters',
    params: [
      { name: 'payment', type: 'string', required: true, description: 'The payment to refund, such as `pay_9Qk2`.' },
      { name: 'destination', type: 'object', description: 'Where the money goes.', children: [{ name: 'method', type: 'string', default: 'bank', description: 'Either `bank` or `credit`.' }] },
    ],
  });
</script>
```

This entry is linkable as `#refund-destination.method`.

### Knobs

- Options: `label`, `params` (`name`, `type`, `required`, `default`, `description`, `children`), `id` (prefix for anchors; the element's id by default, and one of the two is required).
- `open(hash)` opens the way to an entry and focuses it; `destroy()`.
- Descriptions are text. Only `backticks` are turned into code.
- CSS: `--param-list-current` (linked entry), `--param-list-required` (underline), `--param-list-measure`.

### Accessibility and motion

Nested lists with a name on the outer one; disclosures are native `details`. "required" and "optional" are written out. Each anchor is named "Link to <field>". Following a link, on load or later, opens the parents, moves focus to the entry and tints it. Nothing animates.

### Source

The parameters column of [Stripe's API reference](https://docs.stripe.com/api/charges/create).

## Range filter

A two-thumb range over a histogram, with the number of rows it keeps ("312 of 4,810 requests") updating as you move. For latency, price, age and date-like numbers on a dashboard or search page. It counts and reports the range; filtering your table is your code. Not for a single value, where a native range input does.

### Use

Copy `range-filter.css` and `range-filter.js`.

```html
<link rel="stylesheet" href="range-filter.css">
<range-filter id="latency" label="Response time" unit="ms" noun="requests" min="0" max="1200" step="10"></range-filter>
<script src="range-filter.js"></script>
<script>
  const filter = document.getElementById('latency');
  filter.data = [42, 180, 210, 390, 655, 1100];
  filter.addEventListener('change', (e) => console.log(e.detail)); // { from, to, count }
</script>
```

### Knobs

- Attributes: `label` (required), `unit`, `noun` ("rows"), `min` and `max` (default to the data's limits), `step` (1), `bins` (24, up to 200).
- `data`: an array of finite numbers inside `min` to `max`; anything else throws. A range still at full width stays full when new data arrives.
- `value`: `[from, to]`, both ends included. `count` is read-only.
- Events: `input` while moving, `change` when it lands.
- CSS: `--range-filter-bar` (`--viz-1`), `--range-filter-height` (4rem).
- Every move counts the rows again, which suits up to about 100,000.

### Accessibility and motion

Two `slider`s with their own names ("Response time, lowest" and "highest"). Each one's limit is the other's value, so they can meet but not cross, and the tab order never changes. Arrows move one step, Page Up and Down a tenth of the range, Home and End go as far as allowed. The range and count are announced when a move lands. The bars are hidden from screen readers and repeated as a table of bins. Filtered-out bars are hatched as well as unfilled. No animation.

### Source

[APG multi-thumb slider](https://www.w3.org/WAI/ARIA/apg/patterns/slider-multithumb/); the range idea also appears as [Interval in Tweakpane essentials](https://github.com/tweakpane/plugin-essentials).

## report-table

A read-only table for reports and docs: units once in the headers, tabular figures aligned right, an optional bar under one column's numbers, one marked row, and a row name that stays put while a narrow screen scrolls the rest. Plain HTML and CSS. For sorting, selecting or editing use `data-table`; for a trend per row use `sparkline-table`.

### Use
Copy `report-table.css`. No script. The wrapper needs `role="region"`, `tabindex="0"` and `aria-labelledby` pointing at the caption, so keyboard users can scroll it.

```html
<link rel="stylesheet" href="report-table.css">
<div class="report-table" role="region" aria-labelledby="bus" tabindex="0">
  <table>
    <caption id="bus"><span class="report-table__title">Night bus boardings, November</span></caption>
    <thead><tr><th scope="col">Route</th><th scope="col" class="report-table__num">Boardings <span class="report-table__unit">riders</span></th></tr></thead>
    <tbody>
      <tr><th scope="row">N9 Hospital</th><td class="report-table__num report-table__bar" style="--v:1">15,120</td></tr>
      <tr class="report-table__row--mark"><th scope="row">N12 University</th><td class="report-table__num report-table__bar" style="--v:.847">12,804</td></tr>
    </tbody>
  </table>
</div>
<p class="report-table__note">Sample data.</p>
```

The title span keeps the caption in view and wrapping while the table scrolls.

`--v` is the value divided by the largest in that column, worked out when the page is built. Bars start at zero and have no form for negative values; use a chart for those. Give bars to one column, the one the text is about.

### Knobs
`--report-table-bar` (`--accent`), `--report-table-row` (marked row fill, `--accent-soft`), `--report-table-bg` (`--surface`: the sticky column's ground, set it to whatever the table sits on).

### Accessibility and motion
A real table with a caption and row and column headers. The number is always text; the bar only repeats it. The marked row is bold with a rule at its start, so it does not rest on the tint. Say why it is marked in the text beside the table, because a screen reader does not hear the styling. Nothing animates. Bars are borders, so forced colors keeps them.

### Source
[Datawrapper table guide](https://www.datawrapper.de/blog/guide-what-to-consider-when-creating-tables) and [Roselli, under-engineered responsive tables](https://adrianroselli.com/2020/11/under-engineered-responsive-tables.html).

## Scrub number

A number inside a sentence that the reader drags or arrows to change, with the values that depend on it recomputed. For capacity, cost and recipe explanations. Do not use it for a setting that saves, or in a form; use an input there.

### Use

Copy `scrub-number.css` and `scrub-number.js`. The page needs `tokens.css` and a theme.

```html
<link rel="stylesheet" href="scrub-number.css">
<p id="cost">With <scrub-number name="replicas" value="12" min="1" max="64" step="1" label="Replicas">12</scrub-number> replicas the tier costs <span data-out="month">$788</span> a month.</p>
<script src="scrub-number.js"></script>
<script>
scrubNumber.bind(document.getElementById('cost'), ({ replicas }) => ({ month: '$' + Math.round(replicas * 0.09 * 730) }));
</script>
```

Attributes: `value`, `min`, `max`, `step`, `label` (all required), `name` (for `bind`), `unit`, `prefix`. Put the starting text inside the element so the sentence reads without script. The element has a `value` property and fires `input`. `scrubNumber.bind(root, compute)` calls `compute(values)` on every change, writes the result into `[data-out]` elements and returns `{ destroy() }`; a missing key throws.

### Knobs

`--scrub-number-ink`, `--scrub-number-bg`, `--scrub-number-px-per-step` (drag distance for one step, default 4).

### Accessibility and motion

A `spinbutton`: Up, Down, Left and Right move one step, Page Up and Page Down ten, Home and End go to the limits, Backspace returns to the `value` the page was written with. While dragging, Shift moves ten steps per tick, Alt needs four times the distance per step, and Escape puts back the value from before the drag. Enter or a double click opens a text box; Escape cancels, and Enter on something that is not a number marks the box invalid. Changed sentences are announced politely once input pauses. The tinted, dotted underline shows which numbers move. Vertical touch scrolling still works over them. Nothing animates.

### Source

[The dragged number in Red Blob Games' note on draggables](https://www.redblobgames.com/making-of/draggable/).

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

## Status tag

A short label that says what state something is in, with a shape per state so colour is never the only signal. Use it in table rows, lists and record headers for states that need attention or are changing. It is not a button, link or filter, and not every row needs one: if most items are fine, leave them untagged. For latched alarms use `annunciator`.

### Use

Copy `status-tag.css`.

```html
<link rel="stylesheet" href="status-tag.css">
<span class="status-tag" data-state="attention">Rent overdue</span>
```

The states are a fixed set. The words are yours; write adjectives or short descriptions ("Refused"), not verbs.

| `data-state` | Shape | Default token |
|---|---|---|
| `done` | tick | `--good` |
| `active` | disc | `--viz-2` |
| `waiting` | hourglass | `--ink-2` |
| `attention` | triangle | `--warn` |
| `failed` | cross | `--bad` |
| `idle` | ring | `--ink-3` |

### Knobs

- `--status-tag-done`, `--status-tag-active`, `--status-tag-waiting`, `--status-tag-attention`, `--status-tag-failed`, `--status-tag-idle`: the colour of each state's shape and tint. A theme or a section may remap them.

### Accessibility and motion

The visible word is the accessible name; the shape is drawn in CSS and says nothing extra to a screen reader. In forced colours the tint goes, and a border and the shape remain. A `data-state` outside the set gets no shape. No motion.

### Source

[GOV.UK Tag](https://design-system.service.gov.uk/components/tag/): its guidance says not to make tags interactive or rely on colour alone, and it reports that white-on-dark tags were taken for buttons and that uppercase can be harder to read, hence the light tint and sentence case. [Carbon status indicators](https://carbondesignsystem.com/patterns/status-indicator-pattern/) asks for more than colour.

## Task list

Named tasks, each with a status, done in any order and picked up again later. Use it for long applications, onboarding and release checklists. If the steps have a fixed order, use `step-form`; if the job fits one sitting, use a plain form.

### Use

Copy `task-list.css`, `task-list.js` and `../status-tag/status-tag.css`.

```html
<link rel="stylesheet" href="status-tag.css">
<link rel="stylesheet" href="task-list.css">
<div id="apply">
  <p class="task-list__summary">1 of 2 tasks completed</p>
  <ul class="task-list">
    <li class="task-list__item" data-state="done">
      <span class="task-list__main"><a class="task-list__link" href="/contact" aria-describedby="contact-status">Your contact details</a></span>
      <span class="task-list__status" id="contact-status">Completed</span>
    </li>
    <li class="task-list__item" data-state="idle">
      <span class="task-list__main"><a class="task-list__link" href="/size" aria-describedby="size-status">Choose a plot size</a><span class="task-list__hint">Half or full</span></span>
      <span class="task-list__status" id="size-status"><span class="status-tag" data-state="idle">Not started</span></span>
    </li>
  </ul>
</div>
<script src="task-list.js"></script>
<script>taskList(document.getElementById('apply'));</script>
```

- `data-state` uses the `status-tag` states. Finished tasks are plain words, unfinished ones carry a tag.
- A task that cannot start yet has `<span class="task-list__name">` in place of the link.
- "Resumable" means your server saves each task and renders its state. The piece stores nothing.
- Group long lists under headings; one summary counts every list inside the root.

### Knobs

- `taskList(root)` returns `{ refresh() }`; call it after changing a `data-state`.

### Accessibility and motion

Real lists and links. The whole row is the link's target, its status is read as the link's description, and the focus ring goes round the row. The count is plain text, written in the HTML for readers without script. No motion.

### Source

[GOV.UK Task list](https://design-system.service.gov.uk/components/task-list/): its research notes say some users tried to select statuses, so the whole row is linked; uppercase statuses were harder to read; and once several tasks were done it was harder to spot the rest, so "Completed" has no background. The page also says the redesigned component still needs user testing.

## Timeout warning

A modal that says a session is about to end and offers to keep it. Use it wherever the server signs people out after inactivity. Do not use it for a time limit on a task, and do not announce the limit long in advance.

### Use

Copy `timeout-warning.css` and `timeout-warning.js`.

```html
<link rel="stylesheet" href="timeout-warning.css">
<timeout-warning warn-s="120" left-s="1800" note="Your answers so far are saved."></timeout-warning>
<script src="timeout-warning.js"></script>
<script>
  const warning = document.querySelector('timeout-warning');
  // your server owns the session: put its real answer back into the countdown
  warning.addEventListener('extend', async () => {
    const response = await fetch('/session/extend', { method: 'POST', signal: AbortSignal.timeout(10000) });
    if (!response.ok) throw new Error(`session extend failed: ${response.status}`);
    warning.restart((await response.json()).left_s);
  });
  warning.addEventListener('expire', () => { location.href = '/signed-out'; });
</script>
```

The countdown is the client's copy of the server's session. If the extend call fails, the element still shows a fresh countdown, so tell the reader, or call `restart()` with the time really left. Activity that renews the session should call `restart()` too.

### Knobs

- Attributes: `warn-s` (120; at least 20), `left-s` (session length), `note` (say whether work is saved; the default says unsaved work is lost), `expired-note`.
- `restart(left_s)`: start the countdown again, with `left-s` if no number is given.
- `clock`: a function returning milliseconds, `Date.now` by default. Replace it, call `restart()`, then move time and call `tick()` to test without waiting.
- Events: `extend`, `expire`.
- CSS: `--timeout-warning-width` (30rem).

### Accessibility and motion

A native `<dialog>` opened with `showModal()`, so focus is held inside, lands on "Stay signed in" and returns where it was. The button and Escape both mean stay, with no limit on how often. The time is written and announced in whole minutes, then every 20 seconds in the last minute (a first reading between those marks, or on returning to the tab, gives the exact minutes and seconds), through a polite live region; the opening dialog is read once and the region stays empty then. The deadline is a timestamp, rechecked when the tab becomes visible, so a sleeping tab cannot drift. The browser Back button is not intercepted. No motion.

### Source

The [Home Office timeout pattern](https://design.homeoffice.gov.uk/design-system/patterns/help-users-to/manage-service-timing-out) reports: A/B research with 8 users of assistive technology found a modal alerted them faster than a warning page; counting by minutes and then 20 second steps in the last minute worked best for sighted and non-sighted users; warning in advance caused confusion; people hoped their input was saved. It asks for at least 2 minutes' warning, a level 2 heading, a statement about saved work and Escape to stay. [WCAG 2.2.1](https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html) sets the 20 second minimum.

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

- CSS: `--toast-stack-width` (23rem), `--toast-stack-inset` (both edges), `--toast-stack-inset-block` (bottom only), `--toast-stack-inset-inline` (side only).
- Options: `parent`, `history`, `max` (4), `duration_ms` (6000).
- `push({ title, body, kind: 'info'|'good'|'warn'|'bad', action: { label, run }, duration_ms, onClose })`, which returns `{ node, dismiss() }`. `onClose` runs once, however the toast goes.
- `bad` toasts and toasts with an action stay until dismissed and are never evicted by `max`. The history keeps the last 100.
- The stack takes its place in the top layer when it opens. A popover or dialog opened while toasts are showing sits above them.

### Accessibility and motion

Messages go to a `role="status"` region that exists before the first one. Each kind has its own icon shape and spoken word. Hover, focus or a hidden tab pauses every timer. Dismissing a focused toast moves focus to another, or after the last one back to where it came from. Reduced motion shows and removes toasts with no slide.

### Source

[Roselli on toasts](https://adrianroselli.com/2020/01/defining-toast-messages.html), [NN/g notifications](https://www.nngroup.com/articles/indicators-validations-notifications/), [Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API).

## Tune panel

A dense inspector: labelled rows in collapsible groups, each number draggable by its label or its value, a reset on any row that has changed, and "Copy values" as JSON. For explorables, chart options and theme tuning, where many values sit beside the thing they change. For settings that are saved, use a roomy form such as the `settings-page` layout.

### Use

Needs the `scrub-number` piece. Copy `scrub-number.css`, `scrub-number.js`, `tune-panel.css` and `tune-panel.js`.

```html
<link rel="stylesheet" href="scrub-number.css">
<link rel="stylesheet" href="tune-panel.css">
<tune-panel id="chart" label="Chart settings">
  <details open><summary>Line</summary>
    <div class="tune-panel__row"><span class="tune-panel__label">Width</span><scrub-number name="width" value="2" min="0.5" max="8" step="0.5" unit="px" label="Line width">2.0 px</scrub-number></div>
    <div class="tune-panel__row"><label for="grid">Grid</label><input id="grid" type="checkbox" name="grid" checked></div>
    <div class="tune-panel__row"><label for="shape">Shape</label><select id="shape" name="shape"><option value="smooth">Smooth</option><option value="straight">Straight</option></select></div>
  </details>
</tune-panel>
<script src="scrub-number.js"></script>
<script src="tune-panel.js"></script>
<script>
  const panel = document.getElementById('chart');
  panel.addEventListener('input', () => console.log(panel.values));
</script>
```

Load both scripts after the markup, `scrub-number.js` first. Each row holds one control with a `name` unique in the panel: `scrub-number`, `input` (number, range, checkbox, color, text), `select` or `textarea`. Use `<label for>` for native controls and `<span class="tune-panel__label">` beside a `scrub-number`.

### Knobs

- `values`: `{ name: value }`, numbers and booleans typed, `null` for an empty number field. Setting it is partial, fires no events, and throws on an unknown name or option.
- A row's default is the value it had when the panel started.
- CSS: `--tune-panel-label-width` (40%), `--tune-panel-row-gap` (vertical padding of a row), plus the `scrub-number` knobs.

### Accessibility and motion

Rows are native controls and `scrub-number` spinbuttons; the arrows are the keyboard path for numbers, and dragging the label is a pointer shortcut only. Reset buttons are named by row and default ("Reset Width to 2.0 px"), take no place in the tab order until the row differs, and hand focus back to the control. If the clipboard is refused, the JSON appears selected with a line saying what to press. No animation.

### Source

[lil-gui](https://lil-gui.georgealways.com/examples/kitchen-sink/), [Tweakpane bindings](https://tweakpane.github.io/docs/input-bindings/) and [Figma's scrub fields](https://help.figma.com/hc/en-us/articles/360039956914-Adjust-alignment-rotation-position-and-dimensions).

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

## Undo history

A list of the changes made, newest on top, with a marker on the current state. Choosing an entry walks the document back or forward to it. Use it where people make a series of reversible edits and need to see them. For one destructive button with a way back, `undo-action` is enough; the two can share a page.

### Use

Copy `undo-history.css` and `undo-history.js`.

```html
<link rel="stylesheet" href="undo-history.css">
<p id="title">Harbor dredging</p>
<button type="button" id="rename">Rename</button>
<div id="history"></div>
<script src="undo-history.js"></script>
<script>
  const title = document.getElementById('title');
  const history = undoHistory(document.getElementById('history'), { label: 'Edits', start: 'As opened' });
  document.getElementById('rename').onclick = () => {
    const from = title.textContent, to = 'Harbor dredging, version 2';
    title.textContent = to;
    history.push({ label: 'Renamed the story', undo: () => { title.textContent = from; }, redo: () => { title.textContent = to; } });
  };
</script>
```

Make the change first, then `push` it. `undo` and `redo` must not call `push`; doing so throws.

### Knobs

- Options: `label` (required), `start` (name of the state before any change, "Start"), `max` (100; older entries drop off and the bottom row reads "Earlier changes"), `keys` (true; false leaves the keyboard shortcut to someone else, for a second history on one page).
- Returns `push`, `go(index)`, `undo()`, `redo()`, `index` (applied changes) and `destroy()`.
- `undoHistory.stack(max)` is the same state machine without DOM: `push`, `go`, `entries`, `at`.
- CSS: `--undo-history-current` (marker colour), `--undo-history-height` (20rem).
- If an `undo` or `redo` throws, the marker stays at the last state that succeeded and the error reaches you.

### Accessibility and motion

The list is one tab stop; Up, Down, Home and End move through it, Enter or Space jumps. The current entry has `aria-current="step"` and the word "now", undone ones say "undone". A jump is announced ("Back to: Renamed the story"). Ctrl or Command with Z undoes and with Shift redoes, except in a text field, and not when another handler has already taken the press. With `undo-action` on the same page, create `undoActions` first so a pending toast gets the key. Nothing animates.

### Source

[Blender's undo history](https://docs.blender.org/manual/en/latest/interface/undo_redo.html).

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
