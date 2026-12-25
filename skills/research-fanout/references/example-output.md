# Example output

Invented, to show the level of detail. The products and URLs don't exist, so never cite them. Here the territory was "job schedulers' run history pages".

---

# Run history in job schedulers

## Proposals, ranked

### 1. Run strip
- What: one small mark per past run, in a row beside each job's name.
- Seen: https://scheduler-a.example/docs/history, the "Jobs" table, third column.
- Why: a job that fails every Monday shows as a pattern, which "last run: failed" hides. The docs say the strip keeps 30 runs.
- Build: a list of links, one per run, with the result and date as each link's name. Shape differs by result, not only colour.
- Slop risk: medium. A wall of green squares says nothing; show it only where runs repeat.

### 2. Why it didn't run
- What: a skipped run states the reason on its own row.
- Seen: https://scheduler-b.example/runs, an expanded row marked "Skipped".
- Why: "previous run still going" answers the question without opening logs.
- Build: one reason field, filled where the run is skipped.
- Slop risk: low.

## Refinements

### Job list: times have no zone (defect)
- Problem: "02:00" with no zone. Reproduce: open the list with the browser set to another zone.
- Change: show the zone beside the time.
- Better at: https://scheduler-a.example/docs/history, table header.

## Sources that failed

- https://scheduler-c.example/pricing: 403 to the browser. Nothing here rests on it.
