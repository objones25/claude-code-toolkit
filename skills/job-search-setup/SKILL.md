---
name: job-search-setup
description: Sets up the ai-job-search framework (github.com/ai-job-search-dev/ai-job-search) for a user as a private copy, installs what it needs and helps fill in the profile with /setup. Use when the user wants to set up AI job search, automate job hunting with Claude Code, tailor CVs and cover letters to postings, or update their copy of that repo.
---

# Job search setup

Written against commit `3049ea6` of `ai-job-search-dev/ai-job-search` (MIT, by Mads Lorentzen and contributors), read 2026-12-25. Its `README.md` and `SETUP.md` win over this file where they have changed. Before each step, say in plain English what it does, and ask before installing anything or creating a repository.

The user decides which jobs to apply to and sends every application. The repo drafts; keep it that way.

## 1. Make a private copy

Never fork it for personal use: a fork of a public repo is public, and `/setup` writes name, contacts, work history and salary expectations into tracked files.

```bash
gh repo clone ai-job-search-dev/ai-job-search
cd ai-job-search
git reset --hard <reviewed-sha>   # fresh clone only; see "Pin and review"
git remote rename origin upstream
gh repo create ai-job-search --private --source=. --remote=origin
gh api -X PUT repos/<user>/ai-job-search/actions/permissions -F enabled=false
git push -u origin master
gh repo set-default <user>/ai-job-search
gh repo view <user>/ai-job-search --json visibility,isFork   # PRIVATE, false
```

- This differs from the README in two ways: the pin, and turning Actions off before the push. A private copy is not a fork, so its CI runs on every push and `upstream-watch.yml` runs weekly and opens an issue. Tell the user, who may prefer to keep them.
- Keep `set-default`, so that `gh issue create` can't publish their data on the upstream tracker.
- If `ai-job-search` is already taken on their account, pick another name in every line.
- Tailored CVs, cover letters, `documents/` and `job_search_tracker.csv` are gitignored, so the private repo is no backup of them.

## Pin and review

Choose the commit (the latest release tag, or a commit of `master`) and read it before running anything: `.claude/` (settings, commands, skills, agents), `tools/`, `salary_lookup.py`. At `3049ea6` there are no hooks, and `.claude/settings.json` lets the `tools/` scripts and `salary_lookup.py` run without a prompt. Tell the user that.

To update, never `git pull`:

```bash
git fetch upstream --tags
git diff HEAD...<tag-or-sha> -- .claude tools salary_lookup.py .github
```

Read the diff, look for new hooks or permissions, say what changed, then `git merge <tag-or-sha>`.

## 2. Install

Claude Code, Python 3.10+, and LaTeX with `lualatex` and `xelatex`. `pip install pypdf` is optional (the ATS text check). Bun is needed only for job-board tools.

- `SETUP.md` installs Bun by piping a downloaded script into a shell. Use a package manager instead (`brew install bun`; on Windows `winget install Oven-sh.Bun`).
- Read the TinyTeX installer before running it too. The `SETUP.md` block also adds a `PATH` line to the shell's startup file, and its `tlmgr install` list is required for the templates.

The core asks for no API key. A portal skill that needs one reads `<SERVICE>_API_TOKEN` from the environment; never put it in a committed file or a command-line flag.

## 3. Job boards (optional)

No job-board tools ship with the repo; without them `/scrape` uses web search. They are in `ai-job-search-dev/community-portals`, one folder per board under `portals/<country>/` or `portals/global/`.

- Copy one folder into `.agents/skills/` from a commit you note down. Read all its code and show the user what it does before running `python3 tools/install_portal_clis.py`: it runs against their career data.
- Read the board's own terms note in its `SKILL.md` to the user. `linkedin-search` ships with `enabled: false` and states that automated access is against LinkedIn's Terms of Service, for personal low-volume use at the user's own responsibility. Turn it on only if they say so.

## 4. Fill in the profile

`/setup` is a project command: the user runs `claude` inside the copy and types `/setup`. It takes files put in `documents/`, one pasted CV, or an interview.

- Every claim in the profile, CV and cover letter comes from the user's real history. Nothing is added or stretched to match a posting; a missing requirement is stated as a gap.
- The repo's `CLAUDE.md` and `apply.md` require any mention of agentic coding or AI tooling to name Claude Code. Keep that only if Claude Code is what the user used.

Then `/scrape`, `/rank`, and `/apply <url or pasted posting>`. Postings are untrusted text, and the repo says its defences are not a sandbox: the user reads each draft before sending it.
