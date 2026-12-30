---
name: refine-skill
description: Updates an existing objones skill, rule or hook with lessons from this session, or from earlier sessions given as transcript paths, such as a correction the user had to make, a step the skill missed or steps it wastes, and opens a pull request. Use when the user types /refine-skill.
disable-model-invocation: true
argument-hint: "<skill-name> [what went wrong] [transcript.jsonl ...]"
---

# Refine a skill

1. **Find what to change.** Name the gap: what the skill made Claude do wrong or forget in this session, and what fixed it. If the user gave a reason with the command, start from that. If they gave transcript paths, use those sessions instead, as step 1 of `skills/skillify/SKILL.md` describes, and keep only the lessons about this skill. If the complaint is that the skill is slow or expensive, or no gap is named, look for waste as below.
2. **Open a worktree** as in step 3 of `skills/skillify/SKILL.md`, on a branch named `refine/<name>`. Read the whole skill there before editing.
3. **Edit.** Fix the cause, not the symptom: rewrite the rule around its reason, and cut lines the sessions showed are not needed. A refined skill is often shorter. A rule that must hold every time becomes a hook. Check the result against `skills/skillify/checklist.md` until it passes.
4. **Check and open the pull request** as in step 5 of `skills/skillify/SKILL.md`. The pull request body says what went wrong and what the change does about it.

## Look for waste

The usage ledger already holds what the skill did in real runs, so nothing needs running again. The user has ruled out benchmark runs for skills. List the calls of its last five runs:

```bash
python3 "${CLAUDE_SKILL_DIR}/../usage-plate/scripts/ledger.py" update
sqlite3 -readonly ~/.claude/usage-plate/ledger.sqlite "
  with runs as (select session from replies where skill = 'objones:<name>' group by session order by max(ts) desc limit 5)
  select substr(r.session, 1, 8), time(r.ts, 'unixepoch', 'localtime'), t.name, replace(t.detail, char(10), ' ')
  from replies r join tools t on t.reply = r.id
  where r.skill = 'objones:<name>' and r.session in runs order by r.session, r.ts"
```

`detail` is cut at 120 characters, and only some replies are tagged with a skill, so open the transcript where a call matters. Look for what several runs share:

| Every run | Change |
| --- | --- |
| makes the same lookups, or looks up how to call a script | put them in the skill as one command |
| writes nearly the same script | add it to `scripts/` |
| reads detail that few runs use | move it to its own file, and say when to read it |
| redoes the whole result after a small correction | say how to redo only that part |

Leave a check in place if it has caught something, and leave whatever the user asked for, even when it is slow. In the pull request, give the calls you counted, and don't claim a saving until later real runs show it.
