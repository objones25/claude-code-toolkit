"""The audit script: what it must report, what it must leave alone, and when it
must refuse to say "no findings".

Snippets are compared with the exact list of codes, so a false alarm fails a test
just as a miss does.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest
from obslog import redact

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "audit_observability.py"
_spec = importlib.util.spec_from_file_location("audit_observability", SCRIPT)
assert _spec is not None and _spec.loader is not None
audit = importlib.util.module_from_spec(_spec)
sys.modules["audit_observability"] = audit
_spec.loader.exec_module(audit)

LOG = "import logging\nlogger = logging.getLogger(__name__)\n"
WB = "import wandb\n"
WITH_RUN = WB + "with wandb.init(project='p', config={}) as run:\n    "
FAKE_KEY = "0123456789abcdef" * 2 + "01234567"


def codes(tmp_path: Path, source: str, name: str = "mod.py") -> list[str]:
    target = tmp_path / name
    target.write_text(source)
    return sorted(f.code for f in audit.audit_file(target, ()))


def in_except(body: str, clause: str = "except ValueError as e:") -> str:
    return f"{LOG}try:\n    pass\n{clause}\n    {body}\n"


# --- it must not pass code it did not read -----------------------------------

def test_a_parent_folder_named_build_does_not_hide_the_code(tmp_path, capsys):
    src = tmp_path / "build" / "src"
    src.mkdir(parents=True)
    (src / "a.py").write_text("print(1)\n")
    assert audit.main([str(src)]) == 1
    assert "LOG004" in capsys.readouterr().out


def test_generated_folders_below_the_root_are_skipped(tmp_path, capsys):
    (tmp_path / "ok.py").write_text("x = 1\n")
    for name in ("build", "node_modules", "site-packages"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "a.py").write_text("print(1)\n")
    assert audit.main([str(tmp_path)]) == 0
    assert "1 file" in capsys.readouterr().err


def test_env_is_skipped_only_when_it_is_a_virtual_environment(tmp_path, capsys):
    for name in ("env", "myenv"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "a.py").write_text("print(1)\n")
    (tmp_path / "myenv" / "pyvenv.cfg").write_text("")
    assert audit.main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "env/a.py" in out and "myenv" not in out


def test_a_missing_path_is_an_error(tmp_path, capsys):
    (tmp_path / "ok.py").write_text("x = 1\n")
    assert audit.main([str(tmp_path / "ok.py"), str(tmp_path / "nope")]) == 2
    assert "nope" in capsys.readouterr().err


def test_a_folder_without_python_is_an_error(tmp_path, capsys):
    assert audit.main([str(tmp_path)]) == 2
    assert "no Python files" in capsys.readouterr().err


def test_a_file_that_cannot_be_decoded_is_a_finding(tmp_path):
    target = tmp_path / "a.py"
    target.write_bytes(b"x = '\xe9'\n")
    assert [f.code for f in audit.audit_file(target, ())] == ["UNREAD"]


def test_a_declared_encoding_is_respected(tmp_path):
    target = tmp_path / "a.py"
    target.write_bytes(b"# -*- coding: latin-1 -*-\nx = '\xe9'\nprint(x)\n")
    assert [f.code for f in audit.audit_file(target, ())] == ["LOG004"]


def test_one_extreme_file_does_not_hide_the_others(tmp_path, capsys):
    (tmp_path / "a.py").write_text("x = " + " + ".join(["'a'"] * 5000) + "\n")
    (tmp_path / "b.py").write_text("print(1)\n")
    assert audit.main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "a.py" in out and "UNREAD" in out and "LOG004" in out


def test_a_syntax_error_is_a_finding(tmp_path):
    assert codes(tmp_path, "def f(:\n") == ["SYNTAX"]


# --- what must be reported -----------------------------------------------------

@pytest.mark.parametrize("source, expected", [
    # message building
    (LOG + "logger.info('%s' % x)", ["LOG001"]),
    (LOG + "logger.info('a' + x)", ["LOG001"]),
    (LOG + "logger.info('{}'.format(x))", ["LOG001"]),
    (LOG + "logger.log(logging.INFO, f'{x}')", ["LOG001"]),
    (LOG + "logger.info(msg=f'{x}')", ["LOG001"]),
    # aliases
    ("import logging as lg\nlg.info('x')", ["LOG002"]),
    ("from logging import info\ninfo('x')", ["LOG002"]),
    ("from logging import getLogger\nlog = getLogger()", ["LOG003"]),
    ("import logging\nlogging.getLogger('')", ["LOG003"]),
    ("import logging\nlogging.getLogger(None)", ["LOG003"]),
    ("import logging\nlogging.getLogger('root')", ["LOG003"]),
    ("import wandb as wb\nwb.init()", ["WB001", "WB002", "WB003"]),
    ("import sys\nprint('x', file=sys.stderr)", ["LOG004"]),
    # configuration
    ("import logging\nlogging.basicConfig()", ["LOG005"]),
    ("import logging\ndef f():\n    logging.basicConfig()", ["LOG005"]),
    ("from logging.config import dictConfig as dc\ndef f():\n    dc({'version': 1})", ["LOG010"]),
    ("import logging.config\nCFG = {'version': 1}\ndef f():\n    logging.config.dictConfig(CFG)",
     ["LOG010"]),
    ("import logging.config\ndef f():\n    logging.config.dictConfig(dict(version=1))", ["LOG010"]),
    ("import logging.config\ndef f():\n    logging.config.dictConfig(config={'version': 1})",
     ["LOG010"]),
    ("import logging.config\ndef f():\n    logging.config.fileConfig('a.ini')", ["LOG010"]),
    ("import logging.config\ndef f():\n    logging.config.fileConfig('a.ini', None, True)", ["LOG010"]),
    ("def f():\n    pass\nLOGGING = {'version': 1}", ["LOG010"]),
    ("LOGGING = {'version': 1, 'handlers': {}}", ["LOG010"]),
    # exceptions
    (in_except("logger.error('x')"), ["LOG006"]),
    (in_except("logger.warning('x')"), ["LOG006"]),
    (in_except("logger.critical('x')"), ["LOG006"]),
    (in_except("logger.error('x', exc_info=False)"), ["LOG006"]),
    (in_except("logger.log(logging.ERROR, 'x')"), ["LOG006"]),
    (in_except("logger.error(str(e))"), ["LOG006", "LOG011"]),
    (in_except("pass"), ["LOG007"]),
    (in_except("torch = None", "except (ImportError, ValueError):"), ["LOG007"]),
    (in_except("pass", "except ImportError:"), ["LOG007"]),
    (in_except("logger.error(e)"), ["LOG006", "LOG011"]),
    ("def f():\n    try:\n        pass\n    except ValueError:\n        return", ["LOG007"]),
    # secrets
    (LOG + "logger.info('x', extra={'password': v})", ["LOG008"]),
    (LOG + "logger.info('%s', os.environ['OPENAI_API_KEY'])", ["LOG008"]),
    (LOG + "logger.info('%s', os.getenv('OPENAI_API_KEY'))", ["LOG008"]),
    (LOG + "logger.info('sk-proj4567890abc')", ["LOG008"]),
    (WB + "with wandb.init(project='p', config={'hf_token': t}) as run:\n    pass", ["LOG008"]),
    (WITH_RUN + "run.config.update({'api_key': t})", ["LOG008"]),
    (WITH_RUN + "run.config['api_key'] = t", ["LOG008"]),
    (WITH_RUN + "run.config.api_key = t", ["LOG008"]),
    (LOG + "logger.warn('x')", ["LOG009"]),
    # wandb
    (WB + "wandb.init(project='p', config={})", ["WB003"]),
    (WB + "run = wandb.init(project='p', config={})\nbar.finish()", ["WB003"]),
    (WITH_RUN + "wandb.log_artifact(a)", ["WB004"]),
    (WITH_RUN + "run.log(d, step=5)", ["WB006"]),
    (WITH_RUN + "run.log(d, 5)", ["WB006"]),
    (WITH_RUN + "wandb.log(d, step=5)", ["WB004", "WB006"]),
    (WB + f"wandb.login('{FAKE_KEY}')", ["WB005"]),
    (WB + f"wandb.login(key='{FAKE_KEY}')", ["WB005"]),
    (WB + f"key = '{FAKE_KEY}'\nwandb.login(key=key)", ["WB005"]),
    (f"WANDB_API_KEY = '{FAKE_KEY}'", ["WB005"]),
    (f"WANDB_API_KEY: str = '{FAKE_KEY}'", ["WB005"]),
    (f"import os\nos.environ['WANDB_API_KEY'] = '{FAKE_KEY}'", ["WB005"]),
    (f"import os\nos.environ.setdefault('WANDB_API_KEY', '{FAKE_KEY}')", ["WB005"]),
    (f"import os\nos.environ.update({{'WANDB_API_KEY': '{FAKE_KEY}'}})", ["WB005"]),
    (f"import os\nos.environ.update(WANDB_API_KEY='{FAKE_KEY}')", ["WB005"]),
])
def test_reported(tmp_path, source, expected):
    assert codes(tmp_path, source + "\n") == expected


# --- what must be left alone -----------------------------------------------------

@pytest.mark.parametrize("source", [
    LOG + "logger.info('x=%s', x)",
    LOG + "logger.info('one ' + 'sentence')",
    "catalog.info(f'a {x}')",
    "analog.log(x + 1)",
    "print('x', file=fh)",
    "if '__main__' == __name__:\n    print('usage')",
    "import logging.config\ndef f():\n"
    "    logging.config.dictConfig({**BASE, 'root': {}})",
    "import logging.config\ndef f():\n"
    "    logging.config.dictConfig({'version': 1, 'incremental': True})",
    "import logging.config\ndef f():\n"
    "    logging.config.dictConfig({'version': 1, 'disable_existing_loggers': False})",
    "import logging.config\ndef f():\n"
    "    logging.config.fileConfig('a.ini', disable_existing_loggers=False)",
    "LOGGING = {'version': 1, 'disable_existing_loggers': False}",
    "LOGGING = {'a': 1}",
    "def f():\n    LOGGING = {'version': 1}",
    "import logging.config\ndef f():\n    logging.config.fileConfig('a.ini', None, False)",
    "import logging.config\ndef f():\n    logging.config.fileConfig('a.ini', **kw)",
    WB + "with wandb.init('team', 'project', config={}) as run:\n    pass",
    LOG + "logger.info('x', extra={'pass_rate': 1})",
    "import os\nos.putenv('WANDB_API_KEY', key)",
    in_except("logger.exception(str(e))"),
    in_except("logger.error(str(e), exc_info=True)"),
    in_except("raise"),
    in_except("torch = None", "except (ImportError, ModuleNotFoundError):"),
    "import logging\nL = logging.getLogger(__name__)\ntry:\n    pass\nexcept ValueError:\n"
    "    L.exception('x')",
    LOG + "logger.debug('%s %s %s', next_token, pass_rate, auth_method)",
    LOG + "logger.info('Bearer authentication failed')",
    LOG + f"logger.info('built from {FAKE_KEY}')",
    LOG + "logger.info('using sk-learn-pipeline')",
    LOG + "logger.info('x', extra={'auth': True})",
    WB + "with wandb.init(**kw) as run:\n    pass",
    WB + "with wandb.init(project='p', **kw) as run:\n    pass",
    WB + "run = wandb.init(project='p', config={})\nwith run:\n    pass",
    WB + "from contextlib import closing\n"
    "with closing(wandb.init(project='p', config={})) as run:\n    pass",
    WB + "run = wandb.init(project='p', config={})\nrun.finish()",
    WB + "wandb.init(project='p', config={})\nwandb.finish()",
    WB + "try:\n    run = wandb.init(project='p', config={})\nexcept OSError:\n"
    "    run = wandb.init(project='p', config={}, mode='offline')\n    raise\nrun.finish()",
    "runner.log('m', step=1)",
    "WANDB_API_KEY = None",
    "WANDB_API_KEY = ''",
    "WANDB_API_KEY_ENV = 'WANDB_API_KEY'",
    WB + "wandb.login(key=os.environ['WANDB_API_KEY'])",
])
def test_left_alone(tmp_path, source):
    assert codes(tmp_path, source + "\n") == []


def test_secret_names_match_the_runtime_redactor():
    """The script imports nothing, so it holds a copy of the word lists."""
    for name in ("SECRET_WORDS", "SECRET_BIGRAMS", "_HARMLESS_BEFORE", "_HARMLESS_AFTER"):
        assert getattr(audit, name) == getattr(redact, name), name


# --- suppression -------------------------------------------------------------------

@pytest.mark.parametrize("line", [
    "logging.getLogger()  # obs: allow LOG003",
    "logging.getLogger()  # noqa:LOG003",
    "logging.getLogger()  # noqa: E501, LOG003",
    "logging.getLogger()  # noqa: LOG003, E501",
    "logging.getLogger(\n)  # obs: allow LOG003 -- root on purpose",
])
def test_a_comment_suppresses_its_code(tmp_path, line):
    assert codes(tmp_path, f"import logging\n{line}\n") == []


@pytest.mark.parametrize("line", [
    "logging.getLogger()  # obs: allow LOG004",
    "logging.getLogger()  # noqa",
    "logging.getLogger(), '# obs: allow LOG003'",
])
def test_anything_else_does_not_suppress(tmp_path, line):
    assert codes(tmp_path, f"import logging\n{line}\n") == ["LOG003"]


# --- command line --------------------------------------------------------------------

def test_list_codes_needs_no_path(capsys):
    assert audit.main(["--list-codes"]) == 0
    listed = {line.split()[0] for line in capsys.readouterr().out.splitlines()}
    assert listed == {*audit.CODES, "SYNTAX", "UNREAD"}


def test_no_path_is_a_usage_error():
    with pytest.raises(SystemExit) as stop:
        audit.main([])
    assert stop.value.code == 2


def test_ignore_and_json_output(tmp_path, capsys):
    target = tmp_path / "a.py"
    target.write_text("import logging\nprint(1)\nlogging.info('x')\n")
    assert audit.main([str(target), "--ignore", "log004", "--format", "json"]) == 1
    found = json.loads(capsys.readouterr().out)
    assert [(f["code"], f["line"], f["path"]) for f in found] == [("LOG002", 3, str(target))]


def test_the_summary_counts_each_code(tmp_path, capsys):
    target = tmp_path / "a.py"
    target.write_text("import logging\nprint(1)\nprint(2)\nlogging.info('x')\n")
    assert audit.main([str(target)]) == 1
    printed = capsys.readouterr()
    assert "LOG002:1, LOG004:2" in printed.out + printed.err


def test_findings_carry_their_position(tmp_path):
    target = tmp_path / "a.py"
    target.write_text("x = 1\nif x:\n    print(x)\n")
    (finding,) = audit.audit_file(target, ())
    assert (finding.line, finding.col) == (3, 4)


def test_entrypoints_may_print(tmp_path):
    target = tmp_path / "tools" / "report.py"
    target.parent.mkdir()
    target.write_text("print(1)\n")
    assert audit.main([str(target)]) == 1
    assert audit.main([str(target), "--entrypoint", "tools/report.py"]) == 0
    assert codes(tmp_path, "print(1)\n", name="main.py") == []


@pytest.mark.parametrize("source", [
    "auth_logger = logging.getLogger('auth')\nauth_logger.info('ready')",
    LOG + "logger.info('%d characters', len(token))",
    LOG + "logger.info('%s', auth.user_id)",
])
def test_names_that_do_not_reach_the_log_are_not_findings(tmp_path, source):
    assert codes(tmp_path, source if source.startswith("import") else "import logging\n" + source) == []


@pytest.mark.parametrize("value", ["auth.password", "api_key.strip()", "auth.get_token()", "str(password)", "api_key.value"])
def test_values_that_do_reach_the_log_still_are(tmp_path, value):
    assert codes(tmp_path, LOG + f"logger.info('%s', {value})") == ["LOG008"]


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs a folder this user cannot open")
def test_a_folder_that_cannot_be_opened_is_a_finding(tmp_path, capsys):
    (tmp_path / "ok.py").write_text("x = 1\n")
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0)
    try:
        status = audit.main([str(tmp_path)])
    finally:
        locked.chmod(0o700)
    assert status == 1
    assert "UNREAD" in capsys.readouterr().out
