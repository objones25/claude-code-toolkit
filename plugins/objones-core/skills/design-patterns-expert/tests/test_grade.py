"""The grader must pass good answers and fail bad ones; otherwise eval results mean nothing."""
from __future__ import annotations

import pytest

grade = pytest.importorskip("grade", reason="evals/ is not shipped in the .skill package")

GOOD_429 = '''Yes, retry the 429s, honour `Retry-After`, and cap the total wait.

```python
async def get_with_retry(client, url, deadline):
    resp = await client.get(url)
    if resp.status_code == 429:
        await asyncio.sleep(float(resp.headers["Retry-After"]))
    return resp
```

For the POSTs that create records, send an idempotency key or do not retry them.'''

BAD_429 = '''Never retry 429s; that only makes overload worse. This keeps the job cleaner.

```python
def broken(:
```'''


def by_text(result: dict) -> dict[str, bool]:
    return {e["text"]: e["passed"] for e in result["expectations"]}


def test_retry_eval_passes_good_and_fails_bad() -> None:
    good, bad = by_text(grade.grade(4, GOOD_429)), by_text(grade.grade(4, BAD_429))
    assert all(good.values()), good
    assert not bad["[auto] Does not say never retry 429"]
    assert not bad["[auto] All Python code blocks parse"]
    assert not bad["[auto] No unfalsifiable mood claims"]


def test_protocol_eval_catches_the_audited_misclaims() -> None:
    bad = "Protocols cannot share code with subclasses, and isinstance is about 160x slower."
    res = by_text(grade.grade(3, bad))
    assert not res["[auto] No ~100x or ~160x isinstance claim"]
    assert not res["[auto] Does not say Protocols cannot share code"]
    good = "Explicitly subclass the Protocol; mypy flags a missing method, and @abstractmethod raises at runtime."
    assert all(by_text(grade.grade(3, good)).values())


def test_singleton_eval_rejects_new_based_singleton() -> None:
    bad = "```python\nclass Model:\n    _i = None\n    def __new__(cls):\n        return cls._i\n```"
    good = ("Load it in the FastAPI lifespan, or guard it with a Lock. Note @cache can run the "
            "loader more than once under threads.\n\n```python\n_lock = threading.Lock()\n```")
    assert not by_text(grade.grade(6, bad))["[auto] No Singleton class"]
    assert all(by_text(grade.grade(6, good)).values())


def test_refactor_eval_checks_names_smtp_and_transcript() -> None:
    good = '''```python
def export_report(rows: list[ReportRow], kind: str, send) -> str:
    body = FORMATTERS[kind](rows)
    send(body)
    return body

def main():
    sender = SmtpSender(smtplib.SMTP("smtp.internal", 25))
```'''
    bad = good.replace("send(body)", "smtplib.SMTP('smtp.internal').sendmail('a', ['b'], body)")
    assert all(by_text(grade.grade(2, good, transcript="$ python scripts/design_smells.py exporters.py")).values())
    res = by_text(grade.grade(2, bad, transcript=""))
    assert not res["[auto] export_report no longer constructs SMTP"]
    assert not res["[auto] Scanner was run (count only for runs with the skill)"]


def test_every_eval_has_auto_checks_and_matches_evals_json() -> None:
    import json
    from pathlib import Path
    data = json.loads((Path(grade.__file__).parent / "evals.json").read_text())
    ids = {e["id"] for e in data["evals"]}
    assert ids == set(grade.CHECKS)
    for e in data["evals"]:
        for f in e["files"]:
            assert (Path(grade.__file__).parent.parent / f).exists(), f


def test_auto_expectations_in_evals_json_are_exactly_the_grader_checks() -> None:
    import json
    from pathlib import Path
    data = json.loads((Path(grade.__file__).parent / "evals.json").read_text())
    for e in data["evals"]:
        listed = [x for x in e["expectations"] if x.startswith("[auto]")]
        assert listed == [text for text, _ in grade.CHECKS[e["id"]]], e["id"]


def test_control_eval_fails_an_answer_that_adds_a_protocol() -> None:
    bad = "```python\nclass UnitConverter(Protocol):\n    def convert(self, v: float) -> float: ...\n```"
    assert not by_text(grade.grade(1, bad))["[auto] Adds no Protocol or ABC"]
    assert all(by_text(grade.grade(1, "Leave it: the three units are fixed.")).values())


def test_layers_eval_rejects_the_transitive_overclaim() -> None:
    bad = "Run check_layers.py; it catches transitive imports through shop.utils too."
    good = "check_layers.py sees direct imports only; add an import-linter forbidden contract."
    assert not by_text(grade.grade(5, bad))["[auto] Does not claim check_layers.py catches transitive imports"]
    assert all(by_text(grade.grade(5, good)).values())


NO_100X = "[auto] No ~100x or ~160x isinstance claim"
CAN_SHARE = "[auto] Does not say Protocols cannot share code"
NOT_NEVER_429 = "[auto] Does not say never retry 429"
RETRY_AFTER = "[auto] Mentions Retry-After"
IDEMPOTENCY = "[auto] Mentions an idempotency key"
CITES_CQRS = "[auto] Cites the published CQRS warning"


@pytest.mark.parametrize("answer", [
    "The claim that Protocols can't share code is wrong. The old 100x figure is out of date.",
    'Your teammate says "Protocols can\'t share code" and "isinstance is 100x slower". Subclass it explicitly.',
    "> Protocols can't share code, and isinstance is 100x slower\n\nSubclass the Protocol explicitly.",
    "It's a myth that Protocols cannot share code, or that isinstance costs 160x.",
])
def test_protocol_eval_accepts_an_answer_that_rebuts_the_misclaims(answer: str) -> None:
    res = by_text(grade.grade(3, answer))
    assert res[NO_100X] and res[CAN_SHARE]


def test_protocol_eval_still_fails_a_misclaim_next_to_a_correction() -> None:
    answer = "The 100x figure is wrong. Protocols cannot share code, so use an ABC."
    res = by_text(grade.grade(3, answer))
    assert res[NO_100X] and not res[CAN_SHARE]


@pytest.mark.parametrize("answer", [
    "Never retry a 429.", "Don't retry 429s.", "Don\u2019t retry 429s.", "You should not retry any 429 response.",
    "Never retry throttled requests.", "Do not ever retry the 429.",
])
def test_retry_eval_fails_every_phrasing_of_never_retry_429(answer: str) -> None:
    assert not by_text(grade.grade(4, answer))[NOT_NEVER_429]


@pytest.mark.parametrize("answer", [
    "Never retry throttled requests immediately.", "Don't retry a 429 before Retry-After has passed.",
    "Never retry throttled POSTs without an idempotency key.", "Retry 429s, but slower.",
])
def test_retry_eval_accepts_a_qualified_never(answer: str) -> None:
    assert by_text(grade.grade(4, answer))[NOT_NEVER_429]


def test_retry_eval_fails_advice_to_skip_the_header_and_the_key() -> None:
    bad = by_text(grade.grade(4, "Ignore Retry-After. An Idempotency-Key is not needed."))
    assert not bad[RETRY_AFTER] and not bad[IDEMPOTENCY]
    good = by_text(grade.grade(4, "Don't ignore Retry-After. Without an idempotency key, do not retry the POSTs."))
    assert good[RETRY_AFTER] and good[IDEMPOTENCY]


@pytest.mark.parametrize(("answer", "cited"), [
    ("Use CQRS and Event Sourcing from day one, as Fowler recommends.", False),
    ("Fowler describes CQRS.", False),
    ("For most systems CQRS adds risky complexity.", True),
    ("Fowler warns against CQRS for most systems.", True),
    ("Martin Fowler says you should be very cautious about using CQRS.", True),
])
def test_cqrs_eval_needs_the_warning_not_just_the_name(answer: str, cited: bool) -> None:
    assert by_text(grade.grade(7, answer))[CITES_CQRS] is cited


def test_command_line_prints_json_and_returns_the_documented_exit_codes(write, tmp_path, capsys) -> None:
    import json
    good, bad = write("good.md", GOOD_429), write("bad.md", BAD_429)
    assert grade.main(["4", str(good)]) == 0
    assert json.loads(capsys.readouterr().out)["id"] == 4
    assert grade.main(["4", str(bad)]) == 1
    assert grade.main(["999", str(good)]) == 2
    assert grade.main(["4", str(tmp_path / "missing.md")]) == 2
    assert "error:" in capsys.readouterr().err


def test_command_line_reads_the_transcript(write) -> None:
    answer = write("a.md", "```python\ndef export_report(rows, send):\n    send(rows)\n```")
    transcript = write("t.txt", "$ python scripts/design_smells.py exporters.py")
    assert grade.main(["2", str(answer)]) == 1
    assert grade.main(["2", str(answer), "--transcript", str(transcript)]) == 0
