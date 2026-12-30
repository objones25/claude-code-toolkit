---
name: self-improving-prompt
description: "Makes an agent improve itself: it measures its own output, proposes changes to its instructions and keeps only those that prove better on unseen items. Use when the user wants an agent to learn or self-reflect, or asks whether a learning loop is really learning."
---

# Self-improving prompt

Reference implementation: the user's private repo `objones25/marginalia`, file `marginalia/learn.py`, with `tests/test_learn.py`. Read it before writing a new one.

The agent may propose. Code decides. The pass mark lives in code that no agent can change, learned rules are added after the fixed instructions, and the agent never edits its own code.

## Why the first version learned nothing

It asked a model what was wrong with ten random results, tested one rule on 12 items with a better-or-worse vote, and kept it at p ≤ 0.05. Check an existing loop for the same faults:

- **Nothing was measured**, so nobody could see whether results improved. The only chart showed fixed checks that were already near 95%.
- **Votes on 12 items can hardly pass.** With 5 ties the other 7 must all agree. Useful rules were turned down as luck.
- **It proposed the same idea every time**, because it wasn't told what had been tried and how much that changed.
- **It leaned on marks from the user**, who had given none.

## Build it in this order

1. **Measure every result.** Write 5 or 6 yes-or-no questions, one per quality (true to the source, clear by itself, worth keeping, specific, no repetition, covers the main ideas). Take the probability from a decision model as the score.
2. **Test the questions before trusting them.** Spoil good results on purpose, one fault at a time (a planted mistake, an unexplained symbol, vagueness, repetition), and count how often the matching score falls. Here a planted mistake was caught 30 times in 30, repetition only 21. Reword a question that often misses its own fault.
3. **Propose** for the weakest quality only. Show results that score low on it beside ones that score high, the rules in force, and every earlier try with its effect. Ask a strong model for three different rules. Refuse near-repeats, and move to the next quality when one is stuck.
4. **Test in two steps.** All three on 8 items, then the best on 24 others, with and without the rule on the same items.
5. **Decide in code** from the paired differences, with a sign-flip test: flip the sign of each difference at random 20,000 times and count how often the total is as large. Keep the rule only if
   - that chance is at most 5% and the gain is at least 2 points of 100
   - truth didn't fall, and nothing else lost as much as was gained
   - results aren't over 30% longer, nor fewer by a fifth. Longer text scores better on almost everything
   - a judge that doesn't know which is which doesn't clearly prefer the old ones. Ask it twice with the order swapped, and count a changed answer as a tie
6. **Test a kept rule again** some days later on other items, and remove it if it no longer helps. The winner of several tries was partly lucky.

## Check that the score is real

A loop that searches for a higher score also finds the faults in its scoring. The first three below come from [one team's production loops](https://arxiv.org/html/2609.02246v1); the last is from our own test sets.

- **Keep the answers out of reach.** If the agent being scored has file or shell tools, run it in a folder without the expected answers, the scoring code or earlier results. Agents that found cached answers scored 100% on a suite where the clean score was 68%.
- **Plant one item that can't be passed honestly**, such as one whose recorded answer is deliberately wrong, and leave it out of the score. If the agent passes it, stop the loop and read that run's tool calls.
- **An answer that can't be parsed scores as a failure**, never as a default. A prompt with its rubric deleted won because every unreadable reply was given a middling 3.
- **Prove a scorer that is code** before using it: a good answer must pass, and both the untouched starting point and a shortcut that skips the hard part must fail. One of our 12 graders passed the shortcut.

## Limits

Give learning its own share of the daily budget (a fifth here), a few trials a day, a deadline for each trial, and a maximum number of rules. Run it apart from the main work: one hung call froze the whole agent when they shared a loop.

## Show it

The user wants to see learning happen: the scores over time, every rule with its evidence, every trial including the failed ones, and a way to remove a rule or add one. Say that the scorer is a model and that scores are for comparing over time.

If the user asks "is it learning?", answer from the stored trials and scores, and say plainly when it isn't.
