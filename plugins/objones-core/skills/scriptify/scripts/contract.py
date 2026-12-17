"""What a script may print and exit with. Anything else is an error, never a success."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from enum import IntEnum

LIST_FIELDS = ("done", "planned", "residue", "drift")
FIELDS = ("status", *LIST_FIELDS, "error")
RESIDUE_KEYS = ("id", "kind", "step", "reason", "context")
KIND_RE = re.compile(r"[a-z0-9]+(_[a-z0-9]+)*")  # kinds are logged, so they must be labels and not page text
KIND_LENGTH_MAX = 60
STDERR_LINES_MAX = 20


class ExitCode(IntEnum):
    OK = 0
    ERROR = 1
    BAD_INPUT = 2
    DRIFT = 3
    PARTIAL = 4
    REFUSED = 5


STATUS_BY_CODE = {ExitCode.ERROR: "error", ExitCode.BAD_INPUT: "error",
                  ExitCode.DRIFT: "drift", ExitCode.PARTIAL: "partial"}


class ContractError(Exception):
    """The script's output breaks the contract."""


@dataclass(frozen=True)
class Result:
    status: str
    done: list[dict] = field(default_factory=list)
    planned: list[dict] = field(default_factory=list)
    residue: list[dict] = field(default_factory=list)
    drift: list[dict] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _parse(stdout: str) -> Result:
    try:
        data = json.loads(stdout)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise ContractError("stdout must hold exactly one JSON object; send progress and debug messages to stderr")
    missing = [name for name in FIELDS if name not in data]
    if missing:
        raise ContractError(f"output is missing {', '.join(map(repr, missing))}")
    for name in LIST_FIELDS:
        if not isinstance(data[name], list) or not all(isinstance(item, dict) for item in data[name]):
            raise ContractError(f"{name!r} must be a list of objects")
    _check_residue(data["residue"])
    return Result(**{name: data[name] for name in FIELDS})


def _check_residue(items: list[dict]) -> None:
    seen = set()
    for item in items:
        missing = [key for key in RESIDUE_KEYS if key not in item]
        if missing:
            raise ContractError(f"a residue item is missing {', '.join(map(repr, missing))}")
        kind = item["kind"]
        if not isinstance(kind, str) or len(kind) > KIND_LENGTH_MAX or not KIND_RE.fullmatch(kind):
            raise ContractError(f"residue kind {kind!r} must be a short general label like unrecognized_field_type")
        if str(item["id"]) in seen:
            raise ContractError(f"residue id {item['id']!r} is used twice")
        seen.add(str(item["id"]))


def _check_consistent(code: ExitCode, result: Result, *, dry_run: bool) -> None:
    expected = STATUS_BY_CODE.get(code, "planned" if dry_run else "complete")
    if result.status != expected:
        raise ContractError(f"status {result.status!r} does not fit exit code {code.value}"
                            f"{' of a dry run' if dry_run else ''}: expected {expected!r}")
    if code is ExitCode.PARTIAL and dry_run:
        raise ContractError("a dry run must not return 'partial': report residue with status 'planned' and exit 0")
    if code is ExitCode.PARTIAL and not result.residue:
        raise ContractError("a partial run must list its residue")
    if code is ExitCode.OK and result.residue and not dry_run:
        raise ContractError("a complete run must not have residue; exit 4 with status 'partial'")
    if code is ExitCode.DRIFT and not result.drift:
        raise ContractError("a drift exit must list the failed checks in 'drift'")
    if result.done and (dry_run or code is ExitCode.DRIFT):
        raise ContractError("'done' must be empty after a dry run or drift, because neither may act")
    if result.done and code is ExitCode.BAD_INPUT:
        raise ContractError("'done' must be empty after bad input: check the input before acting, or exit 1")
    if code in (ExitCode.OK, ExitCode.PARTIAL):
        leftovers = {"drift": result.drift, "error": result.error, "planned": None if dry_run else result.planned}
        for name, value in leftovers.items():
            if value:
                raise ContractError(f"status {result.status!r} must not come with {name!r}: {value}")


def _tail(text: str) -> str:
    return "\n".join(text.strip().splitlines()[-STDERR_LINES_MAX:])


def interpret(*, stdout: str, stderr: str, returncode: int, dry_run: bool) -> tuple[ExitCode, Result]:
    """Turn what a script did into a checked result. Broken output becomes an error, not an exception."""
    if returncode not in (0, 1, 2, 3, 4):
        return ExitCode.ERROR, Result("error", error=f"script exited with unlisted code {returncode}\n{_tail(stderr)}")
    code = ExitCode(returncode)
    if code in (ExitCode.ERROR, ExitCode.BAD_INPUT) and not stdout.strip():
        # Exit 2 without JSON is argparse or uv failing, so the script is broken and the input is not to blame.
        return ExitCode.ERROR, Result("error", error=_tail(stderr) or f"script exited {returncode} and printed nothing")
    try:
        result = _parse(stdout)
        _check_consistent(code, result, dry_run=dry_run)
    except ContractError as error:
        details = "\n".join(filter(None, [f"contract broken: {error}", _tail(stderr), f"stdout was:\n{_tail(stdout)}"]))
        return ExitCode.ERROR, Result("error", error=details)
    return code, result
