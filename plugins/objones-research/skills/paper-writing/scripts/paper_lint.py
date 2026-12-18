#!/usr/bin/env python3
"""Check a LaTeX paper and its .bib file against the mechanical rules in references/rules.md.

Usage: paper_lint.py PATH... [--profile core|lab] [--stage draft|submit]
                     [--words-per-line N] [--ignore RULE,RULE] [--json]

PATH is a .tex file, a .bib file, or a project folder (its main.tex is checked, and
extra .tex files in the root are reported). A .tex file's \\bibliography files are
read too, so citation order can be checked against their years.

Rule IDs follow references/rules.md. Findings marked "heuristic" are guesses a
person must confirm; the others are mechanical. Paragraph and abstract lengths are
estimated from word counts, since the rendered line count needs the PDF.

Exit codes: 0 no findings, 1 findings, 2 could not check (missing or unreadable input).
Standard library only, so the plugin's hook can import it.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

__all__ = ["BibEntry", "Finding", "Profile", "Stage", "flatten_tex", "is_arxiv", "lint_bib", "lint_paths", "lint_tex", "main", "parse_bib"]

Profile = Literal["core", "lab"]
Stage = Literal["draft", "submit"]

PARAGRAPH_LINES_MAX = 9
PARAGRAPH_LINES_MIN = 3
ABSTRACT_LINES_MAX = 17
ABSTRACT_WORDS_PER_LINE = 15  # the guide measures the abstract in single-column lines
WORDS_PER_LINE_ONE_COLUMN = 15
WORDS_PER_LINE_TWO_COLUMN = 10
SENTENCE_WORDS_MAX = 50
DASHES_MAX = 2
TITLE_WORDS_MAX = 4
LAB_REFERENCES_MIN = 60
INCLUDE_DEPTH_MAX = 3

AI_WORDS = (
    "delve", "delves", "delving", "tapestry", "intricate", "intricacies", "showcase", "showcases",
    "showcasing", "pivotal", "realm", "seamless", "seamlessly", "multifaceted", "holistic", "meticulous",
    "meticulously", "commendable", "paramount", "utilize", "utilizes", "utilizing", "utilization",
    "embark", "unveil", "unveils", "underscore", "underscores", "underscoring", "testament",
)
PRAISE_WORDS = (
    "novel", "groundbreaking", "remarkable", "remarkably", "unprecedented", "revolutionary", "superior",
    "excellent", "great", "critical", "crucial", "outstanding", "impressive",
)
# Technical terms that contain a praise word: "novel views", "critical batch size".
TERMS_OF_ART = re.compile(r"(?:novel\s+(?:view|class|categor|object|scene|pose|word|domain|environment|task|concept)"
                          r"|critical\s+(?:batch|point|path|period|temperature|value|region|section|learning|damping))",
                          re.IGNORECASE)
CONSENSUS_PHRASES = (
    "commonly assumed", "widely believed", "widely accepted", "generally believed", "commonly believed",
    "it is well known", "it is well-known", "conventional wisdom", "common belief",
)
CONTRACTION_RE = re.compile(r"\b[A-Za-z]+n['\u2019]t\b|\b[A-Za-z]+['\u2019](?:re|ve|ll|d|m)\b"
                            r"|\b(?:it|that|there|what|let|here|who)['\u2019]s\b", re.IGNORECASE)
REPORTING_VERBS = ("show", "shows", "showed", "propose", "proposes", "proposed", "demonstrate", "demonstrates",
                   "introduce", "introduces", "introduced", "find", "finds", "found", "observe", "observes",
                   "observed", "report", "reports", "reported", "argue", "argues", "suggest", "suggests", "use",
                   "uses", "used", "study", "studies", "studied")
ABBREVIATIONS_KNOWN = {"GPU", "GPUs", "CPU", "CPUs", "TPU", "TPUs", "RAM", "API", "APIs", "URL", "URLs", "PDF", "RGB",
                       "ID", "IDs", "US", "UK", "USA", "OK", "PhD", "TODO", "FIXME", "XXX", "LaTeX", "AI"}
FLOAT_ENVS = ("figure", "figure*", "table", "table*", "wrapfigure", "wraptable", "algorithm", "algorithm*")
NON_PROSE_ENVS = ("tabular", "tabular*", "tabularx", "equation", "equation*", "align", "align*", "gather",
                  "gather*", "multline", "multline*", "eqnarray", "eqnarray*", "verbatim", "lstlisting", "minted",
                  "algorithmic", "tikzpicture", "displaymath", "math", "textblock", "textblock*")
LIST_ENVS = ("itemize", "enumerate", "description")
MASKED_ARG_COMMANDS = ("ref", "eqref", "autoref", "cref", "Cref", "label", "url", "href", "includegraphics", "input",
                       "include", "usepackage", "documentclass", "bibliography", "bibliographystyle",
                       "newcommand", "renewcommand", "definecolor", "hypersetup", "pageref", "nameref",
                       "begin", "end", "vspace", "hspace", "setlength", "addbibresource", "color", "textcolor",
                       "texttt", "lstinline", "mintinline")
PARTICIPLE_TAILS = ("highlighting", "demonstrating", "showcasing", "underscoring", "emphasizing", "illustrating",
                    "indicating", "suggesting", "revealing", "confirming", "reflecting", "showing")
SENTENCE_STARTERS = ("The", "A", "An", "This", "These", "Those", "That", "We", "It", "Its", "Our", "In", "For", "First",
                     "Second", "Third", "There", "Each", "All", "Both", "One", "Two", "Most", "Some", "When", "If")
SMALL_TITLE_WORDS = {"a", "an", "the", "of", "for", "and", "or", "nor", "in", "on", "to", "with", "by", "at", "vs",
                     "via", "from", "as", "is", "are", "be", "into", "over", "per"}
FRONT_MATTER_COMMANDS = ("title", "author", "thanks", "affiliation", "institution", "address", "email", "date",
                         "icmltitle", "icmlauthor", "icmlaffiliation", "icmlcorrespondingauthor", "icmlkeywords",
                         "AND", "And", "institute", "markboth", "pdfinfo", "runningtitle", "runningauthor")
HEADING_COMMANDS = ("section", "subsection", "subsubsection", "chapter")
TWO_COLUMN_HINTS = re.compile(r"\\documentclass\[[^\]]*twocolumn|\\documentclass(?:\[[^\]]*\])?\{IEEEtran\}|"
                              r"\\usepackage(?:\[[^\]]*\])?\{(?:cvpr|iccv|wacv|icml\d*|aaai\d*|acl|naacl|emnlp)\}")
CITE_RE = re.compile(r"\\(?:cite[a-zA-Z]*|[a-zA-Z]*cite)\*?(?:\[[^\]]*\]){0,2}\{([^}]*)\}")
SECTION_RE = re.compile(r"\\(section|subsection|subsubsection)(\*?)\{((?:[^{}]|\{[^{}]*\})*)\}")
BAD_CITE_COLORS = ("red", "magenta", "pink", "green", "lightgreen")
LAB_BIB_DROP_FIELDS = ("pages", "volume", "number", "publisher", "address", "editor", "month", "organization")
LAB_BOOKTITLE_CHARS_MAX = 20


@dataclass(frozen=True)
class Finding:
    rule: str
    path: str
    line: int
    message: str
    heuristic: bool = False

    def render(self) -> str:
        tag = " [heuristic]" if self.heuristic else ""
        return f"{self.path}:{self.line}: {self.rule} {self.message}{tag}"


@dataclass(frozen=True)
class BibEntry:
    kind: str
    key: str
    fields: dict[str, str] = field(default_factory=dict)
    line: int = 1


# ---------- text helpers ----------

def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _blank(match: re.Match[str]) -> str:
    return re.sub(r"[^\n]", " ", match.group(0))


def _mask(text: str, pattern: str | re.Pattern[str], flags: int = 0) -> str:
    regex = pattern if isinstance(pattern, re.Pattern) else re.compile(pattern, flags)
    return regex.sub(_blank, text)


def _strip_comments(text: str) -> str:
    return re.sub(r"(?<!\\)%[^\n]*", lambda m: " " * len(m.group(0)), text)


def _mask_envs(text: str, envs: Iterable[str]) -> str:
    for env in envs:
        name = re.escape(env)
        text = _mask(text, rf"\\begin\{{{name}\}}.*?\\end\{{{name}\}}", re.DOTALL)
    return text


def _mask_math(text: str) -> str:
    text = _mask(text, r"(?<!\\)\$\$.*?(?<!\\)\$\$", re.DOTALL)
    text = _mask(text, r"(?<!\\)\$.*?(?<!\\)\$", re.DOTALL)
    text = _mask(text, r"\\\[.*?\\\]", re.DOTALL)
    return _mask(text, r"\\\(.*?\\\)", re.DOTALL)


def _blank_span(text: str, start: int, end: int) -> str:
    return text[:start] + re.sub(r"[^\n]", " ", text[start:end]) + text[end:]


def _balanced_end(text: str, open_pos: int) -> int:
    """Position just after the brace group that opens at open_pos, or len(text) if it never closes."""
    depth = 0
    for i in range(open_pos, len(text)):
        if text[i] == "\\":
            continue
        if text[i] == "{" and (i == 0 or text[i - 1] != "\\"):
            depth += 1
        elif text[i] == "}" and text[i - 1] != "\\":
            depth -= 1
            if depth == 0:
                return i + 1
    return len(text)


def _mask_with_args(text: str, names: Sequence[str]) -> str:
    """Blank each named command together with all of its [optional] and {brace} arguments."""
    pattern = re.compile(r"\\(?:" + "|".join(re.escape(n) for n in names) + r")\*?(?![A-Za-z])")
    pos = 0
    for _ in range(100_000):  # bounded: each pass moves forward
        match = pattern.search(text, pos)
        if not match:
            break
        end = match.end()
        while True:
            rest = re.match(r"\s*(\[[^\]]*\]|\{)", text[end:])
            if not rest:
                break
            end = end + rest.start(1) + len(rest.group(1)) if rest.group(1).startswith("[") else _balanced_end(text, end + rest.start(1))
        text = _blank_span(text, match.start(), end)
        pos = end
    return text


def _mask_command_args(text: str) -> str:
    text = _mask(text, r"\\verb\*?([^A-Za-z\s]).*?\1")
    text = _mask_with_args(text, MASKED_ARG_COMMANDS + FRONT_MATTER_COMMANDS)
    return _mask(text, CITE_RE)


def _mask_commands(text: str) -> str:
    return _mask(text, r"\\[A-Za-z@]+\*?|\\.")


@dataclass(frozen=True)
class _Doc:
    raw: str
    stripped: str  # comments removed
    body_start: int
    body_end: int
    prose: str  # stripped, with math, non-prose envs and masked command arguments blanked
    words: str  # prose with command names blanked too
    running: str  # words with floats, lists and the abstract blanked: the running text of the paper
    running_prose: str  # prose with floats blanked


def _prepare(text: str) -> _Doc:
    stripped = _strip_comments(text)
    begin = stripped.find("\\begin{document}")
    end = stripped.find("\\end{document}")
    body_start = begin + len("\\begin{document}") if begin >= 0 else 0
    body_end = end if end >= 0 else len(stripped)
    prose = (re.sub(r"[^\n]", " ", stripped[:body_start]) + stripped[body_start:body_end]
             + re.sub(r"[^\n]", " ", stripped[body_end:]))
    prose = _mask_math(_mask_envs(prose, NON_PROSE_ENVS))
    # Environments are blanked before command arguments, which would erase their \begin{...} markers.
    without_floats = _mask_envs(prose, FLOAT_ENVS)
    running = _mask_envs(without_floats, LIST_ENVS + ("abstract",))
    running = _mask_with_args(running, HEADING_COMMANDS)
    # LaTeX sets \paragraph{} run-in, so a blank line after one does not end the paragraph.
    for match in re.finditer(r"\\paragraph\*?\{", running):
        gap = re.match(r"\s*\n\s*\n", running[_balanced_end(running, match.end() - 1):])
        if gap:
            at = _balanced_end(running, match.end() - 1) + gap.group(0).index("\n") + 1
            running = running[:at] + "~" + running[at + 1:]  # same length, so offsets still match the source
    prose = _mask_command_args(prose)
    return _Doc(text, stripped, body_start, body_end, prose, _mask_commands(prose),
                _mask_commands(_mask_command_args(running)), _mask_command_args(without_floats))


def _words(segment: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", segment)


def _finditer_words(doc: _Doc, words: Sequence[str]) -> Iterable[tuple[int, str]]:
    pattern = re.compile(r"\b(" + "|".join(re.escape(w) for w in words) + r")\b", re.IGNORECASE)
    for match in pattern.finditer(doc.words):
        yield match.start(), match.group(1)


def words_per_line_for(text: str) -> int:
    return WORDS_PER_LINE_TWO_COLUMN if TWO_COLUMN_HINTS.search(text) else WORDS_PER_LINE_ONE_COLUMN


# ---------- structure ----------

@dataclass(frozen=True)
class _Heading:
    level: str
    starred: bool
    title: str
    start: int
    end: int  # end of the heading command


def _headings(doc: _Doc) -> list[_Heading]:
    body = doc.stripped[: doc.body_end]
    heads = []
    for match in re.finditer(r"\\(section|subsection|subsubsection)(\*?)(?:\[[^\]]*\])?\{", body):
        if match.start() < doc.body_start:
            continue
        end = _balanced_end(body, match.end() - 1)
        heads.append(_Heading(match.group(1), bool(match.group(2)), body[match.end(): end - 1], match.start(), end))
    return heads


def _appendix_pos(doc: _Doc) -> int:
    pos = doc.stripped.find("\\appendix", doc.body_start, doc.body_end)
    return pos if pos >= 0 else doc.body_end


def _plain_title(title: str) -> str:
    return re.sub(r"\\[A-Za-z]+\*?|[{}]", " ", title).strip()


def _is_related_work(title: str) -> bool:
    return re.search(r"related work|prior work|related literature", title, re.IGNORECASE) is not None


# ---------- checks ----------

def _check_words(doc: _Doc, path: str) -> list[Finding]:
    found: list[Finding] = []
    body = slice(doc.body_start, doc.body_end)
    for match in CONTRACTION_RE.finditer(doc.words, body.start, body.stop):
        found.append(Finding("L.7", path, _line_of(doc.raw, match.start()),
                             f"contraction '{match.group(0)}': write it out"))
    for pos, word in _finditer_words(doc, AI_WORDS):
        if body.start <= pos < body.stop:
            found.append(Finding("L.2", path, _line_of(doc.raw, pos),
                                 f"'{word}' reads as AI-generated: use a plain, specific word", heuristic=True))
    for pos, word in _finditer_words(doc, PRAISE_WORDS):
        if TERMS_OF_ART.match(doc.words, pos):
            continue
        if body.start <= pos < body.stop and _first_person_sentence(doc.words, pos):
            found.append(Finding("L.5", path, _line_of(doc.raw, pos),
                                 f"'{word}': do not praise your own work; say what it does", heuristic=True))
    return found


def _first_person_sentence(text: str, pos: int) -> bool:
    """True if the sentence around pos talks about the authors' own work."""
    starts = [text.rfind(mark, 0, pos) for mark in (". ", ".\n", "\n\n")]
    ends = [e for e in (text.find(mark, pos) for mark in (". ", ".\n", "\n\n")) if e >= 0]
    sentence = text[max(starts) + 1: min(ends) if ends else len(text)]
    return re.search(r"\b(?:we|our|ours|us|this (?:paper|work|study)|the proposed)\b", sentence, re.IGNORECASE) is not None


def _sentences(text: str, start: int, end: int) -> Iterable[tuple[int, str]]:
    pos = start
    for match in re.finditer(r"(?<=[.!?])\s+(?=[A-Z\\])|\n\s*\n", text[start:end]):
        yield pos, text[pos: start + match.start()]
        pos = start + match.end()
    yield pos, text[pos:end]


def _check_consensus(doc: _Doc, path: str) -> list[Finding]:
    found = []
    for pos, sentence in _sentences(doc.stripped, doc.body_start, doc.body_end):
        lowered = " ".join(sentence.lower().split())
        phrase = next((p for p in CONSENSUS_PHRASES if p in lowered), None)
        if phrase and not CITE_RE.search(sentence):
            found.append(Finding("L.10", path, _line_of(doc.raw, pos + sentence.lower().find(phrase.split()[0])),
                                 f"'{phrase}' with no citation: cite who believes it, or rephrase"))
    return found


def _title_case(title: str) -> bool | None:
    """True for Title Case, False for sentence case, None when the title cannot tell."""
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'\-]*", _plain_title(title))[1:] if w.lower() not in SMALL_TITLE_WORDS]
    plain = [w for w in words if w[1:] == w[1:].lower()]  # skip names such as ResNet or GPU
    if not plain:
        return None
    return all(w[0].isupper() for w in plain)  # one lower-case content word makes it sentence case


def _check_style(doc: _Doc, path: str) -> list[Finding]:
    found = []
    body = doc.stripped[doc.body_start: doc.body_end]
    leads = [(m.start(), m.group(1)) for m in re.finditer(r"\\paragraph\*?\{((?:[^{}]|\{[^{}]*\})*)\}", body)]
    styles = {pos: _title_case(title) for pos, title in leads}
    title_case = [pos for pos, style in styles.items() if style is True]
    sentence_case = [pos for pos, style in styles.items() if style is False]
    if title_case and sentence_case:
        minority = min(title_case, sentence_case, key=len)
        found.append(Finding("C.9", path, _line_of(doc.raw, doc.body_start + minority[0]),
                             f"\\paragraph titles mix Title Case ({len(title_case)}) and sentence case "
                             f"({len(sentence_case)}): pick one"))
    bold_leads = [m.start(1) for m in re.finditer(r"(?:\A|\n\s*\n)\s*(?:\\noindent\s*)?(\\textbf\{)(?!\()", body)]
    if leads and bold_leads:
        first = min(bold_leads) if len(bold_leads) <= len(leads) else leads[0][0]
        found.append(Finding("AP.5", path, _line_of(doc.raw, doc.body_start + first),
                             f"paragraph lead-ins mix \\paragraph{{}} ({len(leads)}) and \\textbf{{}} ({len(bold_leads)}): pick one"))
    words = doc.running
    starters = "|".join(SENTENCE_STARTERS)
    for match in re.finditer(rf":[ \t]+({starters})\b", words[doc.body_start: doc.body_end]):
        found.append(Finding("L.6", path, _line_of(doc.raw, doc.body_start + match.start(1)),
                             f"capital '{match.group(1)}' after a colon: use lower case", heuristic=True))
    tails = "|".join(PARTICIPLE_TAILS)
    for match in re.finditer(rf",\s+({tails})\b", words[doc.body_start: doc.body_end]):
        found.append(Finding("L.3", path, _line_of(doc.raw, doc.body_start + match.start(1)),
                             f"', {match.group(1)} ...' tail: end the sentence and start a new one", heuristic=True))
    return found


def _check_long_sentences(doc: _Doc, path: str) -> list[Finding]:
    found = []
    for pos, sentence in _sentences(doc.running, doc.body_start, doc.body_end):
        count = len(_words(sentence))
        if count > SENTENCE_WORDS_MAX:
            offset = len(sentence) - len(sentence.lstrip())
            found.append(Finding("L.3", path, _line_of(doc.raw, pos + offset),
                                 f"sentence of {count} words: split it", heuristic=True))
    return found


def _dash_positions(doc: _Doc) -> list[int]:
    text = doc.running_prose[doc.body_start: doc.body_end]
    positions = []
    for match in re.finditer(r"---|--|\u2014|\u2013|(?<=\s)-(?=\s)", text):
        before = text[max(0, match.start() - 1): match.start()]
        after = text[match.end(): match.end() + 1]
        if match.group(0) in ("--", "\u2013") and (before.isdigit() or after.isdigit()):
            continue  # a number range such as 1--5
        at = doc.body_start + match.start()
        if match.group(0) == "--" and doc.stripped[at - 1: at] == "}" and doc.stripped[at + 2: at + 3] == "\\":
            continue  # a range between two commands, such as \ref{a}--\ref{b}
        positions.append(doc.body_start + match.start())
    return positions


def _check_dashes(doc: _Doc, path: str) -> list[Finding]:
    positions = _dash_positions(doc)
    if len(positions) <= DASHES_MAX:
        return []
    return [Finding("L.9", path, _line_of(doc.raw, pos),
                    f"dash {i} of {len(positions)}: keep at most {DASHES_MAX} in the paper")
            for i, pos in enumerate(positions, 1)]


def _check_latin(doc: _Doc, path: str) -> list[Finding]:
    found = []
    for match in re.finditer(r"(?<![A-Za-z.\\])(i\.?e|e\.?g)\b\.?,?", doc.words[doc.body_start: doc.body_end]):
        token = match.group(0)
        core = token.rstrip(",")
        if core in ("i.e.", "e.g."):
            continue
        found.append(Finding("T.2", path, _line_of(doc.raw, doc.body_start + match.start()),
                             f"write '{'i.e.' if token.startswith('i') else 'e.g.'}', not '{token}'"))
    italic = re.findall(r"\\(?:textit|emph)\{(?:e\.g\.|i\.e\.)\}|\\(?:eg|ie)\b", doc.stripped[doc.body_start: doc.body_end])
    plain = re.findall(r"(?<![{\\])\b(?:e\.g\.|i\.e\.)", _mask(doc.stripped, r"\\(?:textit|emph)\{(?:e\.g\.|i\.e\.)\}")
                       [doc.body_start: doc.body_end])
    if italic and plain:
        pos = doc.stripped.find(plain[0], doc.body_start) if len(plain) <= len(italic) else doc.stripped.find("\\", doc.body_start)
        found.append(Finding("T.3", path, _line_of(doc.raw, max(pos, doc.body_start)),
                             f"'e.g.'/'i.e.' is italic {len(italic)} times and plain {len(plain)} times: pick one"))
    return found


def _check_numbers(doc: _Doc, path: str) -> list[Finding]:
    found = []
    body = doc.stripped[doc.body_start: doc.body_end]
    for match in re.finditer(r"(?<![\d.])\d+\.\d{2,}\s*\\?%", body):
        found.append(Finding("N.1", path, _line_of(doc.raw, doc.body_start + match.start()),
                             f"'{match.group(0)}': one decimal place is usually enough", heuristic=True))
    prose_body = _mask_envs(body, NON_PROSE_ENVS + FLOAT_ENVS)
    in_math = list(re.finditer(r"(?<!\\)\$\d+\.\d+\$", prose_body))
    plain = list(re.finditer(r"(?<![\w.$\-])\d+\.\d+(?![\w$.]|\.\d)", _mask_math(prose_body)))
    if in_math and plain:
        minority = in_math if len(in_math) <= len(plain) else plain
        found.append(Finding("N.2", path, _line_of(doc.raw, doc.body_start + minority[0].start()),
                             f"numbers appear both in math ({len(in_math)}) and as plain text ({len(plain)}): pick one",
                             heuristic=True))
    return found


def _check_citations(doc: _Doc, path: str, bib: dict[str, BibEntry] | None) -> list[Finding]:
    found = []
    body = doc.stripped[: doc.body_end]
    for match in re.finditer(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\]){0,2}\{", body):
        if match.start() < doc.body_start:
            continue
        before = body[match.start() - 1] if match.start() else "\n"
        if not (before.isspace() or before in "~({[$\n"):
            found.append(Finding("C.6", path, _line_of(doc.raw, match.start()),
                                 "no space before the citation: add '~' or a space"))
    verbs = "|".join(REPORTING_VERBS)
    for match in re.finditer(rf"(\A|[.!?]\s+|\n\s*\n\s*)(\\citep\*?(?:\[[^\]]*\]){{0,2}}\{{[^}}]*\}})|"
                             rf"(\\citep\*?(?:\[[^\]]*\]){{0,2}}\{{[^}}]*\}})\s+(?:{verbs})\b", body):
        start = match.start(2) if match.group(2) else match.start(3)
        if start >= doc.body_start:
            found.append(Finding("C.1", path, _line_of(doc.raw, start),
                                 "\\citep used as part of the sentence: use \\citet", heuristic=True))
    if bib:
        for match in CITE_RE.finditer(body, doc.body_start):
            keys = [k.strip() for k in match.group(1).split(",") if k.strip()]
            years = [_year(bib[k]) for k in keys if k in bib]
            known = [y for y in years if y is not None]
            if len(known) > 1 and known != sorted(known):
                found.append(Finding("C.1", path, _line_of(doc.raw, match.start()),
                                     f"cite in time order: years are {known}"))
    return found


def _year(entry: BibEntry) -> int | None:
    match = re.search(r"\d{4}", entry.fields.get("year", ""))
    return int(match.group(0)) if match else None


def _check_structure(doc: _Doc, path: str) -> list[Finding]:
    found = []
    heads = _headings(doc)
    appendix = _appendix_pos(doc)
    for head in heads:
        line = _line_of(doc.raw, head.start)
        if head.level == "subsubsection":
            found.append(Finding("S.4", path, line, "do not use \\subsubsection: use \\paragraph or a bold lead sentence"))
        title_words = _words(_plain_title(head.title))
        if not head.starred and len(title_words) > TITLE_WORDS_MAX:
            found.append(Finding("S.4", path, line, f"heading has {len(title_words)} words: keep it to 1-{TITLE_WORDS_MAX}"))
    sections = [h for h in heads if h.level == "section" and not h.starred]
    for i, sec in enumerate(sections):
        end = sections[i + 1].start if i + 1 < len(sections) else doc.body_end
        end = min(end, appendix) if sec.start < appendix else end
        subs = [h for h in heads if h.level == "subsection" and sec.start < h.start < end]
        if len(subs) == 1:
            found.append(Finding("S.11", path, _line_of(doc.raw, sec.start),
                                 f"section '{_plain_title(sec.title)}' has one subsection: merge it or add another"))
        if _is_related_work(sec.title) and subs:
            found.append(Finding("C.2", path, _line_of(doc.raw, subs[0].start),
                                 "related work uses \\subsection: use \\paragraph{} topic titles"))
    main = [s for s in sections if s.start < appendix]
    if len(main) > 2 and _is_related_work(main[1].title):
        found.append(Finding("S.1", path, _line_of(doc.raw, main[1].start),
                             "related work comes right after the introduction: move it before the conclusion "
                             "unless the method cannot be followed without it", heuristic=True))
    found += _check_float_only_sections(doc, path, heads)
    return found


def _check_float_only_sections(doc: _Doc, path: str, heads: list[_Heading]) -> list[Finding]:
    found = []
    for i, head in enumerate(heads):
        end = heads[i + 1].start if i + 1 < len(heads) else doc.body_end
        chunk = doc.stripped[head.end: end]
        has_float = re.search(r"\\begin\{(?:" + "|".join(re.escape(e) for e in FLOAT_ENVS) + r")\}", chunk)
        text_words = _words(_mask_commands(_mask_command_args(_mask_envs(chunk, FLOAT_ENVS + NON_PROSE_ENVS))))
        if has_float and len(text_words) < 5:
            found.append(Finding("SUB.4", path, _line_of(doc.raw, head.start),
                                 f"'{_plain_title(head.title)}' holds a figure or table with no text describing it"))
    return found


def _paragraphs(doc: _Doc) -> Iterable[tuple[int, str]]:
    text = re.sub(r"\n[ \t]+\n", lambda m: "\n" + " " * (len(m.group(0)) - 2) + "\n", doc.running)
    pos = doc.body_start
    for match in re.finditer(r"\n\s*\n", text[doc.body_start: doc.body_end] + "\n\n"):
        yield pos, text[pos: doc.body_start + match.start()]
        pos = doc.body_start + match.end()


def _in_acknowledgments(doc: _Doc, pos: int) -> bool:
    """True inside an acknowledgments section or paragraph, which is not part of the argument."""
    before = doc.stripped[doc.body_start: pos + 40]
    heads = list(re.finditer(r"\\(section|subsection|paragraph)\*?\{([^}]*)\}", before))
    if not heads or not re.match(r"\s*acknowledge?ments?", heads[-1].group(2), re.IGNORECASE):
        return False
    # A run-in \paragraph heading covers only the paragraph it starts; a section runs to the next heading.
    return heads[-1].group(1) != "paragraph" or doc.body_start + heads[-1].end() >= pos


def _check_paragraphs(doc: _Doc, path: str, words_per_line: int) -> list[Finding]:
    found = []
    heading_lines = {_line_of(doc.raw, h.start) for h in _headings(doc)}
    for pos, para in _paragraphs(doc):
        count = len(_words(para))
        if count == 0 or _in_acknowledgments(doc, pos + len(para) - len(para.lstrip())):
            continue
        offset = len(para) - len(para.lstrip())
        line = _line_of(doc.raw, pos + offset)
        para_lines = set(range(line, line + para.strip().count("\n") + 1))
        if para_lines <= heading_lines:
            continue
        lines = math.ceil(count / words_per_line)
        if lines > PARAGRAPH_LINES_MAX:
            found.append(Finding("S.2", path, line, f"paragraph of about {lines} lines ({count} words): "
                                 f"split it at {PARAGRAPH_LINES_MAX} lines or less", heuristic=True))
        elif lines < PARAGRAPH_LINES_MIN and not doc.stripped[pos: pos + len(para)].rstrip().endswith(":"):
            found.append(Finding("S.2", path, line, f"paragraph of about {lines} line(s) ({count} words): "
                                 "merge it into a neighbour", heuristic=True))
    return found


def _check_abstract(doc: _Doc, path: str) -> list[Finding]:
    match = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", doc.stripped, re.DOTALL)
    if not match:
        return []
    count = len(_words(doc.words[match.start(1): match.end(1)]))
    lines = math.ceil(count / ABSTRACT_WORDS_PER_LINE)
    if lines <= ABSTRACT_LINES_MAX:
        return []
    return [Finding("S.3", path, _line_of(doc.raw, match.start()),
                    f"abstract is about {lines} single-column lines ({count} words): keep it to {ABSTRACT_LINES_MAX}",
                    heuristic=True)]


def _check_abbreviations(doc: _Doc, path: str) -> list[Finding]:
    text = doc.words[doc.body_start: doc.body_end]
    raw_body = doc.stripped[doc.body_start: doc.body_end]
    defined_at = {}
    for paren in re.finditer(r"\(([^()]*)\)", raw_body):
        for word in re.findall(r"\b[A-Z][A-Za-z0-9]*[A-Z][A-Za-z0-9]*\b", paren.group(1)):
            defined_at.setdefault(word.removesuffix("s") if word.endswith("s") and word[:-1].isupper() else word, paren.start())
    for spelled in re.finditer(r"\b([A-Z][A-Z0-9]{1,7})s?\s+\((?=[a-z])", raw_body):
        defined_at.setdefault(spelled.group(1), spelled.start())
    seen: set[str] = set()
    found = []
    for match in re.finditer(r"\b[A-Z][A-Z0-9]{1,7}s?\b", text):
        word = match.group(0)
        base = word[:-1] if word.endswith("s") and word[:-1].isupper() else word
        if base in seen or base in ABBREVIATIONS_KNOWN or re.fullmatch(r"[IVXLC]+", base) or base.isdigit():
            continue
        if any(ch.isdigit() for ch in base) or "-" in text[match.start() - 1: match.start()] + text[match.end(): match.end() + 1]:
            continue  # a name such as R-CNN, GPT-4, H100 or ADE20K, not an abbreviation to spell out
        seen.add(base)
        if base in defined_at and defined_at[base] <= match.end() + 2:
            continue
        sentence_end = re.search(r"[.!?](?:\s|$)", raw_body[match.end():])
        rest = raw_body[match.end(): match.end() + (sentence_end.start() if sentence_end else 200)]
        if CITE_RE.search(rest):
            continue
        found.append(Finding("T.1", path, _line_of(doc.raw, doc.body_start + match.start()),
                             f"'{base}' is used before it is spelled out: give the full name first", heuristic=True))
    return found


def _check_inputs(doc: _Doc, path: str) -> list[Finding]:
    found = []
    outside_floats = _mask_envs(doc.stripped, FLOAT_ENVS)
    for match in re.finditer(r"\\(input|include)\{([^}]*)\}", outside_floats[doc.body_start: doc.body_end]):
        target = match.group(2)
        if match.group(1) == "input" and re.search(r"fig|tab|macro|math|def|command|preamble|header|style", target, re.IGNORECASE):
            continue
        found.append(Finding("P.3", path, _line_of(doc.raw, doc.body_start + match.start()),
                             f"'{target}' is a separate file: keep the paper in one main.tex", heuristic=True))
    return found


def _check_submit(doc: _Doc, path: str) -> list[Finding]:
    found = []
    preamble = doc.stripped[: doc.body_start]
    macros = re.findall(r"\\newcommand\{?\\([A-Za-z]+)\}?(?:\[1\])\{[^\n]*\\color[^\n]*#1", preamble)
    body = doc.stripped[doc.body_start: doc.body_end]
    pattern = r"\\todo\b|\bTODO\b|\bFIXME\b|\bXXX\b"
    if macros:
        pattern += r"|\\(?:" + "|".join(re.escape(m) for m in macros) + r")\{"
    for match in re.finditer(pattern, body):
        found.append(Finding("SUB.8", path, _line_of(doc.raw, doc.body_start + match.start()),
                             f"leftover author note '{match.group(0).rstrip('{')}': remove before submitting"))
    comments = [m for m in re.finditer(r"(?<!\\)%[^\n]*", doc.raw) if m.group(0).strip("% \t")]
    if comments:
        found.append(Finding("A.6", path, _line_of(doc.raw, comments[0].start()),
                             f"{len(comments)} LaTeX comment lines: arXiv publishes the source, so delete them"))
    return found


def _check_lab_tex(doc: _Doc, path: str) -> list[Finding]:
    found = []
    appendix = doc.stripped.find("\\appendix", doc.body_start, doc.body_end)
    if appendix >= 0:
        after = doc.stripped[appendix: doc.body_end]
        if "\\section*{\\Large Appendix}" not in after or re.search(r"supplementary", after, re.IGNORECASE):
            found.append(Finding("A.8", path, _line_of(doc.raw, appendix),
                                 "start the appendix with \\section*{\\Large Appendix}; do not call it supplementary material"))
    keys = {k.strip() for m in CITE_RE.finditer(doc.stripped, doc.body_start, doc.body_end)
            for k in m.group(1).split(",") if k.strip()}
    if len(keys) < LAB_REFERENCES_MIN:
        found.append(Finding("C.10", path, _line_of(doc.raw, doc.body_start),
                             f"{len(keys)} distinct references cited: the lab expects {LAB_REFERENCES_MIN}+"))
    color = re.search(r"citecolor\s*=\s*(" + "|".join(BAD_CITE_COLORS) + r")\b", doc.stripped[: doc.body_start])
    if color:
        found.append(Finding("C.5", path, _line_of(doc.raw, color.start()),
                             f"citation colour '{color.group(1)}': use a soft blue such as HTML 0071BC"))
    return found


def lint_tex(text: str, *, path: str = "main.tex", profile: Profile = "core", stage: Stage = "draft",
             words_per_line: int | None = None, bib: Sequence[BibEntry] | None = None) -> list[Finding]:
    """Return the findings for one LaTeX source."""
    doc = _prepare(text)
    wpl = words_per_line or words_per_line_for(text)
    by_key = {entry.key: entry for entry in bib} if bib else None
    found = (_check_words(doc, path) + _check_consensus(doc, path) + _check_long_sentences(doc, path)
             + _check_dashes(doc, path) + _check_latin(doc, path) + _check_numbers(doc, path)
             + _check_citations(doc, path, by_key) + _check_structure(doc, path)
             + _check_paragraphs(doc, path, wpl) + _check_abstract(doc, path)
             + _check_abbreviations(doc, path) + _check_inputs(doc, path) + _check_style(doc, path))
    if stage == "submit":
        found += _check_submit(doc, path)
    if profile == "lab":
        found += _check_lab_tex(doc, path)
    return sorted(found, key=lambda f: (f.path, f.line, f.rule))


# ---------- bib ----------

def _read_value(text: str, pos: int) -> tuple[str, int]:
    """Read one field value starting at pos; return it and the position after it."""
    while pos < len(text) and text[pos].isspace():
        pos += 1
    if pos >= len(text):
        return "", pos
    if text[pos] in "{\"":
        close = "}" if text[pos] == "{" else "\""
        depth, i = 0, pos + 1
        while i < len(text):
            ch = text[i]
            if ch == "\\":
                i += 2
                continue
            if ch == "{":
                depth += 1
            elif ch == "}" and depth > 0:
                depth -= 1
            elif ch == close and depth == 0:
                return text[pos + 1: i], i + 1
            i += 1
        raise ValueError(f"unbalanced value starting at offset {pos}")
    match = re.match(r"[^,}\s]+", text[pos:])
    value = match.group(0) if match else ""
    return value, pos + len(value)


def parse_bib(text: str) -> list[BibEntry]:
    """Parse BibTeX entries. Skips @comment, @string and @preamble. Raises ValueError on unbalanced braces."""
    entries = []
    for match in re.finditer(r"@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,", text):
        kind = match.group(1).lower()
        if kind in ("comment", "string", "preamble"):
            continue
        fields: dict[str, str] = {}
        pos = match.end()
        for _ in range(200):  # no real entry has this many fields; stops a malformed file looping
            name = re.match(r"\s*([A-Za-z_][\w\-]*)\s*=", text[pos:])
            if not name:
                break
            value, pos = _read_value(text, pos + name.end())
            fields[name.group(1).lower()] = " ".join(value.split())
            sep = re.match(r"\s*(?:#\s*[^,}]+)?\s*,?", text[pos:])
            pos += sep.end() if sep else 0
            if text[pos: pos + 1] == "}":
                break
        entries.append(BibEntry(kind, match.group(2), fields, _line_of(text, match.start())))
    return entries


def _norm_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"\\[A-Za-z]+|[{}]", "", title).lower()).strip()


def is_arxiv(entry: BibEntry) -> bool:
    blob = " ".join(entry.fields.get(k, "") for k in ("journal", "eprint", "archiveprefix", "url", "howpublished"))
    return "arxiv" in blob.lower() or "eprint" in entry.fields


def lint_bib(text: str, *, path: str = "references.bib", profile: Profile = "core") -> list[Finding]:
    """Return the findings for one .bib source."""
    entries = parse_bib(text)
    found = []
    keys: dict[str, BibEntry] = {}
    titles: dict[str, BibEntry] = {}
    for entry in entries:
        if entry.key in keys:
            found.append(Finding("C.11", path, entry.line, f"duplicate key '{entry.key}' (first at line {keys[entry.key].line})"))
            continue
        keys[entry.key] = entry
        title = _norm_title(entry.fields.get("title", ""))
        if title and title in titles:
            found.append(Finding("C.11", path, entry.line,
                                 f"'{entry.key}' has the same title as '{titles[title].key}': keep one entry"))
        elif title:
            titles[title] = entry
        missing = [f for f in ("title", "year") if not entry.fields.get(f)]
        if not (entry.fields.get("author") or entry.fields.get("editor")):
            missing.insert(0, "author")
        if missing:
            found.append(Finding("C.13", path, entry.line, f"'{entry.key}' is missing {', '.join(missing)}"))
        if profile == "lab":
            found += _lab_bib(entry, path)
    return found


def _lab_bib(entry: BibEntry, path: str) -> list[Finding]:
    problems = []
    if "booktitle" in entry.fields and entry.kind != "inproceedings":
        problems.append(f"conference paper should be @inproceedings, not @{entry.kind}")
    if is_arxiv(entry) and "booktitle" not in entry.fields and entry.kind != "article":
        problems.append(f"arXiv paper should be @article, not @{entry.kind}")
    dropped = [f for f in LAB_BIB_DROP_FIELDS if f in entry.fields]
    if dropped:
        problems.append(f"delete {', '.join(dropped)}")
    booktitle = entry.fields.get("booktitle", "")
    if len(booktitle) > LAB_BOOKTITLE_CHARS_MAX or re.search(r"proceedings|conference", booktitle, re.IGNORECASE):
        problems.append(f"abbreviate booktitle '{booktitle}' (e.g. CVPR, ICML)")
    return [Finding("C.4", path, entry.line, f"'{entry.key}': {p}") for p in problems]


# ---------- files ----------

def _bib_paths(tex_path: Path, text: str) -> list[Path]:
    names = []
    for match in re.finditer(r"\\(?:bibliography|addbibresource)\{([^}]*)\}", _strip_comments(text)):
        names += [n.strip() for n in match.group(1).split(",") if n.strip()]
    return [(tex_path.parent / (n if n.endswith(".bib") else n + ".bib")) for n in names]


def _resolve_include(name: str, including: Path, root: Path) -> tuple[Path, Path] | None:
    """The file an \\input names, as (resolved path, path to report), or None if it is missing or outside root."""
    rel = name if name.endswith(".tex") else name + ".tex"
    for base, shown in ((including.parent.resolve(), including.parent), (root, root)):
        target = (base / rel).resolve()
        if target.is_file() and target.is_relative_to(root):
            return target, shown / rel
    return None


def flatten_tex(path: Path, root: Path, depth: int = 0, seen: set[Path] | None = None,
                shown: Path | None = None) -> tuple[str, list[tuple[str, int]]]:
    """Inline \\input and \\include files after the command that loads them.

    Returns the combined text and, for each of its lines, the file and line it came from.
    Only files inside root are followed, each once, to at most INCLUDE_DEPTH_MAX levels.
    """
    seen = set() if seen is None else seen
    seen.add(path.resolve())
    label = str(shown or path)
    text = path.read_text(encoding="utf-8")
    pieces: list[str] = []
    origin: list[tuple[str, int]] = []
    pos = 0
    for match in re.finditer(r"\\(?:input|include)\{([^}]*)\}", _strip_comments(text)):
        found = _resolve_include(match.group(1).strip(), shown or path, root)
        if depth >= INCLUDE_DEPTH_MAX or found is None or found[0] in seen:
            continue
        chunk = text[pos: match.end()] + "\n"
        first = _line_of(text, pos)
        pieces.append(chunk)
        origin += [(label, first + i) for i in range(chunk.count("\n"))]
        sub_text, sub_origin = flatten_tex(found[0], root, depth + 1, seen, found[1])
        pieces.append(sub_text + "\n")
        origin += sub_origin  # its last entry covers the newline added after it
        pos = match.end()
    rest = text[pos:]
    first = _line_of(text, pos)
    pieces.append(rest)
    origin += [(label, first + i) for i in range(rest.count("\n") + 1)]
    return "".join(pieces), origin


def _lint_tex_file(path: Path, *, profile: Profile, stage: Stage, words_per_line: int | None,
                   bib: Sequence[BibEntry]) -> list[Finding]:
    text, origin = flatten_tex(path, path.parent.resolve())
    found = lint_tex(text, path=str(path), profile=profile, stage=stage, words_per_line=words_per_line, bib=bib)
    return [Finding(f.rule, origin[f.line - 1][0], origin[f.line - 1][1], f.message, f.heuristic) for f in found]


def lint_paths(paths: Sequence[Path], *, profile: Profile = "core", stage: Stage = "draft",
               words_per_line: int | None = None, ignore: Iterable[str] = ()) -> list[Finding]:
    """Lint files or project folders. Raises FileNotFoundError for a missing path.

    A .tex file's \\input files are checked as part of it, and its \\bibliography files are checked too.
    """
    found: list[Finding] = []
    done: set[Path] = set()
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(path)
        if path.is_dir():
            roots = sorted(path.glob("*.tex"))
            main_tex = path / "main.tex"
            if not main_tex.is_file():
                raise FileNotFoundError(f"{path} has no main.tex")
            found += [Finding("P.5", str(p), 1, "extra .tex file in the root: keep only main.tex") for p in roots if p != main_tex]
            path = main_tex
        if path.resolve() in done:
            continue
        done.add(path.resolve())
        if path.suffix == ".bib":
            found += lint_bib(path.read_text(encoding="utf-8"), path=str(path), profile=profile)
            continue
        bib: list[BibEntry] = []
        for bib_path in _bib_paths(path, path.read_text(encoding="utf-8")):
            if bib_path.is_file():
                bib_text = bib_path.read_text(encoding="utf-8")
                bib += parse_bib(bib_text)
                if bib_path.resolve() not in done:
                    done.add(bib_path.resolve())
                    found += lint_bib(bib_text, path=str(bib_path), profile=profile)
        found += _lint_tex_file(path, profile=profile, stage=stage, words_per_line=words_per_line, bib=bib)
    skip = set(ignore)
    return [f for f in found if f.rule not in skip]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a LaTeX paper and its .bib against references/rules.md.")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--profile", choices=("core", "lab"), default="core",
                        help="lab adds the Zhuang Liu lab's house conventions (references/lab-conventions.md)")
    parser.add_argument("--stage", choices=("draft", "submit"), default="draft",
                        help="submit adds checks for leftover comments and author notes")
    parser.add_argument("--words-per-line", type=int, default=None,
                        help="override the estimate (default: 10 for two-column templates, 15 otherwise)")
    parser.add_argument("--ignore", default="", help="comma-separated rule IDs to skip")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        found = lint_paths(args.paths, profile=args.profile, stage=args.stage, words_per_line=args.words_per_line,
                           ignore=[r.strip() for r in args.ignore.split(",") if r.strip()])
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        print(f"paper_lint: cannot check: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps([asdict(f) for f in found], indent=2))
    else:
        for finding in found:
            print(finding.render())
        heuristic = sum(f.heuristic for f in found)
        print(f"{len(found)} findings ({heuristic} heuristic)", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
