# jobs

Runs functions in background threads for the report service and keeps their results.

- `submit(fn, *args)` starts a job and returns its id (`job-1`, `job-2`, ...).
- `status(id)` is `queued`, `running`, `done` or `failed`.
- `wait(id, timeout)` blocks until the job is `done` or `failed` and returns that status, or
  raises `TimeoutError`. The job keeps running after a timeout.
- `result(id)` returns the job's return value once it is `done`, re-raises the job's exception
  once it has `failed`, and raises `NotDone` before that.
- Results are saved in a `Store` (`save(id, value)`, `load(id)`). The default `ResultStore`
  behaves like a disk: now and then a save waits for a sync. Pass your own store to
  `JobRunner(store=...)`.
