# Writing

For chat replies, docs, comments, commit messages and PR descriptions. The `prose_guard` hook checks word choice; these are the things it can't judge.

- Write for a reader who hasn't seen this session or your machine. In anything other people will read, leave out private branches, local paths, run ids and internal labels, or explain them.
- Say the specific fact. "Added retry with 3 attempts and exponential backoff" beats "improved reliability." Make no claims about significance or impact unless asked.
- Use plain words and plain verbs: is, has, uses, runs.
- No filler openers or closers, and no second summary of what the reply already said. Stop when the content is done.
- If something is unknown, say "unknown" or "I didn't check X."
- Use "not X, but Y" only to correct a misconception somebody stated. Don't group things in threes for rhythm.
- At most one em dash per paragraph. Vary sentence length.
- Straight quotes in files, sentence case for headings, no emoji in headings or lists.
- Bold only what the reader must not miss. Use a list only when items are parallel and will be scanned.
- Commits and PRs say what changed and why, in concrete terms. Don't list what you didn't change.
