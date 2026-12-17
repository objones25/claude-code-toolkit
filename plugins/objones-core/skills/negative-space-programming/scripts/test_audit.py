#!/usr/bin/env python3
"""Regression test for audit_negative_space.py. Runs under pytest or bare python:

    python scripts/test_audit.py
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from audit_negative_space import audit_file, main

CASES: list[tuple[str, str, str]] = [
    (
        "NSP001",
        """
def f(a, b):
    c = a + b
    d = c * 2
    return d
""",
        "function with no checks",
    ),
    (
        "NSP002",
        """
def f(x):
    require(x is not None, "x")
    require(x > 0, "x")
    assert (x > 0, "x must be positive")
    return x
""",
        "tuple assert never fires",
    ),
    (
        "NSP003",
        """
def f(queue):
    require(queue is not None, "queue")
    assert queue.pop() is not None
    return queue
""",
        "mutation inside a check",
    ),
    (
        "NSP004",
        """
def f(a, b):
    require(a > 0 and b > 0, "both positive")
    require(a != b, "distinct")
    return a + b
""",
        "compound check",
    ),
    (
        "NSP005",
        """
def f(client):
    require(client is not None, "client")
    require(hasattr(client, "get"), "client.get")
    while True:
        r = client.get()
        if r:
            return r
""",
        "unbounded while True",
    ),
    (
        "NSP006",
        """
def f(path):
    require(path, "path")
    require(isinstance(path, str), "path type")
    try:
        return open(path)
    except:
        raise
""",
        "bare except",
    ),
    (
        "NSP007",
        """
def f(path):
    require(path, "path")
    require(isinstance(path, str), "path type")
    try:
        return open(path)
    except OSError:
        pass
""",
        "swallowed exception",
    ),
    (
        "NSP005",
        """
import itertools

def f(source):
    require(source is not None, "source")
    require(callable(source), "source callable")
    for i in itertools.count():
        if source(i):
            return i
""",
        "for over itertools.count()",
    ),
    (
        "NSP005",
        """
def f(read):
    require(read is not None, "read")
    require(callable(read), "read callable")
    for chunk in iter(read, b""):
        print(chunk)
""",
        "for over iter(callable, sentinel)",
    ),
    (
        "NSP009",
        """
def f(x):
    require(x, "x")
    require(x > 0, "x positive")
    return x  # nsp: ignore NSP005
""",
        "suppression that matches nothing",
    ),
]

CLEAN = """
import logging

log = logging.getLogger(__name__)
MAX = 10


def split(n, frac):
    require(n >= 2, "n")
    require(0.0 < frac < 1.0, "frac")
    k = int(n * frac)
    require(1 <= k <= n - 1, "k")
    return list(range(k)), list(range(k, n))


def poll(source):
    require(source is not None, "source")
    for _ in bounded(range(MAX), MAX):
        try:
            item = source.next()
        except TimeoutError as exc:
            log.warning("poll timed out: %s", exc)
            continue
        if item is not None:
            return item
    require(True, "exhausted")
    return None


def event_loop(handler):
    require(handler is not None, "handler")
    require(callable(handler), "handler callable")
    while True:  # nsp: ignore NSP005
        handler()
"""


def run(source: str, *, strict: bool = False) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "sample.py"
        path.write_text(source, encoding="utf-8")
        return [f.code for f in audit_file(path, min_assertions=2, strict=strict)]


def test_each_code_fires() -> None:
    for code, source, label in CASES:
        codes = run(source)
        assert code in codes, f"{code} ({label}) did not fire; got {codes}"


def test_clean_source_has_no_findings() -> None:
    codes = run(CLEAN)
    assert codes == [], f"expected clean, got {codes}"


def test_strict_flags_plain_assert() -> None:
    source = "def f(x):\n    require(x, 'x')\n    assert x > 0\n    return x\n"
    assert "NSP008" not in run(source, strict=False)
    assert "NSP008" in run(source, strict=True)


def test_suppression_comment() -> None:
    source = (
        "def f(x):\n"
        "    require(x, 'x')\n"
        "    assert (x > 0, 'msg')  # nsp: ignore\n"
        "    return x\n"
    )
    assert "NSP002" not in run(source)


def test_marker_inside_string_is_not_a_suppression() -> None:
    source = 'def f(x):\n    require(x, "x")\n    assert (x, "# nsp: ignore")\n    return x\n'
    codes = run(source)
    assert "NSP002" in codes, f"string literal acted as a suppression: {codes}"


def test_bounded_for_loops_are_clean() -> None:
    source = (
        "import itertools\n"
        "def f(xs):\n"
        "    require(xs, 'xs')\n"
        "    require(len(xs) < 9, 'few')\n"
        "    for _ in itertools.repeat(None, 3):\n"
        "        pass\n"
        "    for _ in itertools.islice(itertools.count(), 5):\n"
        "        pass\n"
        "    return xs\n"
    )
    codes = run(source)
    assert codes == [], f"bounded for-loops flagged: {codes}"


def test_while_true_with_a_bound_is_clean() -> None:
    template = (
        "def f(g):\n"
        "    require(g, 'g')\n"
        "    require(g.x, 'x')\n"
        "    tries = 0\n"
        "    while True:\n"
        "        tries += 1\n"
        "{bound}"
        "        g.go()\n"
    )
    checks = ("        require(tries < 9, 'too many')\n",
              "        if tries > 9:\n            raise TimeoutError\n")
    for bound in checks:
        assert run(template.format(bound=bound)) == [], f"flagged: {bound}"
    assert run(template.format(bound="")) == ["NSP005"]


def test_repeat_is_unbounded_only_without_times() -> None:
    template = "import itertools\nfor _ in itertools.repeat({args}):\n    print(1)\n"
    assert run(template.format(args="None")) == ["NSP005"]
    assert run(template.format(args="None, times=3")) == []


def test_expect_counts_as_a_check() -> None:
    source = (
        "def f(d):\n"
        "    v = expect(d.get('k'), 'k')\n"
        "    w = expect(d.get('j'), 'j')\n"
        "    return v, w\n"
    )
    codes = run(source)
    assert "NSP001" not in codes, f"expect() not counted as a check: {codes}"


def test_auditor_survives_unusual_but_valid_shapes() -> None:
    source = (
        "@deco\n"
        "@deco\n"
        "def twice(x):\n"
        "    require(x, 'x')\n"
        "    require(x > 0, 'x positive')\n"
        "    'a string statement mid-body'\n"
        "    return x\n"
        "\n"
        "def only_a_loop(xs):\n"
        "    for x in xs:\n"
        "        print(x)\n"
    )
    codes = run(source)
    assert codes == ["NSP001"], f"expected only only_a_loop flagged, got {codes}"


def test_test_files_are_exempt_from_density() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "test_thing.py"
        path.write_text("def test_x():\n    y = 1\n    z = 2\n    print(y, z)\n", encoding="utf-8")
        assert audit_file(path, min_assertions=2, strict=True) == []


SWALLOWING_BODIES = ("pass", "...", "'ignored on purpose'", "return", "return None")
REPORTING_BODIES = ("raise", "log.warning('failed')", "return fallback(p)")
BARE_EXCEPT = "try:\n    x = 1\nexcept:\n    raise\n"


def _handler_source(body: str) -> str:
    return (
        "def f(p, log, fallback):\n"
        "    require(p, 'p')\n"
        "    require(p.x, 'x')\n"
        "    try:\n"
        "        return p.go()\n"
        "    except OSError:\n"
        f"        {body}\n"
    )


def test_handlers_that_do_nothing_are_flagged() -> None:
    for body in SWALLOWING_BODIES:
        assert run(_handler_source(body)) == ["NSP007"], f"missed a handler of `{body}`"


def test_handlers_that_do_something_are_clean() -> None:
    for body in REPORTING_BODIES:
        assert run(_handler_source(body)) == [], f"flagged a handler of `{body}`"


def _audit_bytes(source: bytes) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "sample.py"
        path.write_bytes(source)
        return [f.code for f in audit_file(path, min_assertions=2, strict=False)]


def test_files_are_decoded_the_way_python_decodes_them() -> None:
    latin = "# -*- coding: latin-1 -*-\nname = '\xe9'\n".encode("latin-1")
    assert _audit_bytes(latin) == []
    assert _audit_bytes(b"\xef\xbb\xbfx = 1\n") == [], "a byte-order mark is valid Python"


def test_undecodable_files_are_reported_not_raised() -> None:
    assert _audit_bytes(b"x = '\xe9'\n") == ["NSP000"], "not valid UTF-8"
    assert _audit_bytes(b"# coding: no-such-codec\n") == ["NSP000"], "unknown codec"


def _cli(*argv: str) -> tuple[int, str]:
    """Exit code and stdout of one command line."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            code = main(list(argv))
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
    return code, out.getvalue()


def test_cli_exit_codes_and_select() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        clean, bad = Path(tmp) / "clean.py", Path(tmp) / "bad.py"
        clean.write_text("x = 1\n", encoding="utf-8")
        bad.write_text(BARE_EXCEPT, encoding="utf-8")
        assert _cli(str(clean))[0] == 0
        assert _cli(str(bad))[0] == 1
        assert _cli(str(bad), "--select", "NSP006")[0] == 1
        assert _cli(str(bad), "--select", "NSP005")[0] == 0
        assert _cli(str(bad), "--select", "NSP999")[0] == 2
        assert _cli(str(bad), "--min-assertions", "-1")[0] == 2
        assert _cli(str(Path(tmp) / "missing.py"))[0] == 2


def test_cli_min_assertions_sets_the_threshold() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "one_check.py"
        path.write_text("def f(x):\n    require(x, 'x')\n    return x\n", encoding="utf-8")
        assert _cli(str(path))[0] == 1, "the default is 2"
        assert _cli(str(path), "--min-assertions", "1")[0] == 0


def test_cli_reports_counts() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "bad.py"
        path.write_text(BARE_EXCEPT * 2, encoding="utf-8")
        assert "1 file(s) scanned, 2 finding(s): NSP006=2" in _cli(str(path))[1]
        report = json.loads(_cli(str(path), "--json")[1])
        assert report["files_scanned"] == 1
        assert [(f["code"], f["line"]) for f in report["findings"]] == [
            ("NSP006", 3), ("NSP006", 7)]


def test_cli_select_never_hides_a_file_that_cannot_be_parsed() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "broken.py"
        path.write_text("def f(:\n", encoding="utf-8")
        code, out = _cli(str(path), "--select", "NSP006")
        assert code == 1, "a gate must not pass a file nobody checked"
        assert "NSP000" in out


def test_cli_scans_a_target_below_a_folder_named_like_a_build_dir() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "build" / "src"
        skipped = target / "venv"
        skipped.mkdir(parents=True)
        (target / "bad.py").write_text(BARE_EXCEPT, encoding="utf-8")
        (skipped / "vendored.py").write_text(BARE_EXCEPT, encoding="utf-8")
        code, out = _cli(str(target))
        assert code == 1
        assert "1 file(s) scanned" in out, "a venv inside the target is still skipped"


def test_cli_refuses_a_path_with_nothing_to_check() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        notes, clean = Path(tmp) / "notes.md", Path(tmp) / "clean.py"
        empty = Path(tmp) / "empty"
        empty.mkdir()
        notes.write_text("text\n", encoding="utf-8")
        clean.write_text("x = 1\n", encoding="utf-8")
        assert _cli(str(notes))[0] == 2
        assert _cli(str(empty))[0] == 2
        assert _cli(str(clean), str(empty))[0] == 2, "one good path must not hide a bad one"


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as exc:
                failures += 1
                print(f"FAIL {name}: {exc}")
    print(f"\n{failures} failure(s)")
    raise SystemExit(1 if failures else 0)
