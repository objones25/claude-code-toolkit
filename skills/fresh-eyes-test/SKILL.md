---
name: fresh-eyes-test
description: Tests work on viewers or agents who have no hints about it. Use to check whether a drawing, icon or page is recognised, whether a brief, spec, doc or skill is enough to work from, or whether a new version really gives better results than the old one in a blind comparison.
---

# Fresh-eyes test

A subagent is not a fresh viewer. It inherits project context, and in two sessions the first round had to be thrown out because viewers had been told what kind of thing they were looking at.

Before making anything, write down the tasks, the expected answers and the pass mark. Report the result against that mark even when it is a fail, and say what the test doesn't show.

## Is it recognised?

1. Copy the images outside the project under random names, one folder per viewer, each in a different order. Keep the key elsewhere. Mix in unrelated subjects, because a set on one theme nudges the answers.
2. Give each size its own viewers: one who has seen the large version can't judge the small one.
3. Start three viewers per set, each from inside its image folder. These flags keep out project files, plugins, hooks and memory:

```bash
claude -p "$PROMPT" --safe-mode --tools Read --allowedTools Read --strict-mcp-config --no-session-persistence > ../viewer-a.txt
```

The prompt asks the viewer to open each image in order and say what it shows, with a confidence and a second guess unless that is high; to name any existing design it resembles; not to change earlier answers; to open nothing else; and to end with a `HINTS:` line quoting anything in its context that suggests what the images show, or "none".

4. If a viewer reports a hint, the round is void. Fix the leak and repeat it.
5. By default a subject passes when two of three name it. Redraw what fails and test it again.

A sketch that passes says nothing about the finished drawing. Test that too, without captions or page text, and again after its shape changes.

## Is it enough to work from?

Do this before the real build. Give a fresh agent only what a builder will get. Ask what is missing or contradictory, what it would have to guess, and whether the arithmetic holds at real sizes. One such reader found a formula that gave 10 m ripples in a light breeze.

Answer its questions in the brief, not in a reply, then test the new brief on a new agent.

To trial a skill or guide, give each agent one short request in a real person's words and its own copy of the repo. Search the copies for the expected answers first. Git history can hold them too, and deleting branches or tags leaves the old commits readable, so delete the copy's `.git`. If the project's checks need a repo, run `git init` there and make one new commit.

## Is the new version better?

1. Write the tasks before the new work has any ideas in it, so they can't be shaped to suit it.
2. Do each task twice, with identical instructions apart from the version used.
3. Show the user pairs in random order and on random sides. Hold back which is which, and any count that hints at it, until every pick is in.
4. Count separately how often the new thing was used. In one comparison the user preferred the new version in 4 of 6 pairs, but none of those four had used the new parts, so the wins weren't evidence for them.
5. Write new tasks for the next round.
