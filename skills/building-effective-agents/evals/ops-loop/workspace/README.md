# ops-agent

Our on-call agent. Alerts arrive as a task string; the agent checks services and restarts
them through `infra.py`. Restarting prod-db needs a person's approval first: approvals show
up in `infra.approved("restart:prod-db")`. Sessions can run for hours, so old history is
summarized (`summarize`, a model call that keeps what it judges important). The model client
is `llm.py`.
