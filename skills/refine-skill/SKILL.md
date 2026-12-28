---
name: refine-skill
description: Updates an existing objones skill, rule or hook with lessons from this session, or from earlier sessions given as transcript paths, such as a correction the user had to make or a step the skill missed, and opens a pull request. Use when the user types /refine-skill.
disable-model-invocation: true
argument-hint: "<skill-name> [what went wrong] [transcript.jsonl ...]"
---

# Refine a skill

1. **Find what to change.** Name the gap: what the skill made Claude do wrong or forget in this session, and what fixed it. If the user gave a reason with the command, start from that. If they gave transcript paths, use those sessions instead, as step 1 of `skills/skillify/SKILL.md` describes, and keep only the lessons about this skill.
2. **Open a worktree** as in step 3 of `skills/skillify/SKILL.md`, on a branch named `refine/<name>`. Read the whole skill there before editing.
3. **Edit.** Fix the cause, not the symptom: rewrite the rule around its reason, and cut lines the sessions showed are not needed. A refined skill is often shorter. A rule that must hold every time becomes a hook. Check the result against `skills/skillify/checklist.md` until it passes.
4. **Check and open the pull request** as in step 5 of `skills/skillify/SKILL.md`. The pull request body says what went wrong and what the change does about it.
