---
name: film-the-app
description: Makes a demo video of a web or local app from real footage of its screens, recorded frame by frame so that motion is smooth, with captions and optional music. Use when the user asks for a product demo, walkthrough or showcase video of something that runs in a browser, or when a screen recording stutters or shows private data.
---

# Film the app

Show the real app with real content. Drawn stand-ins for its screens look like an advert and can show things it doesn't do.

## What the user corrected

- **No prices, costs or usage counts**, on screen or in captions. They go stale quickly.
- **Music stays out of the way**: sparse and quiet, about -22 LUFS. A fuller track at -15 LUFS was "a little annoying". You can't hear it, so say so.
- **Nothing that looks generated**: plain captions without hype, no decoration, no moving parts that show nothing.

## 1. Prepare

- Run the app on a copy of its data, without a key and with background work off. Look through what will be on screen for anything private, and tell the user which real content appears.
- List the shots: what each one shows, what is clicked, how long. Choose items that look good and are correct.
- Save real answers from slow or paid features once, and replay them. Never call a model while recording.

## 2. Record

`scripts/record.mjs` drives headless Chrome with a clock of its own: it moves the page on by one frame, takes a picture, and repeats. However slow the capture is, the result is smooth. It needs Node 22 and Google Chrome, nothing else.

```bash
node "${CLAUDE_SKILL_DIR}/scripts/record.mjs" shots.mjs <shot> --url http://127.0.0.1:8000/ --out frames --quick
```

`--quick` keeps one picture a second. Go through all shots that way first, then record without it. Shots can run at the same time, a few at once. The head of the script lists what a shot can do and how to fake a reply.

- Wait for the thing itself (`until`, `still`), not for a fixed time. A shot that waited too little recorded an empty page.
- `<shot>.json` holds the pointer's path and the clicks for each frame, so the film can draw a larger pointer and zoom to it.

## 3. Put it together

Draw the film as one page with a `render(seconds)` function that depends on nothing but the time, and capture it the same way. `/hyperframes` also works, with the shots as footage. Render single moments and look at them before rendering everything.

To cover or change something in the footage, edit the frames, not the finished video.

## 4. Encode and check

```bash
bash "${CLAUDE_SKILL_DIR}/scripts/encode.sh" frames/<shot> out.mp4 <expected-frame-count> [music.wav]
```

It refuses when frames are missing, because a render that stopped early once replaced the finished film with a 10-second stub. It also converts the colours: browser pictures use the bt601 matrix and players expect bt709 for HD, which shifts every colour slightly if left alone.

Then look at a contact sheet of the whole film, every cut, and the first and last second. Compare the colour of a flat area with the app's own. Report what nobody has checked: the sound, and the film at full speed.

Save a new version under a new name and leave the old one, unless the user says to replace it.
