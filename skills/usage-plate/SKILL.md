---
name: usage-plate
description: Reports where Claude Code usage went, from a local ledger of every reply in the transcripts, by day, model, project, session, main conversation against subagents, and kind of work (build, fix, review, research, write). Use when the user asks how much they used or spent this week or on a day, what a project, session or subagent cost, or how usage splits between building, reviewing and research.
---

# Usage plate

A SQLite ledger at `~/.claude/usage-plate/ledger.sqlite` holds one row per reply, read from Claude Code's transcripts. Query it; never sum the transcripts directly, because a reply is written as several lines that each repeat its whole usage, and a plain sum comes out two to three times too high.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger.py" update                  # read what was added since the last run
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger.py" spend --by day --days 7  # or model, side, project, session, agent
```

The first `update` reads every transcript and takes about half a minute; later ones read only new lines. For anything `spend` doesn't group by, query the tables with `sqlite3`: `replies` (tokens, `usd`, `ts` in Unix seconds, `session`, `agent`, `prompt`, `project`, `model`, `skill`), `tools`, `prompts`, `agents` (a subagent's type and description) and `sessions` (titles). `kinds.spend` in `scripts/kinds.py` gives dollars by kind of work.

When reporting numbers from it, say these with them:

- Dollars are list prices on the date in `PRICES_AS_OF`, an estimate. On a plan the bill is fixed, and the plan's limit percentages are not in the ledger.
- `unpriced` replies come from a model or speed with no price in `ledger.py`. Name the model and add its price there; don't leave them out silently.
- The ledger covers this machine's Claude Code only, and misses the small side calls Claude Code never writes to a transcript (about 7% of its own session totals when measured on 2026-12-29).
- Days are local time. `skill` is filled for a minority of replies, so call it "tagged to a skill", never a share of all usage.
- Kind of work is sorted by rules, with no model: a subagent by its job description, a turn by what it did. "review" includes testing and evaluating. What fits no rule is "unsorted" and is reported as such.
