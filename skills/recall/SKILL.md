---
name: recall
description: Finds what was said, decided, built or corrected in earlier Claude Code sessions by searching their transcripts, subagent reports and imported notes. Use when the user asks what we did before, where or why something was decided, what a subagent's research found, what they have corrected before, wants to pick up earlier work, or mentions a past session, and before repeating an investigation that an earlier session may have done.
---

# Recall

One full-text index holds what the user typed, what Claude replied and what subagents reported in every session, built from Claude Code's own transcripts. Other tool output is not indexed. Notes imported from claude-mem sit beside them and are marked `[claude-mem]`. A hook lists this folder's latest sessions when a session starts; this skill is for everything older or more specific.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/recall.py" search nature kit rivers mountains research --project Design --days 30
python3 "${CLAUDE_SKILL_DIR}/scripts/recall.py" show 8ae116b9 1431 --around 3
python3 "${CLAUDE_SKILL_DIR}/scripts/recall.py" corrections --project job-search
python3 "${CLAUDE_SKILL_DIR}/scripts/recall.py" recent
```

1. **Search with the words that would have been used then.** Any of them may match, and messages with more of them, and rarer ones, come first, so add words to narrow. It matches words and their endings, not meaning: try the other name for a thing if the first finds nothing. `--project` takes part of a folder name, `--days` limits how far back, and `--limit 50` reaches past the first ten. Each hit prints the date, project, the session and line, who wrote it and an excerpt.
2. **Read around a hit before using it.** `show` takes the session and line exactly as a hit prints them, and gives that message with its neighbours. An excerpt alone often leaves out the correction that came next.
3. **Treat what comes back as a record of that day.** Check a file, flag or decision it mentions against the code as it is now before acting on it, and tell the user the date of the session it came from. An imported note is a model's summary of a session, one step further from what happened than the transcript.

`corrections` lists the typed prompts where the user said something was wrong, generic, unasked for or repeated, newest first, each with the line that shows it. Use it to see what this user has objected to in a project before drafting there, and when gathering lessons for a skill.

If the answer would be in a command's output, open the transcript itself: the file is `~/.claude/projects/<project>/<session>.jsonl`. Read only around the line a hit gives, because transcripts are large.

A search first indexes whatever was written since the last one, for up to 20 seconds. If it says files are left over, run `recall.py index` once and let it finish. `recall.py import-claude-mem` copies notes from `~/.claude-mem/claude-mem.db` into `~/.claude/recall/imported/`, adding only new ones; after that the database is no longer needed.
