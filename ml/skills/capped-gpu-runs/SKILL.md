---
name: capped-gpu-runs
description: Caps spending on cloud GPU runs (RunPod pods), so no launch can overspend, hang or start without the user. Use when planning or scripting paid pods for training, data prep or evaluation, setting a project budget, or when a capped launch is refused.
---

# Capped GPU runs

The user launches paid pods, never Claude. Give them the command, the hours and the maximum cost; the launcher itself demands a typed confirmation at a terminal (refuse without a TTY), so an agent cannot start one even by mistake.

Reference implementation, tested with fakes for `curl` and RunPod: `objones25/llm-from-scratch-v2`, files `scripts/launch.sh`, `scripts/pod_entry.sh`, `src/packedlm/budget.py` and `docs/launching.md`. Read those before writing a new launcher; copy the design, not the project specifics.

## The cap

- Count a launch at its **maximum** cost (hours allowed x price) from the moment it is requested until billing has covered its last possible second plus a billing-lag margin (2 h assumed). Otherwise a pod that just ended looks free and its money is spent twice.
- Write an `intent` line to an append-only launch record before calling the API, and replace it with the pod id after. A request that times out keeps counting until the pod is found or its window passes.
- Read billing in **day** buckets from the project's start and reject any bucket that starts earlier or is longer than a day. RunPod snaps `startTime` and `endTime` to bucket edges; a month bucket once added $63 of spend from before the project.
- Hours for a new pod = money left / price, capped per stage, rounded down to whole minutes. Hold a few dollars back for volume storage.
- Expect a refusal right after a long stage ends: committed spend still holds that stage's maximum for the lag. Here it showed $338 against a $250 cap, and fell to the true $120 two hours later. Tell the user to wait and check `status`, never to edit the record.

## Every pod stops on its own

- Create pods with a stop time (`stopAt`) through the REST API v2 with `curl`. `runpodctl` 3.2 has no flag for it.
- Restart policy `NEVER`. The entry script sends SIGTERM to training about 10 minutes before the stop time, so a checkpoint is saved.
- The pod deletes itself on any failure before or during the stage; on success it exits 0 and the launcher records the stage as finished and deletes it.
- One project pod at a time. Delete any pod billed above the planned price.

## Before the long run

- A **smoke** stage first: a few hundred real steps that kill training mid-run, resume from the checkpoint, compare losses before and after, and run validation and sampling once. It measures throughput and prints the projected total cost; stop and decide if that passes the cap less a margin for restarts.
- Later stages refuse any GPU other than the one smoke measured, because the projection and throughput alert hold only there.
- Launch only from a clean tree at a commit on a public remote: the pod clones that exact commit and installs from the lockfile with the image pinned by digest. Untracked files count as dirty; editor folders go in `.git/info/exclude`.

## Pod facts learned the hard way

- Claude Code cuts the end of the Runpod MCP server's instructions. Before its first call in a session, run `read-guide` with id `runpod-mcp`. Follow `pagination.nextCursor` until `hasNextPage` is false before saying something doesn't exist. When a call is rejected for the shape of its arguments, read `describe-tool` instead of trying variants.
- Probe download speed for 10 s (PyPI and Hugging Face) and self-delete below 10 MB/s: one region gave 47 KB/s, about 17 hours for the install.
- Put the virtual environment on the pod's own disk, not the network volume: unpacking about 3 GB of CUDA wheels there ran past uv's 30 s timeout. Set `UV_HTTP_TIMEOUT=300` and retry the sync a few times.
- Data centers with network volumes can have no free GPU of the type you planned. Allow a second GPU type, with its price, decided before launch.
- CPU capacity runs out too: give data-prep pods an ordered fallback list of CPU types.
- Checkpoint cost is wall time: saving every 100 steps with fsync and a re-read to hash took 50 to 80 s each, 10% of a 26-hour run (about $11). Choose the interval from the save time and the cost of the steps a crash would lose.
