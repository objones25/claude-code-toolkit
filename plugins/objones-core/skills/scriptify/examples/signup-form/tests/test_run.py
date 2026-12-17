"""Tests for the signup script, against a local copy of the site. All names and addresses are made up."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import run
import yaml

sys.path.insert(0, str(Path(__file__).parent))
from fake_site import serve

PERSON = {"name": "Robin Vale", "email": "robin@example.org"}
ANSWERED = {**PERSON, "answers": {"q1": "A friend"}}


@pytest.fixture
def site():
    with serve() as running:
        yield running


@pytest.fixture
def call(site, tmp_path, monkeypatch, capsys):
    config = yaml.safe_load(run.CONFIG.read_text(encoding="utf-8"))
    local = tmp_path / "config.yaml"
    local.write_text(yaml.safe_dump({**config, "base_url": site.url}, sort_keys=False), encoding="utf-8")
    monkeypatch.setattr(run, "CONFIG", local)
    monkeypatch.setattr(run, "ACTION_TIMEOUT_MS", 2_000)
    monkeypatch.setenv("SCRIPTIFY_PROFILES", str(tmp_path / "profiles"))

    def invoke(data, *flags):
        source = tmp_path / "input.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        code = run.main(["--input", str(source), *flags])
        return code, json.loads(capsys.readouterr().out)
    return invoke


def test_dry_run_changes_nothing(call, site):  # REQUIRED
    code, output = call(ANSWERED, "--dry-run")
    assert (code, output["residue"]) == (0, [])
    assert [step["step"] for step in output["planned"]] == ["fill_name", "fill_email", "fill_q1", "submit"]
    assert site.submissions == []


def test_second_run_changes_nothing(call, site):  # REQUIRED
    assert call(ANSWERED)[0] == 0
    code, output = call(ANSWERED)
    assert (code, output["done"]) == (0, [])
    assert site.submissions == [{**PERSON, "q1": "A friend"}]


def test_drift_stops_before_any_action(call, site):  # REQUIRED
    site.email_field = "contact_email"
    code, output = call(ANSWERED)
    assert (code, output["drift"][0]["check"]) == (3, "field_email")
    assert site.submissions == []


def test_unknown_required_question_is_residue(call, site):
    code, output = call(PERSON)
    assert (code, site.submissions) == (4, [])
    [item] = output["residue"]
    assert (item["id"], item["kind"]) == ("q1", "unanswered_required_question")
    assert item["context"]["label"] == "How did you hear about us?"


def test_dry_run_already_reports_the_question(call):
    code, output = call(PERSON, "--dry-run")
    assert (code, [item["id"] for item in output["residue"]]) == (0, ["q1"])


def test_signed_out_page_is_drift(call, site):
    site.signed_in = False
    code, output = call(ANSWERED)
    assert (code, output["drift"][0]["check"]) == (3, "signed_in")
    assert site.submissions == []


@pytest.mark.parametrize("data", [{}, {"name": "Robin Vale"}, {"name": "", "email": "robin@example.org"}])
def test_missing_value_is_bad_input(call, data):
    assert call(data)[0] == 2


def test_answer_cannot_replace_an_input_field(call, site):
    assert call({**ANSWERED, "answers": {"q1": "A friend", "email": "other@example.org"}})[0] == 0
    assert site.submissions[0]["email"] == PERSON["email"]


def test_answer_to_a_question_that_is_not_on_the_form_is_bad_input(call, site):
    code, output = call({**PERSON, "answers": {"q1": "A friend", "q9": "typo"}})
    assert (code, site.submissions) == (2, [])
    assert "q9" in output["error"]


def test_signup_list_that_cannot_be_read_is_drift(call, site):
    assert call(ANSWERED)[0] == 0
    site.item_class = "entry"
    code, output = call(ANSWERED)
    assert (code, output["drift"][0]["check"]) == (3, "done_list")
    assert len(site.submissions) == 1


def test_signup_is_recognised_in_another_letter_case(call, site):
    site.lowercases_emails = True
    person = {**ANSWERED, "email": "Robin@Example.org"}
    assert [call(person)[0], call(person)[0]] == [0, 0]
    assert len(site.submissions) == 1


def test_signup_list_that_loads_late_is_waited_for(call, site):
    site.list_delay_ms = 300
    assert [call(ANSWERED)[0], call(ANSWERED)[0]] == [0, 0]
    assert len(site.submissions) == 1


def test_unnamed_required_questions_stay_separate(call, site):
    site.extra_fields = "<input required aria-label='First'><input required aria-label='Second'>"
    code, output = call(ANSWERED)
    assert (code, len(output["residue"])) == (4, 2)
