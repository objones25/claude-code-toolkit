---
name: paper-dashboard
description: Turns an academic paper into an interactive Claude artifact that teaches it in bite-sized pieces, following the three-pass reading method, with working figures, claims checked against the paper's own data, and recall questions. Use when the user gives a research paper (PDF, arXiv link or DOI) and wants to understand, study, break down or explore it, or asks for a paper dashboard or explainer.
---

# Paper dashboard

The result is one published artifact that a reader can leave after five minutes or work through for an hour. It follows S. Keshav's "How to Read a Paper" (three passes, each with its own stopping point) and J. Tonkin's order (figures before prose, and the ends of the introduction and discussion first).

It suits an original study with methods and results. For a review or a theory paper, keep the three passes and replace the results explorer with a map of the field or a worked example of the theorem.

## 1. Read the paper twice

- **As text**: `pdftotext paper.pdf`. If it is nearly empty, the PDF is a scan: read the pages as images.
- **As pictures**: `pdftoppm -r 110 -png`, and look at every page with a figure, table or equation. Plain text scrambles tables, so take rows from `pdftotext -layout` and compare them with the picture.

Read all of it, limitations, footnotes and table captions included. The best material is where two places disagree: a conclusion that goes further than its experiment, a range that differs between two tables, a comparison that was never run.

## 2. Sort it into three passes

These are the page's three views, in this order. Give each its reading time and a "done when" test.

| View | Holds | Done when the reader can |
| --- | --- | --- |
| Survey, 5 to 10 minutes | The finding as the headline. The five Cs: category, context, correctness (do the assumptions look valid?), contributions, clarity. Who should stop here. | decide whether to go on |
| Grasp, up to an hour | Four to eight idea cards. The main results as an explorer. Claims against evidence. | explain the main result and its evidence to someone else |
| Depth, an hour or more | Steps to rebuild the work. Doubts and hidden assumptions. Recall questions with hidden answers. What to read next, from its references. | rebuild it from memory and name its weak points |

**Idea card.** One idea, shown one card at a time, in the order the ideas depend on each other:

- a question as its title, in words the reader would use
- two or three short paragraphs, with each term explained where it first appears
- something to operate that shows the idea working: the paper's own equation behind a slider, its settings as steps, samples drawn from its ranges
- a line under the figure that says what the current setting means, and changes with it
- derivations and side questions folded away

If nothing in an idea moves, show the paper's own figure and say what to look at. Don't add a control that only reveals text.

**Results explorer.** Every row of the main table, switchable by measure and condition, with a sentence comparing the best result with the strongest baseline. Don't leave out rows that make the paper look worse.

**Claims against evidence.** The authors' main claims, each marked "Holds", "Partly" or "Not tested", with the numbers that decide it. Check each claim in the abstract and conclusion against the tables, not against the text that describes them.

## 3. Keep the paper's words apart from yours

- Every claim taken from the paper has a button that opens the exact sentence and its page.
- Anything you worked out (a derived formula, a doubt, a default the paper leaves open) says so where it appears.
- Copy table numbers into a data array, and compare the array with the `-layout` text in code.

Keep the passages in one block, and cite each by its id:

```html
<script type="application/json" id="sources">
{"aim": {"page": 1, "quote": "word for word, from a single page"}}
</script>
<button data-s="aim">p. 1</button>
```

Then run this from the skill's folder until it reports nothing. It needs `pdftotext` and `pdftoppm` (`brew install poppler`).

```bash
python3 scripts/check_quotes.py paper.pdf index.html
```

It finds misquotes, wrong page numbers, and ids that are missing or unused. When it rejects a sentence you can see in the PDF, a footnote number or an equation is usually stuck to a word: quote a shorter stretch, and don't loosen the check. It can't tell whether a quote supports the sentence beside it, so reread each pair yourself.

## 4. Build and publish

- Read the artifact server's `guide` (topic `pages`) first. Choose the look with the page-direction skill, from this paper's subject. Two papers never share a look.
- Give the views hash links (`#survey`, `#grasp`, `#depth`), so each can be bookmarked.
- Crop the paper's figures with `pdftoppm -r 220 -jpeg -singlefile -f <page> -l <page> -x -y -W -H`, and look at each crop: guessed coordinates have caught body text and cut off an axis title. Use only the figures the page discusses, each with its number and page.
- Run the layout-qa skill, then look at every card yourself. It passed a page where plotted points covered a label.
- Publish with `publish_files`. The artifact starts private. Tell the user if the paper isn't openly licensed and the page reuses its figures, because that matters once they share it.

In the reply, give the link and the one or two most surprising things the claims check found.
