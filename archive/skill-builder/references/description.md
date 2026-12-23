# Writing the description

The description is the only part of a skill that is always in context, and Claude uses it to decide whether to load the skill. A good skill with a poor description does nothing.

## Shape

Three parts, in this order:

1. **What:** one clause.
2. **When:** "Use when" followed by situations, symptoms, and the user's own words. "Why is my loss spiking at step 4000" triggers better than "training stability".
3. **Not when:** "Not for X" or "For X use other-skill". Name the sibling that overlaps most.

Example:

> Write, review and debug concurrent Python: asyncio, httpx, anyio, FastAPI. Use when the user wants code made concurrent, or has async code that is slow, hangs, deadlocks or silently drops tasks. Not for choosing a resilience pattern such as a circuit breaker (design-patterns-expert).

## Rules

- **Use the words people use.** Include symptoms, error text and tool names. Add a catch-all for requests that never name the topic, such as "even if they never say best practices".
- **Leave out the workflow.** A description summarizing the steps can lead an agent to follow the summary and skip the skill body, according to testing reported in the superpowers `writing-skills` skill.
- **Do not list bundled files.** It spends the budget without helping the decision. State a capability only if it would make someone choose the skill.
- **Pair a proactive trigger with limits.** "Use on any code that awaits" fires often, so it needs negative scope.

## Limits

- Aim for 500 characters or less. All installed skills share one listing budget, so a long description can push out another skill's. Cut in this order: bundled files, versions and counts, long library lists.
- 1,024 characters is the hard limit, with no `<` or `>`, which is what skill-creator's validator enforces. `->` contains `>`.
- Claude Code truncates the combined `description` and `when_to_use` at 1,536 characters in its listing. The whole listing has a budget of 1% of the context window, and when it overflows, the least-used skills lose their descriptions first.
- Quote the value if it contains `: `. The docs say malformed YAML loads a skill with empty metadata, which would lose the description.

## Testing it

Do not judge a description by reading it. Write `evals/trigger_evals.json` as described in `evals.md`, and run skill-creator's description loop. Near misses are the useful cases: requests sharing the skill's words that belong to something else.
