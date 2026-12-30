"""bash_guard's decisions. Commands are passed to it as text and never executed."""
from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path

import bash_guard
import pytest

# Run on branch feat/x. {main} is a second repo that is on main.
CASES = [
    ("bash -c 'git push --force origin main'", "deny"),
    ('sh -c "cat .env"', "deny"),
    ("env -i cat .env", "deny"),
    ("git switch main && git commit -m x", "deny"),
    ("gh pr create --body 'Step: run tests && git push -f origin main'", "allow"),
    ("git commit -m '-n flag now works'", "allow"),
    ("git push origin HEAD:main", "deny"),
    ("cat .env", "deny"),
    ("if true; then git push -f origin feat/x; fi", "deny"),
    ("for i in 1; do cat .env; done", "deny"),
    ("{ git push -f; }", "deny"),
    ("! cat .env", "deny"),
    ("timeout 5 git push -f", "deny"),
    ("sudo -u bob cat .env", "deny"),
    ("nice -n 5 cat .env", "deny"),
    ("echo x | xargs cat .env", "deny"),
    ("cat<.env", "deny"),
    ("cat < .env", "deny"),
    ('eval "git push -f"', "deny"),
    ('echo "$(git push -f)"', "deny"),
    ('git commit -m "a; cat .env"', "allow"),
    ('git commit -m "fix (cat .env) case"', "allow"),
    ("git show HEAD:.env", "deny"),
    ("cp .env /tmp/x", "deny"),
    ("git push origin +feat/x", "deny"),
    ("git push origin feat/x", "allow"),
    ("git commit -m ok", "allow"),
    ("git commit -F - <<EOF\ngit push -f\nEOF", "allow"),
    ("bash <<EOF\ngit push -f\nEOF", "deny"),
    ("git switch -c fix/y && git commit -m x", "allow"),
    ("git checkout main; git commit -m x", "deny"),
    ('git commit -am "x" -n', "deny"),
    ("git -c core.hooksPath=/dev/null commit -m x", "deny"),
    ("git push --force-with-lease origin feat/x", "deny"),
    ("git push origin :old", "deny"),
    ("grep -n .env .gitignore", "allow"),
    ("echo 'a && git push -f'", "allow"),
    ("cp .env.example .env", "allow"),
    ("git checkout -- tests/a.py && git commit -m x", "allow"),
    ("echo x#y && git push -f", "deny"),
    ("git status\ngit push -f", "deny"),
    ("echo '&&' git push -f", "allow"),
    ("echo '$(git push -f)'", "allow"),
    ("cd {main} && git commit -m x", "deny"),
]
assert len(CASES) == 44, "the spec's table has 44 rows"

MORE_CASES = [
    # folder and branch tracking
    ("(cd {main} && git pull); git commit -m x", "allow"),
    ("(cd {main} && git commit -m x)", "deny"),
    ("git -C {main} commit -m x", "deny"),
    ("git switch main; git -C {main} status; git push", "deny"),
    ("git switch -c fix/z && git checkout fix/z && git commit -m x", "allow"),
    ("git checkout nosuch && git commit -m x", "allow"),
    ("cd {main} && cd $(git rev-parse --show-toplevel) && git commit -m x", "deny"),
    ('cd "$T" && git init && git commit -m x', "allow"),
    ("git switch --detach main && git commit -m x", "allow"),
    ("git checkout main -- tests/a.py && git commit -m x", "allow"),
    ("git switch -qc fix/q main && git commit -m x", "allow"),
    # credential files
    ("git show HEAD:.env.example", "allow"),
    ("grep -A 3 .env .gitignore", "allow"),
    ("jq -e .env config.json", "allow"),
    ("scp -i ~/.ssh/deploy_rsa build.tgz host:", "allow"),
    ("git cat-file -p HEAD:.env", "deny"),
    ("cp -t /tmp .env", "deny"),
    ("cp a.txt .env", "allow"),
    ("scp .env host:/tmp", "deny"),
    ("grep -e KEY .env", "deny"),
    ("grep KEY .env", "deny"),
    ("grep -f .env notes.txt", "deny"),
    ("echo $(< .env)", "deny"),
    ("cat .env*", "deny"),
    ('cat "$HOME/.ssh/config"', "deny"),
    ("cat ${HOME}/.aws/config", "deny"),
    ("cat $HOMEPAGE/notes.txt", "allow"),
    # options whose value is not a file to read
    ("rsync -avz -e 'ssh -p 2222 -i ~/.ssh/id_ed25519' ./dist/ root@host:/workspace/", "allow"),
    ("rsync -e ~/.ssh/id_rsa_wrapper src/ host:/srv", "allow"),
    ("rsync --rsh='ssh -i ~/.ssh/id_ed25519' -a src/ host:/srv", "allow"),
    ("rsync -av --exclude .env --exclude .git ./ host:/srv/app", "allow"),
    ("rsync -av --exclude=.env --exclude='*.pem' ./ host:/srv/app", "allow"),
    ("rsync -av --exclude .git .env host:/srv/app", "deny"),
    ("jq -r --arg n foo '.[] | select(.name==$n) | .key' data.json", "allow"),
    ("jq --arg n foo . .env", "deny"),
    ("jq --rawfile secrets .env -n '$secrets'", "deny"),
    ("yq eval .data.key f.yaml", "allow"),
    ("rg -t py credentials src/", "allow"),
    ("rg -g '*.py' credentials src", "allow"),
    ("rg -g .env KEY", "deny"),
    ("grep -rn --include '*.py' credentials src", "allow"),
    ("grep -rn --include=.env KEY .", "deny"),
    ("grep -rn foo --exclude=.env .", "allow"),
    # skipped hooks
    ("git -c core.hookspath=/dev/null push origin feat/x", "deny"),
    ("git -c user.name=x commit -m x", "allow"),
    ("git commit --message '-n is a flag'", "allow"),
    ("git commit -nm x", "deny"),
    ("git commit --no-verify -m x", "deny"),
    # a deny anywhere in the line counts
    ("git push --force-with-lease origin feat/x && git push -f", "deny"),
]


def decision(command: str, cwd: Path) -> str:
    found = bash_guard.decide(command, str(cwd))
    return found[0] if found else "allow"


def install_hook(folder: Path, name: str = "pre-commit") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text("#!/bin/sh\nexit 0\n")
    (folder / name).chmod(0o755)


@pytest.mark.parametrize(("command", "expected"), CASES + MORE_CASES)
def test_decision(repo, main_repo, command, expected):
    install_hook(repo / ".git" / "hooks")
    assert decision(command.replace("{main}", str(main_repo)), repo) == expected


COMMIT_WITHOUT_HOOKS = "git -c core.hooksPath=/dev/null commit -m x -- tests/a.py"
PUSH_WITHOUT_HOOKS = "git -c core.hooksPath=/dev/null push origin feat/x"


@pytest.mark.parametrize("command", [COMMIT_WITHOUT_HOOKS, PUSH_WITHOUT_HOOKS])
def test_hooks_may_be_switched_off_where_there_are_none(repo, command):
    """Claude Code's /ship and /steward accept only this form of commit."""
    (repo / ".git" / "hooks").mkdir(exist_ok=True)
    (repo / ".git" / "hooks" / "pre-commit.sample").write_text("#!/bin/sh\n")
    assert decision(command, repo) == "allow"


@pytest.mark.parametrize("command", [COMMIT_WITHOUT_HOOKS, PUSH_WITHOUT_HOOKS])
@pytest.mark.parametrize("name", ["pre-commit", "pre-push"])
def test_an_installed_hook_may_not_be_switched_off(repo, command, name):
    install_hook(repo / ".git" / "hooks", name)
    assert decision(command, repo) == "deny"


def test_a_hook_in_a_configured_folder_may_not_be_switched_off(repo):
    install_hook(repo / ".husky")
    subprocess.run(["git", "-C", str(repo), "config", "core.hooksPath", ".husky"], check=True, timeout=30)
    assert decision(COMMIT_WITHOUT_HOOKS, repo) == "deny"
    assert decision(f"cd tests && {COMMIT_WITHOUT_HOOKS}", repo) == "deny"


def test_a_hook_seen_from_a_worktree_may_not_be_switched_off(repo, tmp_path):
    install_hook(repo / ".git" / "hooks")
    other = tmp_path / "other"
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "-b", "feat/z", str(other)], check=True, timeout=30)
    assert decision(COMMIT_WITHOUT_HOOKS, other) == "deny"


@pytest.mark.parametrize("command", [COMMIT_WITHOUT_HOOKS, "git -c core.hooksPath=/dev/null push origin main"])
def test_main_stays_protected_with_hooks_switched_off(main_repo, command):
    assert decision(command, main_repo) == "deny"


@pytest.mark.parametrize(("command", "expected"), [
    ("git switch main && cd tests && git commit -m x", "deny"),
    ("cd tests && git switch main && cd .. && git commit -m x", "deny"),
    ("cd {main} && git switch -c feat/y && cd tests && git commit -m x", "allow"),
    ("cd {main}/tests && git switch -c feat/y && cd .. && git add . && git commit -m x", "allow"),
])
def test_branch_switch_applies_to_the_whole_repo(repo, main_repo, command, expected):
    assert decision(command.replace("{main}", str(main_repo)), repo) == expected


def test_home_variable_is_followed_by_cd(repo, main_repo, monkeypatch):
    monkeypatch.setenv("HOME", str(main_repo.parent))
    assert decision('cd "$HOME/main-repo" && git commit -m x', repo) == "deny"


def test_first_commit_in_a_new_repo_is_allowed(tmp_path):
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True, timeout=30)
    assert decision("git commit -m first", tmp_path) == "allow"


def test_outside_a_repo_is_allowed(tmp_path):
    assert decision("git commit -m x", tmp_path) == "allow"


def test_unclosed_quote_is_still_checked(repo):
    assert decision('echo "a && git push -f', repo) == "deny"


def test_deep_nesting_is_denied_with_a_reason(repo):
    found = bash_guard.decide("echo $(" * 6 + "ls" + ")" * 6, str(repo))
    assert found is not None
    assert found[0] == "deny"
    assert "nested" in found[1]


def test_unexpected_error_lets_the_command_through(monkeypatch, capsys):
    def broken(command, cwd):
        raise RuntimeError("boom")

    monkeypatch.setattr(bash_guard, "decide", broken)
    monkeypatch.setattr("sys.stdin", io.StringIO('{"tool_input": {"command": "ls"}, "cwd": "/"}'))
    assert bash_guard.main() == 0
    out = capsys.readouterr()
    assert out.out == ""
    assert "RuntimeError: boom" in out.err


def test_malformed_event_lets_the_command_through(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert bash_guard.main() == 0
    assert capsys.readouterr().out == ""


def bash_event(command: str, cwd: Path) -> dict:
    return {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(cwd), "tool_input": {"command": command}}


def test_hook_output_for_a_denied_command(repo, run_hook):
    result = run_hook("bash_guard", bash_event("git push -f", repo))
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert result.returncode == 0
    assert output["hookEventName"] == "PreToolUse"
    assert output["permissionDecision"] == "deny"
    assert "tell the user" in output["permissionDecisionReason"]


def test_hook_says_nothing_about_an_allowed_command(repo, run_hook):
    result = run_hook("bash_guard", bash_event("git status", repo))
    assert (result.returncode, result.stdout) == (0, "")
