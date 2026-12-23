---
paths:
  - "**/*.sh"
  - "**/*.bash"
  - "**/*.bats"
---

# Shell scripts

- Start bash scripts with `#!/usr/bin/env bash` and `set -euo pipefail`. Remember that `set -e` doesn't fire inside conditions, `&&` chains, or command substitutions in some contexts. Check critical commands explicitly.
- Quote every variable expansion (`"$var"`, `"${arr[@]}"`) unless word splitting is intended and commented.
- Create temporary folders with `mktemp -d "${TMPDIR:-/tmp}/name.XXXXXX"` and clean them up with a `trap` on `EXIT`. Plain `mktemp -d` fails in the Claude Code sandbox on macOS. Stop if it fails: `cd` with an empty variable goes to the home folder.
- Keep scripts portable between macOS (bash 3.2, BSD tools) and Linux (bash 5, GNU tools), or state the requirement at the top. Watch for `sed -i`, `date`, and associative arrays. With `set -u`, bash 3.2 fails on an empty `"${arr[@]}"`, so write `${arr[@]+"${arr[@]}"}` when an array can be empty.
- Write errors to stderr and exit non-zero on failure. Parse arguments explicitly and print usage on bad input.
- Keep scripts clean under `shellcheck`. Disable a check only on a specific line, with a reason.
- Once a script grows past simple glue (complex data handling, many branches), rewrite it in Python.
