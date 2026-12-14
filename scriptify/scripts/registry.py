"""Find, run and maintain scripts for tasks that repeat.

Exit codes: `run` passes on the script's code (0 complete or planned, 1 error, 2 bad input, 3 drift, 4 partial)
or returns 5 when it refused to start the script. Every other command returns 0, or 2 with a reason on stderr.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path

import publish
import store
from contract import ExitCode
from publish import PublishError
from runner import Refused, run
from store import Entry, RegistryError, Status

FIND_RESULTS_MAX = 10
STOP_WORDS = frozenset({
    "a", "all", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from", "have", "how", "i",
    "in", "into", "is", "it", "its", "me", "my", "of", "on", "or", "our", "please", "run", "script", "that", "the",
    "them", "then", "these", "this", "to", "up", "use", "we", "with", "you", "your",
})


class BadInput(Exception):
    """The input given to `run` cannot be used."""


def _words(text: str) -> set[str]:
    words = set(re.findall(r"[a-z0-9]+", text.lower())) - STOP_WORDS
    return {word.removesuffix("s") if len(word) > 3 else word for word in words}


def find(entries: Iterable[Entry], text: str) -> list[Entry]:
    """Entries sharing words with the text, most shared words first. The agent judges whether one really fits."""
    wanted = _words(text)
    scored = [(len(wanted & _words(" ".join([entry.slug, entry.task, *entry.triggers]))), entry)
              for entry in entries if entry.status is not Status.RETIRED]
    ranked = sorted((pair for pair in scored if pair[0] > 0), key=lambda pair: (-pair[0], pair[1].slug))
    return [entry for _, entry in ranked]


def _read_input(source: str) -> dict:
    try:
        text = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
        data = json.loads(text)
    except OSError as error:
        raise BadInput(f"cannot read the input: {error}") from error
    except ValueError as error:
        raise BadInput(f"the input must be a JSON object: {error}") from error
    if not isinstance(data, dict):
        raise BadInput("the input must be a JSON object, like {\"name\": \"value\"}")
    return data


def _positive_int(text: str) -> int:
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("must be above 0")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="registry.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    finding = commands.add_parser("find", help="list scripts and candidates that share words with a task")
    finding.add_argument("text")

    running = commands.add_parser("run", help="run an active script and print its result as JSON")
    running.add_argument("slug")
    running.add_argument("--input", required=True, metavar="FILE", help="JSON object; - reads it from stdin")
    running.add_argument("--dry-run", action="store_true", help="report the plan and change nothing")

    candidate = commands.add_parser("candidate", help="record a task that was done once by hand")
    candidate.add_argument("slug")
    candidate.add_argument("--task", required=True)
    candidate.add_argument("--trigger", action="append", default=[])

    new = commands.add_parser("new", help="copy the templates into a new script folder")
    new.add_argument("slug")

    registering = commands.add_parser("register", help="test a script, make it active and commit it")
    registering.add_argument("slug")
    registering.add_argument("--task", help="one line, in the user's words; kept from the existing entry if omitted")
    registering.add_argument("--trigger", action="append", default=[])
    registering.add_argument("--timeout-s", type=_positive_int)
    inputs = registering.add_mutually_exclusive_group()
    inputs.add_argument("--input-name", action="append", metavar="NAME",
                        help="a key its input can hold, once for each, optional ones too; kept from the existing entry if omitted")
    inputs.add_argument("--no-inputs", action="store_true")
    effects = registering.add_mutually_exclusive_group(required=True)
    effects.add_argument("--side-effect", action="append", default=[], help="what it changes, like 'submits form'")
    effects.add_argument("--no-side-effects", action="store_true")

    saving = commands.add_parser("save", help="test and commit one patch")
    saving.add_argument("slug")
    saving.add_argument("-m", "--message", required=True)

    retiring = commands.add_parser("retire", help="stop offering a script")
    retiring.add_argument("slug")
    return parser


def _dispatch(args: argparse.Namespace, home: Path) -> int:
    match args.command:
        case "find":
            found = find(store.load(home).values(), args.text)[:FIND_RESULTS_MAX]
            print(json.dumps([{"slug": entry.slug, "task": entry.task, "status": entry.status.value,
                               "inputs": list(entry.inputs),
                               "side_effects": list(entry.side_effects)} for entry in found]))
        case "run":
            outcome = run(home, args.slug, _read_input(args.input), dry_run=args.dry_run)
            print(json.dumps(outcome.summary()))
            return int(outcome.code)
        case "candidate":
            entry = publish.candidate(home, args.slug, args.task, tuple(args.trigger))
            print(f"recorded {entry.slug} as a candidate")
        case "new":
            print(publish.new(home, args.slug))
        case "register":
            names = () if args.no_inputs else tuple(args.input_name) if args.input_name else None
            entry = publish.register(home, args.slug, task=args.task, triggers=tuple(args.trigger),
                                     side_effects=tuple(args.side_effect), inputs=names, timeout_s=args.timeout_s)
            print(f"{entry.slug} is active; inputs: {', '.join(entry.inputs) or 'none'}; side effects: {'; '.join(entry.side_effects) or 'none'}")
        case "save":
            print(f"committed {publish.save(home, args.slug, args.message)[:12]}")
        case "retire":
            print(f"retired {publish.retire(home, args.slug).slug}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return _dispatch(args, store.home())
    except Refused as error:
        print(f"registry.py: refused: {error}", file=sys.stderr)
        return int(ExitCode.REFUSED)
    except (BadInput, PublishError, RegistryError) as error:
        print(f"registry.py: {error}", file=sys.stderr)
        return int(ExitCode.BAD_INPUT)


if __name__ == "__main__":
    sys.exit(main())
