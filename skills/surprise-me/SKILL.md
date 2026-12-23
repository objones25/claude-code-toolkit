---
name: surprise-me
description: Studies the current project, picks one ambitious, advanced thing it doesn't have yet, and builds it end to end on a branch, verified and ready to demo. Use when the user types /surprise-me, optionally with an area or constraint.
disable-model-invocation: true
argument-hint: "[area or constraint]"
---

# Surprise me

The user wants to be impressed by something they didn't ask for: built, working and specific to this project. Don't ask what to build; choosing is the job. Ask only before an action that is costly or reaches outside the machine (step 4).

## 1. Learn the project

Read until you can say what it does, for whom, where it is heading and what it is missing:

- README, CLAUDE.md, the main code paths, tests, `git log` of the last few weeks, open issues and PRs (`gh issue list`, `gh pr list`), TODO and `shortcut:` comments, and memory.
- Run it if you can: the app, the CLI, the test suite, a notebook.

If the user gave an area or constraint, stay inside it.

## 2. Pick one idea

Write five candidates, each in one line, then score them:

- **Only here.** It builds on this project's own data, domain or code. If it would fit any repo (a linter config, a generic CI badge, a README rewrite), drop it.
- **Advanced.** It uses a technique the project doesn't use yet and a strong engineer would enjoy, such as a simulation, a visualization of the project's real data, a property-based test suite that finds a real bug, a profiler-driven speedup with numbers, an interactive explainer of its core algorithm, or a tool that automates the project's most tedious step.
- **Useful after today.** The user would keep it, not just look at it once.
- **Finishable now.** It can be built and verified in this session. Cut scope, not quality.

Take the highest scorer. Prefer something the user can see or run over a refactor nobody notices.

## 3. Build it

- Work on a new branch, in a worktree if the repo's clone must stay on its main branch. Leave existing behaviour as it is: add, don't rewrite.
- Follow the project's own conventions, tests and checks, and the user's rules.
- Anything visual follows the page-direction skill.
- Verify it the way the project verifies things: tests pass, the thing runs, numbers come from real runs, screenshots for anything visual. An idea that doesn't work at the end is not a surprise; shrink it until it does.

## 4. Stop and ask before

Pushing, opening a PR, deploying, sending anything outside the machine, spending money (paid APIs, GPUs, image generation), installing global tools, or touching data that can't be restored. Build everything up to that point, then ask in one line.

## 5. Show it

Lead with the result: what it is in one sentence, then how to run or see it (a command, a path, a screenshot or an artifact link). Then, briefly:
- why it fits this project,
- what was verified and how,
- what was cut, and the next step if they like it.

Mention the other four candidates in one line each so the user can ask for one.
