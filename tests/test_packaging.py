"""The marketplace, the plugin manifests and the folders agree with each other."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLUGINS = REPO / "plugins"
EXPECTED = {
    "objones-core": {
        "async-expert", "bash-scripting-specialist", "design-patterns-expert", "documentation-expert",
        "install-rules", "negative-space-programming", "observability-expert", "pytest-expert", "scriptify",
    },
    "objones-ml": {
        "massively-parallel-rl", "pytorch", "robot-learning-expert", "scientific-computing",
        "transformer-architecture",
    },
    "objones-tooling": {"audit-skill", "hook-writer", "setup", "skill-builder"},
    "objones-agents": {"building-effective-agents"},
    "objones-research": {"paper-writing"},
}
HOOKS = {
    ("PreToolUse", "Bash", "hooks/bash_guard.py"),
    ("PreToolUse", "Write|Edit|MultiEdit|Bash", "hooks/prose_guard.py"),
    ("PreToolUse", "Edit|Write|Bash", "hooks/weakening_edit_guard.py"),
    ("PostToolUse", "Edit|Write", "hooks/ruff_on_edit.py"),
    ("Stop", None, "hooks/test_weakening_guard.py"),
    ("Stop", None, "hooks/prose_guard.py"),
    ("SessionStart", None, "skills/scriptify/hooks/session_index.py"),
}
RESEARCH_HOOKS = {
    ("PostToolUse", "Edit|Write|MultiEdit", "hooks/paper_lint_on_edit.py"),
}


def marketplace() -> dict:
    return json.loads((REPO / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))


def manifest(plugin: str) -> dict:
    return json.loads((PLUGINS / plugin / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))


def plugin_hooks(plugin: str) -> list[tuple[str, str | None, dict]]:
    events = json.loads((PLUGINS / plugin / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
    return [(event, group.get("matcher"), hook) for event, groups in events.items()
            for group in groups for hook in group["hooks"]]


def core_hooks() -> list[tuple[str, str | None, dict]]:
    return plugin_hooks("objones-core")


def script_of(hook: dict) -> str:
    [path] = hook["args"]
    root, _, script = path.partition("/")
    assert (hook["type"], hook["command"], root) == ("command", "python3", "${CLAUDE_PLUGIN_ROOT}")
    return script


def test_plugins_hold_the_agreed_skills():
    found = {plugin: {md.parent.name for md in (PLUGINS / plugin / "skills").glob("*/SKILL.md")} for plugin in EXPECTED}
    assert found == EXPECTED


def test_no_skill_is_left_outside_a_plugin():
    listed = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "*SKILL.md"], cwd=REPO,
                            capture_output=True, text=True, check=True).stdout.splitlines()
    stray = {path for path in listed if not path.startswith(("archive/", "plugins/"))}
    assert not stray, f"move these into a plugin: {sorted(stray)}"
    assert {folder.name for folder in PLUGINS.iterdir() if folder.is_dir()} == set(EXPECTED)


def test_marketplace_and_manifests_agree():
    entries = marketplace()["plugins"]
    assert [entry["name"] for entry in entries] == list(EXPECTED)
    for entry in entries:
        plugin = manifest(entry["name"])
        assert entry["source"] == f"./plugins/{entry['name']}"
        assert plugin["name"] == entry["name"]
        assert plugin["license"] == "Apache-2.0"
        assert "version" not in entry and "version" not in plugin, "a version would stop updates reaching people"


def test_hooks_json_registers_every_hook():
    assert {(event, matcher, script_of(hook)) for event, matcher, hook in core_hooks()} == HOOKS


def test_research_hooks_json_registers_its_hook():
    hooks = plugin_hooks("objones-research")
    assert {(event, matcher, script_of(hook)) for event, matcher, hook in hooks} == RESEARCH_HOOKS
    for _, _, hook in hooks:
        assert (PLUGINS / "objones-research" / script_of(hook)).is_file()
        assert hook["timeout"] > 0 and "onFailure" not in hook


def test_only_core_and_research_have_hooks():
    assert {p.parent.parent.name for p in PLUGINS.glob("*/hooks/hooks.json")} == {"objones-core", "objones-research"}


def test_hook_scripts_exist_and_only_the_git_guard_blocks_on_failure():
    for _, _, hook in core_hooks():
        script = script_of(hook)
        assert (PLUGINS / "objones-core" / script).is_file(), script
        assert hook["timeout"] > 0
        assert (hook.get("onFailure") == "block") == (script == "hooks/bash_guard.py"), script


def test_the_by_hand_settings_match_the_plugins_hooks():
    guide = (PLUGINS / "objones-core/hooks/README.md").read_text(encoding="utf-8")
    [settings] = [block for block in re.findall(r"```json\n(.*?)```", guide, re.DOTALL) if '"PreToolUse"' in block]
    by_hand = {(event, group.get("matcher"), Path(hook["command"].rstrip('"')).name, hook["timeout"], hook.get("onFailure"))
               for event, groups in json.loads(settings)["hooks"].items() for group in groups for hook in group["hooks"]}
    plugin = {(event, matcher, Path(script_of(hook)).name, hook["timeout"], hook.get("onFailure"))
              for event, matcher, hook in core_hooks() if event != "SessionStart"}
    assert by_hand == plugin


def test_skills_do_not_claim_another_licence():
    claims = {md.parent.name: found[1] for md in PLUGINS.glob("*/skills/*/SKILL.md")
              if (found := re.search(r"^license: *(.+)$", md.read_text(encoding="utf-8"), re.MULTILINE))}
    assert set(claims.values()) <= {"Apache-2.0"}, claims


def test_agent_paths_in_manifests_exist():
    agents = {plugin: manifest(plugin).get("agents", []) for plugin in EXPECTED}
    assert agents["objones-tooling"] == ["./skills/skill-builder/agents/skill-grader.md"]
    assert agents["objones-research"] == ["./skills/paper-writing/agents/paper-reviewer.md"]
    for plugin, paths in agents.items():
        for path in paths:
            assert (PLUGINS / plugin / path).is_file(), path
