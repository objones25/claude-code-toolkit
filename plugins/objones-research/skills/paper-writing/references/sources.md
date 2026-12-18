# Sources

Checked means how much was read: Full, Partial, Abstract only, or Installed (read from the installed package).

| Source | Date checked | Checked | Supports |
|---|---|---|---|
| Zhuang Liu lab writing guide, README.md, https://github.com/zlab-princeton-internal/writing-guide | 2026-12-17 | Full (359 lines) | Every rule in `rules.md`, `lab-conventions.md`, `submission.md` and `review.md`. The repository has no license file (GitHub API reported no license on 2026-12-17), so the rules are restated, not copied |
| Zhuang Liu lab figure guide, https://github.com/zlab-princeton-internal/figure-guide | 2026-12-17 | Downloaded, not read | Only that it exists and that the writing guide defers figure rules to it. This skill does not restate it |
| arXiv API, `export.arxiv.org/api/query` (`id_list` and `search_query=ti:`) | 2026-12-17 | Installed (called live) | Feed format parsed by `parse_arxiv_feed`; title search drops stopwords such as "are" and "there" (a query containing `ti:are` returned 0 results for a paper that exists) |
| arXiv API terms of use, https://info.arxiv.org/help/api/tou.html | 2026-12-17 | Partial (rate-limit paragraph) | `PAUSE_S["arxiv"]`: "no more than one request every three seconds", one connection at a time |
| Semantic Scholar Graph API, `/graph/v1/paper/search/match` | 2026-12-17 | Installed (called live) | Response fields parsed by `parse_s2`; HTTP 429 without an API key on most calls that day |
| Crossref REST API, `api.crossref.org/works?query.bibliographic=` | 2026-12-17 | Installed (called live) | Response fields parsed by `parse_crossref`; ICLR papers were not found (searched "An Image is Worth 16x16 Words") |
| DBLP search API, `dblp.org/search/publ/api` | 2026-12-17 | Installed (called live) | Not used: it answered with a bot challenge page (HTTP 202, HTML), not JSON |
| arXiv sources of 12 papers (IDs in `AUDIT.md`) | 2026-12-17 | Full (linted) | False-positive fixes in `paper_lint.py`; each has a regression test |
| arXiv abstract pages for the 7 template references | 2026-12-17 | Abstract only (titles, authors, comments) | Titles and author lists in `assets/templates/references.bib`; venues from arXiv comments (2201.03545, 2403.08632, 2503.10622) and Semantic Scholar (1512.03385, 2010.11929, 2111.06377, 1706.03762) |
