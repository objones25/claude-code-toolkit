# Changelog

## 1.2.0, 2026-12-17: fixes from a risk-scoped audit

Every fix below answers a finding of the 2026-12-17 audit-skill run (risk scope, 84 of 910 items, blind 3-round review; see `AUDIT.md`). Item ids refer to that report. The four findings it raised that are not listed here are not fixed yet (see `AUDIT.md`).

### Scripts (each fixed test-first: the test was watched failing before the fix)

| Item | Problem | Fix | Test |
|---|---|---|---|
| N-0002 | A link to a missing path passed Gate 1 (warning, exit 0) when a file of the same name existed elsewhere, such as any `index.md` | Such a link fails; the evidence names the other file | `test_link_to_wrong_directory_fails_and_names_the_other_file`, `test_moved_path_in_a_code_span_is_still_only_a_warning` |
| N-0017 | A GitHub footnote (`[^1]: Measured...`) was checked as a link to a file named "Measured" | Footnotes are not link definitions | `test_footnote_definition_is_not_a_link` |
| N-0018 | `docs/my%20file.md` was reported missing | Paths are percent-decoded before they are resolved | `test_percent_encoded_link_resolves` |
| N-0019 | Commands were deduplicated on their first three words, so `widgetkit build x --bogus` after `widgetkit build x --size 1` went unchecked | A project command's flags are checked on every line; other commands still give one claim per first three words | `test_flags_are_checked_when_commands_share_their_first_words` |
| N-0020 | `DEBUG=1 widgetkit --bogus` gave no command or flag claim | Leading `NAME=value` assignments are skipped | `test_environment_prefix_does_not_hide_flags` |
| N-0021 | Flags on backslash-continued lines were not checked | Continued lines are joined into one command, also in `$`/`>` transcripts | `test_continued_lines_are_one_command`, `test_continued_lines_in_a_transcript_are_one_command` |
| N-0022 | `npm audit`, `yarn upgrade` and other package-manager commands were reported as missing scripts | Built-in commands of npm, Yarn and pnpm are skipped; `npm test`, `yarn lint` and `npm run x` still check package.json | `test_package_manager_builtins_are_not_missing_scripts`, `test_package_scripts_are_still_checked` |
| N-0023 | Importing `delta` was verified when the source only had `export { delta as renamed }` | The exported name is the one after `as`; CommonJS keys likewise | `test_renamed_javascript_export_is_known_by_its_public_name` |
| N-0024 | A three-backtick fence inside a four-backtick fence ended the outer block (both scripts) | A fence closes only on at least as many of the same character (CommonMark) | `test_longer_fence_hides_the_fences_nested_in_it`, `test_nested_fence_content_is_not_linted_as_prose` |
| N-0025, N-0028 | An unreadable document or repository gave a traceback and exit 1 | Exit 2 with an error line | `test_unreadable_document_or_repository_exits_2`, `test_unreadable_document_exits_2` |
| R1-0002 | HTML `<a href>`/`<img src>` and `./script` commands gave no claim, and the report said everything resolved | Both are checked; a missing `./` program is `unresolved`, since a build step may create it | `test_html_links_and_images_are_checked`, `test_dot_slash_commands_are_checked` |
| I-W6-0012 | Slugs differed from github-slugger 2.0.0 for `②` and for a literal "Setup 1" after two "Setup" headings | Same character classes and duplicate counter as github-slugger; 3,000 generated documents compared with no difference | `test_slugs_match_github_slugger` |
| N-0015 | `A11Y001` was an error on an empty alt, which the skill prescribes for decorative images, so a page that followed the skill could not pass Gate 1 | A warning asking to confirm the image is decorative | `test_empty_alt_text_is_a_warning_not_an_error` |
| I-W6-0048 | `CODE002` missed `foo(...)` and `[1, 2, ...]` | Flags `(...)`, `[a, ...]` and `{a, ...}` in tagged code blocks; not Python subscripts, spread syntax, C varargs, PHP callables, `Field(...)` or output blocks | `test_elided_code_is_flagged`, `test_three_dots_that_are_syntax_are_not_elision` |
| N-0026 | `LINK003` always reported line 1 | Reports the line where the second target appears | `test_same_link_text_with_two_targets_is_reported_where_they_clash` |
| N-0027 | `DOC001` failed a docs-site page titled in frontmatter | A `title:` in frontmatter counts as the title | `test_frontmatter_title_counts_as_the_title` |
| N-0029 | `scan_repo.py` found 0 public names (Rust, unbuilt TypeScript, monorepo) and said "none: every public name ... appears in some document" | Says no public names were found and what to read instead | `test_no_public_names_found_is_not_reported_as_no_gap`, `test_no_gap_message_when_every_found_name_is_documented` |
| N-0030 | `widgetkit.build_widget()` in a README left `build_widget` listed as undocumented | A name qualified by its package counts | `test_qualified_name_counts_as_documented` |
| N-0031 | No test failed when the link, alt-text and code rules were removed from `lint_prose.py` | Tests for LINK001 to LINK003, A11Y001 and CODE001 to CODE003 | `test_vague_and_bare_url_link_text`, `test_code_fence_without_language_and_long_line` and the tests above |

### Test results by machine

| Date | Machine | Versions | Result |
|---|---|---|---|
| 2026-12-17 | macOS arm64 (Apple Silicon) | Python 3.10.22, 3.11.18, 3.12.16, 3.13.2, 3.14.10, 3.15.2 | 71 passed on each (40 before the change) |

A targeted mutation run over the changed functions left only mutants that do not change behavior, such as an unreachable range bound in the slug check.

### Documentation

| Item | Was | Now |
|---|---|---|
| N-0001 | "the package name, the any entrypoints it declares" | "the package name, the entrypoints it declares" |
| N-0004 | A Rust doctest needs a `main` returning `Result` before `?` works | Either a `Result`-returning `main` or a hidden `# Ok::<(), E>(())` line; checked with cargo 1.94 |
| N-0011 | TSDoc example's `@example` passed a height with no `@param height` | `@param height` added |
| N-0012 | The worked example called two findings judgement calls, then all four "a specific edit rather than a judgement" | Each finding is a specific edit; whether to act is a judgement only for the first two |
| N-0014 | The example for "will" had no "will" | "The file will be archived the next time the backup process runs." (Google's example) |
| N-0016 | The "optional that" example contained "then", not "that" | Keep helper words such as "that" and "then" |

## 1.1.3, 2026-12-17

The license in `SKILL.md` is now Apache-2.0, the same as the repository's. It said MIT. No change in behavior.

## 1.1.2, 2026-12-14

Shorter description (500 characters at most), so that all installed skills fit the listing budget. No change in behavior.

## 1.1.1, 2026-11-19

Type-checking fix only; no change in behaviour. `scripts/test_scripts.py` asserts that the module docstring exists before splitting it. `pyright documentation-expert` still reports the unresolved `widgetkit` import in `evals/files/readme_draft/tests/test_cli.py`, which is eval test data and was left unchanged.

### Test results by machine

| Date | Machine | Versions | Result |
|---|---|---|---|
| 2026-11-19 | macOS arm64 (Apple Silicon) | Python 3.13.2, pytest 9.2.0 | 40 passed, 0 skipped (same count before and after the change) |

## 1.1, 2026-11-15: fixes from a full audit

Every fix below answers a finding of the 2026-11-15 audit-skill run (full scope, 823 items, blind 3-round review; details and the report's location in `AUDIT.md`). Item ids refer to that report.

### Scripts (each fixed test-first: the test was watched failing before the fix)

| Item | Problem | Fix | Test |
|---|---|---|---|
| I-W6-0077 | `scan_repo.py` crashed (AttributeError, exit 1) on a valid `package.json` with nested conditional exports | Recursive resolution of export conditions (import, default, require) | `test_nested_conditional_exports_do_not_crash` |
| I-W6-0069 | An unreadable directory exited 1 with a traceback, not the documented 2 | Checks read and search access first; exits 2 | `test_unreadable_directory_exits_2` (skipped as root) |
| I-W6-0078 | An env var read only under a nested test folder (`src/pkg/tests/`) was reported as undocumented | Test folders are ignored at any depth | `test_env_var_read_only_under_nested_test_dir_is_ignored` |
| I-W6-0067, I-F4-0013 | `scan_repo.py` docstring promised "documented commands that no longer exist", and readme-anatomy.md promised "config keys"; it lists neither | Docstring and reference now say what it lists; stale commands are `verify_claims.py`'s job | `test_docstring_does_not_promise_stale_commands_or_config_keys` |
| I-W6-0012 | Anchor slugs dropped underscores, unlike github-slugger 2.0.0, so `#_private` failed and `#private` passed | Underscores kept | `test_slug_keeps_leading_and_trailing_underscores` |
| I-W6-0015 | `HTTPS://...`, `ftp://` and `//cdn` links were reported as missing files | Schemes matched case-insensitively (RFC 3986); `//` links external, other schemes skipped | `test_link_schemes_are_case_insensitive` |
| I-W6-0018 | A `# comment` line made a shell block look like a transcript, so its commands went unchecked | `#` no longer counts as a prompt | `test_comment_line_does_not_make_a_shell_block_a_transcript` |
| I-W6-0021 | `make VAR=1 test`, `make -C dir t`, `make -f file t`, `make -j 4 t` read an option as the target | Variables and option arguments are skipped | `test_make_options_and_variables_are_not_targets` |
| I-W6-0002, I-W1-0034 | Docstring and SKILL.md said every verified claim gets a `file:line` | Both now say: `file:line` for env vars, flags and JS exports, a file for the rest | `test_verify_claims_docstring_does_not_promise_a_line_for_every_claim` |
| I-W6-0101 | No test failed when the setup.cfg extras guard was removed | New test; watched failing with the guard disabled | `test_setup_cfg_extras_requirement_is_not_an_entrypoint` |
| I-W6-0056 | RM003 counted a linked badge twice (4 linked badges reported as 8) | Linked badges counted once | `test_linked_badges_are_counted_once`, `test_plain_badges_still_count` |
| I-W6-0057 | RM004 let a 120-character description pass; standard-readme says "less than 120" | Fires at 120 or more; message says "under 120" | `test_description_of_exactly_120_characters_is_flagged` |
| I-F6-0001 | DOC001 counted `<h1>` shown inside code fences and code spans | Only `<h1>` outside code counts | `test_h1_in_code_fence_or_span_is_not_a_second_title`, `test_raw_html_h1_still_counts` |
| I-W5-0061 | The word table listed `powerful`, `robust` and `kill`, which the linter does not flag (and Google recommends "powerful") | Those rows are marked "not flagged" | `test_style_rules_word_table_matches_linter` |
| I-W5-0130 (code) | CODE001 was attributed to Google's code-samples page, which has no fence-language rule | Attributed to markdownlint MD040 | `test_code001_source_is_not_attributed_to_google_code_samples` |
| I-F6-0007 | "Run from anywhere" was false for the relative commands in `test_scripts.py` | Commands shown with absolute paths; the suite runs from any directory | `test_run_from_anywhere_commands_do_not_use_relative_paths`, `test_suite_runs_from_another_working_directory` |
| I-W6-0058 | A11Y002 was said to fire only for document position | Comment now says it matches by pattern and cannot tell document from rendering position (behavior unchanged) | none (comment only) |

### Documentation

| Item | Was | Now |
|---|---|---|
| I-W1-0005, I-W1-0006, I-W3-0087 | "a survey of 323 IBM developers" who "prioritized every content problem over every presentation problem" | Two surveys of 323 IBM software professionals; the 254 second-survey respondents (203 developers, 51 architects) prioritized five content-related problems over any presentation problem (SKILL.md, audit-rubric.md) |
| I-W3-0059 | `cargo test --doc` "compiles and runs every doc example" | `ignore` blocks are skipped and `no_run` blocks only compiled |
| I-W3-0124 | Worked example showed "state the step count instead" | The script's real output: "state the step count or the time instead" |
| I-W3-0125 | click's README "deliberately routes install and license" elsewhere | click's README has no install or license section |
| I-W4-0001 | standard-readme "opens its Background with" Ken Williams's quote | Its Background quotes it (second paragraph) |
| I-W5-0001, I-W5-0130 | Everything not marked comes from Google | The fence-language and credential rules are marked as the skill's own |
| I-W5-0002, I-W5-0077 | "enables you to" labelled as the skill's own | Labelled Google (word list, "enable") |
| I-W5-0062 | Each listed word "makes a claim... or replaces a fact with a feeling" | Each word is listed for the reason in its Why column |
| I-F5-0001 | Google says use "we" rarely | Google says use it carefully |
| I-F1-0008 | `main.go` listed as a Go package's entry file | Removed (a `package main` is a program, not an importable package) |
| I-G1-0002 | The manifest is the source of truth for "the entrypoints" | "any entrypoints it declares" (go.mod declares none) |
| I-F1-0015 | Gate 3 is "the only one" that tests the document | Gate 3 tests the document as a reader meets it (Gate 2 also exercises it) |
| I-G6-0001 | Every anti-pattern entry names its cost | Most do (19 of 25) |
| I-W1-0079 (stale) | Test record: 21 passed on Python 3.10 to 3.14 (2026-11-03, macOS arm64) | 40 passed on 3.10 to 3.15 (below) |

Also: `metadata.test-command` added, so skill-builder's packager runs the tests in the unpacked copy. Two long sentences in SKILL.md split after the corrections lengthened them.

Not fixed: A11Y002 still matches "above"/"below" by pattern (documented); a `make` claim's ledger key is still its first three tokens; the audit's 102 disputed and 89 could-not-verify items (mostly unsourced rules of thumb and the skill's own process rules) were not acted on.

### Test results by machine

| Date | Machine | Versions | Result |
|---|---|---|---|
| 2026-11-15 | macOS arm64 (Apple Silicon) | Python 3.10.22, 3.11.18, 3.12.16, 3.13.2, 3.14.10, 3.15.2 (stdlib unittest) | 40 passed on each, 0 skipped |
| 2026-11-03 | macOS arm64 (Apple Silicon) | Python 3.10 to 3.14 | 21 passed on each (recorded before this changelog existed) |

Evals were not rerun for this change.
