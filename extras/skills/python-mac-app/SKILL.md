---
name: python-mac-app
description: Turns a Python project with a local web page into a real Mac app with its own window, icon, background work and login item, using pywebview. Use when the user wants a local tool as a desktop app, asks why it isn't in Applications, wants it to keep running after the window closes or to start at login, or when such an app behaves differently from the terminal.
---

# Mac app from a Python project

Reference implementation: the user's private repo `objones25/marginalia`, files `install.sh`, `marginalia/app.py` and `marginalia/background.py`. Start from those. They use pywebview 6.2.1; its online docs described options that weren't released yet, so check against the installed version.

`install.sh` builds a small app bundle whose launcher runs the project's own `.venv` from the project folder. A code change therefore needs only quit and reopen, and the folder must stay where it is. Put the app in `/Applications`: the user looked there and didn't find it in `~/Applications`.

## What goes wrong

| Symptom | Cause and fix |
| --- | --- |
| Works in the terminal, tools missing in the app | Apps opened from Finder don't get the shell's `PATH`. Add `/opt/homebrew/bin:/usr/local/bin` at start. |
| Copied symbols are garbled | No locale is set either. Set `LC_CTYPE=UTF-8`. |
| Text can't be selected or copied | pywebview turns selection off. Pass `text_select=True`. |
| Work stops when the window closes | Replace the window delegate's `windowShouldClose_` so that it hides the window and returns False. Cmd-Q still quits. |
| Background work slows to a crawl | App Nap. Hold an `NSProcessInfo` activity that allows the Mac to sleep. |
| A hidden start shows its window anyway | macOS can repeat the open event during startup, which looks like a click in the Dock. Ignore it for the first 10 seconds. |
| Two copies run, and pay for the same work twice | Take an `fcntl.flock` on a file in the data folder and exit if it is held. |
| Some sites fail with certificate errors that Safari doesn't have | The site sends an incomplete chain. Use `truststore`, so the system checks it. Don't turn verification off. |
| The window stays blank when it opens behind another | WebKit reports a covered window as `document.hidden`. Always do the first read, and refresh on `visibilitychange`. |
| A window test hangs | `evaluate_js` uses eval, which the page's content security policy blocks. Relax the policy in the test only. |
| The first click on a button does nothing | In an inactive window it only activates the window. Allow for that when testing. |
| Worker processes stay after quitting | They must quit when the app does, even if it closes mid-task or crashes. Test that case. |
| The icon has white corners | Quick Look fills transparency. Render the SVG with AppKit. |

The login item is a LaunchAgent that runs `open -g -j -a <app> --args --hidden`. Adding it needs the user's yes.

## The local server

- Listen on `127.0.0.1` with a random port, and require a random token on every request. Check the `Host` and `Origin` headers, because any website can send requests to localhost.
- Keep a `--no-window` option that prints the address. Browser checks and screenshots use it.
- Take the data folder and the model key from the environment, so a copy of the data can run beside the real app without a key.

## Working beside the user's running app

- Look whether it runs before every restart, and don't stop a copy the user opened. They may be using the window. Tell them to quit and reopen it to get new code.
- The app runs the project folder as it is. Switching branches there changes what the running app serves, so build in a git worktree.
- Static files are served fresh while Python code stays loaded. After an update without a restart the new page talks to the old server, and the errors look like bugs.

## Check it

Test in the real window as well as in a browser: selection and copy, external links, writes, closing and reopening, and a hidden start from `/Applications`. A real logout and login is the user's to try; say so if nobody has.
