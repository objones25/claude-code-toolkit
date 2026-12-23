"""Build a transcript reading page from timed caption segments.

Usage: python3 build.py input.json template.html out.html

input.json:
  {"segments": [{"startMs": 0, "text": "..."}, ...],
   "chapters": [[0, "Title"], [194, "Title"], ...],   # seconds, first at 0, ascending
   "fixes": [["regex", "replacement"], ["regex", "replacement", "i"], ...]}  # optional

The template gets {{LINKS}} (chapter nav), {{BODY}} (sections) and {{WORDS}} (word count).
"""
import html
import json
import re
import sys
from pathlib import Path

PARA_WORDS_MAX = 60
PLACEHOLDERS = ("{{LINKS}}", "{{BODY}}")


class InputError(ValueError):
    pass


def ts(seconds):
    s = int(seconds)
    return f"{s // 60}:{s % 60:02d}"


def check(data):
    segs, chapters = data.get("segments"), data.get("chapters")
    if not segs or not all("startMs" in s and "text" in s for s in segs):
        raise InputError("segments must be a non-empty list of {startMs, text}")
    if not chapters or chapters[0][0] != 0:
        raise InputError("chapters must be a non-empty list of [seconds, title] starting at 0")
    starts = [c[0] for c in chapters]
    if starts != sorted(starts) or len(set(starts)) != len(starts):
        raise InputError(f"chapter starts must be strictly ascending: {starts}")


def apply_fixes(text, fixes):
    for fix in fixes:
        pattern, repl = fix[0], fix[1]
        flags = re.I if len(fix) > 2 and "i" in fix[2] else 0
        text = re.sub(pattern, repl, text, flags=flags)
    return text


def sentences(segs):
    # Caption segments rarely end on a full stop, so split on words instead of segments.
    words = [(w, s["startMs"] / 1000) for s in segs for w in s["text"].split()]
    out, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.?!][\"')\]]*$", w[0]):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def paragraphs(segs, chapter_starts):
    def chapter_of(t):
        return max(i for i, c in enumerate(chapter_starts) if t >= c)

    paras, cur = [], None
    for sent in sentences(segs):
        # A sentence that straddles a chapter start goes where most of it is,
        # so chapters don't open or close on a one-sentence scrap.
        ch = chapter_of(sent[len(sent) // 2][1])
        if cur is None or cur["ch"] != ch or len(cur["words"]) >= PARA_WORDS_MAX:
            cur = {"ch": ch, "start": sent[0][1], "words": [], "i": len(paras)}
            paras.append(cur)
        cur["words"] += [w for w, _ in sent]
    return paras


def render(data, template):
    check(data)
    missing = [p for p in PLACEHOLDERS if p not in template]
    if missing:
        raise InputError(f"template lacks {missing}")
    chapters, fixes = data["chapters"], data.get("fixes", [])
    paras = paragraphs(data["segments"], [c[0] for c in chapters])
    body = []
    for i, (start, title) in enumerate(chapters):
        ps = "".join(
            f'<p><a class="t" href="#p{p["i"]}" id="p{p["i"]}">{ts(p["start"])}</a>'
            f'{html.escape(apply_fixes(" ".join(p["words"]), fixes))}</p>'
            for p in paras if p["ch"] == i)
        body.append(f'<section id="c{i + 1}"><h2><span>{ts(start)}</span>{html.escape(title)}</h2>{ps}</section>')
    links = "".join(f'<a href="#c{i + 1}"><span>{ts(c)}</span>{html.escape(t)}</a>' for i, (c, t) in enumerate(chapters))
    words = sum(len(s["text"].split()) for s in data["segments"])
    page = template.replace("{{LINKS}}", links).replace("{{BODY}}", "".join(body)).replace("{{WORDS}}", f"{words:,}")
    return page, len(paras)


def main(argv):
    if len(argv) != 4:
        sys.exit(__doc__)
    data = json.loads(Path(argv[1]).read_text())
    page, n = render(data, Path(argv[2]).read_text())
    Path(argv[3]).write_text(page)
    print(f"{n} paragraphs")


if __name__ == "__main__":
    main(sys.argv)
