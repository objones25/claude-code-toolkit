---
name: trial-on-a-copy
description: Tries a change to an AI feature with real models on a private copy of the real data, reads the results and fixes what they show before the change is merged. Use when a prompt, model, threshold or agent step was changed and the tests only use stand-in answers, before a job rewrites or deletes stored data, or when the user asks whether an agent's output is any good.
---

# Trial on a copy

Tests with stand-in answers show that the code runs, not that the output is good. In the first use of this, 439 tests passed and a two-cent trial then found four faults: overlong rewrites, a check too weak, a check too strict, and a false claim that passed review.

## Before

- **Ask first**, with what it does, an estimate from this project's own past calls, and a ceiling. Trials spend on the same key but usually aren't in the app's own total, so add them to the day's spending yourself and tell the user.
- **Copy the data** with `sqlite3 "file:<db>?mode=ro" ".backup <copy>"`, never `cp` of a database in use. In the copy, turn off watched folders and background jobs. Have the script assert that it runs on the copy.
- **Rehearse** the whole script with stand-in answers. This also proves that the output file is written before anything is paid for.
- **Check that the key is found**, printing only yes or no. A git worktree doesn't contain the ignored `.env`. If a rule stops you from reading the file, ask whether the script may load it. Don't work around the rule.

## Run

- About 30 items: a few known bad ones, the rest random with a fixed seed. Run independent calls in parallel, so that it takes about a minute.
- Set the spending ceiling in the script.
- Log every answer and **every check's score**, not only what was kept. Then a threshold can be judged again without paying again, and you can see what was turned down.

## Read

Read before and after side by side, every item. Counts such as "14 of 30 changed" say nothing about quality. Look for:

- statements the source doesn't support, and lost conditions, numbers or examples
- good results that were turned down, as well as bad ones that passed
- text that refers to things the reader can't see

Check any claim presented as new by working it out yourself. The model reviewing it can be wrong the same way as the model that wrote it.

## Fix and repeat

Turn each fault into a test where code can catch it, and otherwise into a clearer prompt or threshold. To check a stricter judge, run it several times on one known good and one known bad case: a single pass hides how often it changes its mind.

Then run on **items the fixes have never seen**, with a new seed and a fresh copy. The first sample has shaped the prompt and will look better than the rest.

## Report

Say what the trial found, including what it got wrong; one or two real before-and-after examples; the cost; and which changed parts were not tried. If the change overwrites data for good, say so before the merge and give the backup command. Delete the copy, and only what you made.

For choosing between models use a labeled set instead. This is for seeing whether one change is good enough to ship.
