---
name: cloudflare-workers
description: Builds and checks Cloudflare Workers, including a worker that a server publishes data to so a static site can show it. Use when writing, changing, reviewing or deploying a Worker, when wrangler dev or a deploy fails to start, or when the user asks how a site can show data from a private server.
---

# Cloudflare Workers

## Start it in the real runtime before calling it done

Unit tests, `tsc` and `wrangler deploy --dry-run` never start Cloudflare's runtime, so a worker can pass all three and still not run. After any change to a worker, run:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/worker_smoke.py" workers/*/
```

It starts each folder that has a wrangler config under local `wrangler dev`, all at once, prints `ready` or the runtime's error for each, and stops them. It needs wrangler installed in the project, deploys nothing, and keeps local storage in a temporary folder.

Starting is not working. Also send the new or changed routes real requests under `wrangler dev`: one that should succeed, and one that should be refused.

**The failure this was written for:** `Incorrect type for map entry 'X': the provided value is not of type 'function or ExportedHandler'`. The entry file (`main`) exports a plain value, usually a constant exported for a test. Every named export of that file must be a function or a handler. Move the constant to another file and import it from there. When one worker has this, check its siblings: they were often copied from each other.

## Showing a private server's data on a static site

The server pushes and the site reads the copy, so the server needs no open port and the page still works while it is down:

1. The server sends the JSON to the worker with a `PUT` and a bearer secret.
2. The worker checks the secret, the body's size and its shape, then stores it in KV under one key.
3. The site fetches the worker's public `GET`.

- **Write through the worker, not with a Cloudflare API token.** The API permissions page lists KV access by account and shows no per-namespace option (read 2026-12-24), so such a token on the server could reach every namespace. The worker's own secret can only replace this one value.
- **Build the public JSON from a list of allowed fields.** Look for anything that lets a stranger act as the user (a form or edit link) as well as private facts, and test that the exact output holds nothing else. Tell the user, with real examples, if any published text was written for them personally, and let them decide.
- **Keep publishing off until its URL is set,** so the server's code can ship before the worker exists. Once the URL is set, a missing secret stops the run at the start.
- **Say what the page shows on a day without new data,** and don't let resending old data replace newer data.

## Deploying

Deploys and secrets are the user's to run or approve. A KV binding without an `id` is created by the first `wrangler deploy`, which writes the id into the config file; that change has to be committed.
