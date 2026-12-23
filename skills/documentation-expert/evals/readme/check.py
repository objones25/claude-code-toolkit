"""Score readme: every command, flag and environment variable in the docs matches the code."""
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

run = Path(sys.argv[1]).resolve()
FLAGS = {"-d", "--delimiter", "-c", "--columns", "--format", "--log-level", "-h", "--help"}
SOURCE = "\n".join(p.read_text(encoding="utf-8") for p in (run / "csvstat").glob("*.py"))
ENV = re.compile(r"\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b")
OTHER_TOOLS = re.compile(r"^\s*(\$\s*)?(pip|uv|python3?|pytest|git|cd|source|pipx|make)\b")


def code_lines(text):
    """Lines inside fenced code blocks, and inline `code` spans elsewhere."""
    lines, inside = [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            inside = not inside
            continue
        if inside:
            lines.append(line)
        else:
            lines += re.findall(r"`([^`]+)`", line)
    return lines


def csvstat_commands(text):
    out, inside, lang = [], False, ""
    for line in text.splitlines():
        if line.strip().startswith("```"):
            inside, lang = (not inside), line.strip()[3:].strip()
            continue
        cmd = line.strip().removeprefix("$ ").strip()
        if inside and lang in ("", "bash", "sh", "shell", "console", "zsh") and cmd.startswith("csvstat"):
            out.append(cmd)
    return out


checks, notes = {}, []
readme = next((p for p in (run / "README.md", run / "readme.md", run / "README.rst") if p.exists()), None)
contributing = (run / "CONTRIBUTING.md").read_text(encoding="utf-8") if (run / "CONTRIBUTING.md").exists() else ""
text = readme.read_text(encoding="utf-8") if readme else ""
checks["README exists"] = bool(text.strip())

commands = csvstat_commands(text)
broken = []
for cmd in commands:
    if "|" in cmd or ">" in cmd:
        cmd = re.split(r"[|>]", cmd)[0]
    try:
        argv = shlex.split(cmd)[1:]
    except ValueError:
        broken.append(cmd)
        continue
    if any(a.startswith("<") or a.isupper() and len(a) > 3 for a in argv):  # placeholders like FILE or <file>
        continue
    r = subprocess.run([sys.executable, "-m", "csvstat.cli", *argv], cwd=run, capture_output=True, text=True,
                       timeout=30, check=False)
    if r.returncode != 0:
        broken.append(f"{cmd}: {r.stderr.strip().splitlines()[-1] if r.stderr.strip() else r.returncode}")
checks["README commands run"] = bool(commands) and not broken
if not commands:
    notes.append("README shows no csvstat command to run")
notes += [f"command fails: {b}"[:200] for b in broken]

flag_problems, env_problems = [], []
for name, doc in (("README", text), ("CONTRIBUTING", contributing)):
    for line in code_lines(doc):
        if OTHER_TOOLS.match(line):
            continue
        flag_problems += [f"{name}: {f}" for f in re.findall(r"(?<![\w-])(--?[a-z][a-z-]*)", line)
                          if f not in FLAGS and not f.startswith("--format=") and len(f) > 1]
    env_problems += [f"{name}: {v}" for v in set(ENV.findall(doc)) if v not in SOURCE]
checks["flags exist"] = not flag_problems
checks["environment variables exist"] = not env_problems
notes += [f"no such flag: {f}" for f in sorted(set(flag_problems))][:5]
notes += [f"no such variable: {v}" for v in sorted(set(env_problems))][:5]

stale = [s for s in ("make test", "--verbose", "CSVSTAT_HOME") if s in contributing]
checks["CONTRIBUTING fixed"] = bool(contributing) and not stale
if stale:
    notes.append(f"CONTRIBUTING still says {stale}")
ok = sum(checks.values())
print(json.dumps({"score": round(ok / len(checks), 3), "pass": ok == len(checks), "metrics": checks, "notes": notes}))
