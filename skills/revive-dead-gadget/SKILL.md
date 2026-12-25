---
name: revive-dead-gadget
description: Gets a device working again after its maker shut down the cloud servers it depended on, by finding out what it asks the network for and answering that locally. Use when the user says a company stopped supporting their device, a gadget or smart home device stopped working after a server or app shutdown, or asks to find code that can revive it, self-host its backend or point it at a local server.
---

# Revive a dead gadget

Only the user's own device on their own network. Don't bypass protections on services that are still running or on devices they don't own. Check that the maker's service is really gone; if it still answers or ownership of the device is unclear, ask before going further.

## 1. Observe the device

Don't design anything from the product's name or from what similar devices do. Watch this one start up and be used: which hostnames it looks up, which addresses, ports and protocols it then uses, whether the traffic is encrypted, and what it does when nothing answers.

A computer on the same network normally doesn't see another device's traffic. Capture where the traffic passes: the router, a DNS server the device is set to use, or a computer sharing its connection to the device. Ask the user which of these they can do.

## 2. Search before building

Look for the maker's open-sourced server or firmware, community firmware, existing revival projects, protocol write-ups, and archived docs, companion apps and binaries. Report each find with a link opened in this session and what it covers, including whether it matches the user's hardware revision. Otherwise say "nothing found" and where you looked.

## 3. Take the cheapest route that works

1. An existing community project.
2. The maker's released server code, run locally.
3. A minimal stub of only the endpoints the device was seen to call.
4. Replacement firmware.

Run the fewest services the device needs, not the maker's whole stack, and list which are real and which are stubbed. Prove each step with the device itself: a server that starts is not a device that works.

## 4. Redirect the device

The usual way is a local DNS override pointing the old hostnames at the local server. Test what can block it on this device:

- It ignores the network's DNS server (its own resolver, or encrypted DNS).
- It connects to hard-coded IP addresses, so there is no lookup to override.
- It pins a TLS certificate or trusts only certain authorities, so it refuses the local server's certificate.
- It accepts only signed firmware.

Keep the revived services on the local network, with no port forwarding or public tunnel: the old code is unmaintained.

## Firmware is the last route

Flashing can brick the device. Before it, state the exact hardware revision the image is for, how to back up the current firmware (or that it can't be), and how to recover from a failed flash (or that there is no way). Flash only after the user's explicit yes to that.

## Publishing the result

- Check the licence of every piece of code before republishing it. Public on GitHub with no licence is not permission to redistribute: link to it and publish only your own changes.
- Keep secrets and device keys out, whether they came from old repositories, captures or the device. Check the git history too, and leave raw captures unpublished.
- Say which hardware and firmware versions were tried and what still doesn't work.
