---
name: worth-reading
description: Drafts and revises prose so that it has a point, explains itself in order, gives the reader a reason to care and doesn't read like AI slop. Use when the user asks Claude to write, draft, rewrite, tighten or deslop something people will read, such as a report, results write-up, README, blog post, web page text, email, abstract, caption or talk, or says text is slop, unclear, rambling, full of jargon, pointless or just a list of facts.
---

# Worth reading

Claude's rejected drafts were mostly true. They reported whatever numbers were at hand and left the reader to work out why. The user's words for this were "Don't just list one obscure random fact" and "Right now, I have no idea who the frontrunner is". So decide what you are telling the reader before choosing facts, and check the draft against that before showing it.

For text about the user's own projects, courses or jobs, use the describe-my-work skill for what to include, and section 3 here to check the draft.

## 1. Before drafting

Settle these from the request and the sources:

- **Who is reading, and what do they already know?** Assume they have never seen the project, unless told otherwise.
- **What is the point?** Finish this sentence: "After reading this, they will know or do ___." A topic ("our experiment on resets") is not a point. "Resets help only when rewards are rare, so skip them otherwise" is.
- **Why does it matter to them?** Name what it changes: a decision, a cost, a problem they have, a question they were already asking. If only the user can answer this, ask one short question before drafting. An invented reason was rejected as "slop and isn't really true".

Then choose facts. A fact goes in if the point is weaker without it. Leave the rest out, however hard they were to get, and tell the user about any left-out result that cuts against the point.

## 2. Draft

Give the reader each thing just before they need it. These orders usually work:

| Writing | Order |
|---|---|
| Experiment or results | The question and why anyone would ask it, what you tried, what happened, what to do or believe now. Lead with the answer if the reader has to act on it. |
| Explanation | The problem, the idea that solves it, how it works, where it stops working. |
| README | What it does and who it is for, how to run it, then details. |
| Request or proposal | What you want, why, what it costs them. |
| Account of something that happened | What someone wanted, what got in the way, what they did, how it ended. |

A number needs something to compare it with and what follows from it. Use one only where the point depends on it, and in a report put the rest in a table beside the prose.

A web page caption for an experiment, before and after:

- Rejected: "These are questions somebody typed into a search engine. The red is how a 3B model, trained with PPO, rewrote them. It learned to remove words. Its reward was how high the search ranked the passage that answers the question."
- Final: "For [a class], my team trained a 3B model with PPO to rewrite search queries so that the right passage ranks higher. The red is what it changed, and the crossing out shows how it learned to remove words."

The first reports facts one at a time. The second says who did what, and what for, so the rest makes sense. Before drafting a kind of text you haven't written for this user, read [references/examples.md](references/examples.md): nine more, with what the user said and the text that was published or sent.

## 3. Read it back before showing it

Reread the draft as someone who has only the page. Do this silently, and fix what fails:

1. **Does it have a point?** Say it in one sentence using only what the page says. If you can't, go back to section 1; no rewording will fix it.
2. **Does it make sense?** Every term, name and number is explained where it first appears, or is one this reader uses.
3. **Does it follow?** Join each sentence to the one before with "because", "so", "but" or "then". If only "also" fits, or two sentences could swap places, it is a list. Reorder it or cut.
4. **Would they care?** After each fact, ask "so what?". The answer has to be on the page, as something that happens and not as a claim that it matters.
5. **Does each sentence earn its place?** Delete it. If nothing is lost, leave it deleted. First and last sentences fail this most often.
6. **Is any of it slop?** Check it against section 4.

Fixes bring in new problems, so read it once more after changing it. If the user will send or publish something longer than a page, also give it to a fresh subagent with no background, and ask what the point is, where it got lost and what it would cut. You know too much about the draft to notice what is missing.

If the piece argues for something, such as a recommendation, a proposal or an opinion post, being clear is not enough. Give the draft and its sources to a second fresh subagent and tell it to prove the piece wrong: a false fact, a misread source, a better explanation, the strongest objection a reader would raise. Leave out your own reasons, which would steer it. Then check each objection against the sources, because an agent told to find faults also reports ones that aren't there. Fix what holds up, drop the rest, and take any objection that would change the point to the user.

## 4. Slop

Each of these usually covers for a missing thought. Swapping the word or the punctuation leaves the hole, so work out what the sentence was meant to say and say that, or cut it.

- **Contrast with something nobody said.** "It's not just X, it's Y", "X rather than Y", "No X. No Y. Just Z." State Y.
- **Drama.** Short sentences for effect ("The right passage was 68th. Now it's 1st."), "But here's the thing", "The result?", "Hot take", "And honestly?"
- **Announced importance.** "This highlights", "underscores", "plays a key role", "a testament to", "That's the real unlock", "Here's why that matters", and "-ing" phrases on the end of a sentence that say what it shows.
- **The big finish.** A last line that turns to the future or humanity, sums up what was just said or offers a moral.
- **Threes.** Three adjectives, examples or clauses where one or two are true and useful.
- **Borrowed authority.** "Studies show", "experts say", or a quote or figure with no source you opened.
- **Stock phrases and dressed-up verbs.** "In today's fast-paced world", "landscape", "tapestry", "delve", "leverage", "robust", "seamless", "quietly", "grounded", ideas that "land", things that "live" somewhere, "serves as" or "boasts" for "is" or "has".
- **Vague links.** "Associated with", "in connection with". Say what the link is.
- **Defensive hedging.** Warnings about what the evidence doesn't establish that no reader needs. Give a real limit once, where it affects the point.
- **Coined shorthand.** Private labels and clipped slogans, like "all or nothing" for a method's results. Use a full sentence.
- **Prose chopped into bullets**, bold openers on every line, and headings over single paragraphs.

A word on this list is fine when it is the plain, exact one. A draft can also avoid all of them and still say nothing, so checks 1 to 5 come first.

## 5. Show it

Give the draft, then only what the user has to decide: a reason or claim you need them to confirm, an objection that would change the point, or a result you left out that they may want back. Don't describe the review.

If they reject it, find which check it failed before changing words. After two rejections, stop and ask them to say the point out loud, as they would to a friend, and build the next draft on that answer.
