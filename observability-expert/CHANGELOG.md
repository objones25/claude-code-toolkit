# Changelog

## 0.2.0, 2026-12-16

This version follows a partial audit: four reviewers each took one area (the logging package, W&B and training, the audit script, services and metrics). It did not check every claim in the skill.

### Fixed in `assets/obslog`

- `start_run` wrote secrets into the W&B run config. It now replaces them at any depth and logs a warning that names the keys.
- A forked child lost every record once the parent had logged, which silenced the workers under `gunicorn --preload`. The child now gets its own queue and listener.
- Redaction missed nested fields, plural names and names such as `openai_key`, and it hid harmless ones such as `next_token`.
- The JSON formatter could write a bare `NaN`, which is not JSON, or lose a record with a cycle or a broken `__str__`.
- `define_metric` failing after `wandb.init` left the run open. `wandb_run_id` stayed on records after the run had ended.
- `library_levels` replaced the default list. It now adds to it.
- `setLevel("DEBUG")` on one logger at runtime had no effect on the console. It works now, unless a log file is configured.
- Records logged after the queue listener had stopped were lost.

### Fixed in `scripts/audit_observability.py`

- It reported "no findings" for a path that does not exist, for a folder with no Python, and for code below a folder named `build` or `env`. The first two now exit 2.
- It missed import aliases, loggers with other names, and several forms of LOG003, LOG006, LOG008, LOG010, WB003 and WB005.
- `--list-codes` no longer needs a path.

### Changed behavior to know about when upgrading

- `bind_log_context` raises `KeyError` for a name that `LogRecord` already uses, such as `name` or `module`.
- An unknown level name raises `ValueError`.
- The audit may report findings in code that passed before.

### Added

- `references/service-metrics.md`: rate, errors and duration, labels, histograms, alerting, and when to use a log, a metric or a trace. Its PromQL was not run.
- Shared mode in `references/wandb.md`, from the W&B docs. It was not run.
- Tests for W&B runs, the audit script and the failures above. 262 passed on 2026-12-16, macOS arm64, Python 3.13.
- Three eval cases. No eval case was run against a model for this version.

### Corrected in the references

- The FastAPI middleware lost the access record and the request id when a handler raised.
- The uvicorn, gunicorn and Django recipes printed some lines twice or as plain text.
- Offline, `artifact.wait()` raises too. The resume example took its step from `run.step`, and its `torch.load` lacked `weights_only=True`.
