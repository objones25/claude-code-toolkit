#!/usr/bin/env python3
"""Write a repository's history as garden.json: one entry per file, followed across renames."""
# Contents: git (hardened subprocess), kind_of, read_log, reconcile (with HEAD), extract, main.
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

MAX_COMMITS = 20_000
MAX_FILES = 4_000
MAX_SUBJECT_CHARS = 120
TIMEOUT_S = 120

# The repository's own config is untrusted. These override every key that would make the commands
# used here run a program or reshape their output; log also gets --no-ext-diff and --no-textconv.
SAFE_CONFIG = ("core.fsmonitor=false", "core.hooksPath=/dev/null", "log.showSignature=false", "log.showRoot=true",
               "diff.orderFile=/dev/null", "core.quotepath=off")


class GitError(Exception):
    pass


class NotARepositoryError(GitError):
    pass


def git(repo, *args):
    # GIT_DIR and friends would override the repo argument. A partial clone would otherwise fetch a
    # missing object through whatever transport its config names, so no fetch and no protocol at all.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    command = ["git", "--no-pager", "-C", str(repo), *(a for c in SAFE_CONFIG for a in ("-c", c)), *args]
    try:
        return subprocess.run(command, capture_output=True, timeout=TIMEOUT_S, env=env)
    except subprocess.TimeoutExpired as err:
        raise GitError(f"git {args[0]} took longer than {TIMEOUT_S} s") from err
    except FileNotFoundError as err:
        raise GitError("git is not installed") from err


def kind_of(subject):
    s = subject.strip().lower()
    if s.startswith("revert"):
        return "revert"
    if re.match(r"(fix(es|ed)?|hotfix|bugfix)\b", s):
        return "fix"
    if re.match(r"(feat(\([^)]*\))?!?:|add(s|ed)?\b)", s):
        return "feat"
    if re.match(r"docs?(\([^)]*\))?!?:", s):
        return "docs"
    return "other"


def read_log(repo, max_commits):
    """Yield (sha, time_s, author, subject, merge, changes); changes is {path: [status, old_path, added, removed]}.

    A merge is diffed against each parent, and the entries are pooled.
    """
    run = git(repo, "log", "--date-order", "--reverse", "--raw", "--numstat", "-M", "-z", "--diff-merges=separate",
              "--no-show-signature", "--no-ext-diff", "--no-textconv", "--no-relative", "--encoding=UTF-8",
              f"--max-count={max_commits}", "--format=%x01%H%x00%at%x00%an%x00%P%x00%s")
    if run.returncode:
        raise GitError(f"git log failed: {run.stderr.decode(errors='replace').strip()}")
    tokens = iter(run.stdout.decode(errors="replace").split("\0"))
    commit = None
    for token in tokens:
        record = token.lstrip("\n")
        if record.startswith("\x01"):
            sha, time_s, author, parents, subject = record[1:], int(next(tokens)), next(tokens), next(tokens), next(tokens)
            if commit and commit[0] == sha:
                continue  # the same merge again, diffed against its next parent
            if commit:
                yield commit
            commit = (sha, time_s, author, subject, " " in parents, {})
        elif record.startswith(":"):
            status = record.split()[-1][0]
            old = next(tokens) if status in "RC" else None
            commit[5][next(tokens)] = [status, old, None, None]
        elif "\t" in record:
            added, removed, path = record.split("\t", 2)
            if not path:
                next(tokens)
                path = next(tokens)
            commit[5][path][2:] = [added, removed]
    if commit:
        yield commit


def reconcile(repo, plants, last, truncated):
    """Make the plants standing after the last commit exactly the files of HEAD."""
    run = git(repo, "ls-tree", "-r", "-z", "--full-tree", "--name-only", "HEAD")
    if run.returncode:
        raise GitError(f"git ls-tree failed: {run.stderr.decode(errors='replace').strip()}")
    missing = dict.fromkeys(run.stdout.decode(errors="replace").split("\0")[:-1])
    for plant in plants:
        if plant["deleted"] is None:
            if plant["path"] in missing:
                del missing[plant["path"]]
            else:
                plant["deleted"] = last
                plant["changes"].append([last, 0, 0, 1])
    felled = {p["path"]: p for p in plants if p["deleted"] is not None}
    for path in missing:
        # outside a truncated window nothing says when the file appeared, so it stands from the start
        index = 0 if truncated and path not in felled else last
        plant = felled.get(path)
        if plant is None:
            plant = {"path": path, "born": path, "created": index, "deleted": None, "changes": []}
            plants.append(plant)
        plant["deleted"] = None
        plant["changes"].append([index, 0, 0])


def extract(repo, max_commits=MAX_COMMITS, max_files=MAX_FILES):
    if max_commits < 1 or max_files < 1:
        raise ValueError("max_commits and max_files must be at least 1")
    if not Path(repo).is_dir() or git(repo, "rev-parse", "--git-dir").returncode:
        raise NotARepositoryError(f"{repo} is not a git repository")
    top = git(repo, "rev-parse", "--show-toplevel").stdout.decode().strip()
    data = {"version": 1, "repo": Path(top or Path(repo).resolve()).name, "authors": [], "commits": [],
            "files": [], "truncated": {"commits": False, "files": 0}}
    if git(repo, "rev-parse", "--verify", "-q", "HEAD").returncode:
        return data  # no commits yet
    total = int(git(repo, "rev-list", "--count", "HEAD").stdout)
    data["truncated"]["commits"] = total > max_commits

    authors, plants, live, renamed = {}, [], {}, {}
    for index, (sha, time_s, author, subject, merge, changes) in enumerate(read_log(repo, max_commits)):
        data["commits"].append({"sha": sha[:10], "date": time_s,
                                "author": authors.setdefault(author, len(authors)),
                                "subject": subject[:MAX_SUBJECT_CHARS], "kind": kind_of(subject)})
        for path, (status, old, added, removed) in changes.items():
            plant = live.get(path)
            if merge:
                # The work was counted on its branches; a merge only settles which files exist.
                there = plant is not None and plant["deleted"] is None
                source = live.get(old)
                renames = status == "R" and not there and source is not None and source["deleted"] is None
                if status == "D":
                    if not there:
                        continue
                elif there:
                    continue
                else:
                    status = "R" if renames else "A"
                    if renames or plant is not None:
                        added = removed = None  # an old plant coming back brings no new lines
            if status == "R":
                plant = live.pop(old, None) or live.get(renamed.get(old))
                renamed[old] = path
            elif plant is None and status != "A":
                # a parallel branch still editing the old name of a renamed file
                plant = live.get(renamed.get(path))
            if plant is None:
                plant = {"path": path, "born": path, "created": index, "deleted": None, "changes": []}
                plants.append(plant)
            if status in "RA":
                plant["path"] = path
                live[path] = plant
            else:
                live.setdefault(plant["path"], plant)
            if added == "-":
                plant["binary"] = True
            change = [index, 0 if added in (None, "-") else int(added),
                      0 if removed in (None, "-") else int(removed)]
            plant["deleted"] = index if status == "D" else None
            if status == "D":
                change.append(1)
            plant["changes"].append(change)

    if data["commits"]:
        reconcile(repo, plants, len(data["commits"]) - 1, data["truncated"]["commits"])
    if len(plants) > max_files:
        data["truncated"]["files"] = len(plants) - max_files
        keep = sorted(plants, key=lambda p: (-len(p["changes"]), p["path"]))[:max_files]
        kept = {id(p) for p in keep}
        plants = [p for p in plants if id(p) in kept]
    data["files"] = sorted(plants, key=lambda p: (p["path"], p["created"]))
    data["authors"] = list(authors)
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("-o", "--output", default=str(Path(__file__).parent / "data" / "garden.json"))
    parser.add_argument("--max-commits", type=int, default=MAX_COMMITS, help="keep the newest N commits")
    parser.add_argument("--max-files", type=int, default=MAX_FILES, help="keep the N most-changed files")
    args = parser.parse_args(argv)
    try:
        data = extract(args.repo, args.max_commits, args.max_files)
    except (GitError, ValueError) as err:
        print(f"extract: {err}", file=sys.stderr)
        return 2
    Path(args.output).parent.mkdir(exist_ok=True)
    Path(args.output).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{args.output}: {len(data['commits'])} commits, {len(data['files'])} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
