"""Turn shell text into the simple commands it would run, for hooks that inspect commands.

scan() walks the text once and knows about quotes, escapes, comments, operators, heredocs,
substitutions, and shells started with -c. It does not run or expand anything: variables,
globs and aliases stay as written. `case` patterns inside $(...) can end it early.

shlex is not enough here. With punctuation_chars=True it drops everything after a '#' in a
word, drops line breaks, and returns the same token for && and '&&'.
"""
from __future__ import annotations

import itertools
import os
import re
import shlex
from collections.abc import Iterator
from dataclasses import dataclass, field, replace

MAX_DEPTH = 5
SHELLS = {"bash", "sh", "zsh", "dash"}
KEYWORDS = {"if", "then", "elif", "else", "fi", "do", "done", "while", "until", "esac", "!", "{", "}"}
# Wrapper -> (short options that take a value, plain arguments before the wrapped command).
WRAPPERS = {
    "sudo": ("ughpCTUDR", 0), "env": ("uCS", 0), "nice": ("n", 0), "timeout": ("ks", 1),
    "time": ("of", 0), "exec": ("a", 0), "xargs": ("InPLsdEaJRS", 0),
    "command": ("", 0), "builtin": ("", 0), "nohup": ("", 0), "noglob": ("", 0),
}
WORD_END = " \t\r\n;|&()<>"
ASSIGNMENT = re.compile(r"\w+\+?=")
ANSI_ESCAPES = {"n": "\n", "t": "\t", "r": "\r"}

ROUGH_SEPARATORS = re.compile(r"&&|\|\||;|\||\n|\$?\(|`|\)")
ROUGH_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


class ScanError(ValueError):
    """The text is not shell this scanner can read, such as an unclosed quote."""


class DepthError(ScanError):
    """Shells or substitutions are nested deeper than MAX_DEPTH."""


@dataclass(frozen=True)
class Command:
    words: tuple[str, ...]  # quotes resolved; keywords, assignments and wrappers removed
    reads: tuple[str, ...] = ()  # targets of < redirects
    scope: tuple[int, ...] = ()  # enclosing subshells, outermost first
    writes: tuple[str, ...] = ()  # targets of > redirects; >> is left out, since it keeps what was there
    stdin: str | None = None  # text of its last heredoc
    stdin_expands: bool = False  # the shell fills in $, ` and \ there, since the delimiter was not quoted


@dataclass
class _Word:
    text: str
    quoted: bool = False


@dataclass
class _Draft:
    """A command being read. `stdin_shell` is set once it is known to run its stdin as a script."""
    words: list[_Word] = field(default_factory=list)
    reads: list[str] = field(default_factory=list)
    writes: list[str] = field(default_factory=list)
    here_strings: list[str] = field(default_factory=list)
    stdin_shell: bool = False
    index: int | None = None  # where its Command is in the output


@dataclass
class _Heredoc:
    delimiter: _Word
    strip_tabs: bool
    owner: _Draft


def scan(text: str) -> list[Command]:
    """Every simple command in the text, nested ones included. Raises ScanError or DepthError."""
    out: list[Command] = []
    _Scanner(text, 0, (), out, itertools.count(1)).run()
    return out


def rough_scan(text: str) -> list[Command]:
    """Fallback for text scan() rejects: split on anything that looks like an operator."""
    kept: list[str] = []
    pending: list[str] = []
    for line in text.split("\n"):
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
            continue
        kept.append(line)
        pending = [m.group(2) for m in ROUGH_HEREDOC.finditer(line)]
    parts = (_unwrap([_Word(w) for w in part.split()]) for part in ROUGH_SEPARATORS.split("\n".join(kept)))
    return [Command(tuple(words)) for words in parts if words]


def _takes_next(option: str, value_letters: str) -> bool:
    """True if a short option cluster ends in an option whose value is the next word."""
    if option.startswith("--"):
        return False
    for i, letter in enumerate(option[1:], start=1):
        if letter in value_letters:
            return i == len(option) - 1
    return False


def _unwrap(words: list[_Word]) -> list[str]:
    """Drop leading keywords, assignments and wrapper commands with their options."""
    words = list(words)
    while words:
        head = words[0]
        if (not head.quoted and head.text in KEYWORDS) or ASSIGNMENT.match(head.text):
            words.pop(0)
            continue
        name = os.path.basename(head.text)
        if name not in WRAPPERS:
            break
        value_letters, plain_count = WRAPPERS[name]
        words.pop(0)
        while words and words[0].text.startswith("-") and len(words[0].text) > 1:
            option = words.pop(0).text
            if option == "--":
                break
            if name == "env" and option != "-S" and option.startswith(("--split-string=", "-S")):
                words[:0] = _split_words(option.removeprefix("--split-string=").removeprefix("-S"))
            elif _takes_next(option, value_letters) and words:
                value = words.pop(0).text
                if name == "env" and option.endswith("S"):
                    words[:0] = _split_words(value)
        del words[:plain_count]
    return [word.text for word in words]


def _split_words(text: str) -> list[_Word]:
    try:
        return [_Word(w) for w in shlex.split(text)]
    except ValueError:
        return [_Word(w) for w in text.split()]


def _shell_script(words: list[str]) -> tuple[str | None, bool]:
    """For a shell's words: the -c script if there is one, and whether it runs its stdin."""
    has_script = reads_stdin = False
    i = 1
    while i < len(words) and words[i][:1] in ("-", "+"):
        option = words[i]
        i += 1
        if option.startswith("--"):
            i += option in ("--rcfile", "--init-file")
            continue
        has_script |= "c" in option
        reads_stdin |= "s" in option
        i += "o" in option.lower()
    if has_script:
        return (words[i] if i < len(words) else None), False
    return None, reads_stdin or i >= len(words)


class _Scanner:
    def __init__(self, text: str, depth: int, scope: tuple[int, ...], out: list[Command],
                 ids: Iterator[int]) -> None:
        if depth > MAX_DEPTH:
            raise DepthError(f"commands nested more than {MAX_DEPTH} levels deep")
        self.text, self.depth, self.scope, self.out, self.ids = text, depth, scope, out, ids
        self.pos = 0
        self.heredocs: list[_Heredoc] = []

    def run(self) -> None:
        self._list(closer="")

    # ---------- nesting ----------

    def _nested_text(self, text: str, *, new_scope: bool = True) -> _Scanner:
        scope = (*self.scope, next(self.ids)) if new_scope else self.scope
        return _Scanner(text, self.depth + 1, scope, self.out, self.ids)

    def _group(self) -> None:
        """Read a subshell or substitution body up to its closing parenthesis."""
        if self.depth >= MAX_DEPTH:
            raise DepthError(f"commands nested more than {MAX_DEPTH} levels deep")
        outer = self.scope
        self.depth, self.scope = self.depth + 1, (*outer, next(self.ids))
        self._list(closer=")")
        self.depth, self.scope = self.depth - 1, outer

    # ---------- commands ----------

    def _peek(self, offset: int = 0) -> str:
        return self.text[self.pos + offset:self.pos + offset + 1]

    def _list(self, closer: str) -> None:
        draft = _Draft()
        while self.pos < len(self.text):
            char = self._peek()
            if char in " \t\r":
                self.pos += 1
            elif char == "\n":
                self._finish(draft)
                draft = _Draft()
                self.pos += 1
                self._heredoc_bodies()
            elif char == "#":
                end = self.text.find("\n", self.pos)
                self.pos = len(self.text) if end < 0 else end
            elif char == "&" and self._peek(1) == ">":
                self.pos += 1
            elif char in ";|&":
                self._finish(draft)
                draft = _Draft()
                self.pos += 1
            elif char == "(":
                if (end := self._arithmetic_end(self.pos)) is not None:
                    self._arithmetic(end)
                else:
                    self._finish(draft)
                    draft = _Draft()
                    self.pos += 1
                    self._group()
            elif char == ")":
                self._finish(draft)
                draft = _Draft()
                self.pos += 1
                if closer:
                    return
            elif char in "<>":
                self._redirect(draft)
            else:
                word = self._word()
                is_fd = not word.quoted and word.text.isdigit() and self._peek() in ("<", ">")
                if not is_fd and (word.text or word.quoted):
                    draft.words.append(word)
        if closer:
            raise ScanError("unclosed parenthesis")
        self._finish(draft)

    def _finish(self, draft: _Draft) -> None:
        words = _unwrap(draft.words)
        if words or draft.reads or draft.writes:
            draft.index = len(self.out)
            self.out.append(Command(tuple(words), tuple(draft.reads), self.scope, tuple(draft.writes)))
        if not words:
            return
        name = os.path.basename(words[0])
        if name == "eval":
            self._nested_text(" ".join(words[1:]), new_scope=False).run()
        elif name in SHELLS:
            script, draft.stdin_shell = _shell_script(words)
            if script is not None:
                self._nested_text(script).run()
            if draft.stdin_shell:
                for text in draft.here_strings:
                    self._nested_text(text).run()

    # ---------- redirects and heredocs ----------

    def _redirect(self, draft: _Draft) -> None:
        start = self.pos
        if self._peek(1) == "(":  # process substitution
            self.pos += 2
            self._group()
            draft.words.append(_Word(self.text[start:self.pos], quoted=True))
            return
        operator = re.compile(r"<<<|<<-|<<|<&|<>|<|>>|>&|>\||>").match(self.text, self.pos)
        assert operator is not None, "_redirect is only called at < or >"
        self.pos = operator.end()
        self._skip_blanks()
        target = self._word()
        kind = operator.group()
        if kind in ("<<", "<<-"):
            self.heredocs.append(_Heredoc(target, kind == "<<-", draft))
        elif kind == "<<<":
            draft.here_strings.append(target.text)
        elif kind in ("<", "<>"):
            draft.reads.append(target.text)
        elif kind in (">", ">|"):
            draft.writes.append(target.text)

    def _skip_blanks(self) -> None:
        while self._peek() and self._peek() in " \t":
            self.pos += 1

    def _heredoc_bodies(self) -> None:
        """Called just after a line break: consume the bodies announced on the line before."""
        pending, self.heredocs = self.heredocs, []
        for heredoc in pending:
            lines: list[str] = []
            while self.pos < len(self.text):
                end = self.text.find("\n", self.pos)
                end = len(self.text) if end < 0 else end
                line = self.text[self.pos:end]
                self.pos = min(end + 1, len(self.text))
                if heredoc.strip_tabs:
                    line = line.lstrip("\t")
                if line == heredoc.delimiter.text:
                    break
                lines.append(line)
            body = "\n".join(lines)
            if (index := heredoc.owner.index) is not None:
                self.out[index] = replace(self.out[index], stdin="".join(f"{line}\n" for line in lines),
                                          stdin_expands=not heredoc.delimiter.quoted)
            if heredoc.owner.stdin_shell:
                self._nested_text(body).run()
            elif not heredoc.delimiter.quoted:
                inner = _Scanner(body, self.depth, self.scope, self.out, self.ids)
                inner._expansions(until="")

    # ---------- words ----------

    def _word(self) -> _Word:
        word = _Word("")
        parts: list[str] = []
        while (char := self._peek()) and char not in WORD_END:
            if char == "\\":
                following = self._peek(1)
                if following != "\n":
                    parts.append(following)
                    word.quoted = True
                self.pos += 2
            elif char == "'":
                end = self.text.find("'", self.pos + 1)
                if end < 0:
                    raise ScanError("unclosed single quote")
                parts.append(self.text[self.pos + 1:end])
                self.pos = end + 1
                word.quoted = True
            elif char == '"' or (char == "$" and self._peek(1) == '"'):
                self.pos += 1 if char == '"' else 2
                parts.append(self._expansions(until='"'))
                word.quoted = True
            elif char == "$" and self._peek(1) == "'":
                parts.append(self._ansi_string())
                word.quoted = True
            elif char in "$`":
                parts.append(self._expansion())
            else:
                parts.append(char)
                self.pos += 1
        word.text = "".join(parts)
        return word

    def _ansi_string(self) -> str:
        self.pos += 2
        parts: list[str] = []
        while char := self._peek():
            if char == "'":
                self.pos += 1
                return "".join(parts)
            if char == "\\":
                char = ANSI_ESCAPES.get(self._peek(1), self._peek(1))
                self.pos += 1
            parts.append(char)
            self.pos += 1
        raise ScanError("unclosed $' quote")

    def _expansions(self, until: str) -> str:
        """Read text where only \\, $ and ` are special, up to `until` or the end of the text."""
        special = re.compile(r"[\\$`" + until + "]")
        parts: list[str] = []
        while True:
            found = special.search(self.text, self.pos)
            if found is None:
                if until:
                    raise ScanError("unclosed double quote")
                parts.append(self.text[self.pos:])
                self.pos = len(self.text)
                return "".join(parts)
            parts.append(self.text[self.pos:found.start()])
            self.pos = found.start()
            char = found.group()
            if char == until:
                self.pos += 1
                return "".join(parts)
            if char == "\\":
                following = self._peek(1)
                if following and following in '\\$`"':
                    parts.append(following)
                elif following != "\n":
                    parts.append(char + following)
                self.pos += 2
            else:
                parts.append(self._expansion())

    def _expansion(self) -> str:
        """Read one $ or ` expansion, scanning any command inside it. Returns the raw text."""
        start = self.pos
        if self._peek() == "`":
            end = start + 1
            while (char := self.text[end:end + 1]) != "`":
                if not char:
                    raise ScanError("unclosed backtick")
                end += 2 if char == "\\" else 1
            self.pos = end + 1
            self._nested_text(re.sub(r"\\([\\$`])", r"\1", self.text[start + 1:end])).run()
        elif self._peek(1) == "(":
            if (end := self._arithmetic_end(start + 1)) is not None:
                self.pos += 1
                self._arithmetic(end)
            else:
                self.pos += 2
                self._group()
        elif self._peek(1) == "{":
            self.pos += 2
            self._parameter()
        else:
            self.pos += 1
        return self.text[start:self.pos]

    def _parameter(self) -> None:
        while char := self._peek():
            if char == "}":
                self.pos += 1
                return
            if char == "\\":
                self.pos += 2
            elif char == '"':
                self.pos += 1
                self._expansions(until='"')
            elif char in "$`":
                self._expansion()
            else:
                self.pos += 1
        raise ScanError("unclosed ${")

    def _arithmetic_end(self, start: int) -> int | None:
        """If ((...)) starts here, the position after it. ((a); (b)) is nested subshells, not this."""
        if not self.text.startswith("((", start):
            return None
        level = 0
        for i in range(start + 1, len(self.text)):
            level += {"(": 1, ")": -1}.get(self.text[i], 0)
            if level == 0:
                return i + 2 if self.text.startswith(")", i + 1) else None
        return None

    def _arithmetic(self, end: int) -> None:
        inner = _Scanner(self.text[self.pos + 2:end - 2], self.depth, self.scope, self.out, self.ids)
        inner._expansions(until="")
        self.pos = end
