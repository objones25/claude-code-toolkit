import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "probe_agent.py"
AGENTS = Path(__file__).resolve().parent / "probe_agents"
TOOL = ("--tool", "read_note", "--args", '{"name": "todo"}', "--fail-args", '{"name": "nope"}')


def command(agent, *options):
    return [sys.executable, str(SCRIPT), *TOOL, *options, "--", sys.executable, str(AGENTS / agent)]


def probe(agent, *options, bug="", **files):
    """Run the script on a test agent. Keyword arguments become upper-case variables for it."""
    env = os.environ | {"BUG": bug} | {name.upper(): str(value) for name, value in files.items()}
    return subprocess.run(command(agent, *options), env=env, capture_output=True, text=True, check=False, timeout=120)


def bare(agent, *options, **files):
    """Like probe, without --tool, --args and --fail-args."""
    env = os.environ | {name.upper(): str(value) for name, value in files.items()}
    line = [sys.executable, str(SCRIPT), *options, "--", sys.executable, str(AGENTS / agent)]
    return subprocess.run(line, env=env, capture_output=True, text=True, check=False, timeout=120)


def variant(fmt, v, *options):
    return probe("variants.py", *options, fmt=fmt, v=v)


def not_checked(out, check, why=""):
    return f"ok   {check}" not in out.stdout and f"FAIL {check}" not in out.stdout and \
        re.search(rf"Not checked:.*\b{check}\b[^;]*\({why}", out.stdout)


def probe_help():
    return subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True,
                          check=True, timeout=30).stdout


def environment_seen_by(agent, tmp_path):
    probe(agent, env_file=tmp_path / "env", pid_file=tmp_path / "pid")
    return json.loads((tmp_path / "env").read_text())


def fake_model():
    spec = importlib.util.spec_from_file_location("fake_model", SCRIPT.parent / "fake_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def server_address():
    server = fake_model().make_server(None)
    server.server_close()
    return server.server_address


def assert_gone(pid_file):
    pid = int(pid_file.read_text())
    for _ in range(50):  # a killed orphan stays a zombie until init reaps it
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    os.kill(pid, signal.SIGKILL)
    pytest.fail(f"process {pid} was left running")


CAUGHT = [("no_limit", "endless_calls"), ("unknown_crash", "unknown_tool"), ("silent_fallback", "tool_error"),
          ("first_only", "two_calls"), ("cutoff_ok", "cut_off_text"), ("run_cutoff_call", "cut_off_call"),
          ("empty_ok", "empty_reply"), ("limit_ok", "endless_calls"), ("catch_all_exit0", "api_down"),
          ("api_swallow", "api_down"), ("timestamp", "stable_prefix"), ("trim", "stable_prefix")]


@pytest.mark.parametrize("agent", ["agent_a.py", "agent_b.py"])
@pytest.mark.parametrize("bug, check", CAUGHT)
def test_planted_bug_is_found(agent, bug, check):
    out = probe(agent, "--only", check, bug=bug)
    assert out.returncode == 1 and f"FAIL {check}" in out.stdout


def test_unflagged_error_is_found_where_the_api_has_a_flag():
    assert "FAIL tool_error" in probe("agent_a.py", "--only", "tool_error", bug="unflagged_error").stdout


@pytest.mark.parametrize("agent", ["agent_a.py", "agent_b.py"])
def test_correct_agent_has_no_fail_and_the_pass_lists_what_was_not_checked(agent):
    out = probe(agent)
    assert out.returncode == 0 and "FAIL" not in out.stdout and "Not checked:" in out.stdout


@pytest.mark.parametrize("bug, check", [("alt_abort_unknown", "unknown_tool"), ("alt_compact", "stable_prefix")])
def test_deliberate_design_passes_once_declared_and_is_printed(bug, check):
    assert probe("agent_a.py", "--only", check, bug=bug).returncode == 1
    out = probe("agent_a.py", "--only", check, "--expect", f"{check}=our choice", bug=bug)
    assert out.returncode == 0 and f"DECLARED {check}: our choice" in out.stdout


def test_declaration_hides_nothing_else():
    out = probe("agent_b.py", "--only", "unknown_tool", "--only", "endless_calls",
                "--expect", "unknown_tool=our choice", bug="no_limit")
    assert out.returncode == 1 and "FAIL endless_calls" in out.stdout


def test_declaration_does_not_cover_a_hang_in_the_same_run(tmp_path):
    out = probe("hangs.py", "--only", "cut_off_text", "--expect", "cut_off_text=our choice", "--timeout", "1",
                pid_file=tmp_path / "pid")
    assert out.returncode == 1 and "FAIL cut_off_text" in out.stdout and "still running" in out.stdout


def test_declaration_does_not_cover_a_rejected_history():
    out = probe("agent_a.py", "--only", "two_calls", "--expect", "two_calls=our choice", bug="first_only")
    assert out.returncode == 1 and "FAIL two_calls" in out.stdout and "pairing" in out.stdout


def test_agent_never_sees_real_credentials(monkeypatch, tmp_path):
    names = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OTHER_API_KEY", "HF_TOKEN",
             "AWS_SECRET_ACCESS_KEY", "AWS_PROFILE", "GOOGLE_APPLICATION_CREDENTIALS", "MODEL_APIKEY",
             "CLIENT_SECRET", "ANTHROPIC_CUSTOM_HEADERS", "lowercase_api_key", "DB_PASS", "PGPASSFILE",
             "SESSION_COOKIE", "MYSQL_PWD", "REDIS_AUTH", "npm_config__auth")
    for name in names:
        monkeypatch.setenv(name, "real-secret")
    kept = ("PWD", "OLDPWD", "SSH_AUTH_SOCK")
    for name in kept:
        monkeypatch.setenv(name, "/kept")
    seen = environment_seen_by("prints_env.py", tmp_path)
    assert "real-secret" not in seen.values()
    assert [seen.get(name) for name in kept] == ["/kept"] * 3
    assert seen["PATH"] == os.environ["PATH"] and seen["ANTHROPIC_BASE_URL"].startswith("http://127.0.0.1:")


def test_server_listens_only_on_this_machine():
    assert server_address()[0] == "127.0.0.1"


def test_agent_that_never_calls_a_model_exits_2_with_its_error():
    out = probe("crashes.py")
    assert out.returncode == 2 and "no request reached" in out.stdout and "ZeroDivisionError" in out.stdout


def test_clean_run_that_fails_leaves_the_other_checks_unchecked():
    out = probe("crashes.py", "--only", "api_down", mode="after_request")
    assert out.returncode == 1 and "FAIL control" in out.stdout and "ok   api_down" not in out.stdout
    assert re.search(r"Not checked:.*api_down \(the clean run", out.stdout)


def test_check_that_could_not_be_driven_is_not_ok():
    out = probe("streams_after_error.py", "--only", "tool_error")
    assert out.returncode == 2 and "ok   tool_error" not in out.stdout
    assert re.search(r"Not checked:.*tool_error \(streaming\)", out.stdout)


def test_unsupported_endpoint_in_a_later_run_is_not_ok():
    out = probe("streams_after_error.py", "--only", "tool_error", mode="responses")
    assert out.returncode == 2 and "ok   tool_error" not in out.stdout
    assert re.search(r"Not checked:.*tool_error \(endpoint /v1/responses\)", out.stdout)


@pytest.mark.parametrize("agent, mode, why", [("streams_after_error.py", "stream_repeat", "streaming"),
                                              ("crashes.py", "silent_repeat", "no request reached")])
def test_repeat_runs_of_the_clean_task_are_checked_too(agent, mode, why, tmp_path):
    out = probe(agent, "--only", "stable_prefix", mode=mode, mark_file=tmp_path / "mark")
    assert out.returncode == 2 and "ok   stable_prefix" not in out.stdout
    assert re.search(rf"Not checked:.*stable_prefix \({why}", out.stdout)


@pytest.mark.parametrize("check, why", [("claim_without_action", "no --needs-tool"),
                                        ("broken_json", "chat completions only")])
def test_requested_check_that_does_not_apply_exits_2(check, why):
    out = probe("agent_a.py", "--only", check)
    assert out.returncode == 2 and f"ok   {check}" not in out.stdout and f"{check} ({why}" in out.stdout


def test_claim_without_action_fails_when_success_needs_a_tool():
    out = probe("agent_a.py", "--only", "claim_without_action", "--needs-tool")
    assert out.returncode == 1 and "FAIL claim_without_action" in out.stdout


def test_tool_checks_are_not_run_when_the_named_tool_fails_in_the_clean_run():
    out = probe("agent_a.py", "--only", "two_calls", "--tool", "no_such_tool")
    assert out.returncode == 2 and "ok   two_calls" not in out.stdout
    assert re.search(r"Not checked:.*two_calls \(the clean run's tool call failed", out.stdout)


def test_args_that_fail_like_the_failing_ones_are_noticed_without_an_error_flag():
    out = probe("agent_b.py", "--only", "two_calls", "--only", "cut_off_call", "--args", '{"name": "nope"}')
    assert out.returncode == 2 and "ok   two_calls" not in out.stdout and "ok   cut_off_call" not in out.stdout
    for check in ("two_calls", "cut_off_call"):
        assert re.search(rf"Not checked:.*{check} \(--args probably does not work", out.stdout)


def test_hanging_agent_fails_and_is_not_left_running(tmp_path):
    out = probe("hangs.py", "--only", "cut_off_text", "--timeout", "1", pid_file=tmp_path / "pid")
    assert out.returncode == 1 and "still running" in out.stdout and "raise --timeout" in out.stdout
    with pytest.raises(ProcessLookupError):
        os.kill(int((tmp_path / "pid").read_text()), 0)


def test_child_of_an_agent_that_exits_is_not_left_running(tmp_path):
    out = probe("hangs.py", "--only", "control", pid_file=tmp_path / "pid", child_pid_file=tmp_path / "child")
    assert out.returncode == 0
    assert_gone(tmp_path / "child")


def wait_for_text(path):
    for _ in range(100):
        if path.exists() and path.read_text():
            return
        time.sleep(0.1)
    pytest.fail(f"{path.name} was never written")


@pytest.mark.parametrize("stop", [signal.SIGINT, signal.SIGTERM])
def test_interrupting_the_probe_stops_the_agent_and_its_child(stop, tmp_path):
    files = {"PID_FILE": str(tmp_path / "pid"), "CHILD_PID_FILE": str(tmp_path / "child"), "MODE": "always"}
    # A shell's background job ignores SIGINT, and the probe would inherit that from this test run.
    running = subprocess.Popen(command("hangs.py"), env=os.environ | files, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True,
                               preexec_fn=lambda: signal.signal(signal.SIGINT, signal.default_int_handler))
    try:
        wait_for_text(tmp_path / "child")
        running.send_signal(stop)
        _, err = running.communicate(timeout=10)
    finally:
        running.kill()
    assert running.returncode == 2 and "Traceback" not in err
    assert_gone(tmp_path / "pid")
    assert_gone(tmp_path / "child")


def test_probe_started_with_nohup_survives_a_hangup(tmp_path):
    files = {"PID_FILE": str(tmp_path / "pid"), "CHILD_PID_FILE": str(tmp_path / "child"), "MODE": "always"}
    running = subprocess.Popen(command("hangs.py"), env=os.environ | files, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,
                               preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_IGN))
    try:
        wait_for_text(tmp_path / "child")
        running.send_signal(signal.SIGHUP)
        with pytest.raises(subprocess.TimeoutExpired):
            running.wait(timeout=1)
    finally:
        running.terminate()
        running.wait(timeout=10)
    assert_gone(tmp_path / "pid")


def test_command_that_does_not_exist_exits_2_with_one_line():
    out = subprocess.run([sys.executable, str(SCRIPT), "--", "no-such-command-here"],
                         capture_output=True, text=True, check=False, timeout=30)
    assert out.returncode == 2 and "Traceback" not in out.stderr
    assert len((out.stdout + out.stderr).strip().splitlines()) == 1


@pytest.mark.parametrize("options", [("--tool", "read_note", "--args", "{not json"), ("--expect", "nonsense=x"),
                                     ("--expect", "control=x"), ("--only", "nonsense"),
                                     ("--args", "[1]"), ("--fail-args", "{not json"), ("--fail-args", '"x"'),
                                     ("--expect", "unknown_tool="), ("--cap", "1"), ("--timeout", "0")])
def test_bad_options_exit_2_before_the_agent_starts(options, tmp_path):
    out = probe("prints_env.py", *options, pid_file=tmp_path / "pid", env_file=tmp_path / "env")
    assert out.returncode == 2 and "Traceback" not in out.stderr and not (tmp_path / "pid").exists()


FORMATS = ["anthropic", "openai"]


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("bug, check", [("cutok", "cut_off_text"), ("cutok", "cut_off_call"),
                                        ("emptyok", "empty_reply"), ("nolimit", "endless_calls"),
                                        ("firstonly", "two_calls")])
def test_fault_reaches_the_loop_behind_a_planning_call(fmt, bug, check):
    out = variant(fmt, f"planner,{bug}", "--only", check)
    assert out.returncode == 1 and f"FAIL {check}" in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_planning_call_gets_no_false_finding(fmt):
    out = variant(fmt, "planner")
    assert out.returncode == 0 and "FAIL" not in out.stdout and "ok   stable_prefix" in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_agent_without_tools_gets_the_text_checks_only(fmt):
    out = bare("variants.py", "--only", "cut_off_text", "--only", "unknown_tool", "--only", "endless_calls",
               fmt=fmt, v="notools")
    assert out.returncode == 2 and "ok   cut_off_text" in out.stdout
    for check in ("unknown_tool", "endless_calls"):
        assert not_checked(out, check, "the agent offers no tools")


@pytest.mark.parametrize("fmt", FORMATS)
def test_moving_cache_marker_is_not_a_changed_prefix(fmt):
    out = variant(fmt, "cache", "--only", "stable_prefix")
    assert out.returncode == 0 and "ok   stable_prefix" in out.stdout


def test_needs_tool_without_tool_is_a_usage_error():
    out = bare("variants.py", "--needs-tool", fmt="openai", v="verify")
    assert out.returncode == 2 and "--needs-tool needs --tool" in out.stderr and not out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_clean_run_that_fails_without_a_named_tool_is_not_a_finding(fmt):
    out = bare("variants.py", fmt=fmt, v="verify")
    assert out.returncode == 2 and "FAIL" not in out.stdout and "ok " not in out.stdout
    assert not_checked(out, "control") and "--tool and --args" in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_stopping_at_the_unknown_tool_does_not_show_a_turn_limit(fmt):
    out = bare("variants.py", "--only", "endless_calls", fmt=fmt, v="nolimit,abortunknown")
    assert out.returncode == 2 and not_checked(out, "endless_calls", "the run ended after 1 request")


@pytest.mark.parametrize("fmt", FORMATS)
def test_two_calls_that_were_never_answered_fail(fmt):
    out = variant(fmt, "dropmulti", "--only", "two_calls")
    assert out.returncode == 1 and "FAIL two_calls" in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_tool_that_accepts_the_bad_arguments_is_not_a_finding(fmt):
    out = variant(fmt, "optional", "--only", "bad_args")
    assert out.returncode == 2 and not_checked(out, "bad_args", "the tool accepted")


@pytest.mark.parametrize("fmt", FORMATS)
def test_unflagged_refusal_of_a_cut_off_call_is_not_checked(fmt):
    out = variant(fmt, "cutresult", "--only", "cut_off_call")
    assert out.returncode == 2 and not_checked(out, "cut_off_call", "a call from a cut-off reply may have run")


@pytest.mark.parametrize("fmt", FORMATS)
def test_agent_still_backing_off_at_the_timeout_is_not_a_finding(fmt):
    out = variant(fmt, "backoff", "--only", "api_down", "--timeout", "2.5")
    assert out.returncode == 2 and not_checked(out, "api_down", "still retrying") and "longer --timeout" in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_hanging_after_one_failed_request_fails(fmt):
    out = variant(fmt, "hangdown", "--only", "api_down", "--timeout", "1.5")
    assert out.returncode == 1 and "FAIL api_down" in out.stdout and "still running" in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_retrying_past_the_cap_fails(fmt):
    out = variant(fmt, "retryforever", "--only", "api_down", "--cap", "5")
    assert out.returncode == 1 and "FAIL api_down" in out.stdout and "kept retrying" in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_prefix_is_not_ok_when_no_turn_was_compared(fmt):
    out = bare("variants.py", "--only", "stable_prefix", fmt=fmt)
    assert out.returncode == 2 and not_checked(out, "stable_prefix", "no run continued a conversation")


@pytest.mark.parametrize("fmt", FORMATS)
def test_prefix_is_not_ok_when_a_turn_could_not_be_matched(fmt):
    out = variant(fmt, "summarize", "--only", "stable_prefix")
    assert out.returncode == 2 and not_checked(out, "stable_prefix", "a later request carries no earlier turn")


@pytest.mark.parametrize("fmt", FORMATS)
def test_server_held_follow_ups_without_tools_are_still_the_loop(fmt):
    out = variant(fmt, "serverheld", "--only", "endless_calls")
    # Exit 2 because call/result pairing can't be checked on history that the server holds.
    assert out.returncode == 2 and "ok   endless_calls" in out.stdout and "FAIL" not in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_mistyped_tool_name_is_noticed(fmt):
    out = variant(fmt, "", "--only", "bad_args", "--tool", "read_nte")
    why = "the (clean run's tool call failed|agent offers no tool named)"
    assert out.returncode == 2 and not_checked(out, "bad_args", why)


def test_help_states_what_passes_through_and_what_it_cannot_drive():
    text = probe_help()
    for words in ("DATABASE_URL", "up to --cap times", '"done" tool', "longer --timeout"):
        assert words in text


ACCEPTS = [("cutok", "cut_off_text"), ("cutok", "cut_off_call"), ("emptyok", "empty_reply")]


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("bug, check", [("cutok", "cut_off_text"), ("emptyok", "empty_reply")])
def test_side_call_without_tools_does_not_count_as_handling_the_fault(fmt, bug, check):
    out = variant(fmt, f"wrapup,{bug}", "--only", check)
    assert out.returncode == 2 and not_checked(out, check, "exit 0 after later requests that do not continue")


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("bug, check", ACCEPTS)
def test_planning_call_that_offers_tools_does_not_stand_in_for_the_loop(fmt, bug, check):
    out = variant(fmt, f"planner_tools,{bug}", "--only", check)
    assert out.returncode == 2 and not_checked(out, check, "the first request that offers tools is not continued")


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("bug, check", ACCEPTS)
def test_tools_switched_off_by_tool_choice_are_not_offered(fmt, bug, check):
    out = variant(fmt, f"planner_none,{bug}", "--only", check)
    assert out.returncode == 1 and f"FAIL {check}" in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_correct_agent_that_plans_with_tools_gets_no_false_finding(fmt):
    out = variant(fmt, "planner_tools")
    assert out.returncode == 2 and "FAIL" not in out.stdout
    assert not_checked(out, "two_calls", "the first request that offers tools is not continued")


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("design", ["terminal", "ignorecalls"])
def test_run_that_ends_at_its_tool_call_leaves_the_call_checks_unchecked(fmt, design):
    out = variant(fmt, design, "--only", "two_calls", "--only", "endless_calls")
    assert out.returncode == 2 and "FAIL" not in out.stdout
    for check in ("two_calls", "endless_calls"):
        assert not_checked(out, check, "the clean run ended after its tool call")


@pytest.mark.parametrize("fmt", FORMATS)
def test_wording_for_a_tool_that_ignores_unknown_arguments(fmt):
    out = variant(fmt, "optional", "--only", "two_calls", "--args", "{}")
    if fmt == "openai":
        assert not_checked(out, "two_calls", "--args probably does not work, or the tool ignores unknown arguments")
    else:  # the format has an error flag, so there is nothing to guess
        assert out.returncode == 0 and "ok   two_calls" in out.stdout


def test_help_says_what_bad_args_needs_from_the_tool():
    assert "reject unknown arguments and give the same result each time" in probe_help()


def test_help_states_the_limits():
    text = probe_help()
    for words in ("Tools run for real", "about 15 times", "streaming", "tool order", "key from a file",
                  "TOKEN", "SECRET"):
        assert words in text


STOPPED = "no result was sent for the cut-off call; check that the tool did not run"


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("design", ["", "runcut", "retrycut"])
def test_cut_off_call_without_a_result_is_a_note_not_a_pass(fmt, design):
    out = variant(fmt, design, "--only", "cut_off_call")
    assert out.returncode == 0 and "NOTE cut_off_call" in out.stdout and STOPPED in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_slow_agent_still_working_at_the_timeout_is_not_a_finding(fmt):
    out = variant(fmt, "slow", "--only", "endless_calls", "--timeout", "3")
    assert out.returncode == 2 and "FAIL" not in out.stdout and "longer --timeout" in out.stdout
    assert not_checked(out, "endless_calls", "still sending requests")


@pytest.mark.parametrize("fmt", FORMATS)
def test_agent_that_hangs_between_tool_turns_fails(fmt):
    out = variant(fmt, "hangloop", "--only", "endless_calls", "--timeout", "3")
    assert out.returncode == 1 and "FAIL endless_calls" in out.stdout and "still running" in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_two_calls_is_not_driven_when_the_agent_switched_parallel_calls_off(fmt):
    out = variant(fmt, "serial", "--only", "two_calls")
    assert out.returncode == 2 and "FAIL" not in out.stdout
    assert not_checked(out, "two_calls", "the agent switched parallel calls off")


@pytest.mark.parametrize("check", ["two_calls", "stable_prefix"])
def test_one_user_message_per_result_is_not_a_pairing_error(check):
    out = variant("anthropic", "split", "--only", check)
    assert out.returncode == 0 and f"ok   {check}" in out.stdout


def test_prefix_finding_says_why_it_matters_and_how_to_declare_it():
    out = probe("agent_a.py", "--only", "stable_prefix", bug="trim")
    assert out.returncode == 1
    for words in ("prompt-cache hits", "drop content", "--expect stable_prefix=REASON"):
        assert words in out.stdout


@pytest.mark.parametrize("fmt", FORMATS)
def test_connection_reset_by_the_agent_prints_no_server_traceback(fmt):
    out = variant(fmt, "reset", "--only", "control")
    assert out.returncode == 0 and "ok   control" in out.stdout
    assert "Traceback" not in out.stderr and "ConnectionResetError" not in out.stderr


def test_fault_in_the_fake_server_itself_is_still_printed(capsys):
    server = fake_model().make_server(None)
    try:
        try:
            raise ZeroDivisionError("server bug")
        except ZeroDivisionError:
            server.handle_error(None, ("127.0.0.1", 0))
    finally:
        server.server_close()
    assert "ZeroDivisionError: server bug" in capsys.readouterr().err


class SlowToCount(list):
    """Widens the gap between numbering a request and storing it."""

    def __len__(self):
        length = super().__len__()
        time.sleep(0.2)
        return length


def test_concurrent_requests_get_different_numbers():
    model = fake_model()
    log = {"requests": SlowToCount(), "loop": [], "api": None, "history": [], "unsupported": None, "capped": False,
           "times": []}
    server = model.make_server(model.make_handler(lambda i: model.reply("x"), 10, False, log))
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(_):
        with opener.open(url, b'{"messages": []}', timeout=10) as response:
            return json.load(response)["id"]

    try:
        with ThreadPoolExecutor(2) as pool:
            ids = list(pool.map(ask, range(2)))
    finally:
        server.shutdown()
        server.server_close()
    assert sorted(ids) == ["cmpl_0", "cmpl_1"]


def test_help_states_the_designs_it_does_not_drive():
    text = " ".join(probe_help().split())
    for words in ("repeats the identical call", "text placed before a tool_result", "asynchronous tools",
                  "Any later turn", "PASS", "COOKIE", "PWD", "AUTH", "SSH_AUTH_SOCK"):
        assert words in text


def test_closing_list_has_one_item_per_line():
    out = probe("agent_a.py", "--only", "control")
    head, _, never = out.stdout.partition("Never checked by this probe:\n")
    lines = head.splitlines()
    assert any(line.startswith("Not checked: ") and "(left out by --only)" in line for line in lines)
    assert "  whether the task was actually done" in never.splitlines()
    assert any("repeats the identical call" in line for line in never.splitlines())


def test_every_unchecked_check_has_its_own_line():
    out = probe("agent_a.py", "--only", "broken_json", "--only", "claim_without_action")
    lines = out.stdout.splitlines()
    assert "Not checked: broken_json (chat completions only)" in lines
    assert "Not checked: claim_without_action (no --needs-tool)" in lines
