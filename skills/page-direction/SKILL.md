---
name: page-direction
description: Picks the look of a new page from its subject before any styling, so two pages about different things never share a template. Use when making an HTML page, artifact, landing page, report or explainer, when restyling one, or when the user says a page looks generic, templated or sloppy.
---

# Page direction

A page's look comes from what it is about. A design card, a house style or the last page you built is a starting palette at most, never the answer: reusing one is how two unrelated pages end up identical, which the user called sloppy. A design guide that says to "take the first card as written" still leaves the moment and signature below to you.

## 1. Write the direction before any CSS

Five lines, from the content itself:

- **Subject.** What the page is and who reads it, in one sentence.
- **Character.** Two or three concrete words, like `calm, exact, a little warm` or `terse, plain, irreverent`. Never clean, modern, sleek, minimal or premium.
- **World.** The material the subject lives in: a session log, a terminal, paper and ink, a lab notebook. It sets the tint of the neutrals and the one accent.
- **Moment.** The one rich element, built from the content's own material. Examples that worked: a talk's closing argument drawn as a diagram (each old habit crossed out, beside what does the job now); a person's actual prompts set large in a terminal panel. A chart of section lengths or a list of headings is not a moment, it repeats the navigation.
- **Signature.** One small detail used everywhere it fits and nowhere else, like timestamps as mono chips or a caret after each quote.

When building two or more pages in one session, write a direction for each and check they differ in palette, type and moment.

If the user names a design library, use its pieces. Taking only its colours and hand-building the rest was called generic.

If the user calls the page generic a second time, stop adjusting it. Build about three working mockups with different directions, different enough to be different products, open them and let the user pick. After three rounds of "generic", this produced the style the user asked to keep.

## 2. Build quiet around the moment

- One neutral ramp tinted toward the world, three text roles (primary, secondary, muted), one accent used for the moment, the active state and little else. If the separate atelier plugin is installed, its forge builds this ramp from a seed and repairs contrast; its themes are bases to retune, never the direction itself.
- One text family plus at most one partner: a serif for headlines, or a mono for times and meta. Load every family the page uses, including the mono; a missing one falls back to Courier.
- Weights 400 and 500 (600 at most), sentence case, no uppercase tracked labels.
- Split hero: text on one side, the moment on the other, vertically centred so neither leaves an empty band.
- Light and dark themes, and a layout that still reads at 400px wide.

## 3. Check facts inside the moment

Every quote, number and timestamp in the moment comes from the source, word for word. Search the source for each before publishing; a dropped word in a quote has slipped through before. Anything you inferred stays out of the moment.

## 4. Look at it

Render and read screenshots before showing the user: desktop at 1280 wide, and 400 wide in both themes.

```bash
npx -y playwright@<version> screenshot --viewport-size=1280,900 "file://$PWD/index.html" desk.png
npx -y playwright@<version> screenshot --color-scheme=dark --viewport-size=400,860 "file://$PWD/index.html" phone-dark.png
```

If it fails with "Executable doesn't exist", that Playwright version wants a browser build that isn't installed. Rather than downloading browsers, run a browser already in the Playwright cache (`ls ~/Library/Caches/ms-playwright` on macOS, `~/.cache/ms-playwright` on Linux) directly:

```bash
"<cache>/chromium-<n>/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing" \
  --headless=new --hide-scrollbars --user-data-dir="$PWD/.shot-profile" --virtual-time-budget=15000 \
  --window-size=1280,4000 --screenshot="$PWD/desk.png" http://localhost:8000/
```

Serve the folder first (`python3 -m http.server`) because module scripts fail from `file://`. `--virtual-time-budget` lets canvases and fetches finish; without it they render blank. Add `--force-prefers-reduced-motion` to see animations at their end state. Narrow headless windows can clip the right edge even when nothing overflows: check overflow by loading the page in a 400px-wide iframe and listing elements whose right edge passes `clientWidth`.

Then the template test: swap the title for an unrelated subject. If the page still fits, the moment or the signature is not specific enough; push them further.
