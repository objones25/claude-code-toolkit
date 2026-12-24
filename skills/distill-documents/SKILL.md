---
name: distill-documents
description: Turns a pile of documents (notes, papers, lecture PDFs, transcripts) into short insights that are checked against their source, merged when they repeat, and linked. Use when building or fixing an app or pipeline that extracts insights, claims or key ideas with a model, when extracted notes repeat each other or say things the source doesn't, or when an agent should find new ideas by combining them.
---

# Distill documents into insights

Reference implementation: the user's private repo `objones25/marginalia`, files `agents.py`, `unite.py` and `files.py` in `marginalia/`. Read those before writing new ones; copy the design, not the project specifics.

What the user wants from this: the information itself in one place, quick to look up. Not a file browser, not one summary per document, not flashcards. The insight is the unit, and documents appear only as its source.

## Extract

- Ask for a name, a one-sentence claim, a short explanation, and **a word-for-word quote with its page**. Look the quote up in the text with code, and drop the insight if it isn't there. Allow for small differences in PDF text (exact words first, then most of the words in one place).
- Refuse stock phrases ("plays a crucial role", "this lecture covers") and over-long headlines in code too. Prompts alone don't stop them.
- When an answer is cut off at the output limit, halve the part and read each half. A model stuck on one scanned page gets a second model. What still fails is named next to the document, never dropped silently.
- Look for personal documents (transcripts, letters, forms) before anything is sent, and hold them until the user releases them. File names miss some, so check the text as well.

## Merge duplicates

This lost the most information before it was fixed. Keeping one wording deletes the other, and in a random sample about a quarter of the merges had joined different ideas, such as a first-order and a second-order condition.

1. **Find pairs** by embedding similarity. Include pairs already linked while reading one document; skipping them left hundreds of close pairs never compared.
2. **Let one model propose and a second confirm.** Ask the second whether a textbook would have a single entry for both, and say that differing details don't matter. "Could one replace the other with nothing lost?" turned down plain duplicates such as an abbreviation and its full name. Special cases, parts, consequences and opposites are links, not merges.
3. **Write the insight anew from the passages behind it**, not from the two wordings.
   - Ask of each passage whether it is about this idea. Reread the ones that aren't, so they become insights of their own.
   - Keep it to the named idea and to about 110 words, or it grows into an article that covers its neighbours.
   - Check two things with a decision model: every statement is supported, and nothing important from the old wording is lost. A bar of 0.5 let garbled sentences through; 0.7 with one retry worked. Otherwise the old wording stays.
   - Refuse phrases like "the passages agree". The reader can't see any passages.
4. Never reword what the user marked as good.

If excluding a document must remove what came from it, don't show the model a wording that may rest on a passage which has just been taken away.

## Use the links

Links that are only stored do nothing. Give them to the steps that need them:

- **Search and answers**: add the insights connected to the best matches as candidates.
- **Gaps**: well-connected insights that rest on one document are where more material helps most.
- **New ideas**: start from a shape (a conflict, an analogy, several cases of one idea, two subjects sharing a neighbour), not from random pairs, and tell the model how the insights are connected.

New ideas need three checks, in order of cost: does it follow, and is it routine or already said (include the closest insights in the whole library, not only the ones it was given); then a strong model tries to **disprove** it by working through a small case. Have that check compare how each key term is used in the insights. A false idea that treated a subset as a set got past one attempt in three, so ask twice. Expect to keep very few.

## Related skills

Topics and areas: `sort-by-content`. Drawing the result: `brain-map`. Trying a change to any of these steps: `trial-on-a-copy`.
