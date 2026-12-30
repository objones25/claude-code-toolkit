"""Check that every passage a paper dashboard quotes is in the paper, on the page it names.

Usage: python3 check_quotes.py paper.pdf index.html
Exit 0: all found. 1: problems listed. Needs pdftotext (poppler).
"""

import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

SOURCES = re.compile(r'<script[^>]*\bid="sources"[^>]*>(.*?)</script>', re.S)
CITED = re.compile(r"""\bdata-s=["']([\w-]+)["']""")
LETTER = r"[^\W\d_]"


def words(text):
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(str.maketrans("“”‘’", "\"\"''"))
    # A line-end hyphen can't be told from a real one, so drop both kinds, but keep minus signs.
    text = re.sub(rf"(?<={LETTER})-\s*(?={LETTER})", "", text)
    return " ".join(text.split())


def whole(quote):
    """Match the quote, but not part of a longer word or number."""
    return re.compile(rf"(?<!\w)(?<!\d[.,]){re.escape(quote)}(?!\w|[.,]\d)")


def pdf_pages(path):
    """Text of each page, in reading order and then as laid out, which keeps table rows whole."""
    def extract(*flags):
        run = subprocess.run(["pdftotext", *flags, path, "-"], capture_output=True, check=True, timeout=120)
        return run.stdout.decode("utf-8").split("\f")
    return [f"{read}\n{laid}" for read, laid in zip(extract(), extract("-layout"), strict=True)]


def check(html, pages):
    block = SOURCES.search(html)
    if not block:
        raise ValueError('no <script type="application/json" id="sources"> in the page')
    sources = json.loads(block[1])
    body = html.replace(block[0], "")
    texts = [words(page) for page in pages]
    problems = []
    for key, source in sources.items():
        quote = words(source["quote"])
        found = [n for n, text in enumerate(texts, 1) if whole(quote).search(text)]
        if not quote:
            problems.append(f"{key}: empty quote")
        elif not found:
            problems.append(f"{key}: not in the paper: {source['quote']}")
        elif source["page"] not in found:
            problems.append(f"{key}: on page {found[0]}, not page {source['page']}")
    problems += [f"{key}: cited on the page, but not in sources"
                 for key in sorted(set(CITED.findall(body)) - set(sources))]
    # A script may build the buttons, so any quoted mention of the id counts as a citation.
    problems += [f"{key}: in sources, but never cited"
                 for key in sources if not re.search(rf"""["']{re.escape(key)}["']""", body)]
    return problems


def main(args):
    if len(args) != 2:
        sys.exit(__doc__)
    problems = check(Path(args[1]).read_text(encoding="utf-8"), pdf_pages(args[0]))
    print("\n".join(problems) or "Every quote is in the paper, on the page named.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
