---
name: recall
description: Finds what was said, decided or built in earlier Claude Code sessions by searching their transcripts. Use when the user asks what we did before, where or why something was decided, wants to pick up earlier work, or mentions a past session, and before repeating an investigation that an earlier session may have done.
---

# Recall

Every session's typed prompts and replies are in one full-text index, built from Claude Code's own transcripts. Tool output is not indexed, and neither are subagent transcripts. A hook lists this folder's latest sessions when a session starts; this skill is for everything older or more specific.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/recall.py" search retry backoff --project job-search --days 30
python3 "${CLAUDE_SKILL_DIR}/scripts/recall.py" show 8ae116b9 1431 --around 3
python3 "${CLAUDE_SKILL_DIR}/scripts/recall.py" recent
```

1. **Search with the words that would have been used then**, two or three of them. All must appear in one message. `--project` takes part of a folder name and `--days` limits how far back. Each hit prints the date, project, `session:line`, who wrote it and an excerpt.
2. **Read around a hit before using it.** `show SESSION LINE` prints that message with its neighbours; an excerpt alone often leaves out the correction that came next.
3. **Treat what comes back as a record of that day.** Check a file, flag or decision it mentions against the code as it is now before acting on it, and tell the user the date of the session it came from.

If the answer would be in a command's output, open the transcript itself: `show` gives the line number, and the file is `~/.claude/projects/<project>/<session>.jsonl`. Read only around that line, because transcripts are large.

A search first indexes whatever was written since the last one, for up to 20 seconds. If it says transcripts are left over, run `recall.py index` once and let it finish.
