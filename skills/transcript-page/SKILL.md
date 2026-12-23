---
name: transcript-page
description: Turns a video or talk transcript (timed caption JSON, or pasted text with chapters) into a readable HTML page with chapters, timestamped paragraphs and corrected captions. Use when the user asks to make a transcript, captions or a YouTube video into a page, artifact or readable document.
---

# Transcript page

## 1. Get the input into one JSON file

`scripts/build.py` reads one file:

```json
{"segments": [{"startMs": 0, "text": "..."}],
 "chapters": [[0, "Title"], [194, "Title"]],
 "fixes": [["\\bcloud code\\b", "Claude Code"], ["\\bcloud ?md\\b", "CLAUDE.md", "i"]]}
```

- **Segments**: caption JSON usually already has `startMs` and `text`. Pasted text with timestamps: turn each timestamped line into a segment.
- **Chapters**: in seconds, the first at 0. Take titles and times from the video's own chapters or a written summary the user gives; say where they came from in the page's note. If there are none, write titles from the content in sentence case and say so.
- **Fixes**: auto-captions mishear product and people's names. Read the whole transcript and add a regex for each mishearing, for example `cloud code`/`clock code` for Claude Code, `cloud md` for CLAUDE.md, `Opus 55` for Opus 5.5, `end file` for .env file, `Andre` for Andrej. Fix names and terms only; leave the speaker's grammar and filler alone.

## 2. Build

```bash
python3 scripts/build.py input.json template.html index.html
```

It splits sentences by word, not by caption segment (segments rarely end on a full stop), puts a sentence that straddles a chapter start in the chapter holding most of it, and starts a paragraph every 60 words. The template must contain `{{LINKS}}` and `{{BODY}}`; `{{WORDS}}` is optional. Errors name the bad field.

## 3. Write the page around it

Start from `assets/template.html`. Its layout is a default: a split hero, a sticky chapter sidebar with titles that becomes a scrolling row on narrow screens, and timestamp chips. Choose the look (the `:root` block and fonts) and the hero's moment with the page-direction skill. Never reuse the look of the last transcript page: two videos never share one.

Fill the hero from the transcript:
- a lede with the talk's argument,
- takeaways with the specific tools, numbers and commands the speaker named,
- a moment made of the speaker's own material, like the closing argument as a diagram or their exact quotes.

Search the transcript for every quote and timestamp you put in the hero. When the video makes claims about someone else, the note says they are the video's claims and unchecked.

## 4. Check

Read the rendered text for leftover mishearings (search for `cloud`, `clock`, `UNK`, doubled words), then screenshot as page-direction describes. Tests for the build script: `uv run --isolated --no-project --with pytest python -m pytest` from `scripts/`.
