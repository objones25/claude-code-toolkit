"""shell_scan turns shell text into the simple commands it would run."""
from __future__ import annotations

import time

import pytest
from shell_scan import MAX_DEPTH, DepthError, ScanError, rough_scan, scan

P = ("git", "push", "-f")


def words(text: str) -> list[tuple[str, ...]]:
    return [command.words for command in scan(text)]


@pytest.mark.parametrize(("text", "expected"), [
    # separators, quotes and comments
    ("git push -f", [P]),
    ("a && b || c; d | e & f", [("a",), ("b",), ("c",), ("d",), ("e",), ("f",)]),
    ("git status\ngit push -f", [("git", "status"), P]),
    ("git \\\n push -f", [P]),
    ("echo '&&' git push -f", [("echo", "&&", "git", "push", "-f")]),
    ("echo 'a && git push -f'", [("echo", "a && git push -f")]),
    ("echo a\\;b", [("echo", "a;b")]),
    ("echo $'it\\'s' && git push -f", [("echo", "it's"), P]),
    ("echo x#y && git push -f", [("echo", "x#y"), P]),
    ("ls # don't\ngit push -f", [("ls",), P]),
    ("echo '$(git push -f)'", [("echo", "$(git push -f)")]),
    # redirects, arithmetic and here-strings
    ("pytest 2>&1 | tail -5", [("pytest",), ("tail", "-5")]),
    ("make &>out.log; git push -f", [("make",), P]),
    ("echo $((1<<2))\ngit push -f", [("echo", "$((1<<2))"), P]),
    ("cat <<< 'x'\ngit push -f", [("cat",), P]),
    # keywords, assignments and wrappers
    ("if true; then git push -f; else ls; fi", [("true",), P, ("ls",)]),
    ("for i in 1 2; do git push -f; done", [("for", "i", "in", "1", "2"), P]),
    ("while ! git push -f; do ls; done", [P, ("ls",)]),
    ("{ git push -f; }", [P]),
    ("GIT_TRACE=1 git push -f", [P]),
    ("sudo -u bob git push -f", [P]),
    ("env -i -u HOME A=1 git push -f", [P]),
    ("env -S 'git push -f'", [P]),
    ("timeout -k 5 10 git push -f", [P]),
    ("nice -n 5 nohup time git push -f", [P]),
    ("xargs -n 1 -I {} git push -f", [P]),
    # heredocs
    ("git commit -F - <<'EOF'\ngit push -f\nEOF\nls", [("git", "commit", "-F", "-"), ("ls",)]),
    ("cat <<A <<B\nx\nA\ngit push -f\nB\nls", [("cat",), ("ls",)]),
    ("cat <<EOF\ngit push -f", [("cat",)]),
])
def test_scan(text, expected):
    assert words(text) == expected


@pytest.mark.parametrize("text", [
    'echo "$(git push -f)"',
    "echo `git push -f`",
    'echo "a $(echo "$(git push -f)")"',
    "diff <(git push -f) x",
    "(git push -f)",
    "bash -c 'git push -f'",
    'bash -lc "git push -f"',
    "sudo sh -c 'git push -f'",
    'eval "git push -f"',
    "eval git push -f",
    "bash <<EOF\ngit push -f\nEOF",
    "cat <<EOF\n$(git push -f)\nEOF",
])
def test_finds_nested_commands(text):
    assert P in words(text)


@pytest.mark.parametrize(("text", "reads"), [
    ("cat<.env", (".env",)),
    ("cat < .env", (".env",)),
    ("cat 0<.env", (".env",)),
    ("cat > .env", ()),
])
def test_reads(text, reads):
    (command,) = scan(text)
    assert command.words == ("cat",)
    assert command.reads == reads


def test_subshell_gets_its_own_scope():
    cd, ls, pwd = scan("(cd a; ls); pwd")
    assert len(cd.scope) == 1
    assert cd.scope == ls.scope
    assert pwd.scope == ()


def test_sibling_subshells_have_different_scopes():
    first, second = scan("(cd a); (cd b)")
    assert first.scope != second.scope


def test_braces_share_the_outer_scope():
    assert [command.scope for command in scan("{ cd a; }; pwd")] == [(), ()]


@pytest.mark.parametrize("text", ['echo "a', "echo 'a"])
def test_unclosed_quote_raises_scan_error(text):
    with pytest.raises(ScanError):
        scan(text)


def test_nesting_limit():
    def nested(levels: int) -> str:
        return "echo $(" * levels + "ls" + ")" * levels

    assert ("ls",) in words(nested(MAX_DEPTH))
    with pytest.raises(DepthError):
        scan(nested(MAX_DEPTH + 1))


def test_large_heredoc_is_fast():
    text = "cat <<'EOF'\n" + "it's a line of text\n" * 25_000 + "EOF\ngit push -f"
    start = time.perf_counter()
    assert words(text) == [("cat",), P]
    assert time.perf_counter() - start < 1.0


def test_rough_scan_still_finds_commands():
    assert P in [command.words for command in rough_scan('echo "a && git push -f')]


@pytest.mark.parametrize("text", ["", "'", "<<", "$(", "\\", "\x00"])
def test_rough_scan_never_raises(text):
    assert isinstance(rough_scan(text), list)


@pytest.mark.parametrize(("text", "stdin", "expands"), [
    ("cat > f <<'E'\na $b\nE\nls", "a $b\n", False),
    ("cat > f <<E\na $b\nE", "a $b\n", True),
    ("cat <<'E' > f && ls\na\n\nb\nE", "a\n\nb\n", False),
    ("cat <<-'E'\n\ta\n\tE", "a\n", False),
    ("cat <<'E'\nE", "", False),
    ("cat <<'A' <<'B'\n1\nA\n2\nB", "2\n", False),  # the last redirect wins
    ("cat <<< 'x'", None, False),
    ("cat f", None, False),
])
def test_heredoc_text(text, stdin, expands):
    command = scan(text)[0]
    assert (command.stdin, command.stdin_expands) == (stdin, expands)


def test_heredoc_text_belongs_to_its_own_command():
    found = scan("a <<'A'; b; c <<'C'\n1\nA\n3\nC\nd")
    assert [(c.words[0], c.stdin) for c in found] == [("a", "1\n"), ("b", None), ("c", "3\n"), ("d", None)]


@pytest.mark.parametrize(("text", "writes"), [
    ("echo x > tests/test_a.py", ("tests/test_a.py",)),
    ("echo x >| a.py", ("a.py",)),
    ("make &> out.log", ("out.log",)),
    ("> a.py", ("a.py",)),
    ("cat > 'a b.py' <<'EOF'\nx > y\nEOF", ("a b.py",)),
    ("echo x >> a.py", ()),
    ("make 2>&1", ()),
])
def test_write_targets(text, writes):
    assert scan(text)[0].writes == writes
