# Lab conventions

These are the Zhuang Liu lab's house conventions, restated from its writing guide (https://github.com/zlab-princeton-internal/writing-guide). Apply them only when the user says they follow the lab's style, or asks for it. `paper_lint.py --profile lab` and `PAPER_LINT_PROFILE=lab` for the hook turn on the checkable ones.

## Contents

- Citations and bibliography
- Tools and project setup
- arXiv, release and dissemination
- LaTeX snippets

## Citations and bibliography

| ID | Convention | Check |
|---|---|---|
| C.4 | Format the bibliography like the lab's reference paper (arXiv 2403.08632, "A Decade's Battle on Dataset Bias"): abbreviated venue names only (CVPR, ICML, not the full proceedings title); no pages, volume or similar fields; `@inproceedings` for conference papers and `@article` for arXiv papers; the published version when one exists. Start from Google Scholar's BibTeX, which is closest to this format, rather than arXiv's or Semantic Scholar's, then edit it. | lint for entry type, dropped fields and long venue names; `check_citations.py` reports published versions |
| C.5 | Use a soft citation colour, such as the blue of the reference paper (HTML 0071BC); never red, pink or light green. When unsure about any formatting, copy the reference paper's LaTeX source from arXiv. | lint for named red, pink and green colours |
| C.10 | At least 60 references; mainstream topics often need 90 or more. | lint (counts distinct cited keys) |
| L.8 | Run Grammarly in the browser on the Overleaf project. | process |

## Tools and project setup

| ID | Convention |
|---|---|
| P.1 | Make plots with the lab's plotting notebook (linked from the guide), keeping its ticks, font sizes, grids and legends; colours may change. |
| P.2 | Sync the Overleaf project with Dropbox, using the desktop app, for quick figure updates and as a backup. |

## arXiv, release and dissemination

| ID | Convention | Check |
|---|---|---|
| A.7 | Release code and models under the lab's GitHub and Hugging Face accounts; ask the PI for details. | process |
| A.8 | Start the appendix with `\section*{\Large Appendix}` and never call it "supplementary material". | lint |
| CR.5, CR.6 | Use a coding agent to tidy the repository's file layout, names and README. | process |
| D.2 | Draft the X/Twitter thread in Typefully, with a screenshot of the first page in the first post, and have collaborators and the PI review it before posting. | process |
| D.3 | Post on LinkedIn, or send it to the PI to repost. | process |

The general dissemination steps (code, project page or blog, short video, talks) are in `submission.md`.

## LaTeX snippets

These are the guide's setup lines. `assets/templates/main.tex` already uses the colour and link ones.

```latex
% Paragraph spacing for run-in \paragraph headings
\renewcommand{\paragraph}[1]{\vspace{1.25mm}\noindent\textbf{#1}}

% Link colours: soft blue for citations, red for internal references
\definecolor{citecolor}{HTML}{0071BC}
\definecolor{linkcolor}{HTML}{ED1C24}
\usepackage[pagebackref=false, breaklinks=true, colorlinks,
            citecolor=citecolor, linkcolor=linkcolor, bookmarks=false]{hyperref}

% Let long URLs break at slashes and hyphens
\usepackage{url}
\def\UrlBreaks{\do\/\do-}

% A comment macro per author, removed before submission (SUB.8)
\newcommand{\ab}[1]{{\color{orange}[AB: #1]}}
```

The guide gives only the opening of the `\paragraph` redefinition (`\renewcommand{\paragraph}[1]{\vspace{1.25mm}`). The rest of that line above is this skill's completion, so check it against the lab's own source before relying on it.
