---
name: sort-by-content
description: Sorts a large collection (notes, insights, documents, tickets, bookmarks) into named topics and areas by meaning, using embeddings for the grouping and a cheap decision model such as Jev for the judgements. Use when building or fixing automatic categories, topics, tags or folders, or when the user asks why an item is in the wrong category.
---

# Sort by content

Embeddings are good at gathering similar items and bad at saying where something belongs. Let them propose, and let a model that reads the content decide.

## Find the cause of a wrong category first

Open the group and read its items before changing the sorting. An item that looks misfiled may sit in the right group under **another group's title**. `python3 scripts/check_titles.py groups.json` lists titles that don't match their own items; run it before and after a fix. Its input format is in the file.

Then check whether groups copy their category from the nearest group. That spreads one mistake to every neighbour.

## Build it in this order

1. **Group** items into topics by their embeddings, after subtracting the average vector. Split a topic that grows too large to read in one go.
2. **Name each topic in a request of its own.** Several topics in one request came back with titles swapped, even with numbered topics and a strict JSON schema.
3. **Check each item once** with the decision model: offer its current topic and the closest others, about 8 in all, each as title and main point. Move it only when another is clearly likelier (0.3 worked). Move nothing into a full topic.
4. **Choose the area names** with a strong model from all the topic titles. This is a single call, so quality costs little.
5. **Place each topic in an area** with the decision model, from its title, main point and a few items, never from its neighbours.
6. **Summarise areas last**, once their members are settled.

Do it again only where needed: check new items when they arrive, rename a topic when about a third of its items changed, even if its size didn't, and choose areas again when there are 40% more topics.

## Decision model

Jev on OpenRouter answers typed questions with probabilities. Read https://openrouter.ai/docs/guides/community/jev.md for the current request format and price.

- For a `choice` question, compare the `probabilities`, not only the winner, so "unsure" can mean "leave it".
- Keep a request under about 32,000 bytes; its docs say accuracy drops above that. 15 items with 8 options each fit.
- Its usage fields are `input_tokens` and `output_tokens`, unlike chat replies. Cost tracking that reads only `prompt_tokens` records zero.

## Try it on a copy

Sorting rewrites the whole collection. Run it on a copy of the database first, then:

- Compare the title check before and after.
- Read 25 to 45 random moves as "was, now" and count the clearly wrong ones. The number of moves says nothing about quality.
- Read every area with its topics. Odd ones stand out in seconds, and swapped titles were found this way.
- Look up the item the user complained about.
- Report the cost, and say that some misfits remain.

An existing collection needs the new naming and checking once. Trigger it from the schema change, so it can't run on every start.
