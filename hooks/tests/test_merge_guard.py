"""merge_guard's decisions: agents may not merge, change main or weaken its protection. Nothing here is executed."""
from __future__ import annotations

import json

import bash_guard
import pytest

PR = "repos/o/r/pulls/5"
API = "https://api.github.com"

DENIED = [
    "gh pr merge 5 --squash",
    "gh pr merge --auto 5",
    "gh -R o/r pr merge 5",
    "gh pr -R o/r merge 5",
    "gh pr --repo=o/r merge 5",
    "gh -Ro/r pr merge 5",
    "gh pr merge 5 -R o/r",
    "cd x && gh pr merge",
    "GH_TOKEN=x gh pr merge 5",
    f"gh api -X PUT {PR}/merge",
    f"gh api -XPUT {PR}/merge",
    f"gh api --method=PUT /{PR}/merge -f merge_method=squash",
    f"gh api {PR}/merge --method put",
    f"gh api -iX PUT {API}/{PR}/merge",
    'gh api -X PUT "repos/$REPO/pulls/$N/merge"',
    "gh api -X PUT 'repos/{owner}/{repo}/pulls/5/merge'",
    # main moved without a pull request
    "gh api -X PATCH repos/o/r/git/refs/heads/main -f sha=abc",
    "gh api -X DELETE repos/o/r/git/refs/heads/master",
    "gh api repos/o/r/merges -f base=main -f head=feat/x",
    "gh api -X PUT repos/o/r/contents/a.txt -f message=x -f content=eA==",
    "gh api -X PUT repos/o/r/contents/a.txt -f branch=main -f content=eA==",
    "gh api -X PUT repos/o/r/contents/a.txt --input body.json",
    "gh api repos/o/r/merges --input - <<'X'\n{\"base\": \"main\", \"head\": \"x\"}\nX",
    "gh api repos/o/r/branches/main/rename -f new_name=old",
    # protection weakened
    "gh api -X PUT repos/o/r/rulesets/12 --input new.json",
    "gh api -X DELETE repos/o/r/rulesets/12",
    "gh api -X DELETE repos/o/r/branches/main/protection",
    "gh api -X DELETE repos/o/r/branches/main/protection/required_status_checks",
    # GraphQL
    "gh api graphql -f query='mutation { mergePullRequest(input: {pullRequestId: \"x\"}) { clientMutationId } }'",
    "gh api graphql -f query='mutation { enablePullRequestAutoMerge(input: {}) { clientMutationId } }'",
    "gh api graphql -f query='mutation { deleteRepositoryRuleset(input: {}) { clientMutationId } }'",
    "gh api graphql -f query='mutation { mergeBranch(input: {base: \"main\", head: \"x\"}) { clientMutationId } }'",
    "gh api graphql -f query='mutation($b: String!) { createCommitOnBranch(input: {branch: $b}) { clientMutationId } }' -f b=main",
    "gh api graphql -f query='mutation { updateRef(input: {refId: \"x\", oid: \"y\"}) { clientMutationId } }'",
    "gh api graphql -f query='mutation { updateRefs(input: {}) { clientMutationId } }'",
    "gh api graphql -f query='mutation { deleteRef(input: {refId: \"x\"}) { clientMutationId } }'",
    "gh api graphql --input - <<'X'\n{\"query\": \"mutation { mergePullRequest(input: {}) { clientMutationId } }\"}\nX",
    # curl
    f"curl -X POST {API}/graphql -d '{{\"query\": \"mutation {{ mergePullRequest(input: {{}}) {{ clientMutationId }} }}\"}}'",
    f"curl {API}/graphql --data-raw '{{\"query\": \"mutation {{ updateRef(input: {{}}) {{ clientMutationId }} }}\"}}'",
    f"curl -X PUT -H 'Authorization: Bearer x' {API}/{PR}/merge",
    f"curl -sXPUT {API}/{PR}/merge -d '{{}}'",
    f"curl --request PUT --url {API}/{PR}/merge",
    f"curl {API}/repos/o/r/merges -d '{{\"base\": \"main\", \"head\": \"x\"}}'",
]

ALLOWED = [
    "gh pr create --title 'Explain gh pr merge' --body 'gh api -X PUT repos/o/r/pulls/5/merge'",
    "gh pr view merge",
    "gh pr merge --help",
    "gh pr merge 5 --disable-auto",
    "gh pr checks 5",
    f"gh api {PR}/merge",
    f"gh api {PR}/files --paginate -q '.[].filename'",
    f"gh api -X PUT {PR}/update-branch",
    f"gh api {PR}/comments -f body='please merge to main'",
    "gh api repos/o/r/rulesets",
    "gh api repos/o/r/rulesets/12",
    "gh api repos/o/r/git/refs -f ref=refs/heads/claude/issue-1-a1 -f sha=abc",
    "gh api -X PATCH repos/o/r/git/refs/heads/feat/main -f sha=abc",
    "gh api repos/o/r/merges -f base=feat/x -f head=main",
    "gh api -X PUT repos/o/r/contents/a.txt -f branch=feat/x -f content=eA==",
    "gh api -X GET repos/o/r/contents/a.txt -f ref=main",
    "gh api -X PATCH repos/o/r -f description=x",
    "gh api graphql -f query='query { repository(owner: \"o\", name: \"r\") { mergeCommitAllowed } }'",
    "gh api graphql -f query='mutation { addComment(input: {body: \"updated the ref on main\"}) { clientMutationId } }'",
    f"curl {API}/graphql -d '{{\"query\": \"query {{ viewer {{ login }} }}\"}}'",
    "gh repo edit o/r --default-branch main",  # part of setting up a new repo
    "gh api repos/{owner}/{repo}/rulesets --method POST --input - <<'X'\n{\"name\": \"factory-gate\"}\nX",
    f"curl -s {API}/{PR}/merge",
    "curl -X PUT https://example.com/repos/o/r/pulls/5/merge",
    "echo gh pr merge 5",
]


@pytest.mark.parametrize("command", DENIED)
def test_denied(repo, command):
    found = bash_guard.decide(command, str(repo))
    assert found is not None, "allowed"
    assert found[0] == "deny"


@pytest.mark.parametrize("command", ALLOWED)
def test_allowed(repo, command):
    assert bash_guard.decide(command, str(repo)) is None


@pytest.mark.parametrize(("tool", "given", "denied"), [
    ("mcp__github__merge_pull_request", {"pullNumber": 5}, True),
    ("mcp__claude_ai_GitHub__merge_pull_request", {"pullNumber": 5}, True),
    ("mcp__github__push_files", {"branch": "main"}, True),
    ("mcp__github__create_or_update_file", {"branch": "refs/heads/main"}, True),
    ("mcp__github__delete_file", {}, True),
    ("mcp__github__push_files", {"branch": "feat/x"}, False),
    ("mcp__github__pull_request_read", {"pullNumber": 5}, False),
    ("mcp__drive__delete_file", {"id": "1"}, False),
])
def test_github_tools(run_hook, tool, given, denied):
    done = run_hook("merge_guard", {"tool_name": tool, "tool_input": given})
    assert done.returncode == 0, done.stderr
    if denied:
        assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    else:
        assert done.stdout == ""
