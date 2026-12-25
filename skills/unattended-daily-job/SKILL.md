---
name: unattended-daily-job
description: Puts a script or agent on a small Linux server to run every day without anyone watching, with locks, time limits, backups and an alert when it fails. Use when moving a job off the laptop, writing a crontab or deploy script for one, choosing a server for it, or finding out why a scheduled job ran at the wrong time, ran twice or didn't run.
---

# Unattended daily job

Reference implementation: the user's private repo `objones25/youtube-agent`, files `docs/deploy.md`, `deploy/crontab`, `deploy/logrotate.conf`, `scripts/deploy.sh` and `scripts/backup-db.sh`. Its steps were corrected against a live Ubuntu 24.04 server, so start from them.

Silence must never mean "it broke". That is the goal everything below serves.

## Before the server

- Measure the job's peak memory on the laptop before choosing a size.
- Recommend a provider only on prices read from its own pricing page in this session, with the date. The user rejected a recommendation built on third-party price lists.
- One approval can cover the scheduled run if it has a spending limit. Write that in the project's CLAUDE.md; every other paid run still needs asking.

## The schedule

- **Debian and Ubuntu cron ignores `CRON_TZ`** and uses the system clock, so 06:15 meant 06:15 UTC. Set the zone with `timedatectl set-timezone` and restart cron.
- `flock -n` stops a second run from starting while one is going. `timeout --kill-after=1m` ends a hung one. Set it well past the job's own deadline, because a job killed this way can't report anything.
- Cron has almost no `PATH`: call `uv` and other tools by full path.

## Failing

- One bad item is skipped and counted in the day's output. Only an error that leaves nothing to deliver fails the job.
- A failure sends a message with the run id, the step and the error's type. Leave out the error's text, which can hold request details.
- Some failures can't send that message: the sign-in it needs is broken, the settings don't load, or the process is killed. Tell the user which ones, and that a missing message means "read the log".
- Give the last step its own command, so a failed delivery is repeated without paying for the work again. It must reuse what the first attempt already created.

## State

- The server's database is the only live copy once it moves. Say so in CLAUDE.md: a run on the laptop works on a stale copy.
- Copy a SQLite database with `sqlite3 .backup`, never `cp` while it may be open. Back it up nightly, before each deploy that changes the schema, and somewhere off the server.
- `find -mtime +6 -delete` keeps 7 daily copies; `+7` keeps 8.

## Server setup that failed the first time

- On first boot, unattended upgrades hold the apt lock for minutes: `apt-get -o DPkg::Lock::Timeout=600`.
- logrotate skips a folder owned by a normal user unless the block has `su <user> <group>`. Check with `logrotate -d`.
- Clone with a read-only deploy key, as a user who isn't root, with secrets at mode 600.
- YouTube blocks datacenter addresses, proxies included; transcripts needed a rotating residential proxy. Test every outside service from the server before relying on it.

## Done

Deploys and the first real run are the user's to approve. It is finished after one full run on the server and one run started by cron at the right local time.
