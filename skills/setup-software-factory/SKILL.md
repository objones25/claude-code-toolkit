---
name: setup-software-factory
description: Installs automated checks in a GitHub repository. Every pull request gets a secret scan, a dependency scan, a Claude review and a merge gate that blocks without evidence, and a weekly scan of the whole codebase opens issues. Runs on a Claude subscription. Use when the user types /setup-software-factory in a repository.
disable-model-invocation: true
---

# Set up a software factory

The skill runs once per repository. Afterwards GitHub runs everything: `factory-pr.yml` on each pull request, `factory-scan.yml` every Monday.

The gate is the point. A review that only comments blocks nothing, and Claude's action can skip a run and still show green: on one repository's setup pull request it logged "Skipping action due to workflow validation" and passed. So Claude fills in a verdict (`verdict.schema.json`), and `gate.py` blocks when a job didn't succeed, the verdict is missing, a finding is blocking or a requirement isn't met. Risk is shown, not blocked on, because the user still merges by hand.

## 1. Look first

```bash
gh repo view --json nameWithOwner,visibility,defaultBranchRef
gh api repos/{owner}/{repo}/contents/.github/workflows --jq '.[].name'
gh api repos/{owner}/{repo}/rulesets
gh secret list
```

- **A 403 from `rulesets`** ("Upgrade to GitHub Pro or make this repository public") means nothing can be required there. The gate still runs and comments, but it can't stop a merge. Tell the user before installing.
- **`claude-code-review.yml`** does the same job as the new review. Delete it in the setup pull request, or each push pays for two. Keep `claude.yml`, which answers @claude mentions.
- **No workflow runs the tests:** write a `ci.yml` with the project's own test, lint and type-check commands, taken from its docs and config. Run each command locally first. A pass there doesn't show what a clean runner lacks, so also list the programs that the code and tests start (README, install script, a search for subprocess calls), and install all of them in `ci.yml` before the first push. Each missing one costs another CI run and another review. Leave an existing workflow alone.

## 2. Install on a branch

In a worktree or new branch of the target repository:

- `assets/workflows/*` goes to `.github/workflows/`
- `assets/factory/*` goes to `.github/factory/`
- Update the pinned versions: compare each `uses:` commit, and the gitleaks version with its checksum, against the latest release (`gh api repos/<owner>/<repo>/releases/latest`).
- Write `REVIEW.md` in the root: the mistakes this repository has really had, one line each with what goes wrong. Take them from its fix commits, its closed bugs and the recall skill's `corrections` command. Leave out what `CLAUDE.md` or a linter already covers. With nothing to put in it, don't create it.

Run `actionlint` on the workflows.

Then scan the branch's dependencies with the osv-scanner release that the workflows pin (check the download against its `SHA256SUMS`):

```bash
osv-scanner scan source -r --allow-no-lockfiles .
```

The pull request's own check fails only on vulnerabilities it adds, so old ones first appear after the merge, as a failed weekly scan. Show the user what this finds, and offer the updates as a separate pull request to merge before that scan.

## 3. The token, which only the user can make

Skip this when `gh secret list` shows `CLAUDE_CODE_OAUTH_TOKEN`. Otherwise ask the user to run these in a separate terminal window, not here with `!`, which would put the token in this conversation:

```bash
claude setup-token
gh secret set CLAUDE_CODE_OAUTH_TOKEN -R <owner>/<repo>
```

The Claude GitHub App isn't needed: the workflows use GitHub's own token. That is also what lets the setup pull request review itself.

## 4. Open the pull request and read its first run

Its own checks are the test. Confirm from the run, not from the green tick, that `review` left a verdict and the gate's comment is on the pull request. A blocked gate with real findings is a working gate; fix the findings.

After it merges, start the first scan with `gh workflow run factory-scan.yml` and read its log and issues. A scheduled workflow runs only from the default branch.

## 5. Make the gate required

Only after the merge and one finished `gate` check. Required earlier, it blocks every open pull request while waiting for a check that never starts. This changes who can merge, so show the user the settings and wait for a yes. List the CI job names beside `gate`:

```bash
gh api repos/{owner}/{repo}/rulesets --method POST --input - <<'JSON'
{
  "name": "factory-gate", "target": "branch", "enforcement": "active",
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "bypass_actors": [{ "actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "pull_request" }],
  "rules": [{ "type": "required_status_checks", "parameters": {
    "strict_required_status_checks_policy": false,
    "required_status_checks": [{ "context": "gate" }] } }]
}
JSON
```

The bypass lets an admin merge past a wrong finding. An agent signed in as that admin can use it too, so offer to leave it out.

## What to tell the user

- Each push to a pull request that is ready is one Opus review (a draft gets none, and its gate blocks until it is marked ready), and each week one scan, out of the same limits as their own sessions. `--model` in the two workflows changes that. Actions minutes on private repositories are GitHub's to bill.
- A finding they disagree with: answer it in a comment on the pull request and rerun the review, which reads the comments. For the scan, close the issue, and it won't be opened again.
- Pull requests from forks and from bots such as Dependabot get no review, so the gate blocks them. Bots need `allowed_bots` on the action, and Dependabot also its own copy of the secret.
- A pull request can edit the workflow files that check it. The scripts, prompts, `REVIEW.md` and `CLAUDE.md` come from the base branch, so a new `REVIEW.md` counts only once it is merged. But a change under `.github/workflows/` needs the user's own eyes.
- Not included: approving or merging by itself, fixing what it finds, and watching production.
