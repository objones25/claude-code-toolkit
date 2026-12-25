---
name: bluetooth-finder
description: Finds the user's own lost phone, earbuds, tracker or laptop nearby with a terminal Bluetooth signal meter that beeps faster as they get closer. Use when the user has lost or misplaced their own Bluetooth device somewhere close, Find My is unavailable, or they ask for a Bluetooth finder or signal strength meter.
---

# Bluetooth finder

For the user's own devices only. Never use it to locate or follow someone else's device or a person, and don't add logging or history of scans.

## Run it

Don't write a new scanner. The script lists devices strongest first, the user picks one, and a big 0 to 100 number beeps faster as it rises.

It needs a keyboard, so give the user this command to run in their own terminal, with `<skill>` replaced by this skill's folder:

```bash
uv run --no-project --with bleak==3.1.0 python <skill>/scripts/find.py
```

Add `--list` to scan once without the prompt; use that to check it works.

## Tell the user

- **Move a few steps, stop, wait a few seconds.** Adverts can be seconds apart and the number is a median of the last 8 s, so it lags. RSSI also swings with walls, bodies and how the device lies: read it as warmer or colder, never as distance.
- **Pick by name.** macOS gives apps a per-Mac UUID in place of the MAC address, so an address from another device or a label won't match.
- **The device may not show.** Only Bluetooth LE advertisements are seen. Earbuds and trackers usually advertise steadily, but may stop while connected, in a closed case or flat. A locked phone may advertise little.
- **Phones are the hard case.** They often show as `(no name)` and change their random address for privacy, so the UUID can change mid-hunt. If the signal is lost, run it again. Among unnamed entries, the one that rises as the user walks one way and falls the other way is a guess, not an identification.

## If it fails

macOS grants Bluetooth per app: System Settings, Privacy & Security, Bluetooth, then enable the terminal app (or the editor that hosts the terminal) and restart it. Without it the script exits with `Bluetooth unavailable: ... denied`, or the process may abort with no Python traceback. Ask the user to grant it; don't work around it.

Tests, from `scripts/`: `uv run --isolated --no-project --with pytest python -m pytest`
