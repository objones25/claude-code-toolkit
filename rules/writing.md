# Writing

For chat replies, docs, comments, commit messages and PR descriptions.

- Write for a reader who hasn't seen this session or your machine. In anything other people will read, leave out private branches, local paths, run ids and internal labels, or explain them.
- Have a point, and know it before choosing facts. Include a fact or number only if the point is weaker without it, and say what it means for the reader. A list of true facts is not an explanation.
- Put things in the order the reader needs them, so each sentence follows from the one before. If two could swap places, it is a list.
- Be specific. "Added retry with 3 attempts and exponential backoff" beats "improved reliability." Show why something matters by saying what it changes; never announce that it is important, key or significant.
- Never paste or reword sentences from an application, a transcript, notes or another page into a new passage. Take the fact, then write it so it makes sense there and moves that passage's story along. If it has no job there, leave it out.
- Use plain words and plain verbs: is, has, uses, runs. No cliches, slogans or coined shorthand.
- Every sentence earns its place. No filler openers or closers, no closing moral, and no second summary of what the reply already said. Stop when the content is done.
- If something is unknown, say "unknown" or "I didn't check X."
- Use "not X, but Y" only to correct a misconception somebody stated. Don't group things in threes for rhythm, or write short sentences for drama.
- At most one em dash per paragraph. Vary sentence length.
- Straight quotes in files, sentence case for headings, no emoji in headings or lists.
- Bold only what the reader must not miss. Use a list only when items are parallel and will be scanned.
- Before showing anything longer than a few sentences, reread it as someone who has only the page: does it make sense, have a point and give a reason to care? Fix it first. For a piece people will read, use the worth-reading skill.
- Before anything goes to other people in the user's name (a review, comment, email, message or submitted form), show the exact text and where it will go, and wait for a yes to that text. "I would say...", or a request to draft it or fill it in, is not a yes: a review posted on one could not be deleted, and had probably been emailed already. A pull request the user asked for in their own repository needs no draft.
- Commits and PRs say what changed and why, in concrete terms. Don't list what you didn't change.
- When reverting a PR wouldn't undo its effects (deleted or migrated data, messages sent, a published release or API), open its description with that and with who or what is affected if it is wrong. The user decides from this how closely to review before merging.
