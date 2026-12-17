"""Tests for the files people copy: assets/negative_space.py and assets/examples/after.py."""

from __future__ import annotations

import doctest
import random
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "assets"), str(ROOT / "assets" / "examples")]

import after  # noqa: E402  needs the path set above
import negative_space  # noqa: E402
from negative_space import (  # noqa: E402
    CheckFailed,
    bounded,
    check_finite,
    check_shape,
    expect,
    require,
    unreachable,
)

URL = "https://example.com"


def test_doctests_pass() -> None:
    result = doctest.testmod(negative_space, optionflags=doctest.ELLIPSIS)
    assert result.attempted > 0
    assert result.failed == 0


def test_require_and_unreachable() -> None:
    require(condition=True)
    with pytest.raises(CheckFailed, match=r"^broken$"):
        require(condition=False, message="broken")
    with pytest.raises(CheckFailed, match=r"^requirement failed$"):
        require(condition=False)
    with pytest.raises(CheckFailed, match=r"^no such state$"):
        unreachable("no such state")


def test_expect_rejects_only_none() -> None:
    assert expect(0) == 0
    assert expect("") == ""
    with pytest.raises(CheckFailed, match=r"^expected a value, got None$"):
        expect(None)


def test_bounded_allows_exactly_the_limit() -> None:
    assert list(bounded(range(3), 3)) == [0, 1, 2]
    assert list(bounded(range(1), 1)) == [0]
    with pytest.raises(CheckFailed, match=r"exceeded its bound of 3"):
        list(bounded(range(4), 3))
    with pytest.raises(CheckFailed, match=r"at least 1"):
        list(bounded(range(1), 0))


def test_check_shape_wildcards_names_and_sizes() -> None:
    array = SimpleNamespace(shape=(8, 3, 32, 32))
    assert check_shape(array, ("B", None, -1, "W")) == {"B": 8, "W": 32}
    with pytest.raises(CheckFailed, match=r"axis 1 expected 4, got 3"):
        check_shape(array, (8, 4, 32, 32))
    with pytest.raises(CheckFailed, match=r"dim 'H' is 3 elsewhere"):
        check_shape(array, ("B", "H", "H", "W"))
    with pytest.raises(CheckFailed, match=r"no .shape"):
        check_shape(object(), ("B",))


def test_check_finite_on_floats_and_arrays() -> None:
    np = pytest.importorskip("numpy")
    for good in (0.5, np.ones(2)):
        check_finite(good)
    for bad in (float("inf"), np.array([1.0, np.nan])):
        with pytest.raises(CheckFailed, match=r"not finite"):
            check_finite(bad)


@pytest.mark.parametrize("value", [0.1, 0.7, -0.3, 1e-300, 1e300])
def test_running_mean_accepts_constant_input(value: float) -> None:
    """The rolling total rounds, so a mean can land one step outside [min, max]."""
    assert after.running_mean([value] * 10, 3) == pytest.approx([value] * 10)


def test_running_mean_accepts_any_finite_input() -> None:
    rng = random.Random(0)  # noqa: S311  test data
    for _ in range(300):
        scale = 10.0 ** rng.randint(-6, 12)
        values = [rng.uniform(-1, 1) * scale for _ in range(rng.randint(1, 40))]
        window = rng.randint(1, 8)
        expected = [
            sum(values[max(0, i - window + 1) : i + 1]) / min(i + 1, window)
            for i in range(len(values))
        ]
        assert after.running_mean(values, window) == pytest.approx(expected, abs=scale * 1e-9)


@dataclass
class _Response:
    status: int
    body: bytes | None = b"ok"


class _Client:
    """Returns the given statuses in order and counts calls."""

    def __init__(self, *statuses: int) -> None:
        self.statuses = list(statuses)
        self.calls = 0

    def get(self, url: str) -> after.Response:
        assert url == URL
        status = self.statuses[self.calls]
        self.calls += 1
        return _Response(status)


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    recorded: list[float] = []
    monkeypatch.setattr("time.sleep", recorded.append)
    return recorded


@pytest.mark.parametrize("status", [408, 429, 503])
def test_fetch_retries_statuses_that_waiting_can_fix(status: int, sleeps: list[float]) -> None:
    client = _Client(status, 200)
    assert after.fetch_with_retry(client, URL) == b"ok"
    assert client.calls == 2
    assert len(sleeps) == 1


def test_fetch_gives_up_at_once_on_other_client_errors(sleeps: list[float]) -> None:
    client = _Client(404, 200)
    with pytest.raises(OSError, match=r"returned 404 on attempt 1"):
        after.fetch_with_retry(client, URL)
    assert client.calls == 1
    assert sleeps == []


def test_fetch_does_not_sleep_after_the_last_attempt(sleeps: list[float]) -> None:
    client = _Client(*[503] * after.MAX_RETRIES)
    with pytest.raises(TimeoutError, match=r"failed after 5 attempts"):
        after.fetch_with_retry(client, URL)
    assert client.calls == after.MAX_RETRIES
    assert len(sleeps) == after.MAX_RETRIES - 1


def test_threaded_example_in_skill_md_behaves_as_its_text_says() -> None:
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```python\n(.*?)```", text, re.DOTALL)
    source = next(b for b in blocks if "from negative_space import require" in b)
    assert source.count("require(") == 7
    namespace: dict[str, object] = {"random": random}
    exec(source, namespace)  # noqa: S102  our own file
    split = cast("Callable[[int, float], tuple[list[int], list[int]]]", namespace["split_indices"])
    with pytest.raises(CheckFailed, match=r"leaves an empty side"):
        split(5, 0.1)
    train, val = split(10, 0.8)
    assert sorted(train + val) == list(range(10))
