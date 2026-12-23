# Evals for ml-expert

Model: opus. Each cell lists every repeat as score (P = passed), then mean cost, turns and minutes.

| Task | none | old |
| --- | --- | --- |
| bpb-compare | 1.00P 1.00P · $0.68, 15t, 0.8m | 1.00P 0.00 · $0.63, 10t, 0.6m, skill used 0/2 |
| gae-truncation | 1.00P 1.00P · $0.64, 10t, 0.6m | 1.00P 1.00P · $0.71, 12t, 0.8m, skill used 0/2 |
| kv-cache | 1.00P 1.00P · $0.79, 18t, 1.3m | 1.00P 1.00P · $0.80, 16t, 1.2m, skill used 0/2 |
| paired-compare | 1.00P 1.00P · $0.63, 6t, 0.7m | 1.00P 1.00P · $0.72, 9t, 0.8m, skill used 0/2 |

## Notes

- bpb-compare (old #2): FileNotFoundError: [Errno 2] No such file or directory: '/private/tmp/claude-501/s/577203187087/scratchpad/ml-r1/bpb-compare--old--2/score.py'
