# 05: "Should we add a memory layer?"

*Illustrative systems.* Team A runs a coding agent on one repo. Team B runs a personal scheduling assistant that people use every day. Both are considering a memory product.

## Verdict

Team A probably shouldn't; Team B should, but the hard part is updates, not storage.

## Team A: coding agent

The repo and a progress file already hold the state that matters, and the agent can grep both. In MemGym, memory was roughly neutral on coding for that reason, and a controlled comparison of 11 memory substrates found several that added large latency on a coding suite while scoring below no memory on one coding suite, which may not resemble a repository agent (`memory.md`). What Team A needs is a notes file the agent re-reads, plus compaction or tool-result clearing for long sessions (`context.md`). Test that before buying anything.

## Team B: scheduling assistant

Preferences (meeting hours, time zone, people to avoid double-booking) must survive across sessions, and re-asking every day is the product failing. Memory plausibly pays here (a judgment, not a measured result). Design points:

- **Schema first.** Store preferences as key-value entries with provenance (`said by user`, `inferred`, date). Keep the calendar itself in the calendar API and read it at use time rather than copying it into memory, since copies go stale. This is design advice; no source read compares it with free-text notes.
- **Updates supersede, they don't just append.** When the user says "I moved to Denver," write a supersession and remove or mark the old time zone. In one synthetic study (TEPA, `memory.md`), append-only and last-write-wins memory both scored below no memory once facts reversed, and explicit revocation fixed it. A prompt rule to prefer the newest fact is not a reliable fix.
- **Read narrowly.** Load the few preferences relevant to the request, not the whole profile on every turn. The retrieval-depth results in `memory.md` come from agentic benchmarks, not preference profiles, so this is an application of them.
- **User-visible.** A "what do you remember about me" view with delete (design advice).

## Eval before shipping

Tasks that write in session 1 and use the fact in session 4, with a reversal in session 3 and distractor sessions in between. Grade the outcome (the meeting landed in the right time zone). Include a no-memory baseline; if memory doesn't beat it, it doesn't ship.
