#!/usr/bin/env python3
"""Look up each .bib entry online and report references that may not exist or are attributed wrongly.

Usage: check_citations.py REFS.bib [--tex main.tex] [--keys k1,k2] [--sources s2,arxiv,crossref]
                          [--max-entries N] [--json]

With --tex, only the keys cited in that file (and its \\input files) are checked.
Each entry is searched by title in Semantic Scholar, then arXiv, then Crossref, and the
search stops at the first source that confirms it. A match needs a near-identical title;
the first author's surname and the year (within one) are then compared.

Statuses: verified, mismatch (found, but author or year differ), not_found (every source
answered and none matched: check it by hand, since no source covers every venue), and
unchecked (a source was down or rate-limited and nothing matched).
For an arXiv entry whose paper has a published version, the message names the venue.

Set S2_API_KEY to use a Semantic Scholar key; without one, its shared rate limit often
answers HTTP 429 and the checker moves on to arXiv and Crossref.

Exit codes: 0 all verified, 1 any mismatch or not_found, 2 could not check (bad input,
any entry unchecked, or entries left out by --max-entries). Standard library only.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

sys.path.insert(0, str(Path(__file__).resolve().parent))

from paper_lint import CITE_RE, BibEntry, flatten_tex, is_arxiv, parse_bib

__all__ = ["Candidate", "LookupSource", "SourceUnavailable", "Verdict", "arxiv_id", "arxiv_title_query", "check_entry", "default_sources", "fetch",
           "judge", "main", "parse_arxiv_feed", "parse_crossref", "parse_s2", "plain_title", "same_surname", "surname"]

Status = Literal["verified", "mismatch", "not_found", "unchecked"]

TITLE_SIMILARITY_MIN = 0.92
SUBTITLE_PREFIX_WORDS_MIN = 4
YEAR_TOLERANCE = 1  # an arXiv version often comes a year before the venue
TIMEOUT_S = 20
RETRIES_MAX = 2
MAX_ENTRIES_DEFAULT = 300
ALLOWED_HOSTS = {"api.semanticscholar.org", "export.arxiv.org", "api.crossref.org"}
PAUSE_S = {"s2": 1.1, "arxiv": 3.0, "crossref": 0.5}  # arXiv's API terms ask for 3 s between calls
USER_AGENT = "paper-writing-skill-citation-check/0.1"
# arXiv's search index drops these, so a query term made of one never matches.
STOPWORDS = {"the", "and", "are", "for", "with", "from", "into", "that", "this", "there", "yet", "not", "all", "its",
             "can", "you", "your", "our", "how", "why", "what", "when", "who", "which", "via", "over", "than"}


class SourceUnavailable(Exception):
    """A lookup service could not answer (rate limit, outage, timeout)."""


@dataclass(frozen=True)
class Candidate:
    title: str
    authors: list[str]
    year: int | None
    venue: str
    source: str
    preprint: bool


@dataclass(frozen=True)
class Verdict:
    key: str
    status: Status
    message: str
    source: str = ""


# ---------- matching (pure) ----------


def _norm(text: str) -> str:
    text = re.sub(r"\\[A-Za-z]+|[{}$]", "", text)
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def plain_title(title: str) -> str:
    """The title without LaTeX commands, braces or extra spaces, for search queries."""
    return " ".join(re.sub(r"\\[A-Za-z]+|[{}$]", "", title).split())


def arxiv_title_query(title: str) -> str:
    """An arXiv search for the title's words. Words with apostrophes are dropped: the search splits them."""
    words = [w for w in re.findall(r"[A-Za-z0-9']+", plain_title(title))
             if "'" not in w and len(w) > 2 and w.lower() not in STOPWORDS]
    return " AND ".join(f"ti:{w.lower()}" for w in words[:10])


NAME_SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}


def _ascii(text: str) -> str:
    """Drop TeX accent commands and Unicode accents: M{\\"u}ller and Müller both become Muller."""
    text = re.sub(r"\\[\"'`^~=.uvHckbdrt]\s*\{?([A-Za-z])\}?", r"\1", text)
    text = text.replace("{", "").replace("}", "")
    return "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))


def surname(name: str) -> str:
    """Lower-case surname from 'Last, First' or 'First Last', without accents."""
    name = _ascii(name).strip()
    if "," in name:
        return name.split(",")[0].strip().lower()
    parts = [p for p in name.split() if p.lower().strip(".") not in NAME_SUFFIXES]
    return parts[-1].lower() if parts else ""


def same_surname(a: str, b: str) -> bool:
    """Compare the last word of each surname, so 'van Gool, Luc' matches 'Luc Van Gool'."""
    last_a, last_b = surname(a).split(), surname(b).split()
    return bool(last_a and last_b) and last_a[-1] == last_b[-1]


def _bib_authors(entry: BibEntry) -> list[str]:
    raw = entry.fields.get("author") or entry.fields.get("editor") or ""
    return [a.strip() for a in re.split(r"\s+and\s+", raw) if a.strip()]


def _bib_year(entry: BibEntry) -> int | None:
    match = re.search(r"\d{4}", entry.fields.get("year", ""))
    return int(match.group(0)) if match else None


def _similarity(a: str, b: str) -> float:
    """Title similarity in [0, 1]. A title that only drops the other's subtitle counts as equal."""
    left, right = _norm(a), _norm(b)
    shorter, longer = sorted((left, right), key=len)
    if len(shorter.split()) >= SUBTITLE_PREFIX_WORDS_MIN and longer.startswith(shorter + " "):
        return 1.0
    return difflib.SequenceMatcher(None, left, right).ratio()


def judge(entry: BibEntry, candidates: Sequence[Candidate]) -> Verdict:
    """Compare one entry with lookup results. Returns not_found when no title is close enough."""
    title = entry.fields.get("title", "")
    scored = sorted(((c, _similarity(title, c.title)) for c in candidates), key=lambda pair: -pair[1])
    matches = [c for c, score in scored if score >= TITLE_SIMILARITY_MIN]
    if not title or not matches:
        return Verdict(entry.key, "not_found", "no close title match in any source; check it by hand")
    best = matches[0]
    problems = []
    authors = _bib_authors(entry)
    with_authors = [c for c in matches if c.authors]
    if authors and with_authors and not any(same_surname(authors[0], c.authors[0]) for c in with_authors):
        problems.append(f"first author is '{with_authors[0].authors[0]}', not '{authors[0]}'")
    year = _bib_year(entry)
    with_years = [c for c in matches if c.year]
    if year and with_years and not any(abs(year - c.year) <= YEAR_TOLERANCE for c in with_years if c.year):
        problems.append(f"year is {with_years[0].year}, not {year}")
    if problems:
        return Verdict(entry.key, "mismatch", "; ".join(problems), best.source)
    message = f"found in {best.source}"
    published = next((c for c in matches if not c.preprint and c.venue), None)
    if is_arxiv(entry) and "booktitle" not in entry.fields and published:
        message += f"; a published version exists ({published.venue}): cite it instead of arXiv"
    return Verdict(entry.key, "verified", message, best.source)


Source = Callable[[BibEntry], list[Candidate]]


@dataclass(frozen=True)
class LookupSource:
    """A lookup function with the name used in messages."""

    label: str
    lookup: Source

    def __call__(self, entry: BibEntry) -> list[Candidate]:
        return self.lookup(entry)


def check_entry(entry: BibEntry, sources: Sequence[Source]) -> Verdict:
    """Try each source in turn until one verifies the entry."""
    seen: list[Candidate] = []
    failures: list[str] = []
    answered: list[str] = []
    for source in sources:
        try:
            seen += source(entry)
        except SourceUnavailable as exc:
            failures.append(str(exc))
            continue
        answered.append(getattr(source, "label", getattr(source, "__name__", "a source")))
        verdict = judge(entry, seen)
        if verdict.status == "verified":
            return verdict
    verdict = judge(entry, seen)
    if verdict.status == "not_found" and failures:
        searched = f"; no match in {', '.join(answered)}" if answered else ""
        return Verdict(entry.key, "unchecked", "; ".join(failures) + searched)
    return verdict


# ---------- parsing service responses (pure) ----------


def parse_s2(payload: dict[str, Any]) -> list[Candidate]:
    out = []
    for item in payload.get("data") or []:
        venue_info = item.get("publicationVenue") or {}
        venue = venue_info.get("name") or item.get("venue") or ""
        preprint = not venue or "arxiv" in venue.lower() or venue_info.get("type") not in ("conference", "journal")
        out.append(Candidate(item.get("title") or "", [a.get("name", "") for a in item.get("authors") or []],
                             item.get("year"), venue, "Semantic Scholar", preprint))
    return out


def parse_arxiv_feed(xml_text: str) -> list[Candidate]:
    ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    root = ET.fromstring(xml_text)
    out = []
    for item in root.findall("a:entry", ns):
        title = " ".join((item.findtext("a:title", "", ns)).split())
        published = item.findtext("a:published", "", ns)
        journal = " ".join((item.findtext("arxiv:journal_ref", "", ns) or "").split())
        authors = [" ".join((a.findtext("a:name", "", ns)).split()) for a in item.findall("a:author", ns)]
        out.append(Candidate(title, authors, int(published[:4]) if published[:4].isdigit() else None,
                             journal, "arXiv", preprint=not journal))
    return out


def parse_crossref(payload: dict[str, Any]) -> list[Candidate]:
    out = []
    for item in (payload.get("message") or {}).get("items") or []:
        parts = ((item.get("issued") or {}).get("date-parts") or [[None]])[0]
        venue = " ".join(item.get("container-title") or [])
        authors = [f"{a.get('given', '')} {a.get('family', '')}".strip() for a in item.get("author") or []]
        preprint = item.get("type") not in ("proceedings-article", "journal-article", "book-chapter")
        out.append(Candidate(" ".join(item.get("title") or []), authors, parts[0] if parts else None, venue,
                             "Crossref", preprint))
    return out


# ---------- network ----------


def fetch(url: str, headers: dict[str, str] | None = None) -> str:
    """GET an https URL on an allowed host. Raises ValueError for any other URL, SourceUnavailable on failure."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError(f"refusing to fetch {url!r}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    for attempt in range(RETRIES_MAX + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:  # scheme and host checked above
                return response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return ""
            if exc.code in (429, 500, 502, 503, 504) and attempt < RETRIES_MAX:
                time.sleep(2 ** (attempt + 1))
                continue
            raise SourceUnavailable(f"{parsed.hostname}: HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise SourceUnavailable(f"{parsed.hostname}: {exc}") from exc
    raise SourceUnavailable(f"{parsed.hostname}: no answer")


def _s2(entry: BibEntry) -> list[Candidate]:
    query = urllib.parse.quote(plain_title(entry.fields.get("title", "")))
    key = os.environ.get("S2_API_KEY")
    body = fetch(f"https://api.semanticscholar.org/graph/v1/paper/search/match?query={query}"
                 "&fields=title,year,venue,authors,publicationVenue", {"x-api-key": key} if key else None)
    time.sleep(PAUSE_S["s2"])
    return parse_s2(json.loads(body)) if body else []


def arxiv_id(entry: BibEntry) -> str | None:
    """The arXiv identifier from the eprint field, an 'arXiv:' mention, or an arxiv.org URL; never from a DOI."""
    eprint = entry.fields.get("eprint", "").strip()
    if re.fullmatch(r"\d{4}\.\d{4,5}(v\d+)?", eprint):
        return eprint.split("v")[0]
    blob = " ".join(entry.fields.get(k, "") for k in ("journal", "url", "note", "howpublished"))
    match = re.search(r"(?:arxiv:\s*|arxiv\.org/(?:abs|pdf)/)(\d{4}\.\d{4,5})", blob, re.IGNORECASE)
    return match.group(1) if match else None


def _arxiv(entry: BibEntry) -> list[Candidate]:
    eprint = arxiv_id(entry)
    if eprint:
        url = f"https://export.arxiv.org/api/query?id_list={eprint}"
    else:
        query = urllib.parse.quote(arxiv_title_query(entry.fields.get("title", "")))
        url = f"https://export.arxiv.org/api/query?search_query={query}&max_results=5"
    body = fetch(url)
    time.sleep(PAUSE_S["arxiv"])
    try:
        return parse_arxiv_feed(body) if body else []
    except ET.ParseError as exc:
        raise SourceUnavailable(f"arXiv: unreadable reply ({exc})") from exc


def _crossref(entry: BibEntry) -> list[Candidate]:
    query = urllib.parse.quote(plain_title(entry.fields.get("title", "")))
    body = fetch(f"https://api.crossref.org/works?query.bibliographic={query}&rows=5"
                 "&select=title,author,issued,container-title,type")
    time.sleep(PAUSE_S["crossref"])
    return parse_crossref(json.loads(body)) if body else []


SOURCES: dict[str, Source] = {"s2": LookupSource("Semantic Scholar", _s2), "arxiv": LookupSource("arXiv", _arxiv),
                              "crossref": LookupSource("Crossref", _crossref)}


def default_sources(names: Sequence[str]) -> list[Source]:
    return [SOURCES[name] for name in names]


# ---------- CLI ----------


def _cited_keys(tex: Path) -> set[str]:
    text, _ = flatten_tex(tex, tex.parent.resolve())
    text = re.sub(r"(?<!\\)%[^\n]*", "", text)
    return {k.strip() for m in CITE_RE.finditer(text) for k in m.group(1).split(",") if k.strip()}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check that .bib entries exist and are attributed correctly.")
    parser.add_argument("bib", type=Path)
    parser.add_argument("--tex", type=Path, help="only check keys cited in this file and its \\input files")
    parser.add_argument("--keys", default="", help="comma-separated keys to check, added to those --tex finds")
    parser.add_argument("--sources", default="s2,arxiv,crossref", help="lookup order, from s2, arxiv, crossref")
    parser.add_argument("--max-entries", type=int, default=MAX_ENTRIES_DEFAULT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    names = [n.strip() for n in args.sources.split(",") if n.strip()]
    if not names or any(n not in SOURCES for n in names):
        print(f"check_citations: --sources must name some of {sorted(SOURCES)}", file=sys.stderr)
        return 2
    try:
        entries = parse_bib(args.bib.read_text(encoding="utf-8"))
        wanted = _cited_keys(args.tex) if args.tex else None
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        print(f"check_citations: cannot check: {exc}", file=sys.stderr)
        return 2
    if args.keys:
        wanted = (wanted or set()) | {k.strip() for k in args.keys.split(",") if k.strip()}
    selected = [e for e in entries if wanted is None or e.key in wanted]
    chosen = selected[: args.max_entries]
    truncated = len(selected) - len(chosen)
    if truncated:
        print(f"check_citations: checking {len(chosen)} of {len(selected)} entries (--max-entries); "
              f"{truncated} not checked", file=sys.stderr)
    sources = default_sources(names)
    verdicts = []
    for entry in chosen:
        verdict = check_entry(entry, sources)
        verdicts.append(verdict)
        if not args.json:
            print(f"{verdict.status:10} {verdict.key}: {verdict.message}", flush=True)
    if args.json:
        print(json.dumps([asdict(v) for v in verdicts], indent=2))
    statuses = {v.status for v in verdicts}
    if statuses & {"mismatch", "not_found"}:
        return 1
    if "unchecked" in statuses or truncated:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
