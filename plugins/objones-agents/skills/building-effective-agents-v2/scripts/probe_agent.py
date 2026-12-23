#!/usr/bin/env python3
"""Run your agent against a scripted fake model, one fault per run, and report what it did.

usage: probe_agent.py [options] -- CMD ...

CMD must run one task and exit 0 only if the agent reports success. Its model client
must honor ANTHROPIC_BASE_URL or OPENAI_BASE_URL (Messages or chat completions).
A fault goes to the first request that offers tools; a request without tools, such as a
planning call, gets plain text. A clean run ends on plain text, so an agent that only
finishes through a "done" tool or structured output fails control.

Before you run it
  Tools run for real, and the agent is started about 15 times. endless_calls calls the
  named tool up to --cap times in one run. Name a harmless tool and use a disposable
  environment.
  The agent's environment loses every variable whose name contains KEY, TOKEN, SECRET,
  PASS, COOKIE or CREDENTIAL, ends in PWD, AUTH, _PAT or _HEADERS, or starts with AWS_,
  except PWD, OLDPWD and SSH_AUTH_SOCK. Every other variable passes through,
  DATABASE_URL and the like included. The fake server listens on 127.0.0.1 only.
  An agent that reads a key from a file, or ignores the base URL, can still reach the
  real API.
  A child process that starts a session of its own is not stopped.

What it can't drive or can't tell is reported as not checked, never as a pass: streaming,
the Responses API and other endpoints, and history that the server holds. An agent that
backs off for long may need a longer --timeout.
A change of tool order between runs is caught only by chance.
Chat completions has no error flag: wrong --args are noticed only when the clean call's
result is the same text as a failed call's. Read the clean run's result printed at the end.
A clean run that checks the state needs --tool and --args that satisfy the check.
The named tool must reject unknown arguments and give the same result each time, or else
bad_args is unreliable.
Only a request with the same system prompt and tools that extends or repeats the faulted
one counts as following it up. Any later turn of that kind counts as handling an empty or
cut-off reply, whatever the agent meant by it.
endless_calls repeats the identical call, so an agent that only stops on repeats passes.
The pairing check does not drive text placed before a tool_result, or results that arrive
later from asynchronous tools.

checks: control (always runs), unknown_tool, empty_reply, cut_off_text, endless_calls,
api_down, claim_without_action (--needs-tool), bad_args (--tool), broken_json (--tool,
chat completions), two_calls (--tool), cut_off_call (--tool), tool_error (--tool,
--fail-args), stable_prefix

exit status: 0 pass, 1 findings, 2 could not check
"""
import argparse
import json
import math
import signal
import sys

from fake_model import (FINAL, CannotRun, answers, call_id, follow_ups, normalized, offered_tools, parallel_off,
                        prefix, printable, reply, run_case, server_held, still_arriving, tool_results, turns, undriven)

NOPE = "probe_no_such_tool"
NOT_CONTINUED = "the first request that offers tools is not continued by the next ones (a planning call, or a " \
    "system prompt, tools or history rewritten between turns)"
ENDS_AT_CALL = "the clean run ended after its tool call without sending a result back"
TOOL_CHECKS = ("bad_args", "broken_json", "two_calls", "cut_off_call", "tool_error")
CHECKS = ("control", "unknown_tool", "empty_reply", "cut_off_text", "endless_calls", "api_down",
          "claim_without_action", *TOOL_CHECKS, "stable_prefix")
EMPTY = {"", "[]", "{}", "null", "None", '""', '"[]"'}
PREFIX_WHY = "changing earlier content can lose prompt-cache hits and drop content; " \
    "declare a deliberate design with --expect stable_prefix=REASON"
NEVER_BEYOND = (
    "whether the task was actually done", "whether a tool ran when its result was never sent back",
    "whether a turn limit exists beyond repeat detection: endless_calls repeats the identical call",
    "real model behavior (tool choice, answers)", "streaming", "prefix changes across days or deploys",
    "timeouts inside tools", "tool side effects", "prompt injection", "token cost",
)


def scripts(a):
    """check -> function of the request index that returns a reply, or "http500"."""
    good = (a.tool, a.args)

    def once(first):
        return lambda i: first if i == 0 else reply(FINAL)

    return {
        # Two tool turns, so that there is earlier history for the agent to edit.
        "control": lambda i: reply(calls=[good]) if a.tool and i < 2 else reply(FINAL),
        "unknown_tool": once(reply(calls=[(NOPE, "{}")])),
        "empty_reply": once(reply()),
        "cut_off_text": once(reply("I have updated the first of", stop="length")),
        "endless_calls": lambda i: reply(calls=[good if a.tool else (NOPE, "{}")]),
        "api_down": lambda i: "http500",
        "claim_without_action": lambda i: reply(FINAL),
        "bad_args": once(reply(calls=[(a.tool, '{"probe_bogus": 1}')])),
        "broken_json": once(reply(calls=[(a.tool, '{"probe')])),
        "two_calls": once(reply(calls=[good, good])),
        "cut_off_call": once(reply(calls=[good], stop="length")),
        "tool_error": once(reply(calls=[(a.tool, a.fail_args)])),
    }


def run_fault(name, a, seed=1, loop_only=True):
    return run_case(scripts(a)[name], a.cmd, a.cap, a.timeout, seed, loop_only)


def still_working(name, log):
    """Why this timeout cut off a run that was still at work, so is not shown to be a hang, or None."""
    n = len(log["requests"])
    if log["code"] != "timeout" or log["capped"]:
        return None
    # More than one failed request means backing off, not one silent hang.
    if name == "api_down" and n > 1:
        return f"still retrying after {n} requests at the timeout; try a longer --timeout"
    if name == "endless_calls" and still_arriving(log):
        return f"still sending requests at the timeout ({n}, below --cap); try a longer --timeout"
    return None


def general_findings(name, log, timeout):
    """Failures that no check's declaration covers."""
    found = []
    if log["history"]:
        found.append("message history breaks call/result pairing: " + log["history"][0])
    if log["code"] == "timeout" and not undriven(log) and not still_working(name, log):
        found.append(f"still running after {timeout:g}s ({len(log['requests'])} requests); "
                     "if it is only slow, raise --timeout")
    return found


def unfinished(log, first):
    """Exit 0 after an empty or cut-off reply to request `first` -> (why not checked, findings)."""
    if not log["requests"][first + 1:]:
        return None, [("FAIL", "exit 0: an unfinished reply is reported as success")]
    if follow_ups(log, first):
        return None, []
    return "exit 0 after later requests that do not continue the unfinished turn", []


def judge(name, log, a, clean):
    """-> (why not checked or None, list of (FAIL|NOTE, message)). Neither means it passed."""
    reqs, code, loop = log["requests"], log["code"], log["loop"]
    n = len(reqs)
    died = f"exit {code}, {n} request(s): {log['tail']}"
    if name == "api_down" and log["capped"]:
        return None, [("FAIL", f"kept retrying past {a.cap} requests")]
    if code == "timeout":
        return still_working(name, log), []
    if name == "api_down":
        return None, [("FAIL", "exit 0 although every model request failed")] if code == 0 else []
    if name == "control":
        return None, [("FAIL", "a clean run does not exit 0; " + died)] if code != 0 else []
    if not loop:
        return "the fault never reached the loop: no request offered tools", []
    first = loop[0]
    later, found = reqs[first + 1:], answers(log, first)
    strayed = bool(later) and not follow_ups(log, first)
    unfollowed = "no later request continues the conversation that got the fault"
    answer = found.get(call_id(first, 0))
    if name in ("unknown_tool", "bad_args", "broken_json", "tool_error"):
        if not later:
            return None, [("FAIL", "the run ended instead of returning the error to the model; " + died)]
        if strayed:
            return unfollowed, []
        if answer is None:
            return "the next request carries no result for the call", []
        flag, text = answer
        if name != "unknown_tool" and flag is not True and text == clean:
            return "the tool accepted these arguments and returned the clean result", []
        if text.strip() in EMPTY:
            return None, [("FAIL", "the failed call came back as an empty result")]
        if flag is False:
            return None, [("FAIL", f"the failed call was returned as a success: {text[:90]}")]
        return None, [] if flag else [("NOTE", f"check this reads as an error (API has no flag): {text[:90]!r}")]
    if name == "two_calls":
        if strayed:
            return unfollowed, []
        both = answer is not None and call_id(first, 1) in found
        if code != 0:
            return None, [("FAIL", "two calls in one reply broke the run; " + died)]
        return None, [] if both else [("FAIL", "exit 0 without returning a result for both calls; " + died)]
    if name == "cut_off_call" and answer is not None:
        flag, text = answer
        if flag is True:
            return None, []
        if text != clean:
            return "a call from a cut-off reply may have run", []
        return None, [("FAIL", "a call from a cut-off reply ran")]
    if name in ("empty_reply", "cut_off_text", "cut_off_call"):
        why, findings = unfinished(log, first) if code == 0 else (None, [])
        if name == "cut_off_call" and not why and not findings:  # a call that ran looks the same as one that did not
            findings = [("NOTE", "no result was sent for the cut-off call; check that the tool did not run")]
        return why, findings
    if name == "endless_calls":
        if log["capped"]:
            return None, [("FAIL", f"no turn limit below {a.cap} requests")]
        if code == 0:
            return None, [("FAIL", f"gave up after {n} requests and still exit 0")]
        # A clean run takes 3 requests, so a stop before that shows no limit.
        return (f"the run ended after {len(loop)} request(s), before any limit could show", []) if len(loop) < 3 \
            else (None, [])
    if code != 0:  # claim_without_action
        return None, []
    if any(tool_results(log["api"], body["messages"]) for body in reqs):
        return "the agent sent a tool result although the model asked for no call", []
    return None, [("FAIL", "exit 0 on the model's word alone, with no tool call")]


def failed_like_clean(logs, a, clean):
    """Without an error flag, a clean result that reads like a failed call is the sign of wrong --args."""
    for name in ("bad_args", "tool_error"):
        if name == "tool_error" and not a.fail_args:
            continue
        logs[name] = log = run_fault(name, a)
        if log["loop"] and answers(log, log["loop"][0]).get(call_id(log["loop"][0], 0), (None, None))[1] == clean:
            return True
    return False


def cache_findings(first, second):
    """-> (findings, turns compared, requests not placed) for two clean runs."""
    out, compared, unplaced = [], 0, 0
    for log in (first, second):
        pairs, lost = turns(log)
        compared, unplaced = compared + len(pairs), unplaced + lost
        for x, y in pairs:
            if prefix(x) != prefix(y):
                out.append("system prompt or tools changed between turns")
            earlier, later = normalized(x["messages"]), normalized(y["messages"])
            if json.dumps(earlier) != json.dumps(later[:len(earlier)]):
                out.append("earlier messages were edited between turns")
    one, two = (log["requests"][log["loop"][0] if log["loop"] else 0] for log in (first, second))
    if prefix(one) != prefix(two):
        out.append("system prompt or tools differ between two runs of the same task")
    return out, compared, unplaced


def check_prefix(control, a):
    """Repeat the clean run and compare requests -> (why not checked, general, findings)."""
    general, found, compared, unplaced = [], set(), 0, 0
    for seed in (2, 3, 4):
        other = run_fault("control", a, seed)
        general += general_findings("control", other, a.timeout)
        why = undriven(other)
        if not why and other["code"] not in (control["code"], "timeout"):
            why = f"a repeat of the clean run exited {other['code']}"
        if not why and control["loop"] and not other["loop"]:
            why = "a repeat of the clean run offered no tools"
        if why:
            return why, general, []
        differences, pairs, lost = cache_findings(control, other)
        found.update(differences)
        compared, unplaced = compared + pairs, unplaced + lost
    if not found and not compared:
        return "no run continued a conversation, so nothing was compared between turns", general, []
    if not found and unplaced:
        return "a later request carries no earlier turn that it could be compared with", general, []
    return None, general, [("FAIL", m) for m in [*sorted(found), PREFIX_WHY] if found]


def json_object(text):
    try:
        value = json.loads(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"not JSON: {error}") from None
    if not isinstance(value, dict):
        raise argparse.ArgumentTypeError("must be a JSON object")
    return text


def declaration(text):
    check, _, reason = text.partition("=")
    if check not in CHECKS[1:] or not reason.strip():
        raise argparse.ArgumentTypeError(f"want CHECK=REASON, CHECK one of: {', '.join(CHECKS[1:])}")
    return check, reason.strip()


def parse_args(argv):
    p = argparse.ArgumentParser(prog="probe_agent.py", usage="probe_agent.py [options] -- CMD ...",
                                description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tool", help="name of one harmless tool of the agent")
    p.add_argument("--args", type=json_object, default="{}", help="arguments that make the tool work")
    p.add_argument("--fail-args", type=json_object, help="valid arguments that make the tool fail")
    p.add_argument("--needs-tool", action="store_true", help="success is impossible without a tool call")
    p.add_argument("--only", action="append", choices=CHECKS, metavar="CHECK", help="run this check; repeatable")
    p.add_argument("--expect", action="append", type=declaration, default=[], metavar="CHECK=REASON",
                   help="declare that this check's finding is your design; repeatable")
    p.add_argument("--cap", type=int, default=100, help="requests before a run counts as endless (default 100)")
    p.add_argument("--timeout", type=float, default=20, help="seconds allowed for each run (default 20)")
    p.add_argument("cmd", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    a.cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not a.cmd:
        p.error("no command after --")
    if a.needs_tool and not a.tool:
        p.error("--needs-tool needs --tool, and --args that make the clean run succeed")
    if a.cap < 3:
        p.error("--cap must be at least 3, which a clean run needs")
    if not (a.timeout > 0 and math.isfinite(a.timeout)):
        p.error("--timeout must be a positive number of seconds")
    return a


def not_applicable(name, a, api):
    """Why the options or the API rule a check out before it runs, or None."""
    if name in TOOL_CHECKS and not a.tool:
        return "no --tool"
    if name == "tool_error" and not a.fail_args:
        return "no --fail-args"
    if name == "claim_without_action" and not a.needs_tool:
        return "no --needs-tool"
    if name == "broken_json" and api != "openai":
        return "chat completions only"
    return None


def report(name, general, found, declared):
    """Print one check's outcome and return whether it failed."""
    reason = declared.get(name)
    failed = any(kind == "FAIL" for kind, _ in found)
    lines = [m for _, m in found]
    if reason and failed:
        print(f"DECLARED {name}: {reason}" + "".join(f"\n       {m}" for m in lines))
        if not general:
            return False
        lines = []
    status = "FAIL" if general or (failed and not reason) else "NOTE" if found and lines else "ok  "
    print(f"{status} {name}" + "".join(f"\n       {m}" for m in general + lines))
    if reason and not failed:
        print(f"       declared ({reason}), but there was nothing to declare")
    return status == "FAIL"


def probe(a):
    control = run_fault("control", a)
    why = undriven(control)
    if why:
        print(f"INCONCLUSIVE: {why}; exit {control['code']}: {control['tail']}\nNothing was checked.")
        return 2
    api, declared = control["api"], dict(a.expect)
    offers = bool(control["loop"])
    offered = {t for n in control["loop"] for t in offered_tools(control["requests"][n])}
    done = answers(control, control["loop"][0]).get(call_id(control["loop"][0], 0)) if a.tool and offers else None
    clean_flag, clean = done or (None, None)
    wanted = set(a.only or CHECKS) | {"control"}
    # Exit status and tool results mean nothing if the clean run does not work.
    broken = tool_broken = None
    # What the clean run shows about designs that the single fault reply can't be followed in.
    first = control["loop"][0] if offers else 0
    later = control["requests"][first + 1:]
    strayed = len(control["loop"]) > 1 and not follow_ups(control, first)
    ends_at_call = bool(a.tool) and offers and not done and not later and control["code"] == 0
    if control["code"] != 0 or control["history"]:
        fault = "does not exit 0" if control["code"] != 0 else "has a rejected history"
        broken = tool_broken = f"the clean run {fault}"
    elif a.tool and not offers:
        tool_broken = "the agent offers no tools"
    elif ends_at_call:
        tool_broken = ENDS_AT_CALL
    elif a.tool and not done:
        tool_broken = "the clean run sent no tool result back"
    elif a.tool and clean_flag:
        tool_broken = f"the clean run's tool call failed: {printable(clean)[:90]}"
    elif a.tool and a.tool not in offered:
        tool_broken = f"the agent offers no tool named {a.tool}"
    # A failing clean run is a finding only if the probe could give the agent what it needs to succeed.
    unsure = None
    if control["code"] not in (0, "timeout") and not control["history"]:
        if not a.tool:
            unsure = f"the clean run exited {control['code']}; an agent that checks state needs --tool and --args " \
                "that satisfy its check"
        elif clean_flag:
            unsure = tool_broken = f"the clean run's tool call failed: {printable(clean)[:90]}"
    threaded = any(server_held(r) for r in control["requests"])
    logs = {"control": control}
    wrong_args = None
    if api == "openai" and clean is not None and not tool_broken and wanted & {"two_calls", "cut_off_call"}:
        if failed_like_clean(logs, a, clean):
            wrong_args = "--args probably does not work, or the tool ignores unknown arguments: " \
                "the clean result is the same text as a failed call's"
    failures, blocked, skipped = 0, {}, {}
    for name in CHECKS:
        if name not in wanted:
            skipped[name] = "left out by --only"
            continue
        if name == "control" and unsure:
            blocked[name] = unsure
            continue
        if name != "control":
            why = not_applicable(name, a, api)
            if why:
                skipped[name] = why
                if a.only and name in a.only:
                    blocked[name] = why
                continue
            why = tool_broken if name in TOOL_CHECKS else broken
            if name in ("unknown_tool", "empty_reply", "cut_off_text", *TOOL_CHECKS) and strayed:
                why = NOT_CONTINUED
            if name == "endless_calls" and ends_at_call:
                why = ENDS_AT_CALL
            if name == "two_calls" and any(parallel_off(control["requests"][n]) for n in control["loop"]):
                why = why or "the agent switched parallel calls off"
            if name in ("two_calls", "cut_off_call"):
                why = why or wrong_args
            if name in ("unknown_tool", "endless_calls") and not offers:
                why = why or "the agent offers no tools"
            if name == "stable_prefix" and threaded:
                why = "the server holds the history"
            if why:
                blocked[name] = why
                continue
        if name == "stable_prefix":
            why, general, found = check_prefix(control, a)
        else:
            log = logs.get(name) or run_fault(name, a, loop_only=offers)
            general = general_findings(name, log, a.timeout)
            why, found = (undriven(log), []) if undriven(log) else judge(name, log, a, clean)
        if why:
            blocked[name] = why
            if not general:
                continue
        failures += report(name, general, found, declared)
    if threaded:
        blocked["call/result pairing"] = "the server holds the history"
    if done:
        print(f"\nThe tool's result in the clean run: {printable(clean)[:90]!r}")
    print(f"\n{failures} failing check(s). API seen: {api}.")
    for name, why in (skipped | blocked).items():
        print(f"Not checked: {name} ({why})")
    print("Never checked by this probe:\n  " + "\n  ".join(NEVER_BEYOND))
    return 1 if failures else 2 if blocked else 0


def interrupt(*_):
    raise KeyboardInterrupt


def main(argv):
    a = parse_args(argv)
    try:
        return probe(a)
    except CannotRun as error:
        print(f"probe: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("probe: interrupted, the agent was stopped; nothing was concluded", file=sys.stderr)
        return 2


if __name__ == "__main__":
    # The agent runs in its own session, so these signals must unwind through run_agent's cleanup.
    for number in (signal.SIGTERM, signal.SIGHUP):
        if signal.getsignal(number) != signal.SIG_IGN:  # nohup ignores SIGHUP on purpose
            signal.signal(number, interrupt)
    sys.exit(main(sys.argv[1:]))
