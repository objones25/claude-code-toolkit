---
name: be-ambitious
description: Rewrites a task prompt at a more ambitious level. Finds the goal beyond the goal, picks which kinds of ambition fit (outcome, depth, range), and returns the rewritten prompt ending with an outside check of what counts as a pass. Use when the user types /be-ambitious with a task.
disable-model-invocation: true
argument-hint: "<task>"
---

# Be ambitious

Rewrite the task in `$ARGUMENTS` so it asks for a better result, judged by something other than Claude. Better, not bigger: more features, pages or steps count only when they make the result better.

## The three kinds of ambition

- **Outcome.** Ask for the goal beyond the task. "Fix this late report" becomes "make every report land on time". Look at the files, the project and the conversation to find what the task is for.
- **Depth.** Say what a top expert in this field would actually do here beyond what was asked, and ask for that. Telling a model to act like a professional only changes its vocabulary; name the concrete things the expert does.
- **Range.** For work that matters most, bring in three or four roles that would make it better (an analyst, an editor, a tough customer). Each one does its real job on the work, then their findings are combined into one result.

Most tasks need one or two. Pick only the kinds that change the result, and skip range for small or routine work.

## The outside check

The rewritten prompt ends with what counts as a pass, checkable without trusting Claude's own judgement: a test that passes, numbers that trace back to a source file, a command's output, a measurable target, or a named person's sign-off. "Looks good" and "high quality" are not checks.

Name the ways the task could look finished and still be wrong, and pick a check that the most harmful of them would fail. "Move login to the new API" can end with everyone signed out, and a successful new login won't show it; a session opened before the change that still works after it will. If the user hasn't said which outcome they want, write the one you assumed into the prompt so they can correct it.

Have the prompt ask for the check's actual output in the final reply, because the user wasn't there to see it run.

## Reply

Use this shape exactly, then stop. Don't start the work; the user runs the prompt.

1. **Goal beyond the goal:** one line.
2. **Kinds that fit:** the kinds you picked, each with a short reason.
3. **Rewritten prompt:** in a code block, ready to paste, ending with the outside check.
