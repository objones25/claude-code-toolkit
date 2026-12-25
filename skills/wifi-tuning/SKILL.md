---
name: wifi-tuning
description: Finds why Wi-Fi is slow from a Mac, using speed tests and signal, band and channel readings, then changes router settings one at a time with the user's approval. Use when the user says their Wi-Fi or internet is slow, wants a faster connection, or asks which Wi-Fi channel, band or router setting to use.
---

# Wi-Fi tuning from a Mac

Tuning can't go faster than the internet plan being paid for. Say so at the start, and ask what the plan's speed is.

## Rules for changes

- Before the first change, back up the router's settings with its export feature. If it has none, write every value you may touch to a local file. The backup can hold the Wi-Fi password: don't print or commit it.
- Changes go through the router's admin page or app, made by the user, or by you with their approval. The user types the router password.
- One change at a time. Show the setting, old value and new value, and wait for a yes.
- A change can drop the connection you are working over. Before it, tell the user how to put the old value back without you.
- Run the speed test after every change. Undo a change that made it worse.
- Finish with the download and upload speed before and after, and whether it was the Wi-Fi at all.

## Commands

Checked on macOS 26.5.1. The old `airport` tool is gone.

| Need | Command |
| --- | --- |
| Speed | `networkQuality -s -I en0` |
| Signal, channel, band, neighbours | `system_profiler SPAirPortDataType` |
| Wi-Fi interface name, if not `en0` | `networksetup -listallhardwareports` |
| Router address (the `gateway` line) | `route -n get default` |

`wdutil info` needs `sudo`, so ask the user to run it if you need it. `networkQuality` uses data on the user's plan.

## Comparing speed tests

- Keep the flags, the Mac's position, the VPN state and other traffic the same. `-s` tests download and upload separately; without it they run together, so don't compare the two kinds.
- One run is noisy. Take at least three and compare medians, before and after alike.
- With `-c` (JSON, bits per second), a run can report a throughput and also an `error_code`. Discard that run.
- If possible, run the test once over Ethernet (with that interface in `-I`). If wired is just as slow, the cause isn't the Wi-Fi.

## Reading the Wi-Fi report

- `Current Network Information` is the link in use; `Other Local Wi-Fi Networks` lists neighbours. macOS may print network names as `<redacted>`.
- `Signal / Noise: -52 dBm / -95 dBm`: the first is RSSI, where closer to 0 is stronger. The gap between the two (43 dB here) is what matters.
- `Channel: 149 (5GHz, 80MHz)`: channel, band and width.
- `PHY Mode` is the Wi-Fi standard. `Transmit Rate` is the link rate in Mbps, not the speed to expect.
- Neighbours may have no signal reading, as on the Mac this was checked on. Then you can count who shares a channel but can't say who is stronger. Don't guess. Wireless Diagnostics (Option-click the Wi-Fi menu) may show it in its scan window (unverified).

## Router settings

Compare against Apple's [recommended router settings](https://support.apple.com/en-us/102766), read as of 2026-12-25:

- WMM enabled.
- All bands enabled, with one network name for all of them. So for a Mac on the slower band, don't split the names: check that the faster band is on, then compare readings closer to the router.
- Channel on Auto. Pick one by hand only if the router has no Auto.
- Width 20 MHz on 2.4 GHz; Auto or all widths on 5 and 6 GHz.
