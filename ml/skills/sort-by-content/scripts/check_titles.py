"""List groups whose title shares almost no words with their own items, and the group each title seems to describe.

Usage: python3 check_titles.py groups.json
The file holds a list of {"title": "...", "items": ["...", ...]}. Only words are compared, so a synonym or an
abbreviation can be a false alarm.
"""
import json
import re
import sys
from collections import Counter

FIT_MIN = 0.05


def stems(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[^\W\d_]{4,}", text.lower())}


def mismatched(groups: list[dict]) -> list[tuple[str, str]]:
    """(title, title of the group it fits best) for every title that doesn't fit its own items."""
    counts = [Counter(s for item in g["items"] for s in stems(item)) for g in groups]

    def fit(words: set[str], n: int) -> float:
        return sum(counts[n][w] for w in words) / max(1, len(groups[n]["items"]))

    found = []
    for n, g in enumerate(groups):
        words = stems(g["title"])
        if words and g["items"] and fit(words, n) < FIT_MIN:
            best = max(range(len(groups)), key=lambda m: fit(words, m))
            found.append((g["title"], groups[best]["title"] if fit(words, best) >= FIT_MIN else "no group"))
    return found


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf8") as f:
        listed = json.load(f)
    bad = mismatched(listed)
    print(f"{len(bad)} of {len(listed)} titles share almost no words with their own items")
    for title, fits in bad:
        print(f"  {title!r} fits: {fits!r}")
