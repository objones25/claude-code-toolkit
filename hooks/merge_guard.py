#!/usr/bin/env python3
"""Keep merging, and changes to main, with the user.

Agents work under the user's own GitHub login, so GitHub can't refuse them. This denies the calls
that merge a pull request, move main without one, or weaken main's protection:
  - `gh pr merge`, and the same through `gh api`, GraphQL or curl
    (bash_guard.py calls check_github for every command)
  - GitHub's MCP tools, as its own PreToolUse hook
Creating a ruleset is allowed, since it only adds protection.

Known gaps: a request body read from a file where the branch can't be told (denied for file writes and
branch merges, missed in GraphQL), a default branch not named main or master, scripts and other HTTP clients.
"""
from __future__ import annotations

import json
import os
import re
import sys

from shell_scan import Command

PROTECTED_BRANCHES = {"main", "master"}
MERGE = "Merging is the user's decision. Leave the pull request open and tell the user that it is ready."
MOVE = "Changing main directly is blocked. Push a feature branch and open a pull request."
WEAKEN = "Changing what protects main is the user's decision. Show the user the exact command to run themselves."
NO_BRANCH = " If this targets a feature branch, name it in the command (-f branch=<name>) so that it can be checked."

GH_VALUE = set("FHXfpqt"), {"--cache", "--field", "--header", "--hostname", "--input", "--jq", "--method",
                            "--preview", "--raw-field", "--template"}
CURL_VALUE = set("AbCcDdEeFHhKmoPQrTtUuwXxYyz"), {"--data", "--data-ascii", "--data-binary", "--data-raw", "--header",
                                                  "--json", "--output", "--request", "--url", "--user"}
CURL_DATA = {"-d", "--data", "--data-ascii", "--data-binary", "--data-raw", "--json"}
GRAPHQL_MERGE = re.compile(r"\b(mergePullRequest|enablePullRequestAutoMerge|enqueuePullRequest)\b")
GRAPHQL_WEAKEN = re.compile(r"\b(update|delete)(RepositoryRuleset|BranchProtectionRule)\b")
# Denied for every branch: most name theirs by an opaque id, and a feature branch can be pushed with git.
GRAPHQL_MOVE = re.compile(r"\b(mergeBranch|createCommitOnBranch|updateRefs?|deleteRef)\b")
# Routes that write to the branch named in the request body, and the field that names it.
BRANCH_FIELD = [(re.compile(r"/merges$"), "base"), (re.compile(r"/merge-upstream$"), "branch"),
                (re.compile(r"/contents/"), "branch")]

Options = list[tuple[str, str]]


def split_options(words: tuple[str, ...], spec: tuple[set[str], set[str]]) -> tuple[Options, list[str]]:
    """Options with their values, and the plain arguments."""
    letters, long_names = spec
    options: Options = []
    plain: list[str] = []
    rest = iter(words)
    for word in rest:
        if word.startswith("--"):
            name, given, value = word.partition("=")
            options.append((name, value if given else next(rest, "") if name in long_names else ""))
        elif word.startswith("-") and len(word) > 1:
            for i, letter in enumerate(word[1:], start=2):
                if letter in letters:
                    options.append((f"-{letter}", word[i:].removeprefix("=") or next(rest, "")))
                    break
                options.append((f"-{letter}", ""))
        else:
            plain.append(word)
    return options, plain


def json_fields(text: str | None) -> dict[str, str]:
    try:
        body = json.loads(text or "")
    except ValueError:
        return {}
    return {k: v for k, v in body.items() if isinstance(v, str)} if isinstance(body, dict) else {}


def check_request(method: str, url: str, fields: dict[str, str]) -> str | None:
    """Why a GitHub REST call is denied, or None."""
    if method.upper() in {"GET", "HEAD"}:
        return None
    route = "/" + re.sub(r"^https?://[^/]+", "", url).split("?")[0].strip("/")
    if re.search(r"/pulls/[^/]+/merge$", route):
        return MERGE
    if re.search(r"/rulesets/[^/]+$|/branches/[^/]+/protection(/|$)", route):
        return WEAKEN
    named = re.search(r"/git/refs/heads/(.+)$|/branches/([^/]+)/rename$", route)
    if named and (named[1] or named[2]) in PROTECTED_BRANCHES:
        return MOVE
    for pattern, field in BRANCH_FIELD:
        if pattern.search(route):
            return check_branch(fields.get(field))
    return None


def check_branch(branch: str | None) -> str | None:
    if not branch:
        return MOVE + NO_BRANCH  # GitHub falls back to the default branch
    return MOVE if branch.removeprefix("refs/heads/") in PROTECTED_BRANCHES else None


def check_graphql(query: str) -> str | None:
    if GRAPHQL_MERGE.search(query):
        return MERGE
    if GRAPHQL_WEAKEN.search(query):
        return WEAKEN
    return MOVE if GRAPHQL_MOVE.search(query) else None


def check_gh(command: Command) -> str | None:
    words = list(command.words[1:])
    while words and words[0] in {"-R", "--repo"}:
        words = words[2:]
    if len(words) > 2 and words[1] in {"-R", "--repo"}:
        del words[1:3]
    if words[:2] == ["pr", "merge"]:
        return None if {"--help", "-h", "--disable-auto"} & set(words) else MERGE
    if words[:1] != ["api"]:
        return None
    options, plain = split_options(tuple(words[1:]), GH_VALUE)
    fields = json_fields(command.stdin)
    fields.update(v.split("=", 1) for name, v in options if name in {"-f", "-F", "--field", "--raw-field"} and "=" in v)
    if "graphql" in plain:
        return check_graphql(fields.get("query", ""))
    sends = bool(fields) or any(name == "--input" for name, _ in options)
    method = next((v for name, v in reversed(options) if name in {"-X", "--method"}), "POST" if sends else "GET")
    return check_request(method, plain[0], fields) if plain else None


def check_curl(command: Command) -> str | None:
    options, plain = split_options(command.words[1:], CURL_VALUE)
    urls = [u for u in plain + [v for name, v in options if name == "--url"] if re.match(r"(https?://)?api\.github\.com/", u)]
    data = [v for name, v in options if name in CURL_DATA]
    method = next((v for name, v in reversed(options) if name in {"-X", "--request"}), "POST" if data else "GET")
    fields = json_fields(data[0] if data else None)
    if any(u.split("?")[0].endswith("/graphql") for u in urls):
        return check_graphql(fields.get("query", ""))
    return next((reason for u in urls if (reason := check_request(method, u, fields))), None)


def check_github(command: Command) -> str | None:
    name = os.path.basename(command.words[0]) if command.words else ""
    return check_gh(command) if name == "gh" else check_curl(command) if name == "curl" else None


def check_tool(tool: str, given: dict[str, str]) -> str | None:
    """The same for a GitHub MCP tool, such as mcp__github__merge_pull_request."""
    server, _, action = tool.rpartition("__")
    if "github" not in server.lower():
        return None
    if action == "merge_pull_request":
        return MERGE
    return check_branch(given.get("branch")) if action in {"push_files", "create_or_update_file", "delete_file"} else None


def main() -> int:
    try:
        event = json.load(sys.stdin)
        reason = check_tool(event.get("tool_name") or "", event.get("tool_input") or {})
    except Exception as error:  # noqa: BLE001 - a bug here must not block every tool
        print(f"merge_guard: internal error, call allowed ({type(error).__name__}: {error})", file=sys.stderr)
        return 0
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
