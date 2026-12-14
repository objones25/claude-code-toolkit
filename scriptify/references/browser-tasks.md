# Browser tasks

`examples/signup-form/` is a complete script of this kind. Start from it.

## How the work is split

The script opens its own browser and closes it when it ends. Your own browser tools cannot see a form the script left half filled, so residue goes back to the script as answers:

1. A dry run reads the pages, changes nothing, and lists the questions it cannot answer.
2. You add `answers` to the input and do another dry run.
3. The user approves the plan, which now holds the real values.
4. The real run fills and submits in one go.

Do not submit while a required question is unanswered: exit 4 with nothing submitted. On a form with several pages, later pages only appear once earlier ones are filled, so this can take more rounds. If the site saves drafts, saving one is a side effect. Declare it.

## Signing in

Playwright cannot automate Chrome's default profile, so each site gets its own under `~/.local/state/scriptify/profiles/<site>/`. It holds cookies, which is why it is outside the scripts repository.

The user signs in once. Ask them to run this themselves, and to close the window when done:

```
! uv run --script ~/.claude/scripts/<slug>/run.py --sign-in
```

This is the one case where `run.py` is started directly. A signed-out page is drift. Ask the user to sign in again, and never type a password yourself.

## Installing Chromium

Use the Playwright version pinned in `run.py`:

```bash
uvx --from playwright==1.65.2 playwright install --no-remove chromium
```

`--no-remove` keeps browser builds that other Playwright versions installed.

## Detecting what matters

- **Already done:** check a page that lists past submissions before opening the form. Wait for the list, or for the site's "nothing here yet" message. If neither appears, that is drift: an empty result from a renamed or slow list would submit twice. Compare values the way the site stores them, for example ignoring letter case in emails. If the site has no such page, keep a record of what was sent under `~/.local/state/scriptify/`, never in the script's folder, and tell the user that it cannot see submissions made elsewhere.
- **Drift:** check that every selector in `config.yaml` matches exactly one element, before filling anything.
- **Unknown questions:** look for `[required]` fields that neither the config nor the answers cover. Sites that mark required fields another way need their own check.
- **Success:** wait for the confirmation element. If it does not appear, exit 1, since the form may have been submitted.

## Testing

Save a trimmed copy of the page under `tests/fixtures/`, with made-up values. Serve it from a small local server that counts submissions, as `examples/signup-form/tests/fake_site.py` does, and assert on that count.
