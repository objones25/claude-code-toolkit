# Submission, arXiv, release and dissemination

Checklists for the last stage, restated from the Zhuang Liu lab writing guide (https://github.com/zlab-princeton-internal/writing-guide). The guide's authors report that, even with a full draft, meeting every requirement has taken at least 5 days of full-time work, so start early. Lab-only items are in `lab-conventions.md`.

Run `scripts/paper_lint.py main.tex --stage submit` first: it adds checks for leftover author notes (SUB.8) and LaTeX comments (A.6).

## Contents

- Conference submission
- arXiv
- Code release
- Dissemination

## Conference submission

| ID | Item | Check |
|---|---|---|
| SUB.1 | No grammar, spelling or typing errors anywhere, captions included. Captions change at the last minute, so check them again after every edit. Use one pass per tool (a grammar checker and two LLMs) if time allows. | process; see `review.md` |
| SUB.2 | No paragraph ending in a last line of only 1 to 3 words: shorten the paragraph slightly. | process: needs the PDF |
| SUB.3 | Each figure and table sits where it is easiest to read, usually right after the text describing its setting. | review |
| SUB.4 | Nothing forgotten in the appendix; no section or subsection that is only a table or plot with no text. | lint for float-only sections |
| SUB.5 | The main text fills the page limit exactly (8 or 9 pages), not a line under or over. | process: needs the PDF |
| SUB.6 | The abstract on the submission site (for example OpenReview) is the final one, not the one entered at registration. | process |
| SUB.7 | The pasted abstract has no LaTeX left in it (`\citet{}`, `\emph{}`, method-name macros). | process |
| SUB.8 | All author comments are gone from the PDF. | lint (`--stage submit`) |
| SUB.9 | Upload a complete version at least 30 minutes before the deadline. | process |

## arXiv

| ID | Item | Check |
|---|---|---|
| A.1 | Agree the primary category (cs.CV, cs.LG, cs.CL and so on) and cross-lists with the coauthors. | process |
| A.2 | The abstract on the arXiv page matches the PDF's final abstract, and its math, citations and links render. | process |
| A.3 | Once accepted, add the venue to the arXiv comments field. | process |
| A.4 | Submit through Overleaf's arXiv export; first-timers should ask a collaborator for help. | process |
| A.5 | arXiv's daily cutoff is 14:00 US Eastern; the paper appears around 21:00 Eastern (as stated by the guide; arXiv's schedule can change, so check arxiv.org). | process |
| A.6 | arXiv publishes the LaTeX source. Delete unused files and figures (rebuttal files included) and every LaTeX comment in the .tex. | lint (`--stage submit`) for comments |

A.7 and A.8 are lab conventions.

## Code release

| ID | Item |
|---|---|
| CR.1 | Links in the README are clickable, and the README uses proper Markdown. |
| CR.2 | After acceptance, add the venue. |
| CR.3 | Include the title, authors, institutions, arXiv link, license, acknowledgements and a BibTeX citation. |
| CR.4 | Put the commands for the most important scripts in the main README. |

## Dissemination

The guide treats this as part of the work: more people now meet a paper through other material than through the PDF. When the paper goes public (arXiv or acceptance):

| ID | Item |
|---|---|
| D.1 | Release the code and models (see Code release). |
| D.2 | Write a thread on X/Twitter, with a screenshot of the first page in the first post, reviewed by the coauthors before posting. |
| D.3 | Post on LinkedIn. |
| D.4 | Make a project page or a blog post, or both; if only one, the guide recommends the blog. |
| D.5 | Record a short (about 5 minute) talk over the slides and post it on YouTube. A polished promotional video suits some projects. |
| D.6 | Give talks: accept invitations, and ask to present at seminars and reading groups. |
