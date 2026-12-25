---
name: layout-qa
description: Runs a browser check over every page of a web project in each theme, at desktop and phone widths, with reduced motion and forced colours, after clicking and typing, and writes a markdown report of overflow, clipped or overlapping text, wrapped buttons, split units, font fallback, console errors and accessibility violations. Use after building or changing UI, before calling a page done, or when the user says it looked fine but broke when clicked, something overflows or gets cut off, or it breaks on mobile or in dark mode.
---

# Layout QA

Checking that a page loads with no console errors and passes axe misses the bugs that appear once it is used: a long currency value once spilled into the next card that way. Run this harness, which uses the page before judging it, and don't call UI done while it reports failures.

- **Only against throwaway data.** It clicks buttons and fills fields, so it can save, send or delete. Full-page navigation and form posts that navigate are blocked, but `fetch` calls are not.
- **Fix the page, not the report.** An exclusion is only for something intended, and says why.
- **A pass is not a look.** Read a screenshot of each page yourself too; the harness can't tell ugly or wrong from tidy. See the blind spots below.

## Run it

Copy `scripts/qa.mjs` and `scripts/checks.mjs` into the project, so they resolve its packages:

```bash
npm install -D playwright@1.66.1 axe-core@4.14.1
npx playwright install chromium
node scripts/qa.mjs qa.config.json            # --page checkout  --out some/dir
```

It writes `report.md`, `report.json` and screenshots to `qa-report/` beside the config (keep it out of git). Exit 0 is clean, 1 is failures, 2 means it could not start. Each row names the element, the settings it was seen in, and the round it first appeared; the clicks are seeded by page and round, so a rerun replays them.

```json
{
  "root": "dist",
  "pages": ["index.html", "checkout.html#step-2"],
  "themes": [
    { "name": "light", "colorScheme": "light" },
    { "name": "dark", "colorScheme": "dark" },
    { "name": "compact", "attribute": { "data-density": "compact" } },
    { "name": "brand", "class": "theme-brand" },
    { "name": "print", "query": { "theme": "print" } }
  ],
  "widths": [1440, 390]
}
```

- `root` is a folder to serve, relative to the config. With a dev or preview server use `"baseUrl": "http://localhost:3000"` instead. A host that isn't local also needs `"allowRemote": true`.
- `themes` defaults to the light and dark schemes, `widths` to 1440 and 390. List every theme the project has: a theme's fonts and spacing move things. A `class` or `attribute` is set on the root element after load.
- Reduced motion and forced colours run once per page and width, in the first theme.

## Exclusions

| Attribute | Allows, for the element and inside it |
| --- | --- |
| `data-qa-overlap` | text on other text |
| `data-qa-clip` | cut-off text (marquees, scrubbed windows) |
| `data-qa-overflow` | content sticking out of its box |

Give the reason as the value, `data-qa-clip="ticker scrolls its own text"`, or in an HTML comment just before the element. Without one the run reports `unexplained`.

## Blind spots

Not checked, so look at these by eye:

- text drawn by `::before` and `::after`
- vertical writing modes
- text in a canvas or iframe, and closed shadow roots
- states that need a particular sequence, a login or real data: seeded clicking reaches only some (three rounds of eight controls)

## Changing it

A new check gets a planted defect in `scripts/fixtures/defects.html` and an entry in the test, so it is proven to fire, and must stay quiet on `clean.html`. Run the tests from a copy, so no `node_modules` lands in the skill:

```bash
tmp="$(mktemp -d)" && cp -R scripts/. "$tmp" && (cd "$tmp" && npm ci && npx playwright install chromium && npm test)
```
