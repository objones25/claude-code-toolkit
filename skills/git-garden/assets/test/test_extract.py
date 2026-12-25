"""Contents: history following; bounds and CLI; hostile repository config; merges against HEAD."""
import itertools
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract  # noqa: E402


# every git command gets its own later second, so --date-order never has a tie to break
CLOCK = itertools.count(1_700_000_000, 60)


def git(repo, *args, author="Ann", stdin=None):
    when = f"{next(CLOCK)} +0000"
    return subprocess.run(
        ["git", "-C", str(repo), "-c", f"user.name={author}", "-c", "user.email=x@example.com",
         "-c", "commit.gpgsign=false", *args],
        check=True, capture_output=True, timeout=30, input=stdin,
        env={**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when},
    ).stdout


def commit(repo, message, author="Ann", **files):
    for name, body in files.items():
        path = repo / name.replace("__", "/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body if isinstance(body, bytes) else body.encode())
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message, "--allow-empty", author=author)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    return tmp_path


def by_path(data):
    return {f["path"]: f for f in data["files"]}


def test_rename_stays_one_plant(repo):
    commit(repo, "feat: start", **{"a.py": "1\n2\n3\n4\n5\n"})
    git(repo, "mv", "a.py", "b.py")
    commit(repo, "move it", **{"b.py": "1\n2\n3\n4\n5\n6\n"})
    commit(repo, "more", **{"b.py": "1\n2\n3\n4\n5\n6\n7\n"})
    data = extract.extract(repo)
    assert [f["path"] for f in data["files"]] == ["b.py"]
    plant = data["files"][0]
    assert plant["born"] == "a.py"
    assert plant["created"] == 0
    assert plant["changes"] == [[0, 5, 0], [1, 1, 0], [2, 1, 0]]


def test_delete_leaves_deleted_index_and_recreate_revives(repo):
    commit(repo, "one", **{"a.txt": "x\n"})
    git(repo, "rm", "-q", "a.txt")
    commit(repo, "two")
    assert extract.extract(repo)["files"][0]["deleted"] == 1
    commit(repo, "three", **{"a.txt": "y\n"})
    [plant] = extract.extract(repo)["files"]
    assert plant["deleted"] is None
    assert plant["changes"] == [[0, 1, 0], [1, 0, 1, 1], [2, 1, 0]]


def test_binary_file_has_no_line_counts(repo):
    commit(repo, "bin", **{"img.bin": b"\0\1\2\3"})
    [plant] = extract.extract(repo)["files"]
    assert plant["changes"] == [[0, 0, 0]]
    assert plant["binary"] is True


def test_merge_commit_listed_and_changes_counted_once(repo):
    commit(repo, "base", **{"a.py": "a\n"})
    git(repo, "checkout", "-q", "-b", "side")
    commit(repo, "side work", author="Bo", **{"b.py": "b\n"})
    git(repo, "checkout", "-q", "main")
    commit(repo, "main work", **{"c.py": "c\n"})
    git(repo, "merge", "-q", "--no-ff", "side", "-m", "Merge side")
    data = extract.extract(repo)
    assert len(data["commits"]) == 4
    assert data["commits"][-1]["subject"] == "Merge side"
    assert len(by_path(data)["b.py"]["changes"]) == 1
    assert sorted(data["authors"]) == ["Ann", "Bo"]


def test_edit_of_old_name_on_parallel_branch_follows_rename(repo):
    commit(repo, "base", **{"a.py": "1\n2\n3\n4\n5\n6\n7\n8\n"})
    git(repo, "checkout", "-q", "-b", "side")
    git(repo, "checkout", "-q", "main")
    git(repo, "mv", "a.py", "b.py")
    commit(repo, "rename")
    git(repo, "checkout", "-q", "side")
    commit(repo, "edit old name", **{"a.py": "1\n2\n3\n4\n5\n6\n7\n8\n9\n"})
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "side", "-m", "Merge side")
    assert [f["path"] for f in extract.extract(repo)["files"]] == ["b.py"]


def test_empty_repo(repo):
    data = extract.extract(repo)
    assert data["commits"] == [] and data["files"] == [] and data["authors"] == []


def test_non_repo_fails_with_specific_error(tmp_path):
    with pytest.raises(extract.NotARepositoryError):
        extract.extract(tmp_path)
    with pytest.raises(extract.NotARepositoryError):
        extract.extract(tmp_path / "missing")


def test_bounds_keep_newest_commits_and_busiest_files(repo):
    commit(repo, "one", **{"a.py": "1\n"})
    commit(repo, "two", **{"b.py": "1\n"})
    commit(repo, "three", **{"b.py": "2\n", "c.py": "1\n"})
    data = extract.extract(repo, max_commits=2)
    assert [c["subject"] for c in data["commits"]] == ["two", "three"]
    assert data["truncated"]["commits"] is True
    data = extract.extract(repo, max_files=1)
    assert [f["path"] for f in data["files"]] == ["b.py"]
    assert data["truncated"]["files"] == 2


@pytest.mark.parametrize("subject,kind", [
    ("fix: a thing", "fix"), ("fix(ui)!: a thing", "fix"), ("Fixes crash", "fix"),
    ('Revert "feat: x"', "revert"), ("revert: x", "revert"),
    ("feat: x", "feat"), ("Add thing", "feat"), ("docs: x", "docs"), ("docs(readme): x", "docs"),
    ("refine brain-map", "other"), ("prefix the keys", "other"),
])
def test_kind(subject, kind):
    assert extract.kind_of(subject) == kind


def test_cli_writes_compact_json(repo, tmp_path_factory):
    commit(repo, "fix: caf\u00e9", **{"dir__sp ace \u00e9.md": "x\n"})
    out = tmp_path_factory.mktemp("out") / "garden.json"
    script = Path(extract.__file__)
    run = subprocess.run([sys.executable, str(script), str(repo), "-o", str(out)],
                         capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    data = json.loads(out.read_text())
    assert data["files"][0]["path"] == "dir/sp ace \u00e9.md"
    assert data["commits"][0]["kind"] == "fix"
    assert len(data["commits"][0]["sha"]) == 10
    bad = subprocess.run([sys.executable, str(script), str(out.parent), "-o", str(out)],
                         capture_output=True, text=True, timeout=30)
    assert bad.returncode == 2 and "not a git repository" in bad.stderr


# ---- a repository must not be able to run programs through the extractor --------------------------

@pytest.fixture
def evil(tmp_path_factory):
    """A script that records that it ran, and the file it records in."""
    folder = tmp_path_factory.mktemp("evil")
    marker, script = folder / "ran", folder / "evil.sh"
    script.write_text(f'#!/bin/sh\necho "$@" >> "{marker}"\necho "gpg: fake signature" >&2\n')
    script.chmod(0o755)
    return script, marker


def sign_head(repo):
    raw = git(repo, "cat-file", "commit", "HEAD")
    head, message = raw.split(b"\n\n", 1)
    signature = b"gpgsig -----BEGIN PGP SIGNATURE-----\n \n abc\n -----END PGP SIGNATURE-----"
    signed = head + b"\n" + signature + b"\n\n" + message
    sha = git(repo, "hash-object", "-t", "commit", "-w", "--stdin", stdin=signed).decode().strip()
    git(repo, "update-ref", "HEAD", sha)


def test_signed_commit_with_show_signature_runs_nothing(repo, evil):
    script, marker = evil
    commit(repo, "one", **{"a.txt": "x\n"})
    sign_head(repo)
    git(repo, "config", "log.showSignature", "true")
    git(repo, "config", "gpg.program", str(script))
    data = extract.extract(repo)
    assert [f["path"] for f in data["files"]] == ["a.txt"]
    assert not marker.exists()


def test_hostile_config_runs_nothing_and_changes_nothing(repo, evil):
    script, marker = evil
    commit(repo, "one", **{"a.txt": "x\n", ".gitattributes": "*.txt diff=evil\n"})
    commit(repo, "two", **{"a.txt": "x\ny\n"})
    for key in ("core.fsmonitor", "core.pager", "diff.external", "diff.evil.command", "diff.evil.textconv",
                "core.alternateRefsCommand", "core.sshCommand", "gpg.program", "gpg.ssh.program"):
        git(repo, "config", key, str(script))
    for key, value in (("log.showSignature", "true"), ("log.showRoot", "false"), ("diff.orderFile", "/nonexistent"),
                       ("i18n.logOutputEncoding", "UTF-16"), ("diff.relative", "true")):
        git(repo, "config", key, value)
    marker.unlink(missing_ok=True)  # setting fsmonitor lets the fixture's own git commands run it
    data = extract.extract(repo)
    assert {f["path"]: f["changes"] for f in data["files"]}["a.txt"] == [[0, 1, 0], [1, 1, 0]]
    assert not marker.exists()


def test_missing_object_in_partial_clone_fetches_nothing(repo, evil):
    script, marker = evil
    commit(repo, "one", **{"a.txt": "unique blob\n"})
    blob = git(repo, "rev-parse", "HEAD:a.txt").decode().strip()
    for key, value in (("core.repositoryformatversion", "1"), ("extensions.partialClone", "origin"),
                       ("remote.origin.url", f"ext::{script}"), ("remote.origin.promisor", "true"),
                       ("protocol.ext.allow", "always")):
        git(repo, "config", key, value)
    (repo / ".git" / "objects" / blob[:2] / blob[2:]).unlink()
    with pytest.raises(extract.GitError):
        extract.extract(repo)
    assert not marker.exists()


def test_git_environment_does_not_override_the_repository(repo, tmp_path_factory, monkeypatch):
    other = tmp_path_factory.mktemp("other")
    git(other, "init", "-q", "-b", "main")
    commit(other, "theirs", **{"theirs.txt": "x\n"})
    commit(repo, "mine", **{"mine.txt": "x\n"})
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(other))
    assert [f["path"] for f in extract.extract(repo)["files"]] == ["mine.txt"]


# ---- merges: the last frame is HEAD ---------------------------------------------------------------

def standing(data, n=None):
    n = len(data["commits"]) if n is None else n
    out = []
    for f in data["files"]:
        seen = [c for c in f["changes"] if c[0] < n]
        if seen and len(seen[-1]) == 3:
            out.append(f["path"])
    return sorted(out)


def head_files(repo):
    return sorted(git(repo, "ls-tree", "-r", "-z", "--name-only", "HEAD").decode().rstrip("\0").split("\0"))


def forked(repo, side_files, main_files):
    commit(repo, "base", **{"base.txt": "b\n", "keep.txt": "k\n"})
    git(repo, "checkout", "-q", "-b", "side")
    side_files()
    git(repo, "checkout", "-q", "main")
    commit(repo, "main work", **main_files)


def test_file_dropped_by_an_ours_merge_is_not_left_standing(repo):
    forked(repo, lambda: commit(repo, "side", **{"ghost.txt": "g\n"}), {"c.txt": "c\n"})
    git(repo, "merge", "-q", "-s", "ours", "side", "-m", "ours")
    data = extract.extract(repo)
    assert standing(data) == head_files(repo) == ["base.txt", "c.txt", "keep.txt"]
    ghost = by_path(data)["ghost.txt"]
    assert ghost["deleted"] == len(data["commits"]) - 1


def test_file_kept_by_an_ours_merge_comes_back(repo):
    def side():
        git(repo, "rm", "-q", "keep.txt")
        commit(repo, "side deletes")

    forked(repo, side, {"c.txt": "c\n"})
    git(repo, "merge", "-q", "-s", "ours", "side", "-m", "ours")
    data = extract.extract(repo)
    assert standing(data) == head_files(repo)
    assert "keep.txt" in standing(data)
    assert sum(c[1] for c in by_path(data)["keep.txt"]["changes"]) == 1  # coming back adds no lines


def test_files_added_and_deleted_inside_a_merge_show_from_the_merge(repo):
    forked(repo, lambda: commit(repo, "side", **{"b.txt": "b\n"}), {"c.txt": "c\n"})
    git(repo, "merge", "-q", "--no-ff", "--no-commit", "side")
    git(repo, "rm", "-q", "keep.txt")
    commit(repo, "evil merge", **{"evil.txt": "1\n2\n"})
    commit(repo, "after", **{"c.txt": "c\nd\n"})
    data = extract.extract(repo)
    assert standing(data) == head_files(repo) == ["b.txt", "base.txt", "c.txt", "evil.txt"]
    merge = [c["subject"] for c in data["commits"]].index("evil merge")
    assert standing(data, merge + 1) == head_files(repo)
    assert by_path(data)["evil.txt"]["changes"] == [[merge, 2, 0]]
    assert len(by_path(data)["b.txt"]["changes"]) == 1


def test_last_frame_is_head_when_history_is_truncated(repo):
    commit(repo, "one", **{"old.txt": "1\n"})
    commit(repo, "two", **{"new.txt": "1\n"})
    commit(repo, "three", **{"new.txt": "2\n"})
    data = extract.extract(repo, max_commits=2)
    assert standing(data) == head_files(repo) == ["new.txt", "old.txt"]
    assert standing(data, 1) == ["new.txt", "old.txt"]
