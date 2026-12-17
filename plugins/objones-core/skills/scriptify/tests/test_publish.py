from __future__ import annotations

import subprocess

import publish
import pytest
import store
from contract import ExitCode
from publish import REQUIRED_TESTS, PublishError
from store import EventKind, Status

PASSING = "def test_ok():\n    pass\n"
RUN = '# /// script\n# requires-python = ">=3.11"\n# dependencies = []\n# ///\nVALUE = 1\n'


def git(home, *args) -> str:
    return subprocess.run(["git", *args], cwd=home, check=True, capture_output=True, text=True).stdout


def write_script(home, slug="demo", *, tests=PASSING):
    folder = home / slug
    (folder / "tests").mkdir(parents=True)
    (folder / "run.py").write_text(RUN, encoding="utf-8")
    (folder / "tests" / "test_run.py").write_text(tests, encoding="utf-8")
    return folder


def register(home, slug="demo", **overrides):
    return publish.register(home, slug, **{"task": "demo task", "triggers": (), "inputs": ("lines",), "side_effects": (), **overrides})


def patch(folder, value=2):
    (folder / "run.py").write_text(RUN.replace("= 1", f"= {value}"), encoding="utf-8")
    (folder / "tests" / "test_new_case.py").write_text(PASSING, encoding="utf-8")


def test_new_copies_the_template(home):
    folder = publish.new(home, "demo")
    assert sorted(str(path.relative_to(folder)) for path in folder.rglob("*") if path.is_file()) == [
        "config.yaml", "run.py", "tests/test_run.py"]


def test_new_refuses_to_overwrite(home):
    folder = write_script(home)
    with pytest.raises(PublishError, match="exists"):
        publish.new(home, "demo")
    assert (folder / "run.py").read_text(encoding="utf-8") == RUN


def test_candidate_is_recorded_on_one_line(home):
    entry = publish.candidate(home, "demo", "rename\n scans", ("scans",))
    assert store.load(home) == {"demo": entry}
    assert (entry.status, entry.task) == (Status.CANDIDATE, "rename scans")


def test_second_candidate_says_to_write_the_script(home):
    publish.candidate(home, "demo", "rename scans", ())
    with pytest.raises(PublishError, match="done before"):
        publish.candidate(home, "demo", "rename scans", ())


def test_register_turns_a_candidate_active_and_keeps_its_description(home):
    publish.candidate(home, "demo", "rename scans", ("scans",))
    write_script(home)
    entry = register(home, task=None)
    assert (entry.status, entry.task, entry.triggers) == (Status.ACTIVE, "rename scans", ("scans",))
    assert store.load(home)["demo"] == entry


def test_register_commits_script_lockfile_and_registry(home):
    write_script(home)
    register(home)
    assert git(home, "ls-files").split() == [
        "demo/run.py", "demo/run.py.lock", "demo/tests/test_run.py", "registry.json"]
    assert git(home, "status", "--porcelain") == ""


def test_register_needs_a_task_when_there_is_no_candidate(home):
    write_script(home)
    with pytest.raises(PublishError, match="--task"):
        register(home, task=None)


def test_register_needs_a_script(home):
    with pytest.raises(PublishError, match="run.py"):
        register(home)


def test_register_refuses_failing_tests(home):
    publish.candidate(home, "demo", "x", ())
    write_script(home, tests="def test_bad():\n    assert 'left' == 'right'\n")
    with pytest.raises(PublishError, match="test_bad"):
        register(home)
    assert store.load(home)["demo"].status is Status.CANDIDATE
    assert git(home, "ls-files").split() == ["registry.json"]


@pytest.mark.parametrize("tests", ["", "import pytest\n@pytest.mark.skip\ndef test_skipped():\n    pass\n"])
def test_register_refuses_a_suite_where_nothing_passed(home, tests):
    write_script(home, tests=tests)
    with pytest.raises(PublishError, match="no test passed"):
        register(home)


@pytest.mark.parametrize("missing", REQUIRED_TESTS)
def test_register_names_the_missing_safety_test(home, missing):
    write_script(home, tests="".join(f"def {name}():\n    pass\n" for name in REQUIRED_TESTS if name != missing))
    with pytest.raises(PublishError, match=missing):
        register(home, side_effects=("submits form",))


def test_skipped_safety_test_does_not_count(home):
    tests = "import pytest\n" + "".join(f"def {name}():\n    pass\n" for name in REQUIRED_TESTS[1:])
    write_script(home, tests=f"{tests}@pytest.mark.skip\ndef {REQUIRED_TESTS[0]}():\n    pass\n")
    with pytest.raises(PublishError, match=REQUIRED_TESTS[0]):
        register(home, side_effects=("submits form",))


def test_register_revives_a_stale_script(home):
    folder = write_script(home)
    register(home)
    for _ in range(3):
        store.append_event(home, "demo", store.Event(ts=1.0, kind=EventKind.RUN, exit_code=ExitCode.DRIFT))
    with store.edit(home) as entries:
        entries["demo"] = store.Entry("demo", "demo task", (), Status.STALE)
    patch(folder)
    assert register(home, task=None).status is Status.ACTIVE
    assert store.compute_stats(store.read_events(home, "demo")).consecutive_drift == 0


def test_register_twice_without_changes_is_fine(home):
    write_script(home)
    register(home)
    assert register(home).status is Status.ACTIVE


def test_save_commits_and_resets_the_counts(home):
    folder = write_script(home)
    register(home)
    patch(folder)
    commit = publish.save(home, "demo", "fix: handle dotted numbers")
    assert git(home, "log", "-1", "--format=%H %s").strip() == f"{commit} fix: handle dotted numbers"
    assert store.read_events(home, "demo")[-1].kind is EventKind.SAVED


def test_save_refuses_code_change_without_a_test_change(home):
    folder = write_script(home)
    register(home)
    (folder / "config.yaml").write_text("a: 1\n", encoding="utf-8")
    with pytest.raises(PublishError, match="fixture or test"):
        publish.save(home, "demo", "fix: x")
    assert git(home, "rev-list", "--count", "HEAD").strip() == "1"


def test_save_refuses_failing_tests(home):
    folder = write_script(home)
    register(home)
    patch(folder)
    (folder / "tests" / "test_new_case.py").write_text("def test_bad():\n    assert False\n", encoding="utf-8")
    with pytest.raises(PublishError, match="test_bad"):
        publish.save(home, "demo", "fix: x")


def test_save_refuses_to_drop_a_safety_test(home):
    folder = write_script(home, tests="".join(f"def {name}():\n    pass\n" for name in REQUIRED_TESTS))
    register(home, side_effects=("submits form",))
    (folder / "tests" / "test_run.py").write_text(PASSING, encoding="utf-8")
    with pytest.raises(PublishError, match=REQUIRED_TESTS[0]):
        publish.save(home, "demo", "fix: x")


def test_save_with_nothing_changed_says_so(home):
    write_script(home)
    register(home)
    with pytest.raises(PublishError, match="nothing to save"):
        publish.save(home, "demo", "fix: x")


def test_save_refuses_a_stale_script(home):
    folder = write_script(home)
    register(home)
    with store.edit(home) as entries:
        entries["demo"] = store.Entry("demo", "demo task", (), Status.STALE)
    patch(folder)
    with pytest.raises(PublishError, match="register"):
        publish.save(home, "demo", "fix: x")


def test_save_commits_only_its_own_folder(home):
    folder = write_script(home)
    register(home)
    (home / "other").mkdir()
    (home / "other" / "draft.py").write_text("x = 1\n", encoding="utf-8")
    git(home, "add", "other")
    patch(folder)
    publish.save(home, "demo", "fix: x")
    assert git(home, "show", "--name-only", "--format=").split() == ["demo/run.py", "demo/tests/test_new_case.py"]
    assert git(home, "status", "--porcelain").strip() == "A  other/draft.py"


def test_reverting_a_save_restores_the_previous_script(home):
    folder = write_script(home)
    register(home)
    patch(folder)
    publish.save(home, "demo", "fix: x")
    git(home, "revert", "--no-edit", "HEAD")
    assert (folder / "run.py").read_text(encoding="utf-8") == RUN
    assert not (folder / "tests" / "test_new_case.py").exists()


def test_run_data_is_never_committed(home):
    folder = write_script(home)
    register(home)
    for name in ("last_result.json", ".run.lock"):
        (folder / name).write_text("private", encoding="utf-8")
    patch(folder)
    publish.save(home, "demo", "fix: x")
    tracked = git(home, "ls-files")
    assert not [name for name in ("runs.log", "last_result.json", "INDEX.md", ".run.lock", "registry.lock") if name in tracked]


def test_retire_keeps_the_entry(home):
    write_script(home)
    register(home)
    assert publish.retire(home, "demo").status is Status.RETIRED
    assert store.load(home)["demo"].status is Status.RETIRED


def test_retire_unknown_script_is_an_error(home):
    with pytest.raises(PublishError, match="nope"):
        publish.retire(home, "nope")


def test_run_data_stays_out_of_git_when_a_gitignore_already_exists(home):
    folder = write_script(home)
    (home / ".gitignore").write_text("*.pyc\n", encoding="utf-8")
    register(home)
    for name in ("last_result.json", ".run.lock", ".input.json"):
        (folder / name).write_text("private", encoding="utf-8")
    patch(folder)
    publish.save(home, "demo", "fix: x")
    assert set(git(home, "ls-files").split()) == {"demo/run.py", "demo/run.py.lock", "demo/tests/test_run.py",
                                                  "demo/tests/test_new_case.py", "registry.json"}
    assert (home / ".gitignore").read_text(encoding="utf-8") == "*.pyc\n"


def test_register_refuses_stray_data_in_the_script_folder(home):
    folder = write_script(home)
    (folder / "out.csv").write_text("a real person\n", encoding="utf-8")
    with pytest.raises(PublishError, match=r"out\.csv"):
        register(home)
    assert store.load(home) == {}


def test_save_refuses_stray_data_in_the_script_folder(home):
    folder = write_script(home)
    register(home)
    patch(folder)
    (folder / "sent.jsonl").write_text("a real person\n", encoding="utf-8")
    with pytest.raises(PublishError, match=r"sent\.jsonl"):
        publish.save(home, "demo", "fix: x")


def test_helper_modules_and_config_are_allowed(home):
    folder = write_script(home)
    (folder / "helpers").mkdir()
    (folder / "helpers" / "dates.py").write_text("", encoding="utf-8")
    (folder / "config.yaml").write_text("a: 1\n", encoding="utf-8")
    register(home)
    assert "demo/helpers/dates.py" in git(home, "ls-files")


@pytest.fixture
def failing_commits(home):
    def install():
        hook = home / ".git" / "hooks" / "pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
    return install


def test_failed_commit_leaves_register_undone(home, failing_commits):
    publish.candidate(home, "demo", "x", ())
    failing_commits()
    write_script(home)
    with pytest.raises(PublishError, match="commit"):
        register(home)
    assert store.load(home)["demo"].status is Status.CANDIDATE
    assert git(home, "diff", "--cached", "--name-only") == ""


def test_failed_first_commit_leaves_no_entry(home, failing_commits):
    write_script(home)
    publish.ensure_repo(home)
    failing_commits()
    with pytest.raises(PublishError, match="commit"):
        register(home)
    assert store.load(home) == {}
    assert git(home, "ls-files") == ""


def test_failed_commit_leaves_save_unstaged(home, failing_commits):
    folder = write_script(home)
    register(home)
    failing_commits()
    patch(folder)
    with pytest.raises(PublishError, match="commit"):
        publish.save(home, "demo", "fix: x")
    assert git(home, "diff", "--cached", "--name-only") == ""
    assert "VALUE = 2" in (folder / "run.py").read_text(encoding="utf-8")


def test_candidate_and_retire_are_committed(home):
    publish.candidate(home, "demo", "x", ())
    publish.retire(home, "demo")
    assert git(home, "status", "--porcelain") == ""
    assert git(home, "log", "--format=%s").splitlines() == ["retire demo", "record candidate demo"]


def test_save_works_when_the_folder_was_not_a_repository_yet(home):
    folder = write_script(home)
    with store.edit(home) as entries:
        entries["demo"] = store.Entry("demo", "x", (), Status.ACTIVE)
    patch(folder)
    publish.save(home, "demo", "fix: x")
    assert "demo/run.py" in git(home, "ls-files")


def test_text_that_cannot_be_written_is_refused(home):
    with pytest.raises(PublishError, match="UTF-8"):
        publish.candidate(home, "demo", "caf\udce9", ())
    assert store.load(home) == {}


def test_stale_hint_is_a_complete_command(home):
    write_script(home)
    register(home)
    publish.retire(home, "demo")
    with pytest.raises(PublishError, match="--no-side-effects"):
        publish.save(home, "demo", "fix: x")


def test_script_tests_run_without_the_active_environment(home):
    tests = "import sys\ndef test_clean():\n    assert 'yaml' not in sys.modules\n    import importlib.util\n"
    write_script(home, tests=f"{tests}    assert importlib.util.find_spec('yaml') is None\n")
    register(home)


def test_first_registration_needs_the_input_names(home):
    write_script(home)
    with pytest.raises(PublishError, match="--input-name"):
        register(home, inputs=None)
    assert store.load(home) == {}


def test_registering_again_keeps_the_input_names(home):
    write_script(home)
    register(home, inputs=("name", "email"))
    assert register(home, inputs=None).inputs == ("name", "email")


@pytest.mark.parametrize("name", ["", "two words", "a\nb", "answers"])
def test_unusable_input_name_is_refused(home, name):
    write_script(home)
    with pytest.raises(PublishError, match="input name"):
        register(home, inputs=(name,))
