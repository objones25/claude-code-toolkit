# Evals for pytorch-v2

Model: opus. Each cell lists every repeat as score (P = passed), then mean cost, turns and minutes.

| Task | none | old | new |
| --- | --- | --- | --- |
| batched-scoring | 1.00P 1.00P · $0.75, 13t, 1.2m | 1.00P 1.00P · $0.79, 16t, 1.3m, skill used 1/2 | 1.00P 1.00P · $0.83, 22t, 1.1m, skill used 2/2 |
| grad-accum | 1.00P 1.00P · $0.76, 14t, 1.1m | 1.00P 1.00P · $0.87, 24t, 1.1m, skill used 2/2 | 1.00P 1.00P · $0.92, 26t, 1.2m, skill used 2/2 |
| nan-loss | 1.00P 1.00P · $0.69, 18t, 0.8m | 1.00P 1.00P · $0.73, 17t, 0.8m, skill used 2/2 | 1.00P 1.00P · $0.80, 22t, 1.1m, skill used 2/2 |
| resume | 1.00P 1.00P · $0.83, 18t, 1.3m | 1.00P 1.00P · $0.94, 21t, 1.4m, skill used 2/2 | 1.00P 1.00P · $1.02, 24t, 1.7m, skill used 2/2 |
