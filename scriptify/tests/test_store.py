from __future__ import annotations

import multiprocessing
from pathlib import Path

import pytest
import store
from store import (
    Entry,
    Event,
    EventKind,
    RegistryError,
    Status,
    check_slug,
    compute_stats,
)

RUN, DRY_RUN, SAVED = EventKind.RUN, EventKind.DRY_RUN, EventKind.SAVED


def ev(kind, code=None, done=0, kinds=(), ts=0.0):
    return Event(ts=ts, kind=kind, exit_code=code, done_count=done,
                 residue_count=len(kinds), residue_kinds=tuple(kinds))


def entry(slug="weekly-grades", **overrides):
    fields = {"slug": slug, "task": "export grades", "triggers": ("grades",), "status": Status.ACTIVE}
    return Entry(**{**fields, **overrides})


def add_entry(home: Path, slug: str) -> None:
    with store.edit(home) as entries:
        entries[slug] = entry(slug)


@pytest.mark.parametrize("slug", ["../x", "a/b", "A", "", "-a", "a--b", "a\n"])
def test_rejects_slug_that_could_leave_the_folder(slug):
    with pytest.raises(RegistryError):
        check_slug(slug)


def test_accepts_hyphenated_slug():
    assert check_slug("weekly-grades-2") == "weekly-grades-2"


def test_home_defaults_to_claude_scripts(monkeypatch):
    monkeypatch.delenv("SCRIPTIFY_HOME")
    assert store.home() == Path.home() / ".claude" / "scripts"


def test_missing_registry_is_empty_and_creates_nothing(home):
    assert store.load(home) == {}
    assert not home.exists()


def test_entry_survives_a_round_trip(home):
    saved = entry(side_effects=("submits form",), timeout_s=30)
    with store.edit(home) as entries:
        entries[saved.slug] = saved
    assert store.load(home) == {saved.slug: saved}


def test_failed_edit_leaves_the_registry_unchanged(home):
    add_entry(home, "one")
    before = (home / "registry.json").read_bytes()
    with pytest.raises(ZeroDivisionError), store.edit(home) as entries:
        entries["two"] = entry("two")
        raise ZeroDivisionError
    assert (home / "registry.json").read_bytes() == before


def test_concurrent_edits_keep_every_entry(home):
    context = multiprocessing.get_context("spawn")
    slugs = [f"task-{n}" for n in range(4)]
    workers = [context.Process(target=add_entry, args=(home, slug)) for slug in slugs]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=30)
    assert sorted(store.load(home)) == slugs


@pytest.mark.parametrize("text", ["{", "[]", '{"x": {"task": 1}}', '{"../x": {}}'])
def test_corrupt_registry_raises_and_is_left_alone(home, text):
    home.mkdir()
    (home / "registry.json").write_text(text, encoding="utf-8")
    with pytest.raises(RegistryError):
        store.load(home)
    assert (home / "registry.json").read_text(encoding="utf-8") == text


def test_index_shows_entry_and_run_history(home):
    add_entry(home, "weekly-grades")
    store.append_event(home, "weekly-grades", ev(RUN, 4, 1, ["k"], ts=1797249600))
    add_entry(home, "other")
    row = next(line for line in (home / "INDEX.md").read_text(encoding="utf-8").splitlines() if "weekly-grades" in line)
    assert row == "| weekly-grades | export grades | grades | active | none | 2026-12-14 | 1 | 0 |"


def test_events_survive_a_round_trip(home):
    events = [ev(RUN, 4, 2, ["k"], ts=5.0), ev(SAVED, ts=6.0)]
    for event in events:
        store.append_event(home, "a", event)
    assert store.read_events(home, "a") == events


def test_no_log_means_no_events(home):
    assert store.read_events(home, "a") == []


def test_torn_last_log_line_is_skipped(home):
    store.append_event(home, "a", ev(RUN, 0))
    with (home / "a" / "runs.log").open("a", encoding="utf-8") as log:
        log.write('{"ts": 1')
    assert store.read_events(home, "a") == [ev(RUN, 0)]


def test_bad_middle_log_line_raises(home):
    store.append_event(home, "a", ev(RUN, 0))
    with (home / "a" / "runs.log").open("a", encoding="utf-8") as log:
        log.write("garbage\n")
    store.append_event(home, "a", ev(RUN, 0))
    with pytest.raises(RegistryError, match="line 2"):
        store.read_events(home, "a")


def test_three_drifts_in_a_row():
    assert compute_stats([ev(RUN, 3), ev(DRY_RUN, 3), ev(RUN, 3)]).consecutive_drift == 3


def test_successful_dry_run_neither_counts_nor_resets_drift():
    assert compute_stats([ev(RUN, 3), ev(DRY_RUN, 0), ev(RUN, 3)]).consecutive_drift == 2


def test_finished_run_resets_drift():
    assert compute_stats([ev(RUN, 3), ev(RUN, 0, done=2)]).consecutive_drift == 0


def test_error_between_drifts_breaks_the_row():
    assert compute_stats([ev(RUN, 3), ev(RUN, 1), ev(RUN, 3)]).consecutive_drift == 1


def test_saved_resets_drift_residue_and_kinds():
    stats = compute_stats([ev(RUN, 4, 1, ["k"])] * 3 + [ev(RUN, 3), ev(SAVED)])
    assert (stats.consecutive_drift, stats.mean_residue_share, stats.repeated_kinds) == (0, None, ())


def test_last_run_survives_saved():
    stats = compute_stats([ev(RUN, 4, 1, ["k"], ts=7.0), ev(SAVED, ts=9.0)])
    assert (stats.last_run, stats.last_residue_count) == (7.0, 1)


def test_share_needs_three_finished_runs():
    assert compute_stats([ev(RUN, 4, 1, ["a", "b"])] * 2).mean_residue_share is None
    assert compute_stats([ev(RUN, 4, 1, ["a", "b"])] * 3).mean_residue_share == pytest.approx(2 / 3)


def test_share_uses_only_the_last_three_finished_runs():
    events = [ev(RUN, 4, 0, ["a"]), *[ev(RUN, 0, 1)] * 2, ev(RUN, 1), ev(RUN, 0, 1)]
    assert compute_stats(events).mean_residue_share == 0


def test_run_with_no_steps_has_no_residue_share():
    assert compute_stats([ev(RUN, 0)] * 3).mean_residue_share == 0


def test_kind_repeated_within_one_run_is_not_a_repeat():
    assert compute_stats([ev(RUN, 4, 1, ["k", "k"])]).repeated_kinds == ()
    assert compute_stats([ev(RUN, 4, 1, ["k"])] * 2).repeated_kinds == ("k",)


def test_append_after_a_torn_line_keeps_the_log_readable(home):
    store.append_event(home, "a", ev(RUN, 0))
    with (home / "a" / "runs.log").open("a", encoding="utf-8") as log:
        log.write('{"ts": 1')
    store.append_event(home, "a", ev(RUN, 3))
    assert store.read_events(home, "a") == [ev(RUN, 0), ev(RUN, 3)]


def dry(input_hash, *kinds):
    return Event(ts=0.0, kind=DRY_RUN, input_hash=input_hash, exit_code=0,
                 residue_count=len(kinds), residue_kinds=kinds)


def test_kinds_seen_in_dry_runs_of_different_inputs_repeat():
    assert compute_stats([dry("a", "k"), dry("b", "k")]).repeated_kinds == ("k",)


def test_repeating_one_dry_run_is_not_a_repeat():
    assert compute_stats([dry("a", "k"), dry("a", "k")]).repeated_kinds == ()


def test_dry_run_and_its_real_run_count_once():
    real = Event(ts=0.0, kind=RUN, input_hash="a", exit_code=4, residue_count=1, residue_kinds=("k",))
    assert compute_stats([dry("a", "k"), real]).repeated_kinds == ()


def rejected(input_hash, kind=DRY_RUN):
    return Event(ts=0.0, kind=kind, input_hash=input_hash, exit_code=2)


def test_input_rejected_for_two_different_requests_is_worth_a_patch():
    assert compute_stats([rejected("a"), rejected("b", RUN)]).repeated_kinds == ("rejected_input",)


def test_one_input_rejected_twice_is_not_a_repeat():
    assert compute_stats([rejected("a"), rejected("a")]).repeated_kinds == ()


def test_saving_a_patch_clears_rejections():
    assert compute_stats([rejected("a"), rejected("b"), ev(SAVED), rejected("c")]).repeated_kinds == ()
