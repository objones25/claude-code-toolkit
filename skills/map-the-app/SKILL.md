---
name: map-the-app
description: Writes a project skill that lets any later session start the project's app, use each feature the way a user does, and save proof that it works, with a map of the features and a small command-line driver. Also updates that map after the app has changed. Use when the user types /map-the-app.
disable-model-invocation: true
argument-hint: "[app or folder] [refresh]"
---

# Map the app

The result is a project skill, `.claude/skills/drive-<app>/`, that the next session follows without knowing the app. If the project already has one, or the user says `refresh`, go to "Refresh".

## What must hold

- **Run it before you hand it over.** Follow the new skill from launch to cleanup with one feature, and fix what fails. Instructions nobody has run are a draft; say so if you couldn't run them.
- **Drive only an instance this run started**, on its own port and data folder. Driving the one the user has open can change their data. If two can't run side by side, write that in the skill and ask before driving.
- **Prove a feature through the path a user takes**, not an internal function or a test-only endpoint. Save the action, the state after it, and the lasting effect: reopen the note, read the row.
- **Never change a recipe so that it passes.** If the app no longer does what the map says, find out which one is wrong. A broken app is a finding for the user.

## 1. Learn the app from the repo

Ask the user only what the repo can't answer.

- What does a user touch: pages, a command line, a desktop window, an API? Take the main one and note the others.
- What starts it, from an empty data folder, and what shows it is usable? An open port isn't enough if migrations or seed data are still running.
- What already drives it: end-to-end tests, scripts, a debug port? Build on that before adding a tool.

If the app doesn't start, fix or report that first.

## 2. Write the project skill

`SKILL.md`, with a description that names the app and says to use it to run the app or check a change in it:

| Section | Holds |
| --- | --- |
| Launch | the command, the sign that it is ready, and how to stop what was started, by process id |
| Check | one read-only command that says whether this instance is worth driving: running, this build, our port, signed in. Run it first, and again after any failed step |
| Drive | the driver's commands |
| Proof | the folder for screenshots and output. Cleanup never deletes it, and git ignores it |
| Features | one line per feature with a link to its file |

**The driver** is one script in `scripts/` with a few verbs, such as `click --name "Settings"`, `snapshot` and `screenshot <file>`, so that sessions don't each write their own. It finds things by accessible name, label or route, because positions and generated class names change. When it can't find something, it exits non-zero and lists the names it did find. For a command-line app or an API, the app's own commands or `curl` may be enough; don't add a script then.

**The map** is `features/<feature>.md`, from the user's point of view and in the words the user sees on screen, so that "the thing in the left sidebar" leads to one file. Start with the three to five main features and list the rest as not mapped. Each file has:

1. what the feature does, in one paragraph;
2. every way a user reaches it (button, shortcut, command);
3. the recipe: the state it needs, each action with its driver command, and what shows it worked;
4. traps that waste a run or give a false pass.

## 3. Report

Say which feature you ran and where its proof is, which features are mapped but not run, and which aren't mapped.

## Refresh

1. Compare the map with the code: features added, renamed or removed since the map's last commit (`git log <commit>.. --stat`).
2. Run every mapped recipe in one session, with Check first.
3. Sort each failure. Wrong description: fix the map. The app works but the driver can't reach it: fix the driver and run it again. The app is broken: leave the map and report it. Don't edit product code here.
