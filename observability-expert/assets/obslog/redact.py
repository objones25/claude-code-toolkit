"""Last-resort redaction of secrets on their way into a log record.

The real rule is "never pass a secret to a log call". This filter exists because
that rule is enforced by humans and humans paste dicts into log lines. It is a
safety net, not a license: it only sees what it can pattern-match, so anything
it catches is a bug to fix at the call site.

Two mechanisms:

1. Key-based, always on: any `extra={...}` field (or context field) whose *name*
   looks secret gets its value replaced, at any depth of dicts, lists and tuples.
   Names are matched word by word, so `hf_token` and `apiKey` are redacted but
   `max_tokens` and `author` are not.
2. Value-based, opt-in with `scan_message=True` because it costs regex time per
   record: the formatted message is scanned for `key=value` and `"key": "value"`
   pairs with a secret-looking key, Bearer and Basic credentials, passwords in
   URLs, and a few well-known token shapes.

Not covered, even with both on: exception messages and tracebacks, string values
in `extra` under a harmless name, the attributes of objects, and any secret that
has neither a telling name nor a known shape. With scanning off, which is the
default, `logger.info("password=%s", pw)` goes through untouched.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from typing import Any

REDACTED = "***REDACTED***"

# Field names are split into words (snake_case, kebab-case, dotted, camelCase)
# and matched word by word. A plain substring search redacts ML config keys
# such as `max_tokens`, `tokenizer`, `tokens_per_sec`, `author` and `passes`,
# which silently corrupts the experiment record it was meant to protect.
SECRET_WORDS = frozenset(
    {
        "password", "passwords", "passwd", "pass", "pwd", "secret", "secrets",
        "token", "apikey", "apikeys", "credential", "credentials",
        "authorization", "auth", "cookie", "ssn", "sessionid", "bearer",
    }
)
SECRET_BIGRAMS = frozenset(
    {
        ("api", "key"), ("access", "key"), ("private", "key"), ("secret", "key"),
        ("api", "keys"), ("access", "keys"), ("private", "keys"),
        ("access", "tokens"), ("refresh", "tokens"), ("auth", "tokens"),
        ("api", "tokens"), ("session", "id"), ("card", "number"),
        # `key` alone is usually a dict or sort key, so it needs an owner.
        ("openai", "key"), ("anthropic", "key"), ("wandb", "key"), ("hf", "key"),
        ("stripe", "key"), ("encryption", "key"), ("signing", "key"), ("ssh", "key"),
    }
)
# Words that make the word before or after them harmless: `pad_token` and
# `token_budget` are a vocabulary entry and a count, not credentials.
_HARMLESS_BEFORE = {
    "token": frozenset({"pad", "eos", "bos", "unk", "sep", "cls", "mask", "next", "special"}),
    "pass": frozenset({"forward", "backward", "first", "second"}),
}
_HARMLESS_AFTER = {
    "token": frozenset({"id", "ids", "count", "len", "type", "budget", "limit"}),
    "auth": frozenset({"method", "type", "mode", "enabled", "required"}),
}
_WORD_RE = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")


def name_words(name: str) -> list[str]:
    """`hfAPIToken` -> ['hf', 'api', 'token']; `max_tokens` -> ['max', 'tokens']."""
    return [w.lower() for w in _WORD_RE.findall(str(name))]


def is_secret_name(name: str, extra: tuple[str, ...] = ()) -> bool:
    """True if a field/variable name looks like it holds a credential."""
    if str(name).lower() in extra:
        return True
    words = name_words(name)
    for prev, word, nxt in zip(["", *words], words, [*words[1:], ""]):
        if (word, nxt) in SECRET_BIGRAMS:
            return True
        if word not in SECRET_WORDS:
            continue
        if prev in _HARMLESS_BEFORE.get(word, ()) or nxt in _HARMLESS_AFTER.get(word, ()):
            continue
        if word == "pass" and nxt:  # pass_rate, pass_at_1; a password ends in "pass"
            continue
        return True
    return False


# Bounded and anchored, so a long message cannot make them scan quadratically.
_KEY_RE = re.compile(r"(?<![\w.\-])(?P<key>[A-Za-z][\w.\-]{0,63})[\"']?\s{0,3}[:=]\s{0,3}")
_VALUE_RE = re.compile(r"\"[^\"]*\"|'[^']*'|[^\s\"',;&{}]+")
_CREDENTIAL_PATTERNS: tuple[re.Pattern[str], ...] = (
    # A digit or an inner capital tells a credential from "Bearer authentication".
    re.compile(r"\b(?i:bearer|basic)\s+(?=\S*(?:\d|[a-z][A-Z]))[\w.~+/=\-]{8,}"),
    re.compile(r"(?<=://)[^\s/:@]{0,256}:[^\s/@]{1,256}(?=@)"),
    re.compile(r"\bsk-(?=\S*\d)[A-Za-z0-9._\-]{8,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[opsur]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bhf_[A-Za-z0-9]{20,}"),
    re.compile(r"\bxox[abeprs]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"\beyJ[\w\-]{5,}\.[\w\-]{5,}\.[\w\-]+"),
)


def redact_text(text: str, extra_keys: tuple[str, ...] = ()) -> str:
    """Replace credentials in free text. See the module docstring for what it misses."""
    for pattern in _CREDENTIAL_PATTERNS:
        text = pattern.sub(REDACTED, text)
    parts: list[str] = []
    done = 0
    for match in _KEY_RE.finditer(text):
        if match.start() < done or not is_secret_name(match["key"], extra_keys):
            continue
        value = _VALUE_RE.match(text, match.end())
        if value is None:
            continue
        quote = value[0][0] if value[0][0] in "\"'" else ""
        parts += [text[done : value.start()], quote, REDACTED, quote]
        done = value.end()
    return "".join(parts) + text[done:]


_DEPTH_MAX = 20


def _redact_value(
    value: Any,
    extra_keys: tuple[str, ...] = (),
    found: list[str] | None = None,
    path: tuple[str, ...] = (),
    parents: tuple[int, ...] = (),
) -> Any:
    """A copy of `value` with secret-named entries replaced.

    What cannot be walked to the end (a cycle, extreme nesting) is replaced by a
    marker, because returning it as it is could let a secret through.
    """
    if not isinstance(value, (dict, list, tuple)):
        return value
    if id(value) in parents:
        return "<circular reference>"
    if len(parents) >= _DEPTH_MAX:
        return "<nested too deeply>"
    parents = (*parents, id(value))
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            where = (*path, str(key))
            if is_secret_name(str(key), extra_keys):
                out[key] = REDACTED
                if found is not None:
                    found.append(".".join(where))
            else:
                out[key] = _redact_value(item, extra_keys, found, where, parents)
        return out
    items = [
        _redact_value(item, extra_keys, found, (*path, str(i)), parents)
        for i, item in enumerate(value)
    ]
    if isinstance(value, list):
        return items
    make = getattr(value, "_make", tuple)  # a namedtuple takes its fields one by one
    return make(items)


def redact_mapping(config: Mapping[str, Any], found: list[str] | None = None) -> dict[str, Any]:
    """A copy of `config` with secrets replaced at every depth.

    Pass a list as `found` to collect the dotted paths of what was replaced.
    """
    return _redact_value(dict(config), (), found)


class RedactingFilter(logging.Filter):
    """Redact secret-looking fields on every record that passes through.

    Attach to handlers so it covers third-party libraries too. `extra_keys`
    adds project-specific field names (e.g. "member_id") to the key pattern.
    """

    def __init__(
        self,
        *,
        scan_message: bool = False,
        extra_keys: tuple[str, ...] = (),
    ) -> None:
        super().__init__()
        self.scan_message = scan_message
        self.extra_keys = tuple(k.lower() for k in extra_keys)

    def _is_secret_key(self, key: str) -> bool:
        return is_secret_name(key, self.extra_keys)

    def filter(self, record: logging.LogRecord) -> bool:
        for key, value in list(record.__dict__.items()):
            if key.startswith("_"):
                continue
            if self._is_secret_key(key):
                record.__dict__[key] = REDACTED
            elif isinstance(value, (dict, list, tuple)):
                record.__dict__[key] = _redact_value(value, self.extra_keys)

        if self.scan_message:
            # getMessage() applies the %-args, so this catches secrets that
            # arrived as positional args too. Writing the result back to `msg`
            # and clearing `args` keeps downstream formatters from re-expanding.
            try:
                message = record.getMessage()
            except Exception:
                # A wrong format call or a broken __str__. Raising here would hit
                # the caller; the handler reports the same error on stderr.
                return True
            redacted = redact_text(message, self.extra_keys)
            if redacted != message:
                record.msg = redacted
                record.args = ()
        return True
