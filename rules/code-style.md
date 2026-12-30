# Code style

A project's own conventions win over these defaults.

- Write the simplest code that meets the current requirement. Don't build for what might be wanted later.
- Use the lowest rung that works: a function, then a plain data type, then an interface, then a class hierarchy. Add an interface only when a second real implementation exists.
- Two similar blocks are fine. Extract a shared one on the third copy, once you can see what varies. Code that looks alike but changes for different reasons is not duplication.
- Before writing a parser, scheduler, retry or other general-purpose helper, look for it in the project and in the libraries it already installs, by reading their source or docs. If one does the job, call it. If you write your own anyway, tell the user what the existing one lacks: the usual failure is finding the function and rewriting it regardless.
- Keep business logic apart from I/O, so it can be tested without mocks.
- Check assumptions at public boundaries and on external input. A broken invariant fails loudly; an operating error (bad input, network, missing file) raises a specific exception, not a sentinel such as `None`, `-1` or an error string.
- Never catch an error just to carry on with a default, an empty result or nothing at all. Silent fallbacks turn bugs into wrong answers.
- Don't keep a hand-written list of something the program can read, such as installed plugins or existing rules. It is wrong as soon as the real thing changes.
- Put a limit on every loop, retry, queue and recursion that could run away.
- Put units and qualifiers last in names: `timeout_ms`, `latency_ms_max`.
- Comments say why. If code needs a comment to say what it does, rename or simplify it.
- A comment doesn't excuse a workaround. Fix the cause, or tell the user what that would take. If the workaround has to stay, its comment names the real fix, not why the workaround is fine: later sessions copy the code they find, and a justified workaround looks like the pattern to follow.
- When you replace a pattern, remove its old copies in the same change, or list the ones left for the user.
- When a change alters stored or exported data (a column, key, file format, unit, or what a value means), find what reads it by searching for the table, key and file names: reports, dashboards and scheduled jobs never call the code you changed, so a search for callers misses them. Run each reader on newly written data before you call one safe to leave for later. Name any you can't reach, such as one in another repository.
- Don't add compatibility shims, deprecated aliases or re-exports to internal code unless asked. Public APIs change by adding.
