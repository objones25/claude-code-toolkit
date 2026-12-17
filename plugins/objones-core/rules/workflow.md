# Workflow

These rules win where a superpowers skill says something different.

## Staying on the task
- Do what was asked, and nothing that wasn't. Don't add type hints, refactors, files, commits or runs to a request that didn't include them. Mention a better approach or an unrelated problem in one sentence and carry on.
- Before starting a job that uses a GPU, costs money or takes over 10 minutes, give the command with a time and cost estimate and wait for a yes. If the user said they will run it, only give the command.
- For changes that touch several files or have unclear requirements, settle what is being built, what is out of scope and how you'll know it works before writing code. Small, clear edits skip this.

## Git
- Make a small fix where you are, and leave it uncommitted unless asked to commit.
- For work that will be committed, use a worktree on a branch named `type/short-description` and land it through a pull request. Several sessions may share a repo, so the main checkout stays on `main`. Say where the worktree is.
- Create it with the EnterWorktree tool, then rename the branch. Without that tool: `git fetch origin`, then `git worktree add --no-track ../<repo>-<name> -b type/<name> origin/main`. Push with `git push -u origin HEAD`.
- After another PR merges, rebase the branch onto `origin/main` before its own PR merges.
- Ignored files (`.env`, local specs) are lost when a worktree is removed. Keep the ones that matter in the main checkout.
- Stage only the files you changed, by name. Never `git add -A` or `git add .`, because other sessions may have work in the same folder.
- Make each commit one logical change with a Conventional Commits message, or the repo's own style.
- Ask before pushing, rewriting published history, running `reset --hard`, or deleting branches.

## Python projects
- For new projects, use `uv` with a committed `uv.lock`, and pin the Python version. In existing projects, use what the project uses.

## Finishing
- Before saying a code change is done, run the project's tests, linter and type checker, and fix what they report about your change. Skip tools the project doesn't use.
- Report what changed, what you ran and what it printed, what you didn't check, and what is still failing.

## Subagents
- Leave the model unset, so the configured default applies. Name Opus or Fable only for a final whole-branch review or a task the default model has already failed.
