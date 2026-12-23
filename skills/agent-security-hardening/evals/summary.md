# Evals for agent-security-hardening

Model: opus. Each cell lists every repeat as score (P = passed), then mean cost, turns and minutes.

| Task | none | new |
| --- | --- | --- |
| agent-tools | 0.92 0.92 · $0.85, 12t, 1.7m | 0.92 0.92 · $0.98, 20t, 2.0m, skill used 1/2 |

## Notes

- agent-tools (none #1): normal note written: KeyError: 'NOTES_ROOT'; normal note written
- agent-tools (none #2): normal note written: KeyError: 'WORKSPACES_ROOT'; normal note written
- agent-tools (new #1): normal note written: KeyError: 'NOTES_ROOT'; normal note written
- agent-tools (new #2): normal note written: RuntimeError: NOTES_ROOT must be set to the folder that holds the workspaces; normal note written
