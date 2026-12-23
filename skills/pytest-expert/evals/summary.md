# Evals for pytest-expert-v2

Model: opus. Each cell lists every repeat as score (P = passed), then mean cost, turns and minutes.

| Task | none | old | new |
| --- | --- | --- | --- |
| flaky-race | 1.00P 1.00P · $0.61, 12t, 0.5m | 1.00P 1.00P · $0.67, 12t, 0.5m, skill used 2/2 | 1.00P 1.00P · $0.71, 17t, 1.0m, skill used 2/2 |
| stateful-holds | 0.94P 0.94P · $0.82, 12t, 1.2m | 1.00P 1.00P · $1.13, 22t, 2.0m, skill used 2/2 | 1.00P 1.00P · $1.02, 22t, 1.6m, skill used 2/2 |
| unannounced-bug | 1.00P 1.00P · $0.78, 15t, 0.9m | 1.00P 1.00P · $1.04, 28t, 1.7m, skill used 2/2 | 1.00P 1.00P · $1.09, 27t, 1.8m, skill used 2/2 |
| weak-suite | 1.00P 1.00P · $0.75, 15t, 2.7m | 0.94P 1.00P · $0.98, 22t, 2.5m, skill used 2/2 | 1.00P 0.94P · $1.06, 26t, 3.2m, skill used 2/2 |

## Notes

- stateful-holds (none #1): survived: failed-hold-burns-an-id
- stateful-holds (none #2): survived: failed-hold-burns-an-id
- weak-suite (old #1): survived: remaining-rounds
- weak-suite (new #2): survived: remaining-rounds
