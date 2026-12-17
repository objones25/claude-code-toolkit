"""Build URL slugs."""

import re

from negative_space import require

MAX_SLUG_CHARS = 80


def slugify(title: str) -> str:
    """Raise ValueError if the title, which a user typed, has no usable characters."""
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:MAX_SLUG_CHARS].rstrip("-")
    if not slug:
        raise ValueError(f"title has no letters or digits: {title!r}")
    require(len(slug) <= MAX_SLUG_CHARS, "slug is longer than its limit")
    require(not slug.startswith("-"), "slug starts with a separator")
    return slug
