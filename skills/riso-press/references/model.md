# Model, limits and measurements

## Contents

- What is modelled
- Limits
- Measured speed
- Measured colour error
- Compared with real prints

## What is modelled

1. Separation: each ink is a multiply filter in linear light. The target is the source seen through the ink film on the chosen paper, so white is bare paper and an exact ink colour prints as that ink at 100%.
2. Screens: round AM dots, uneven like a thermal master's, that merge in shadows; or a stochastic grain tile.
3. Press: per-drum offset and rotation, density mottling, streaks, edge starving, pinholes, paper tooth, dot gain. Coverages under 6% are thinned and over 94% are closed up, as a prepress operator would.

`suggestInks` estimates ΔE over the image's 96 most common colours. It keeps the best few sets while adding one ink at a time, then tries single swaps; it is not exhaustive. The hue weight of 0.15 was chosen on three images (at 0.1 the citrus pair was still sunflower and black):

| Image, 2 inks | Closest colour only | With hue loss | ΔE cost |
| --- | --- | --- | --- |
| Citrus | sunflower + black | yellow + burgundy | +3.2 |
| Poster | pink + blue | pink + blue | 0 |
| Orange flight suit portrait | orange + black | orange + federal blue | +3.9 |
| Spacesuit portrait (not used to choose the weight) | blue + black | brown + federal blue | +0.7 |

The two portraits are not shipped.

## Limits

- The overprint model is plain multiply with independent dots. Real ink trapping is not modelled, so changing drum order mostly changes which screen angle and offset an ink gets.
- Two inks cannot reach most colours.
- Output is sRGB: fluorescent inks look duller than on paper. Paper colours are picks, not measured stock.
- No ghosting, set-off, roller marks or paper curl.
- Plates are sampled at the nearest pixel, so hard edges can step by a pixel under rotation.
- The page does not refresh its suggestions when paper or opacity change; press Suggest inks again.
- The grain tile is filtered noise, not true blue noise.
- The same seed gives identical pixels within one browser engine; not compared across engines.
- Small type in the poster demo is rough at phone width and 1x pixel density.

## Measured speed

2026-12-25, Apple M4 Pro (14 cores), macOS, Playwright 1.66.1 headless Chromium, `printRiso` on a 2000x1500 canvas, new page per case, with other work running (load average 7 to 13). Ranges over six runs of the timing test. "First" includes building the separation table.

| Case | First | Later (median of 3) |
|---|---|---|
| 2 inks, dots | 246 to 274 ms | 231 to 257 ms |
| 2 inks, grain | 235 to 267 ms | 224 to 252 ms |
| 3 inks, dots | 311 to 376 ms | 306 to 335 ms |
| 4 inks, dots | 348 to 394 ms | 347 to 405 ms |

`printRisoAsync` with a fresh worker, 4-ink first render, after each half of the sheet was given only its own rows to separate: 242 to 251 ms in four runs at load 6 to 12, 306 to 436 ms in one run at load 6, and 318 to 624 ms in one run during a burst of other browser work, which failed the test. It needs two free cores. `suggestInks` on the citrus sample: about 370 ms for 4 inks in the same conditions.

## Measured colour error

Mean CIELAB ΔE76 on the shipped fixtures (pink is fluorescent pink). "Solver" is the predicted mix against its target, "Source" against the untouched image, "Print" is the finished print against the image over 16 px blocks, so it includes paper and faults.

| Image, inks | Solver | Source | Print |
| --- | --- | --- | --- |
| Citrus, pink + blue | 50.1 | 58.0 | 54.6 |
| Citrus, sunflower + black | 12.7 | 18.7 | 23.6 |
| Citrus, yellow + burgundy | 11.3 | 21.3 | 24.2 |
| Citrus, yellow + pink + blue | 0.5 | 9.2 | 17.4 |
| Citrus, yellow + orange + green + hunter green | 1.0 | 9.3 | 14.8 |
| Poster, pink + blue | 9.6 | 14.3 | 20.8 |
| Poster, sunflower + pink + blue | 0.8 | 9.6 | 16.2 |

A large solver number is the inks' gamut: pink and blue cannot mix citrus yellows and greens.

## Compared with real prints

Viewed, not copied: [aqua and fluorescent pink](https://www.reddit.com/r/risograph/comments/yy74q9/two_colour_sasquatch_risograph_print_aqua_blue/), [blue and pink with grain](https://www.reddit.com/r/risograph/comments/1tr8cga/first_riso_print_with_blue_fluro_pink/), [overprint swatches](https://www.natalieandrewson.com/products/riso-color-swatch-in-blue-yellow-and-fluorescent-pink), [a Risotto Studio print](https://risottostudio.com/blogs/inspiration/risotto-studio-paper-cyclus-ink-fluorescent-pink-ink-aqua-blue-author-risotto-studio-314). None shows a photo next to its source file, so the comparison covers texture and press faults, not colour.
