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

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/label.py" run --turns-max 100   # costs a little: asks Claude Haiku what each new turn was
```

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/plate.py" week          # the last seven days as JSON: days against the usual, cargo by kind, top lists
python3 "${CLAUDE_SKILL_DIR}/scripts/plate.py" page --open   # the same days drawn on the schooner Thomas W. Lawson, in the browser
```

Asked for the plate with no question, run `page --open` and say the headline.

## What keeps it current

Nobody runs these by hand. A SessionStart and SessionEnd hook (`scripts/card_hook.py`) draws the card from the ledger, then starts `plate.py refresh` detached. The first session of a day gets the whole ship, later ones three lines. The refresh reads only the new transcript lines, labels up to 30 new turns, and stores `week.json` and the page, so a session start never waits on the transcripts and its card counts up to the last refresh. It opens the page on the first session of each day. One refresh runs at a time, and `refresh.log` holds the last one's errors.

The plan's weekly limit reaches Claude Code only through the status line. To open the card with it and draw it as the ship's load line, set this in `~/.claude/settings.json`; each reading is kept in `limits.json`:

```json
"statusLine": {"type": "command", "command": "python3 <this skill's folder>/scripts/statusline.py"}
```

The week is the seven local days that end today. A day's "usual" is the median of that weekday over the earlier weeks, and is left out until there are three.

When reporting numbers from it, say these with them:

- The card's forecast for the weekly limit assumes the rate so far continues. It is left out for the first day of the limit's week.
- Dollars are list prices on the date in `PRICES_AS_OF`, an estimate. On a plan the bill is fixed, and the plan's limit percentages are not in the ledger.
- `unpriced` replies come from a model or speed with no price in `ledger.py`. Name the model and add its price there; don't leave them out silently.
- The ledger covers this machine's Claude Code only, and misses the small side calls Claude Code never writes to a transcript (about 7% of its own session totals when measured on 2026-12-29).
- Days are local time. `skill` is filled for a minority of replies, so call it "tagged to a skill", never a share of all usage.
- Kind of work: a subagent is sorted by rules from its job description. A main-conversation turn takes the label Claude Haiku gave it, if `label.py` has run since it finished, and otherwise is sorted by rules from what it did, which is much less reliable. Say what share was labelled (`labelled_usd` of `main_usd` from `kinds.spend`). `label.py` sends each turn's prompts and command heads to Haiku through the user's own `claude`, and nothing runs it automatically. "review" includes testing and evaluating; what fits nothing is "unsorted" and is reported as such.
