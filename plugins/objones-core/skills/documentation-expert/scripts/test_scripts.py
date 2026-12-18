#!/usr/bin/env python3
"""Regression tests for the three bundled scripts. Stdlib unittest only.

Run from anywhere. Paths inside the tests resolve from this file, so the
commands work from any directory when given the skill's absolute path:
    python3 -m unittest discover -s /path/to/documentation-expert/scripts -p "test_*.py"
    python3 /path/to/documentation-expert/scripts/test_scripts.py

Each test builds a throwaway repository in a temporary directory, runs a script
as a subprocess, and checks its output or exit code.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERIFY = HERE / "verify_claims.py"
LINT = HERE / "lint_prose.py"
SCAN = HERE / "scan_repo.py"


def run(script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, "-I", str(script), *args],
                          capture_output=True, text=True, cwd=cwd, env=env, check=False)


def write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return p


def make_repo(root: Path) -> None:
    write(root, "pyproject.toml", """
        [project]
        name = "widgetkit"
        version = "0.1.0"

        [project.scripts]
        widgetkit = "widgetkit.cli:main"
    """)
    write(root, "src/widgetkit/__init__.py", """
        from widgetkit.core import build_widget
        __all__ = ["build_widget"]
    """)
    write(root, "src/widgetkit/core.py", """
        import os
        def build_widget(name):
            return os.environ.get("WIDGETKIT_TIMEOUT", name)
    """)
    write(root, "src/widgetkit/cli.py", """
        import argparse
        def main():
            ap = argparse.ArgumentParser()
            ap.add_argument("--dry-run", action="store_true")
            ap.add_argument("--size", type=int)
            return ap.parse_args()
    """)
    write(root, "docs/guide.md", """
        # Guide

        ## my_var option

        Text.

        ## Install & configure

        Text.
    """)


def ledger(root: Path, doc: Path, *extra: str) -> list[dict]:
    res = run(VERIFY, str(doc), "--repo", str(root), "--json", *extra)
    return json.loads(res.stdout)[0]["claims"]


def verdict(claims: list[dict], value: str) -> str:
    hits = [c["verdict"] for c in claims if c["value"] == value]
    return hits[0] if hits else "(no claim)"


class VerifyClaims(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        make_repo(self.root)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_github_slugs_keep_double_hyphens_and_underscores(self):
        doc = write(self.root, "README.md", """
            # W

            ## Install & configure

            See [install](#install--configure),
            [var](docs/guide.md#my_var-option),
            [both](docs/guide.md#install--configure).
        """)
        claims = ledger(self.root, doc)
        anchors = {c["value"]: c["verdict"] for c in claims if c["kind"] == "anchor"}
        self.assertEqual(anchors.get("#install--configure"), "verified", anchors)
        self.assertEqual(anchors.get("docs/guide.md#my_var-option"), "verified", anchors)
        self.assertEqual(anchors.get("docs/guide.md#install--configure"), "verified", anchors)

    def test_collapsed_slug_is_reported_missing(self):
        doc = write(self.root, "README.md", """
            # W

            ## Install & configure

            See [install](#install-configure).
        """)
        self.assertEqual(verdict(ledger(self.root, doc), "#install-configure"), "missing")

    def test_flag_prefix_does_not_verify(self):
        doc = write(self.root, "README.md", """
            # W

            ```bash
            widgetkit --dry
            widgetkit --dry-run
            widgetkit --siz 3
            ```
        """)
        claims = ledger(self.root, doc)
        self.assertEqual(verdict(claims, "--dry"), "missing")
        self.assertEqual(verdict(claims, "--dry-run"), "verified")
        self.assertEqual(verdict(claims, "--siz"), "missing")

    def test_env_var_prefix_does_not_verify(self):
        doc = write(self.root, "README.md", """
            # W

            Set `WIDGETKIT_TIME` or `WIDGETKIT_TIMEOUT`.
        """)
        claims = ledger(self.root, doc)
        self.assertEqual(verdict(claims, "WIDGETKIT_TIME"), "missing")
        self.assertEqual(verdict(claims, "WIDGETKIT_TIMEOUT"), "verified")

    def test_runner_prefix_still_checks_project_flags(self):
        doc = write(self.root, "README.md", """
            # W

            ```bash
            uv run widgetkit --bogus
            ```
        """)
        self.assertEqual(verdict(ledger(self.root, doc), "--bogus"), "missing")

    def test_python_m_package_needs_dunder_main(self):
        doc = write(self.root, "README.md", """
            # W

            ```bash
            python -m widgetkit
            python -m widgetkit.cli
            python -m venv .venv
            python -m pip install -e .
            ```
        """)
        claims = ledger(self.root, doc)
        by_value = {c["value"]: c["verdict"] for c in claims if c["kind"] == "command"}
        self.assertEqual(by_value.get("python -m widgetkit"), "missing", by_value)
        self.assertEqual(by_value.get("python -m widgetkit.cli"), "verified", by_value)
        self.assertEqual(by_value.get("python -m venv"), "skipped", by_value)
        self.assertEqual(by_value.get("python -m pip"), "skipped", by_value)
        write(self.root, "src/widgetkit/__main__.py", "from widgetkit.cli import main\nmain()\n")
        by_value = {c["value"]: c["verdict"] for c in ledger(self.root, doc) if c["kind"] == "command"}
        self.assertEqual(by_value.get("python -m widgetkit"), "verified", by_value)

    def test_shell_control_flow_and_mime_types_are_not_claims(self):
        doc = write(self.root, "README.md", """
            # W

            Send `application/json` and use `POST`. Set `HTTPS_PROXY` if needed.

            ```bash
            if widgetkit --dry-run; then
              echo ok
            fi
            ```
        """)
        claims = ledger(self.root, doc)
        noisy = [c for c in claims if c["severity"] in ("missing", "warn")]
        self.assertEqual(noisy, [])

    def test_fail_on_is_a_threshold(self):
        doc = write(self.root, "README.md", """
            # W

            See [gone](docs/gone.md).
        """)
        self.assertEqual(run(VERIFY, str(doc), "--repo", str(self.root), "--fail-on", "warn").returncode, 1)
        self.assertEqual(run(VERIFY, str(doc), "--repo", str(self.root)).returncode, 1)

    def test_fail_on_rejects_unknown_severity(self):
        doc = write(self.root, "README.md", "# W\n\nSee [gone](docs/gone.md).\n")
        self.assertEqual(run(VERIFY, str(doc), "--repo", str(self.root), "--fail-on", "mising").returncode, 2)

    def test_rst_is_skipped_not_misread(self):
        doc = write(self.root, "README.rst", """
            Title
            =====

            Usage
            ~~~~~

            Wrap ``tqdm()`` around any iterable.
        """)
        res = run(VERIFY, str(doc), "--repo", str(self.root))
        self.assertEqual(res.returncode, 2)
        self.assertIn("Markdown only", res.stderr)

    def test_indented_snippet_and_bare_decorator_parse(self):
        doc = write(self.root, "README.md", """
            # W

            ```python
                def f():
                    return 1
            ```

            ```python
            @click.option("--upper", flag_value="upper")
            ```
        """)
        claims = ledger(self.root, doc)
        self.assertEqual([c for c in claims if c["verdict"] == "syntax-error"], [])

    def test_real_syntax_error_still_fails(self):
        doc = write(self.root, "README.md", "# W\n\n```python\ndef broken(:\n    pass\n```\n")
        res = run(VERIFY, str(doc), "--repo", str(self.root))
        self.assertEqual(res.returncode, 1)
        self.assertIn("syntax", res.stdout)

    def test_setup_cfg_extras_are_not_entrypoints(self):
        (self.root / "pyproject.toml").unlink()
        write(self.root, "setup.cfg", """
            [options.entry_points]
            console_scripts =
                widgetkit = widgetkit.cli:main

            [options.extras_require]
            dev =
                pytest
        """)
        doc = write(self.root, "README.md", "# W\n\n```bash\ndev --flag\nwidgetkit --size 2\n```\n")
        claims = ledger(self.root, doc)
        commands = {c["value"]: c["verdict"] for c in claims if c["kind"] == "command"}
        self.assertNotEqual(commands.get("dev --flag"), "verified", commands)
        self.assertEqual(commands.get("widgetkit --size 2"), "verified", commands)

    def test_poetry_scripts_are_entrypoints(self):
        write(self.root, "pyproject.toml", """
            [tool.poetry]
            name = "widgetkit"

            [tool.poetry.scripts]
            wk = "widgetkit.cli:main"
        """)
        doc = write(self.root, "README.md", "# W\n\n```bash\nwk --size 2\nwk --nope\n```\n")
        claims = ledger(self.root, doc)
        self.assertEqual(verdict(claims, "--size"), "verified")
        self.assertEqual(verdict(claims, "--nope"), "missing")

    def test_slug_keeps_leading_and_trailing_underscores(self):
        doc = write(self.root, "README.md", """
            # W

            ## _private

            ## trailing_

            See [a](#_private), [b](#trailing_), [c](#private).
        """)
        claims = ledger(self.root, doc)
        anchors = {c["value"]: c["verdict"] for c in claims if c["kind"] == "anchor"}
        self.assertEqual(anchors.get("#_private"), "verified", anchors)
        self.assertEqual(anchors.get("#trailing_"), "verified", anchors)
        self.assertEqual(anchors.get("#private"), "missing", anchors)

    def test_link_schemes_are_case_insensitive(self):
        doc = write(self.root, "README.md", """
            # W

            See [a](HTTPS://example.com), [b](ftp://host/file), [c](//cdn.example/x.js),
            [d](MAILTO:a@b.c).
        """)
        claims = {c["value"]: c["verdict"] for c in ledger(self.root, doc) if c["kind"] == "link"}
        self.assertEqual(claims.get("HTTPS://example.com"), "external", claims)
        self.assertEqual(claims.get("ftp://host/file"), "skipped", claims)
        self.assertEqual(claims.get("//cdn.example/x.js"), "external", claims)
        self.assertEqual(claims.get("MAILTO:a@b.c"), "skipped", claims)

    def test_comment_line_does_not_make_a_shell_block_a_transcript(self):
        doc = write(self.root, "README.md", """
            # W

            ```bash
            # build it
            widgetkit --dry-run
            nosuchtool --run
            ```
        """)
        claims = ledger(self.root, doc)
        self.assertEqual(verdict(claims, "nosuchtool --run"), "unresolved", claims)

    def test_make_options_and_variables_are_not_targets(self):
        write(self.root, "Makefile", "test:\n\techo hi\n")
        doc = write(self.root, "README.md", """
            # W

            ```bash
            make VAR=1 test
            make -C . test
            make -f Makefile test
            make -j 4 test
            make nope
            ```
        """)
        cmds = {c["value"]: c["verdict"] for c in ledger(self.root, doc) if c["kind"] == "command"}
        for key in ("make VAR=1 test", "make -C .", "make -f Makefile", "make -j 4"):
            self.assertEqual(cmds.get(key), "verified", cmds)
        self.assertEqual(cmds.get("make nope"), "missing", cmds)

    def test_setup_cfg_extras_requirement_is_not_an_entrypoint(self):
        # The extras entry carries "=" so only the end-of-section guard keeps it
        # out of the entrypoints; an extras line without "=" would pass either way.
        (self.root / "pyproject.toml").unlink()
        write(self.root, "setup.cfg", """
            [options.entry_points]
            console_scripts =
                widgetkit = widgetkit.cli:main

            [options.extras_require]
            dev =
                pytest==8.0
        """)
        doc = write(self.root, "README.md", "# W\n\n```bash\npytest --size 2\n```\n")
        cmds = {c["value"]: c["verdict"] for c in ledger(self.root, doc) if c["kind"] == "command"}
        self.assertIn("pytest --size 2", cmds)
        self.assertNotEqual(cmds["pytest --size 2"], "verified", cmds)

    def commands(self, body: str) -> dict[str, str]:
        doc = write(self.root, "README.md", "# W\n\n```bash\n" + body + "```\n")
        return {c["value"]: c["verdict"] for c in ledger(self.root, doc)
                if c["kind"] in ("command", "flag", "path")}

    def links(self, text: str) -> dict[str, str]:
        doc = write(self.root, "README.md", text)
        return {c["value"]: c["verdict"] for c in ledger(self.root, doc) if c["kind"] in ("link", "anchor")}

    def test_footnote_definition_is_not_a_link(self):
        claims = self.links("# W\n\nFast.[^1] See [g].\n\n[^1]: Measured on a laptop.\n[g]: docs/gone.md\n")
        self.assertEqual(claims, {"docs/gone.md": "missing"})

    def test_percent_encoded_link_resolves(self):
        write(self.root, "docs/my file.md", "# F\n\n## Part\n\nText.\n")
        claims = self.links("# W\n\n[a](docs/my%20file.md#part) [b](docs/no%20file.md)\n")
        self.assertEqual(claims.get("docs/my%20file.md#part"), "verified", claims)
        self.assertEqual(claims.get("docs/no%20file.md"), "missing", claims)

    def test_link_to_wrong_directory_fails_and_names_the_other_file(self):
        doc = write(self.root, "README.md", "# W\n\nSee [guide](manual/guide.md).\n")
        res = run(VERIFY, str(doc), "--repo", str(self.root))
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("found docs/guide.md", res.stdout)

    def test_moved_path_in_a_code_span_is_still_only_a_warning(self):
        doc = write(self.root, "README.md", "# W\n\nEdit `cli.py`.\n")
        res = run(VERIFY, str(doc), "--repo", str(self.root))
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertIn("WARN", res.stdout)

    def test_html_links_and_images_are_checked(self):
        doc = write(self.root, "README.md", """
            # W

            <img alt="logo"
                 src="docs/gone.png">
            <a href='docs/guide.md#nope'>guide</a> <a href="https://example.com">site</a>

            <!-- <img src="docs/commented.png"> -->
            Write `<img src="docs/sample.png">` for images.

            ```html
            <img src="docs/fenced.png">
            ```
            <img src="docs/last.png">
        """)
        claims = {(c["kind"], c["value"], c["line"]): c["verdict"] for c in ledger(self.root, doc)}
        self.assertEqual(claims, {
            ("link", "docs/gone.png", 4): "missing",
            ("link", "docs/guide.md#nope", 5): "verified",
            ("anchor", "docs/guide.md#nope", 5): "missing",
            ("link", "https://example.com", 5): "external",
            ("link", "docs/last.png", 13): "missing",
        })

    def test_dot_slash_commands_are_checked(self):
        write(self.root, "scripts/setup.sh", "echo hi\n")
        cmds = self.commands("./scripts/setup.sh --all\n./scripts/nope.sh\n")
        self.assertEqual(cmds, {"./scripts/setup.sh": "verified", "./scripts/nope.sh": "unresolved"})

    def test_flags_are_checked_when_commands_share_their_first_words(self):
        cmds = self.commands("widgetkit build x --size 1\nwidgetkit build x --bogus\n")
        self.assertEqual(cmds.get("--size"), "verified", cmds)
        self.assertEqual(cmds.get("--bogus"), "missing", cmds)

    def test_environment_prefix_does_not_hide_flags(self):
        cmds = self.commands("DEBUG=1 NAME='a b' widgetkit --bogus\n")
        self.assertEqual(cmds.get("--bogus"), "missing", cmds)

    def test_assignment_in_program_output_does_not_make_a_command(self):
        cmds = self.commands("h=1e-08  complex step 2.7e+00\nresult=None created at x.py:1> took 0.4 s\n")
        self.assertEqual(cmds, {})

    def test_continued_lines_are_one_command(self):
        cmds = self.commands("widgetkit \\\n  --size 2\\\n  --bogus 3\n")
        self.assertEqual(cmds.get("--size"), "verified", cmds)
        self.assertEqual(cmds.get("--bogus"), "missing", cmds)

    def test_command_claims_carry_the_line_the_command_starts_on(self):
        doc = write(self.root, "README.md", "# W\n\n```bash\nls\nwidgetkit \\\n  --bogus\n```\n")
        lines = {c["value"]: c["line"] for c in ledger(self.root, doc)}
        self.assertEqual((lines.get("ls"), lines.get("--bogus")), (4, 5), lines)

    def test_continued_lines_in_a_transcript_are_one_command(self):
        cmds = self.commands("$ widgetkit \\\n> --bogus 3\nsome output --fake\n")
        self.assertEqual(cmds.get("--bogus"), "missing", cmds)
        self.assertNotIn("--fake", cmds)

    def test_package_manager_builtins_are_not_missing_scripts(self):
        write(self.root, "package.json", json.dumps({"name": "w", "scripts": {"lint": "x", "deploy": "y"}}))
        builtins = ["npm audit", "npm run", "npm uninstall left-pad", "yarn upgrade", "yarn dlx", "pnpm outdated",
                    "pnpm -r", "yarn --frozen-lockfile"]
        cmds = self.commands("\n".join(builtins) + "\n")
        self.assertEqual(cmds, dict.fromkeys(builtins, "skipped"))

    def test_package_scripts_are_still_checked(self):
        write(self.root, "package.json", json.dumps({"name": "w", "scripts": {"lint": "x", "deploy": "y"}}))
        cmds = self.commands("yarn lint\npnpm deploy\nnpm run audit\nnpm test\nyarn gone\n")
        self.assertEqual(cmds, {"yarn lint": "verified", "pnpm deploy": "verified", "npm run audit": "missing",
                                "npm test": "missing", "yarn gone": "missing"})

    def test_renamed_javascript_export_is_known_by_its_public_name(self):
        write(self.root, "package.json", json.dumps({"name": "jskit"}))
        write(self.root, "index.js", """
            export {
              alpha, // first
              delta as renamed,
              omega
            };
            module.exports = { shown: hidden, plain };
        """)
        doc = write(self.root, "README.md", "# W\n\n```js\nimport { alpha, delta, renamed, omega, "
                    "shown, hidden, plain } from 'jskit';\n```\n")
        claims = {c["value"].split(":")[1]: c["verdict"] for c in ledger(self.root, doc)}
        self.assertEqual(claims, {"alpha": "verified", "delta": "missing", "renamed": "verified",
                                  "omega": "verified", "shown": "verified", "hidden": "missing",
                                  "plain": "verified"})

    def test_longer_fence_hides_the_fences_nested_in_it(self):
        claims = self.links("""
            # W

            ````markdown
            ```bash
            widgetkit --size 1
            ```

            ## Sample

            See [x](nope/gone.md).
            ````

            See [sample](#sample).
        """)
        self.assertEqual(claims, {"#sample": "missing"})

    def test_unreadable_document_or_repository_exits_2(self):
        if os.geteuid() == 0:
            self.skipTest("root can read any file")
        doc = write(self.root, "README.md", "# W\n\nText.\n")
        locked = self.root / "locked"
        locked.mkdir()
        for target, args in ((doc, (str(doc), "--repo", str(self.root))),
                             (locked, (str(doc), "--repo", str(locked)))):
            mode = target.stat().st_mode
            target.chmod(0o000)
            try:
                res = run(VERIFY, *args)
            finally:
                target.chmod(mode)
            self.assertEqual(res.returncode, 2, res.stderr)
            self.assertNotIn("Traceback", res.stderr)

    def test_slugs_match_github_slugger(self):
        # Expected values were produced by github-slugger 2.0.0.
        claims = self.links("""
            # W

            ## Caf\u00e9 \u2461 x

            ## Plan \u24b6

            ## Setup

            ## Setup

            ## Setup 1

            [a](#caf\u00e9--x) [b](#plan-\u24d0) [c](#setup-1) [d](#setup-1-1) [e](#setup-2)
        """)
        self.assertEqual(claims, {"#caf\u00e9--x": "verified", "#plan-\u24d0": "verified", "#setup-1": "verified",
                                  "#setup-1-1": "verified", "#setup-2": "missing"})

    def test_slugs_keep_enclosed_letters_to_the_end_of_each_range(self):
        # Expected values were produced by github-slugger 2.0.0. Each heading
        # holds the first and last letter of a range and the symbol after it.
        headings = ["a \u24e9 \u24ea", "b \U0001F130\U0001F149\U0001F14A", "c \U0001F150\U0001F169\U0001F16A",
                    "d \U0001F170\U0001F189\U0001F18A", "e \U0001F12F"]
        slugs = ["a-\u24e9-", "b-\U0001F130\U0001F149", "c-\U0001F150\U0001F169", "d-\U0001F170\U0001F189", "e-"]
        text = "# W\n\n" + "".join(f"## {h}\n\n" for h in headings) + " ".join(f"[x](#{s})" for s in slugs) + "\n"
        self.assertEqual(self.links(text), dict.fromkeys([f"#{s}" for s in slugs], "verified"))


class LintProse(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_list_rules_needs_no_document(self):
        res = run(LINT, "--list-rules")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("A11Y003", res.stdout)

    def test_long_sentence_across_wrapped_lines(self):
        doc = write(self.root, "notes.md", """
            # Notes

            This sentence is deliberately made extremely long so that it definitely
            exceeds the twenty six word limit that the accessibility rule enforces for
            readers here today and then it keeps going.
        """)
        res = run(LINT, str(doc), "--json")
        rules = [(f["rule"], f["line"]) for f in json.loads(res.stdout)[0]["findings"]]
        self.assertIn(("A11Y003", 3), rules)

    def test_twenty_six_words_is_already_too_long(self):
        words = " ".join(["word"] * 26) + "."
        doc = write(self.root, "notes.md", f"# Notes\n\n{words}\n")
        res = run(LINT, str(doc), "--json")
        self.assertIn("A11Y003", [f["rule"] for f in json.loads(res.stdout)[0]["findings"]])

    def test_unknown_disable_rule_is_an_error(self):
        doc = write(self.root, "notes.md", "# Notes\n\nText.\n")
        self.assertEqual(run(LINT, str(doc), "--disable", "STYLE002").returncode, 2)

    def test_clean_readme_passes(self):
        doc = write(self.root, "README.md", """
            # Widget toolkit

            Build widgets from Python with typed sizes.

            ## Install

            Install the package with pip:

            ```bash
            pip install widgetkit
            ```

            ## Usage

            The following example builds one widget:

            ```python
            from widgetkit import build_widget
            ```

            ## Contributing

            Open an issue before sending a pull request.

            ## License

            MIT
        """)
        res = run(LINT, str(doc))
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertIn("Totals: clean", res.stdout)

    def lint_rules(self, text: str, *extra: str) -> list[str]:
        doc = write(self.root, "README.md", text)
        res = run(LINT, str(doc), "--json", *extra)
        return [f["rule"] for f in json.loads(res.stdout)[0]["findings"]]

    def test_h1_in_code_fence_or_span_is_not_a_second_title(self):
        rules = self.lint_rules("# T\n\n```html\n<h1>Demo</h1>\n```\n\nUse `<h1>` for titles.\n")
        self.assertNotIn("DOC001", rules)

    def test_raw_html_h1_still_counts(self):
        rules = self.lint_rules("# T\n\n<h1>Second</h1>\n")
        self.assertIn("DOC001", rules)

    def test_linked_badges_are_counted_once(self):
        def badges(n: int) -> str:
            one = "[![b](https://img.shields.io/x.svg)](https://ci.example/x) "
            return "# T\n\n" + one * n + "\n\nText.\n"
        self.assertNotIn("RM003", self.lint_rules(badges(6), "--readme"))
        self.assertIn("RM003", self.lint_rules(badges(7), "--readme"))

    def test_plain_badges_still_count(self):
        one = "![b](https://img.shields.io/x.svg) "
        self.assertNotIn("RM003", self.lint_rules("# T\n\n" + one * 6 + "\n", "--readme"))
        self.assertIn("RM003", self.lint_rules("# T\n\n" + one * 7 + "\n", "--readme"))

    def test_description_of_exactly_120_characters_is_flagged(self):
        def para(n: int) -> str:
            return "# T\n\n" + "a" * n + "\n"
        self.assertIn("RM004", self.lint_rules(para(120), "--readme"))
        self.assertNotIn("RM004", self.lint_rules(para(119), "--readme"))

    def test_code001_source_is_not_attributed_to_google_code_samples(self):
        res = run(LINT, "--list-rules")
        block = res.stdout.split("CODE001", 1)[1].split("CODE002", 1)[0]
        self.assertNotIn("Google style: code samples", block)

    def test_style_rules_word_table_matches_linter(self):
        table = (HERE.parent / "references" / "style-rules.md").read_text(encoding="utf-8")
        section = table.split("## Words to cut or replace", 1)[1]
        words = []
        for row in section.splitlines():
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            if not row.startswith("|") or len(cells) < 4 or cells[0] in {"Word or phrase", "---"}:
                continue
            if cells[0].startswith("---") or "not flagged" in cells[0]:
                continue
            for w in cells[0].split(", "):
                words.append(re.sub(r"\s*\(.*?\)", "", w).strip())
        self.assertGreater(len(words), 30, words)
        doc = write(self.root, "w.md", "# T\n\n" + "".join(f"This is {w} here.\n\n" for w in words))
        res = run(LINT, str(doc), "--json")
        flagged = {f["excerpt"] for f in json.loads(res.stdout)[0]["findings"]}
        missing = [w for w in words if not any(f"This is {w} here." == e for e in flagged)]
        self.assertEqual(missing, [])

    def findings(self, text: str) -> list[tuple[str, int]]:
        doc = write(self.root, "page.md", text)
        res = run(LINT, str(doc), "--json")
        return [(f["rule"], f["line"]) for f in json.loads(res.stdout)[0]["findings"]]

    def test_vague_and_bare_url_link_text(self):
        found = self.findings("# T\n\nRead [here](a.md).\n\nRead [the guide](b.md).\n\n"
                              "Read [https://x.example](https://x.example).\n")
        self.assertEqual(found, [("LINK001", 3), ("LINK002", 7)])

    def test_same_link_text_with_two_targets_is_reported_where_they_clash(self):
        found = self.findings("# T\n\n[guide](a.md)\n\n[guide](a.md)\n\n[guide](b.md)\n")
        self.assertEqual(found, [("LINK003", 7)])

    def test_empty_alt_text_is_a_warning_not_an_error(self):
        doc = write(self.root, "page.md", "# T\n\n![](decor.png)\n\n![Chart](chart.png)\n")
        res = run(LINT, str(doc))
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(re.findall(r"(\w+) +L(\d+) +A11Y001", res.stdout), [("WARN", "3")])

    def test_code_fence_without_language_and_long_line(self):
        found = self.findings("# T\n\n```\nx\n```\n\n```text\n" + "a" * 80 + "\n" + "a" * 81 + "\n```\n")
        self.assertEqual(found, [("CODE001", 3), ("CODE003", 9)])

    def test_elided_code_is_flagged(self):
        for code in ("...", "x = 1  ...", "foo(...)", "foo(a, ...)", "[1, 2, ...]", "{a: 1, ...}", "foo(\u2026)"):
            with self.subTest(code=code):
                self.assertEqual(self.findings(f"# T\n\n```python\n{code}\n```\n"), [("CODE002", 4)])

    def test_three_dots_that_are_syntax_are_not_elision(self):
        for lang, code in (("python", "x: tuple[int, ...] = ()"), ("python", "y = a[0, ...]"),
                           ("python", "def f(): ..."), ("python", "name: str = Field(...)"),
                           ("js", "f(...args); const b = [...a, 1];"), ("js", "const c = { ...a };"),
                           ("bash", "go vet ./..."), ("c", "int printf(const char *fmt, ...);"),
                           ("php", "$f = strlen(...);"), ("text", "model(...) runs after eval()"),
                           ("json", '{"out": "f(..., scope=1, ...)", "q": [1, 2]}'),
                           ("python", "print('see f(...)')")):
            with self.subTest(code=code):
                self.assertEqual(self.findings(f"# T\n\n```{lang}\n{code}\n```\n"), [])

    def test_frontmatter_title_counts_as_the_title(self):
        self.assertEqual(self.findings("---\ntitle: Setup\n---\n\nText.\n"), [])
        self.assertEqual(self.findings("---\ntitle: Setup\n---\n\n# Setup\n\nText.\n"), [])
        self.assertIn("DOC001", [r for r, _ in self.findings("---\nslug: x\n---\n\nText.\n")])
        self.assertIn("DOC001", [r for r, _ in self.findings("---\ntitle: S\n---\n\n# A\n\nT.\n\n# B\n\nT.\n")])

    def test_nested_fence_content_is_not_linted_as_prose(self):
        self.assertEqual(self.findings("# T\n\n````markdown\n```bash\nls\n```\n\n[here](a.md)\n````\n"), [])

    def test_unreadable_document_exits_2(self):
        if os.geteuid() == 0:
            self.skipTest("root can read any file")
        doc = write(self.root, "page.md", "# T\n\nText.\n")
        doc.chmod(0o000)
        try:
            res = run(LINT, str(doc))
        finally:
            doc.chmod(0o644)
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertNotIn("Traceback", res.stderr)


class NoWrites(unittest.TestCase):
    def test_scripts_leave_no_bytecode_cache(self):
        cache = HERE / "__pycache__"
        before = set(cache.iterdir()) if cache.exists() else set()
        with tempfile.TemporaryDirectory() as tmp:
            doc = write(Path(tmp), "README.md", "# W\n\nText.\n")
            env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
            for script in (LINT, SCAN):
                args = [str(doc)] if script is LINT else [tmp]
                subprocess.run([sys.executable, str(script), *args], env=env,
                               capture_output=True, check=False)
        after = set(cache.iterdir()) if cache.exists() else set()
        new_files = {p.name for p in after - before if p.name.startswith("verify_claims")}
        self.assertEqual(new_files, set())


class ScanRepo(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-C", str(self.root), "-c", "user.email=t@t", "-c", "user.name=t",
                        *args], check=True, capture_output=True)

    def test_drift_counts_flat_layout_and_excludes_doc_commit(self):
        write(self.root, "setup.py", "from setuptools import setup\nsetup(name='flat')\n")
        write(self.root, "flatpkg/__init__.py", "X = 1\n")
        write(self.root, "README.md", "# Flat\n\nUses `X`.\n")
        try:
            self.git("init", "-q")
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("git not available")
        self.git("add", "-A")
        self.git("commit", "-qm", "both at once")
        data = json.loads(run(SCAN, str(self.root), "--json").stdout)
        readme = next(d for d in data["docs"] if d["path"] == "README.md")
        self.assertEqual(readme.get("source_commits_since_doc_touched"), 0, readme)
        write(self.root, "flatpkg/__init__.py", "X = 2\n")
        self.git("commit", "-qam", "code only")
        data = json.loads(run(SCAN, str(self.root), "--json").stdout)
        readme = next(d for d in data["docs"] if d["path"] == "README.md")
        self.assertEqual(readme.get("source_commits_since_doc_touched"), 1, readme)

    def test_unreadable_directory_exits_2(self):
        if os.geteuid() == 0:
            self.skipTest("root can read any directory")
        locked = self.root / "locked"
        locked.mkdir()
        locked.chmod(0o000)
        try:
            res = run(SCAN, str(locked))
        finally:
            locked.chmod(0o755)
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertNotIn("Traceback", res.stderr)

    def test_nested_conditional_exports_do_not_crash(self):
        write(self.root, "package.json", json.dumps(
            {"name": "j7", "exports": {".": {"import": {"types": "./dist/index.d.ts",
                                                          "default": "./dist/index.js"}}}}))
        write(self.root, "dist/index.js", "export function alpha() {}\n")
        res = run(SCAN, str(self.root), "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout)["public_surface_count"], 1)

    def test_env_var_read_only_under_nested_test_dir_is_ignored(self):
        write(self.root, "src/pkg/tests/t.py", "import os\nos.environ.get('ONLY_NESTED_TEST')\n")
        write(self.root, "src/pkg/a.py", "import os\nos.environ.get('REAL_CONFIG_VAR')\n")
        data = json.loads(run(SCAN, str(self.root), "--json").stdout)
        envs = " ".join(data["gaps"]["undocumented_env_vars"])
        self.assertIn("REAL_CONFIG_VAR", envs)
        self.assertNotIn("ONLY_NESTED_TEST", envs)

    def test_docstring_does_not_promise_stale_commands_or_config_keys(self):
        doc = " ".join(SCAN.read_text(encoding="utf-8").split('"""', 2)[1].split())
        self.assertNotIn("commands that no longer exist", doc)
        self.assertNotIn("config key", doc)

    def test_no_public_names_found_is_not_reported_as_no_gap(self):
        write(self.root, "Cargo.toml", '[package]\nname = "crate"\n')
        write(self.root, "src/lib.rs", "pub fn alpha() {}\n")
        write(self.root, "README.md", "# crate\n\nText.\n")
        res = run(SCAN, str(self.root))
        self.assertNotIn("every public name", res.stdout)
        self.assertIn("public names: none found", res.stdout)

    def test_qualified_name_counts_as_documented(self):
        write(self.root, "pyproject.toml", '[project]\nname = "widgetkit"\n')
        write(self.root, "src/widgetkit/__init__.py", "def build_widget(): pass\ndef resize(): pass\n"
              "def size(): pass\n")
        write(self.root, "README.md", "# W\n\nCall `widgetkit.build_widget()`, `widgetkit.core.resize()` "
              "and read `photo.size`.\n")
        gaps = json.loads(run(SCAN, str(self.root), "--json").stdout)["gaps"]
        self.assertEqual(gaps["undocumented_public_names"], ["size (src/widgetkit/__init__.py)"])

    def test_no_gap_message_when_every_found_name_is_documented(self):
        write(self.root, "pkg/__init__.py", "def alpha(): pass\n")
        write(self.root, "README.md", "# W\n\nCall `alpha()`.\n")
        res = run(SCAN, str(self.root))
        self.assertIn("none: every public name, env var", res.stdout)


class Meta(unittest.TestCase):
    def test_verify_claims_docstring_does_not_promise_a_line_for_every_claim(self):
        doc = " ".join(VERIFY.read_text(encoding="utf-8").split('"""', 2)[1].split())
        self.assertNotIn("when verified, a `file:line` citation", doc)

    def test_run_from_anywhere_commands_do_not_use_relative_paths(self):
        assert __doc__ is not None
        doc = __doc__.split("Run from anywhere", 1)[1].split("Each test", 1)[0]
        commands = [ln.strip() for ln in doc.splitlines() if ln.strip().startswith("python3")]
        self.assertTrue(commands)
        for cmd in commands:
            self.assertNotRegex(cmd, r"(?<![\w/.-])scripts/", cmd)
            self.assertNotRegex(cmd, r"-s scripts\b", cmd)

    def test_suite_runs_from_another_working_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = subprocess.run(
                [sys.executable, "-I", str(HERE / "test_scripts.py"),
                 "LintProse.test_list_rules_needs_no_document"],
                capture_output=True, text=True, cwd=tmp, check=False,
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
