# Sources and choices

Read on 2026-12-25.

## Contents

- Knuth and Plass
- Hyphenation
- Protrusion and expansion
- Rivers
- What the stricter typography costs
- Breaking at the chosen places
- Demo text
- Ragged setting

## Knuth and Plass

D. E. Knuth and M. F. Plass, "Breaking Paragraphs into Lines", *Software: Practice and Experience*
11 (1981), 1119-1184. Copy read: <https://gwern.net/doc/design/typography/tex/1981-knuth.pdf> (a scan;
checked through `pdftotext`, so some formulas had to be read around OCR errors).

Followed from the paper (page numbers are the journal's):

| Item | Paper | Here |
| --- | --- | --- |
| Boxes, glue, penalties; flagged penalties | pp. 1122-1123 | `items.js` |
| Zero-width flagged break after an explicit hyphen or dash | p. 1123 | `items.js` |
| Finishing glue and a forced break at the end | pp. 1123-1124 | `items.js` |
| Adjustment ratio r | pp. 1124-1125 | `measure()` |
| Badness 100 abs(r)^3, infinite when r < -1 | p. 1127 | `measure()` |
| Demerits (1 + badness + penalty)^2, the two other sign cases, plus alpha for two flagged lines | p. 1128 | `cost()` |
| Fitness classes split at r = -0.5, 0.5, 1; gamma when neighbours differ by more than one | p. 1155 | `cost()` |
| Dropping a class worse than the best by more than gamma | p. 1155 | `solve()` |
| Looseness | pp. 1155-1156, 1160-1161 | `solve()` |
| Hyphen penalty 50, gamma = 3000 | pp. 1161-1162 | `DEFAULTS` |

From TeX itself (`tex.web`, <https://mirrors.ctan.org/systems/knuth/dist/tex/tex.web>):

- The last-resort pass that takes an overfull line so a paragraph is never lost.
- `final_hyphen_demerits`: a cost for hyphenating the next-to-last line.
- TeX's demerit formula is `(line_penalty + badness)^2 + penalty^2`, not the paper's. This code uses the paper's.

Departures:

- The rule against stacked hyphens, the rule against a hyphen into the last line and the minimum last
  line cost 1e11 each. The paper's alpha is 3000. At 1e11 they are broken only when nothing else fits.
- Word spaces stretch by 1/2 of their width and shrink by 1/5. cmr10's metrics (`tftopl cmr10.tfm`)
  give stretch 1/2 and shrink 1/3. EB Garamond's space is narrow, and at 1/3 and then 1/4 the tight lines
  read as run together.
- Hyphenation leaves at least 3 letters before the break (TeX's US default is 2), and a paragraph ends on
  at least 12 characters.
- Rivers are not in the paper. See below.

## Hyphenation

F. M. Liang, *Word Hy-phen-a-tion by Com-put-er*, Stanford, 1983. I did not read the thesis. The
implementation is checked against TeX instead: `test/tex-hyphens.txt` holds the output of
`\showhyphens` (pdfTeX from TeX Live 2026, `hyph-en-us.tex`, `\lefthyphenmin=2`,
`\righthyphenmin=3`) for 3,000 random words from `/usr/share/dict/words` and 9 chosen ones.

British: `hyph-en-gb`, Copyright (C) 1992, 1996, 2005, 2016 Dominik Wujastyk and Graham Toal, MIT
licence; `patterns-en-gb.js` keeps the header with the licence text. `test/tex-hyphens-gb.txt` is the
same 3,009 words through TeX with these patterns; 1,669 of them break differently from American.

American patterns: `hyph-en-us` from the hyph-utf8 project (<https://github.com/hyphenation/tex-hyphen>), taken
from the local TeX Live 2026 copy. Copyright (C) 1990, 2004, 2005 Gerard D.C. Kuiken. Licence, from the
file header: "Copying and distribution of this file, with or without modification, are permitted in any
medium without royalty provided the copyright notice and this notice are preserved."
`patterns-en-us.js` keeps the whole header.

## Protrusion and expansion

`protrusion.js` transcribes the `EBGaramond-default` and `EBGaramond-it` sets of microtype's
`mt-EBGaramond.cfg` (v2.0, 2021/10/25, R. Schlicht; LPPL 1.3c), as shipped in TeX Live 2026. The values
are thousandths of the character's own width, which `microtype.dtx` documents as the default `unit`.
Only characters likely in running English are kept (no figures, Greek or guillemets).

microtype's default expansion limit is 20/1000 of glyph width, stretch and shrink alike
(`microtype.dtx`, options `stretch` and `shrink`). microtype scales the glyphs. A browser cannot do
that to live text without a variable width axis, so this uses letter-spacing with the same 2% cap on a
line's glyph width, and only for the part of a line's error that word spaces cannot take within
abs(r) <= 1.

## Rivers

No published detector is followed. A river here is a chain of word spaces on 3 or more consecutive
lines, each overlapping the one above horizontally. It counts short, faint chains as well as obvious
ones, so the counts are good for comparing two settings and overstate what a reader would notice.

Plain total fit cannot see rivers. `setParagraph` adds a term to the dynamic programme: each word space
is given a depth (1, or one more than the deepest space it overlaps on the line above), and every space
at depth 3 or more costs `riverDemerits`. The programme then keeps, for each break, up to four ways of
reaching it that differ in the previous break, so the cost can depend on the line above. It is exact
for pairs of lines only: depth 3 also depends on the line two above, which is taken from the cheapest
path to each state.

It replaced a heuristic that set the paragraph, penalised the lines in rivers and set it again, up to 12
times. At the same price (50,000), over the demo text at nine measures from 260 to 500 px, in Chromium:

| | Re-set heuristic | Term in the programme |
| --- | --- | --- |
| Rivers, demo text, all nine measures | 73 | 71 |
| Rivers, one 1000-word paragraph at 420 px | 27 | 5 |
| Time for that paragraph | about 30 ms | about 12 ms |
| Lines the browser broke elsewhere | 10 | 0 |

The broken lines came from the left-margin bug described below, not from the heuristic. Running both
together gave 71 rivers and took about 95 ms. The price is now 200,000, which gave 57 rivers in the same
nine-measure run against 71 at 50,000, with the loosest line up to 0.2 worse at two measures.

## What the stricter typography costs

Demo text, rivers over measures 260, 300, 360, 420 and 500 px (native justification: 159). Each change
alone against the earlier settings (shrink 1/4, 2 letters before a hyphen, last line 8 characters):

| Change | Rivers |
| --- | --- |
| Earlier settings | 34 |
| Shrink 1/5 | 35 |
| Last line at least 12 characters | 37 |
| At least 3 letters before a hyphen | 39 |
| All three (current) | 43 |
| Negative tracking capped at 1% (tried, not kept) | 47 |

The loosest line at those measures went from 2.55, 1.82, 1.41, 1.10, 1.04 to 2.67, 2.07, 1.41, 1.54, 1.36.
The tracking cap was dropped because tracking does not change the gap between words (the word spacing
cancels it on the space), so the cap did nothing for words running together.

## Breaking at the chosen places

Each justified line is filled to the measure plus what hangs, so the browser can fit nothing more and
breaks where planned. Inside a word the break is a U+00AD, which Chromium draws as a hyphen and ignores
in find-in-page. Observed in Chromium, and handled in `compositor.js`:

- A `Range` over the first letter after a soft hyphen also returns the hyphen's rectangle on the line
  above.
- An empty inline spacer with a negative margin stays on the line above, so left-margin hanging is a
  margin on the span that holds the text.

## Demo text

William Morris and Emery Walker, "Printing", from *Arts and Crafts Essays*, as reprinted in *The Art and
Craft of Printing*, Project Gutenberg eBook 31596 (<https://www.gutenberg.org/ebooks/31596>), public
domain in the United States. Three passages, with two diagrams omitted and the sentences around them
joined.

## Ragged setting

Not from the paper's ragged-right construction (stretchable glue at the line end): spaces are fixed and
each line costs `1 + 2000 * (shortfall / measure)^2`, added rather than squared, plus prices for a
hyphen (250), a short word at the line end (25) and a third line stepping the same way (20). The prices
were chosen by trying a few on the test text. Results are the ragged setting against Chromium's own rag, widths 200 to
600 px, EB Garamond 18 px, in headless Chromium:

| Text | Mean squared shortfall / measure | Lines ending on a short word |
| --- | --- | --- |
| Test paragraph (prices chosen on it) | 0.0086 against 0.0104 | 69 against 185 |
| Held out: Emerson, "Self-Reliance", first 4 prose paragraphs (Project Gutenberg 2944) | 0.0074 against 0.0088 | 120 of 3901 against 406 of 3916 |
| Held out: two paragraphs of software writing | 0.0088 against 0.0106 | 18 of 793 against 68 of 800 |

The two goals trade against each other: at prices 1000/40/40/200 an earlier build only tied Chromium on
shortfall (0.0104) while leaving 33 short line ends.

A ragged break is held by a float of the line's leftover width, checked in Chromium for breaks at a
space and at a soft hyphen.

`balance` mode is CSS `text-wrap: balance`. A total-fit version written first chose the same breaks in
all 66 heading settings tried (6 headlines, 11 widths), so it was removed.
