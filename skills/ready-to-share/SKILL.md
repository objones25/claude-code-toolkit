---
name: ready-to-share
description: Makes a tool that was built for one person work for anyone, by finding what assumes its author's setup and running it as a stranger. Use when the user wants to share a personal app, dashboard, script or plugin with a friend or publish it, asks what would break for someone else, or notices that it treats their own things differently.
---

# Ready to share

A personal tool usually runs for a stranger and still fails them. It offers commands they don't have, skips their own files, and labels things from the author's point of view. In the project this comes from, nothing crashed, but 33 of 36 suggested prompts named the author's own plugin.

## 1. Find what assumes the author

- Search the code, page text, prompts, tests and docs for the author's name, folders, plugins, repositories and commands. One visible label is rarely the only place, so list them all before fixing any.
- Read every label as a stranger. "Yours" and "Others" break as soon as the code decides which is which by name. So does wording that sorts things by who made them when the reader wants to know what to do with them.
- Look for consent that only the author gave: background calls on the user's account, data sent out, settings changed. Each person must be asked before the first one.

## 2. Run it as a stranger

Run the real app with an invented home folder: a plugin from someone else, one rule of their own, and none of the author's tools. Give it its own data and cache folders, so that the author's stay untouched, and switch off paid or network calls. Count how many outputs still name something the stranger doesn't have. Look at the page as well, because an empty or misleading headline doesn't show up in a count.

## 3. Fix the cause

| Found | Do this |
| --- | --- |
| A name decides what is "mine" | Work it out from evidence on the machine, such as a Git copy the person has committed to. A copy they only read is not theirs |
| Files are read from the author's folder | Read them from where everyone has them, and use the author's folder only when it exists |
| A prompt or button needs an optional tool | Use it when it is installed. Otherwise give plain instructions that work without it |
| The tool is one other people would want too | Offer to install it, with a link, the author's name and the license |
| Something was agreed to only by the author | Ask once, remember the answer, and do nothing until then |

Before crediting or linking a tool, open its original repository. Confirm who published it and under which license, and pin the commit you read. The copy on the author's machine may have lost its attribution.

## 4. Keep it that way

Turn the stranger from step 2 into a test. It runs the app with that home folder and fails if any output matches the author's names. When a public tool is offered to everyone on purpose, take its name off that list and say why in a comment.

Then tell the user what a stranger still can't do, including whether they can reach the repository at all: a private one needs an invitation.
