"""Every finding kind has a positive case; every defect found in the audit has a regression test."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import design_smells as ds


def kinds(path: Path, root: Path | None = None, **thresholds: int) -> list[str]:
    target = str(root if root is not None else path)
    return [f.kind for f in ds.scan([target], thresholds).findings
            if root is None or f.file == str(path)]


# ----------------------------------------------------------------- positives

POSITIVES = {
    "dispatch_chain": """
        def export(kind, data):
            if kind == "pdf": return 1
            elif kind == "html": return 2
            elif kind == "csv": return 3
        """,
    "isinstance_chain": """
        def render(node):
            if isinstance(node, int): return "i"
            elif isinstance(node, str): return "s"
        """,
    "long_param_list": "def f(a, b, c, d, e, g): ...\n",
    "boolean_positional": "def render(text: str, bold: bool = False): ...\n",
    "boolean_flags": "def render(text, *, bold: bool = False, italic: bool = False, caps: bool = False): ...\n",
    "long_function": "def f():\n" + "    x = 1\n" * 70,
    "deep_nesting": """
        def f(rows):
            for r in rows:
                if r:
                    for c in r:
                        while c:
                            c -= 1
        """,
    "god_class": "class Big:\n" + "".join(f"    def m{i}(self): ...\n" for i in range(11)),
    "concrete_construction": """
        class SESEmailer: ...
        def confirm(order_id):
            SESEmailer().send(order_id)
        """,
    "import_time_io": """
        import requests
        CONFIG = requests.get("https://example.com/config").json()
        """,
    "cache_on_method": """
        from functools import cache
        class Prices:
            @cache
            def lookup(self, sku): ...
        """,
}


@pytest.mark.parametrize("kind", sorted(POSITIVES))
def test_each_kind_has_a_positive(kind: str, write) -> None:
    assert kind in kinds(write("mod.py", POSITIVES[kind]))


def test_singleton_plain_assign(write) -> None:
    src = """
        class Config:
            _instance = None
            def __new__(cls):
                return cls._instance
        """
    assert "singleton" in kinds(write("m.py", src))


def test_infra_in_domain_inside_a_domain_package(write, tmp_path: Path) -> None:
    write("shop/__init__.py")
    write("shop/domain/__init__.py")
    mod = write("shop/domain/orders.py", "import sqlalchemy\n")
    assert kinds(mod, tmp_path) == ["infra_in_domain"]


def test_reversed_comparison_is_the_same_dispatch(write) -> None:
    src = """
        def f(kind):
            if "a" == kind: return 1
            elif "b" == kind: return 2
            elif "c" == kind: return 3
        """
    assert "dispatch_chain" in kinds(write("m.py", src))


# ------------------------------------------------- regressions from the audit

def test_flat_elif_chain_is_not_deep_nesting(write) -> None:
    src = """
        def classify(n):
            if n < 0: return "neg"
            elif n == 0: return "zero"
            elif n < 10: return "small"
            elif n < 100: return "medium"
            else: return "large"
        """
    assert "deep_nesting" not in kinds(write("m.py", src))


def test_match_dispatch_is_detected(write) -> None:
    src = """
        def export(kind):
            match kind:
                case "pdf": return 1
                case "html": return 2
                case "csv": return 3
                case _: raise ValueError(kind)
        """
    assert kinds(write("m.py", src)) == ["dispatch_chain"]


def test_singleton_with_annotated_classvar(write) -> None:
    src = """
        from typing import ClassVar
        class Config:
            _instance: ClassVar["Config | None"] = None
            def __new__(cls):
                return cls._instance
        """
    assert "singleton" in kinds(write("m.py", src))


def test_singleton_metaclass_by_attribute(write) -> None:
    src = """
        import meta
        class Config(metaclass=meta.SingletonMeta): ...
        """
    assert "singleton" in kinds(write("m.py", src))


@pytest.mark.parametrize("dirname", ["scorecard", "models-research", "hardcore"])
def test_domain_hint_is_a_whole_token_not_a_substring(dirname: str, write, tmp_path: Path) -> None:
    mod = write(f"{dirname}/client.py", "import requests\n")
    assert "infra_in_domain" not in kinds(mod, tmp_path / dirname)


def test_parent_dirs_outside_the_package_do_not_count(write, tmp_path: Path) -> None:
    write("core-api/app/__init__.py")
    mod = write("core-api/app/http.py", "import requests\n")
    assert "infra_in_domain" not in kinds(mod, tmp_path / "core-api")


def test_two_keyword_only_flags_are_the_recommended_fix_not_a_smell(write) -> None:
    src = "def render(text, *, bold: bool = False, italic: bool = False): ...\n"
    assert kinds(write("m.py", src)) == []


def test_property_setter_and_dunder_bools_are_exempt(write) -> None:
    src = """
        class W:
            @property
            def visible(self): return True
            @visible.setter
            def visible(self, value: bool): ...
            def __exit__(self, a, b, c, suppress: bool = False): ...
        """
    assert "boolean_positional" not in kinds(write("m.py", src))


def test_construction_in_the_composition_root_is_fine(write) -> None:
    src = """
        class SESEmailer: ...
        def main():
            SESEmailer()
        def create_app():
            SESEmailer()
        def build_emailer():
            return SESEmailer()
        """
    assert "concrete_construction" not in kinds(write("m.py", src))


def test_construction_in_tests_is_fine(write) -> None:
    src = """
        class FakeRepository: ...
        def test_it():
            FakeRepository()
        """
    assert "concrete_construction" not in kinds(write("test_orders.py", src))


def test_inner_function_of_a_factory_is_fine(write) -> None:
    src = """
        import smtplib
        def build_smtp_sender(host):
            def send(recipient, body):
                smtplib.SMTP(host).sendmail("a", [recipient], body)
            return send
        """
    assert "concrete_construction" not in kinds(write("m.py", src))


def test_adapter_packages_may_construct_infrastructure(write, tmp_path: Path) -> None:
    write("shop/__init__.py")
    write("shop/adapters/__init__.py")
    mod = write("shop/adapters/mail.py", "import smtplib\ndef send(r, b):\n    smtplib.SMTP('h').sendmail('a', [r], b)\n")
    assert "concrete_construction" not in kinds(mod, tmp_path)


def test_nested_construction_is_reported_once_on_the_inner_function(write) -> None:
    src = """
        class SESEmailer: ...
        def outer():
            def inner():
                SESEmailer()
            return inner
        """
    found = [f for f in ds.scan([str(write("m.py", src))]).findings if f.kind == "concrete_construction"]
    assert [f.detail.split("()")[0] for f in found] == ["inner"]


def test_infra_factory_via_module_is_construction(write) -> None:
    src = """
        import boto3
        def upload(data):
            boto3.client("s3").put_object(Body=data)
        """
    assert "concrete_construction" in kinds(write("m.py", src))


def test_guarded_main_block_is_not_import_time_io(write) -> None:
    src = """
        if __name__ == "__main__":
            print(open("x").read())
        """
    assert kinds(write("m.py", src)) == []


def test_cached_property_and_staticmethod_cache_are_fine(write) -> None:
    src = """
        from functools import cache, cached_property
        class Prices:
            @cached_property
            def table(self): ...
            @staticmethod
            @cache
            def lookup(sku): ...
        """
    assert kinds(write("m.py", src)) == []


def test_nested_function_with_cache_inside_a_method_is_not_a_method(write) -> None:
    src = """
        from functools import cache
        class Prices:
            def run(self):
                @cache
                def helper(self_like): ...
                return helper
        """
    assert "cache_on_method" not in kinds(write("m.py", src))


# ----------------------------------------------------------------------- CLI

def test_unknown_only_kind_is_an_error_not_a_clean_report(write, capsys) -> None:
    path = write("m.py", POSITIVES["dispatch_chain"])
    assert ds.main([str(path), "--only", "dispach_chain"]) == 2
    assert "unknown kind" in capsys.readouterr().err


def test_missing_path_is_an_error_not_a_clean_report(write, tmp_path: Path, capsys) -> None:
    path = write("m.py", POSITIVES["dispatch_chain"])
    missing = tmp_path / "does_not_exist.py"
    assert ds.main([str(path), str(missing)]) == 2
    captured = capsys.readouterr()
    assert "does_not_exist.py" in captured.err
    assert "recommend no pattern" not in captured.out


UNPARSEABLE = "def f(:\n"
CLEAN = "def f(a): ...\n"


@pytest.mark.parametrize(("name", "source"), [("broken.py", UNPARSEABLE), ("notes.txt", "hello\n")])
@pytest.mark.parametrize("flags", [[], ["--fail-on-findings"], ["--only", "god_class"]])
def test_scanning_nothing_is_an_error_not_a_clean_report(name: str, source: str, flags: list[str],
                                                         write, capsys) -> None:
    path = write(name, source)
    assert ds.main([str(path), *flags]) == 2
    captured = capsys.readouterr()
    assert name in captured.out
    assert "No structural smells found" not in captured.out and "No findings of kind" not in captured.out
    assert "nothing was scanned" in captured.err


def test_directory_without_python_files_is_an_error(write, tmp_path: Path, capsys) -> None:
    write("pkg/notes.txt", "hello\n")
    assert ds.main([str(tmp_path / "pkg")]) == 2
    assert "nothing was scanned" in capsys.readouterr().err


def test_partly_scanned_clean_report_names_the_file_it_missed(write, tmp_path: Path, capsys) -> None:
    write("ok.py", CLEAN)
    write("broken.py", UNPARSEABLE)
    assert ds.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "1 file(s)" in out and "broken.py" in out
    assert "recommend no pattern" not in out
    assert ds.main([str(tmp_path), "--fail-on-findings"]) == 2


def test_partly_scanned_report_with_findings_names_the_file_it_missed(write, tmp_path: Path, capsys) -> None:
    write("m.py", POSITIVES["dispatch_chain"])
    write("broken.py", UNPARSEABLE)
    assert ds.main([str(tmp_path), "--fail-on-findings"]) == 1
    out = capsys.readouterr().out
    assert "[dispatch_chain]" in out and "broken.py" in out


def test_json_reports_unscanned_files_and_exits_2(write, capsys) -> None:
    path = write("broken.py", UNPARSEABLE)
    assert ds.main([str(path), "--json"]) == 2
    data = json.loads(capsys.readouterr().out)
    assert data["files_scanned"] == 0 and "broken.py" in data["errors"][0]


def test_clean_scan_still_recommends_no_pattern(write, capsys) -> None:
    assert ds.main([str(write("ok.py", CLEAN))]) == 0
    out = capsys.readouterr().out
    assert "in 1 file(s)" in out and "recommend no pattern" in out


@pytest.mark.parametrize("raw", [
    b"\xef\xbb\xbf" + POSITIVES["long_param_list"].encode(),
    b"# -*- coding: latin-1 -*-\n# caf\xe9\n" + POSITIVES["long_param_list"].encode(),
], ids=["utf-8 BOM", "latin-1 cookie"])
def test_files_python_can_decode_are_scanned(raw: bytes, tmp_path: Path) -> None:
    path = tmp_path / "m.py"
    path.write_bytes(raw)
    assert kinds(path) == ["long_param_list"]


@pytest.mark.parametrize(("source", "flagged"), [
    ('f = lambda: open("x")\n', False),
    ('f = lambda handle=open("x"): handle\n', True),
    ('DATA = open("x").read()\n', True),
])
def test_import_time_io_ignores_lambda_bodies_but_not_their_defaults(source: str, flagged: bool, write) -> None:
    assert ("import_time_io" in kinds(write("m.py", source))) is flagged


# The last value that passes and the first that is flagged, for each size threshold.
@pytest.mark.parametrize(("kind", "at_limit", "over_limit", "detail"), [
    ("long_param_list", "def f(a, b, c, d, e): ...\n", "def f(a, b, c, d, e, g): ...\n", "6 parameters"),
    ("long_function", "x = 1\n\n\ndef f():\n" + "    x = 1\n" * 60,
     "x = 1\n\n\ndef f():\n" + "    x = 1\n" * 61,
     "spans 61 lines"),
    ("god_class", "class C:\n" + "".join(f"    def m{i}(self): ...\n" for i in range(10)),
     "class C:\n" + "".join(f"    def m{i}(self): ...\n" for i in range(11)), "11 public methods"),
])
def test_size_thresholds_are_exclusive(kind: str, at_limit: str, over_limit: str, detail: str, write) -> None:
    assert kind not in kinds(write("at.py", at_limit))
    (finding,) = [f for f in ds.scan([str(write("over.py", over_limit))]).findings if f.kind == kind]
    assert detail in finding.detail


def test_class_pattern_match_needs_three_cases(write) -> None:
    def source(n: int) -> str:
        return "def f(x):\n    match x:\n" + "".join(f"        case C{i}(): return {i}\n" for i in range(n))
    assert "isinstance_chain" not in kinds(write("two.py", source(2)))
    assert "isinstance_chain" in kinds(write("three.py", source(3)))


@pytest.mark.parametrize("source", [
    "import redis as r\nCONN = r.Redis()\n",
    "from sqlalchemy import create_engine\nENGINE = create_engine('sqlite://')\n",
    "import sqlite3\nDB = sqlite3.connect('x.db')\n",
])
def test_import_time_io_sees_infra_calls_through_aliases(source: str, write) -> None:
    assert "import_time_io" in kinds(write("m.py", source))


def test_ordinary_module_level_calls_are_not_import_time_io(write) -> None:
    source = "import re\nimport redis\nRX = re.compile('x')\nCACHE = dict()\nERR = redis.RedisError('x')\n"
    assert "import_time_io" not in kinds(write("m.py", source))


@pytest.mark.parametrize(("source", "flagged"), [
    ("import redis as r\ndef f():\n    return r.Redis()\n", True),
    ("from redis import Redis as Store\ndef f():\n    return Store()\n", True),
    ("import redis\ndef f():\n    return redis.RedisError()\n", False),
    ("class Order: ...\ndef f():\n    return Order()\n", False),
])
def test_construction_follows_import_aliases_and_ignores_plain_objects(source: str, flagged: bool, write) -> None:
    assert ("concrete_construction" in kinds(write("m.py", source))) is flagged


def test_branches_on_different_subjects_are_not_one_dispatch(write) -> None:
    source = "def f(a, b, c):\n    if a == 1: return 1\n    elif b == 1: return 2\n    elif c == 1: return 3\n"
    assert "dispatch_chain" not in kinds(write("m.py", source))


@pytest.mark.parametrize("params", ["x, flag=False", "x, flag: 'bool'", "flag: bool, /"])
def test_boolean_positional_sees_defaults_and_string_annotations(params: str, write) -> None:
    assert "boolean_positional" in kinds(write("m.py", f"def f({params}): ...\n"))


@pytest.mark.parametrize("body", ["    _instance = None\n", "    def __new__(cls): return object.__new__(cls)\n"])
def test_singleton_needs_both_new_and_an_instance_attribute(body: str, write) -> None:
    assert "singleton" not in kinds(write("m.py", "class C:\n" + body))


def test_singleton_by_qualified_base_class(write) -> None:
    assert "singleton" in kinds(write("m.py", "import lib\nclass C(lib.SingletonBase): ...\n"))


def test_cache_on_method_sees_the_qualified_decorator(write) -> None:
    source = "import functools\nclass C:\n    @functools.lru_cache(maxsize=8)\n    def f(self, k): ...\n"
    assert "cache_on_method" in kinds(write("m.py", source))


def test_threshold_and_domain_flags_change_the_scan(write, tmp_path: Path, capsys) -> None:
    path = write("m.py", POSITIVES["dispatch_chain"])
    assert ds.main([str(path), "--dispatch-branches", "4", "--fail-on-findings"]) == 0
    assert ds.main([str(path), "--threshold", "dispatch_branches=4", "--fail-on-findings"]) == 0
    pricing = write("pricing/m.py", "import redis\n")
    assert ds.main([str(pricing), "--fail-on-findings"]) == 0
    assert ds.main([str(tmp_path / "pricing"), "--fail-on-findings"]) == 0
    write("pricing/__init__.py")
    assert ds.main([str(tmp_path / "pricing"), "--domain-dirs", "pricing", "--fail-on-findings"]) == 1


def test_virtualenv_folders_are_skipped(write, tmp_path: Path) -> None:
    write("ok.py", CLEAN)
    write(".venv/lib/m.py", POSITIVES["dispatch_chain"])
    report = ds.scan([str(tmp_path)])
    assert report.files_scanned == 1 and report.findings == []


def test_text_report_shows_location_snippet_and_counts(write, capsys) -> None:
    path = write("m.py", POSITIVES["long_param_list"])
    ds.main([str(path)])
    out = capsys.readouterr().out
    assert "L1  [long_param_list]" in out and "| def f(a, b, c, d, e, g): ..." in out
    assert "1 finding(s) across 1 file(s): long_param_list=1" in out


def test_filtered_empty_report_does_not_claim_no_pattern(write, capsys) -> None:
    path = write("m.py", POSITIVES["dispatch_chain"])
    assert ds.main([str(path), "--only", "god_class"]) == 0
    out = capsys.readouterr().out
    assert "recommend no pattern" not in out and "Other kinds were not checked" in out


def test_fail_on_findings_exit_code(write) -> None:
    path = write("m.py", POSITIVES["dispatch_chain"])
    assert ds.main([str(path)]) == 0
    assert ds.main([str(path), "--fail-on-findings"]) == 1


def test_threshold_override_and_validation(write) -> None:
    path = write("m.py", "def f(a, b, c, d, e, g): ...\n")
    assert kinds(path, max_params=6) == []
    with pytest.raises(SystemExit) as exc:
        ds.main([str(path), "--threshold", "max_parms=3"])
    assert exc.value.code == 2


def test_json_output_includes_thresholds(write, capsys) -> None:
    path = write("m.py", POSITIVES["long_param_list"])
    ds.main([str(path), "--json", "--max-params", "4"])
    data = json.loads(capsys.readouterr().out)
    assert data["thresholds"]["max_params"] == 4
    assert data["findings"][0]["kind"] == "long_param_list"


def test_list_kinds_needs_no_paths_but_scanning_does(capsys) -> None:
    assert ds.main(["--list-kinds"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == len(ds.KINDS)
    with pytest.raises(SystemExit) as exc:
        ds.main([])
    assert exc.value.code == 2


def test_every_kind_is_documented() -> None:
    covered = set(POSITIVES) | {"singleton", "infra_in_domain"}
    assert covered == set(ds.KINDS)
