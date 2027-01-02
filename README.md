# claude-code-toolkit

`objones` is my personal Claude Code plugin: skills, hooks and rules that build up from real work. It holds many small skills, one per job, and no benchmarks. When a session goes well, `/skillify` turns it into a skill; when a skill falls short, `/refine-skill` fixes it. Each change arrives as a pull request, and once merged, every project gets it.

## Install

In Claude Code:

```
/plugin marketplace add objones25/claude-code-toolkit
/plugin install objones@objones25
```

Two optional plugins come from the same marketplace, so their skills are listed only where you want them:

```
/plugin install objones-ml@objones25        # GPU budgets, model comparison, training health, document pipelines
/plugin install objones-extras@objones25    # app packaging, demo videos, picture pieces, home and device jobs
```

Install `objones-ml` inside a project with `claude plugin install objones-ml@objones25 --scope project`.

Turn on auto-update so merged skills arrive without a manual update. In `~/.claude/settings.json`:

```json
"extraKnownMarketplaces": {
  "objones25": {
    "source": { "source": "github", "repo": "objones25/claude-code-toolkit" },
    "autoUpdate": true
  }
}
```

Claude Code then refreshes the plugin within ten minutes of your first message in a session; run `/reload-plugins` to load it in that session. Without auto-update, open `/plugin` > Marketplaces, select `objones25` and choose "Update marketplace".

The hooks need `python3` (3.10 or later). For type errors after each edit, also install the `pyright-lsp` plugin.

### Rules

A plugin cannot install rules, so they come from a clone. `/skillify` and `/refine-skill` also use this clone, at `~/claude-code-toolkit`:

```bash
git clone https://github.com/objones25/claude-code-toolkit ~/claude-code-toolkit
python3 ~/claude-code-toolkit/scripts/install_rules.py            # copy into ~/.claude/rules/objones/
python3 ~/claude-code-toolkit/scripts/install_rules.py --link     # or symlink, so `git pull` updates them
python3 ~/claude-code-toolkit/scripts/install_rules.py --uninstall
```

Keep the clone on `main`. The script only replaces its own `objones/` folder.

## Adding to it

| Command | What it does |
| --- | --- |
| `/skillify [name] [transcripts]` | Turns what this session learned into a new skill, rule or hook. Given the paths of earlier sessions' transcripts, it uses those instead; with several, it merges the lessons that repeat and asks before writing. A lesson that only fits the current repository goes in that repository's `.claude/skills/`; anything else goes to this plugin through a pull request. |
| `/refine-skill <name> [transcripts]` | Updates an existing skill with a correction from this session, or from the transcripts given, through a pull request. |
| `/review-sessions <transcripts>` | Reviews past sessions: what cost the most time or money and why, what happened to earlier advice, and the few changes worth making. A script lays out each transcript and checks every quote and duration in the findings. It changes nothing until you say which changes to make. |
| `/doctor-plus` | Runs `/doctor`, then audits the workspace's CLAUDE.md, skills, rules and memory against the Claude 5 context-engineering shifts. Reports first, changes nothing until you approve. |

Both `/skillify` and `/refine-skill` check their work against [skills/skillify/checklist.md](skills/skillify/checklist.md), which holds the standards for skills, hooks and rules.

## What is in it

- **Skills**, one folder per job: the ones for everyday work in [skills/](skills/), and the optional plugins' in [ml/skills/](ml/skills/) and [extras/skills/](extras/skills/).
- **Agents** in [agents/](agents/). `lean-worker` does delegated work with shell, file and web tools only, which costs less than a general-purpose agent. `checker` reviews code or checks claims on Sonnet and changes nothing. `builder` implements one task test-first on Sonnet and summarises its context at 200k tokens, because long building agents spent most of their cost rereading their own conversation.
- **Hooks** block risky git and shell commands, leave merging pull requests to you, stop calls that name a path that isn't there, keep model weights and secrets out of commits, stop edits that loosen linter settings, format Python with ruff where the project uses it, recap a folder's latest sessions when one starts, notify you when Claude is waiting, warn when the computer is overloaded, and restore git state after compaction. See [hooks/README.md](hooks/README.md).
- **Rules** set standards for code style, Python, security, shell scripts, tests, verification and writing. See [rules/](rules/).

## License

Apache-2.0
