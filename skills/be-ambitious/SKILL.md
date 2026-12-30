---
name: be-ambitious
description: Rewrites a task prompt at a more ambitious level. Finds the goal beyond the goal, picks which kinds of ambition fit (outcome, depth, range), and returns the rewritten prompt ending with an outside check of what counts as a pass. Use when the user types /be-ambitious with a task.
disable-model-invocation: true
argument-hint: "<task>"
---

# Be ambitious

Rewrite the task in `$ARGUMENTS` so it asks for a better result, judged by something other than Claude. Better, not bigger: more features, pages or steps count only when they make the result better.

## Look at it first

If the task is about something that can be opened or run, such as a site, an app or a report, use the current version the way its user does before you write. Source files don't show what a visitor sees: a prompt for a home page, written from the code alone, added controls to a graphic that made no sense at first sight, and the idea was dropped as soon as the page was opened. If you can't open it, say so in the reply.

## The three kinds of ambition

- **Outcome.** Ask for the goal beyond the task. "Fix this late report" becomes "make every report land on time". Look at the files, the project and the conversation to find what the task is for.
- **Depth.** Say what a top expert in this field would actually do here beyond what was asked, and ask for that. Telling a model to act like a professional only changes its vocabulary; name the concrete things the expert does.
- **Range.** For work that matters most, bring in three or four roles that would make it better (an analyst, an editor, a tough customer). Each one does its real job on the work, then their findings are combined into one result.

Most tasks need one or two. Pick only the kinds that change the result, and skip range for small or routine work.

## The outside check

The rewritten prompt ends with what counts as a pass, checkable without trusting Claude's own judgement: a test that passes, numbers that trace back to a source file, a command's output, a measurable target, or a named person's sign-off. "Looks good" and "high quality" are not checks.

Name the ways the task could look finished and still be wrong, and pick a check that the most harmful of them would fail. "Move login to the new API" can end with everyone signed out, and a successful new login won't show it; a session opened before the change that still works after it will.

Have the prompt ask for the check's actual output in the final reply, because the user wasn't there to see it run.

## Reply

Use this shape exactly, then stop. Don't start the work; the user runs the prompt.

1. **Goal beyond the goal:** one line.
2. **Kinds that fit:** the kinds you picked, each with a short reason.
3. **My guesses:** up to three things the user didn't say whose answer would change the prompt most, such as which outcome they want, where the result should live or what form it takes. Give your best guess for each. Leave this out if there are none. A guess that is only inside the prompt gets missed: a design library was set up in the wrong place, and the user found out after the build had started.
4. **Rewritten prompt:** in a code block, ready to paste, built on those guesses and ending with the outside check.
