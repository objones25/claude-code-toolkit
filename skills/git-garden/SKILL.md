---
name: git-garden
description: Draws a git repository's history as a hand-inked botanical plate, where every file is a plant, every top-level folder a bed, and a slider replays the commits. Use when the user wants to visualize their git history, show how a repo grew, see a picture of their codebase over time, make a repo poster, or get something beautiful out of git log.
---

# Git garden

`assets/` is the finished tool: a Python extractor, a plain-module web page with no build step, and its tests. Copy the whole folder into the project and change it there. Don't redraw the plate from scratch.

## Run it

```sh
cp -R <this skill>/assets garden && cd garden
python3 extract.py /path/to/repo              # Python 3 standard library and git; writes data/garden.json
python3 -m http.server 8000                   # modules do not load from file://
# open http://localhost:8000/
```

- `-o FILE` writes elsewhere; view it with `?src=data/other.json` (same origin only) or drop the file on the page.
- `--max-commits N` (20,000) keeps the newest, `--max-files N` (4,000) the most-changed. The plate says at its foot when either cut the history.
- `?n=120` shows the garden after 120 commits without animation. Printing the page prints the plate.

The JSON and the plate carry file paths, commit subjects and **author names** (no email addresses). Ask before publishing either, or a screenshot of the plate, and keep `data/garden.json` out of commits unless the user wants those names there.

The page asks Google Fonts for two faces and falls back to a serif offline. It borrows nothing from other skills.

## Keep the repository hostile-proof

A repository's own `.git/config` can make `git log` run programs. Both were demonstrated here: `log.showSignature` with `gpg.program` ran a script (and crashed the parser), and a partial clone with a missing object fetched it through an `ext::` transport. Keep all of these in `extract.py`:

| Guard | Why |
| --- | --- |
| `-c` overrides in `SAFE_CONFIG`, plus `--no-show-signature` | signature checking and fsmonitor run programs; `orderFile` and `showRoot` break or drop output |
| `--no-ext-diff`, `--no-textconv` | diff drivers are programs. The present output format never runs them, so no test fails without these; they stay for the day someone adds `-p` |
| `GIT_NO_LAZY_FETCH=1`, `GIT_ALLOW_PROTOCOL=` (empty) | no missing object is fetched, over any transport |
| every `GIT_*` variable stripped | `GIT_DIR` and friends override the repository argument |
| `--no-relative`, `--encoding=UTF-8`, a timeout | user config must not reshape the paths or hang the run |

This covers the keys found by reading git's config docs. It is not a proof that none remain, so re-check when adding a git command.

On the page, the JSON is untrusted too: `buildModel` checks its shape and bounds, text goes in through `textContent`, and `?src=` is same-origin.

## What made it work

- **Height means lines, honestly.** Height comes from log lines alone, comparable within one kind (moss and grass grow lower). Rank only puts big files in front with more room. An earlier version scaled height by rank inside a bed, and a 1-line file alone stood taller than a 400-line one. A narrow slot squeezes a crown sideways, never down.
- **The last frame is `HEAD`.** `git log` gives merges no diff, so files added, dropped or kept by a merge go wrong (`-s ours` left ghosts). Merges are diffed against each parent for which files exist, then the result is reconciled with `git ls-tree -r HEAD`. Between merges, date order can mix branches into a frame no commit held; lines edited while resolving a merge are not counted.
- **A mass deletion starts a new plate.** When one commit fells over half the standing files (and at least 20), the next plate is laid out afresh: Pl. II, III, up to VIII. Without this, one reorganisation leaves early history empty or piles everything on itself. A bed cleared before its plate opens is one felled plot with a date and count, not hundreds of stumps.
- **Captions never collide.** `captions` tries the full wording, then wrapped, then abbreviated, slides past neighbours and then down, and treats title, key, signatures and plate number as obstacles. It throws rather than overlap.
- **It is a plate, not a dashboard.** Paper, iron-gall ink and pigment washes, a printed key and a determination label. A new visual element needs a row in `KEY` and must stand for something in the history.
- **Announce only a deliberate choice.** The hidden `#announce` status line speaks on click or Enter, never on hover or during playback; a live label spoke dozens of times in three seconds. Keyboard: one Tab stop per bed, arrows within it, and the table under the plate is the text version.
- **Deterministic.** Shapes are seeded from a file's first path and first commit; nothing uses `Math.random` or the clock. A plant keeps its shape across renames and scrubbing. Pixels repeat within one browser engine, not across engines.

## Keep it fast

Each plant and growth stage is drawn once into a cached sprite; only changed 96 px tiles are repainted, time-boxed by `REGROW_MS` and `REPAINT_MS`. `SPRITE_BUDGET_PX` is 120 million pixels, up to about 480 MB of bitmap. It is large on purpose: smaller caches caused 40 to 70 ms garbage-collection pauses. Lower it for low-memory devices and measure again.

## Where to change things

| Where | Name | Effect |
| --- | --- | --- |
| `garden.js` | `PIGMENTS`, `EXT`, `TEST_PATH` | author colours; which files grow as what |
| `garden.js` | `PLATES`, `DRAW`, `erasOf` | proportions; each species' drawing; when a new plate starts |
| `plate.js` | `KEY`, `drawPaper` | the printed key and lettering |
| `app.js` | `PLAY_MS` | length of playback |
| `extract.py` | `kind_of` | which commit subjects count as fix, revert, feature or docs |

## Needs

For the checks only (the tool itself needs Python 3, git and a browser). `package.json` pins playwright 1.66.1 and axe-core 4.14.1:

```sh
npm install && npx playwright install chromium
```

`uv` supplies pytest without installing it.

## Check it

From the copied folder:

```sh
uv run --isolated --no-project --with pytest python -m pytest test
node --test test/garden.test.mjs
node --test test/browser.mjs                  # writes screenshots to test/shots/
```

- The checks make their own histories with `test/fixture.mjs` and `make_synthetic.py`; no real repository is needed.
- The frame check asserts the slowest of about 1,000 frames is under 16 ms. Measured in headless Chromium (software rendering) on an M4 Pro: median about 7 ms, p99 about 12, slowest usually 13 to 16. On a loaded machine the slowest reached 33 ms. A max-of-N assertion is fragile: check `uptime` and compare medians before touching code, and don't raise the limit to get a pass.
- Passing tests are not enough. After changing the logic behind a test, break it on purpose and see the test fail: remove `reconcile`, the lazy-fetch variables, the final overlap check in `captions`, or make `stature` constant.
- Then have someone who has not seen your reasoning review the code. Every earlier round of that found real bugs behind green tests.
- Look at the screenshots, and run the unslop skill on the page in polish mode.

Only Chromium has been tested. Not checked: Safari, Firefox, a real screen reader, GPU frame times, touch, printing.
