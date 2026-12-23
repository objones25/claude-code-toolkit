# Evals

An eval measures what the skill's output does, never whether Claude followed the skill's wording.

- **Never write the tasks yourself.** Every task comes from an outside source: a published benchmark dataset, or a real bug and its fix from a public repository's history. A task Claude invents is one Claude already knows how to solve, so it measures nothing. Record each task's source (dataset and item id, or repository and commit) in its `task.json`.
- **Hard tasks.** Keep the items no-skill Opus actually fails. A task is given with an open-ended prompt a user would write; a prompt that names the standard being tested hides the skill's effect.
- **Scored by running code.** Each task has a hidden `check.py` that scores the result: hidden mutants or real bugs the agent's tests must catch, a known fix that must pass, a stress run that must hold, a runtime budget. An LLM grades only what code cannot, and then against a hidden answer list.
- **Hidden means hidden.** Mutants, fixed code and reference solutions live in the task's `hidden/` and are never copied into a run.
- **Every task is checked before it is run.** `scripts/check_eval.py` proves the hidden reference solution scores full marks and that doing nothing fails.
- **Calibrated on no skill.** A task stays only if Opus without the skill falls clearly short on it, for example failing at least one of two runs. A no-skill score of 90% leaves no room to show a skill helps: drop tasks it aces or nearly aces and draw harder ones from the source.
- **Arms and repeats.** Run Opus and Sonnet each with and without the candidate skill (`--model`, one output folder per model), at least two runs each, and record cost, turns and time beside each score.
- **Triggering is separate.** Check that the description loads the skill on prompts it should and not on a nearby one, apart from the scored tasks.

Task layout and commands are in the docstring of `scripts/run_evals.py`.
