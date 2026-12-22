# Archive

Skills and hooks I no longer use. They get no updates, so treat their version-specific advice as dated. To use a skill, copy its folder into `~/.claude/skills/`.

| Skill | What it does |
| --- | --- |
| [annotate-research-paper](annotate-research-paper/) | Writes expert margin notes, highlights and critique onto a paper's PDF through a build-gated pipeline that splits the work across subagents. |
| [audit-skill](audit-skill/) | Fact-checks a skill without changing it: tests its claims, scripts and citations, and writes a report that cites a source for every verdict. |
| [building-effective-agents](building-effective-agents/) | Diagnoses and designs LLM agents and their harnesses, routing each symptom to a starting reference, with mostly stdlib scripts and an A/B eval set. Replaced by [building-effective-agents-v2](../plugins/objones-agents/skills/building-effective-agents-v2/). |
| [dockerfile-expert](dockerfile-expert/) | Writes and reviews Dockerfiles and `.dockerignore` files, with Python, Node and Go templates, a linter and an image verifier. |
| [kubernetes-expert](kubernetes-expert/) | Writes and reviews Kubernetes manifests, with a kustomize base, a Job template and a policy checker tested against recorded API-server verdicts. |
| [pytest-expert](pytest-expert/) | Builds, audits and hardens pytest suites, with scripts that catch tests that cannot fail and tests weakened to get green, plus mutation, flaky-test and CI tooling. Replaced by [pytest-expert-v2](../plugins/objones-core/skills/pytest-expert-v2/). |
| [pytorch](pytorch/) | PyTorch 2.16 engineering reference with a linter, a training triage tool, memory sizing and an API drift checker. Replaced in December 2026 by a smaller [pytorch](../plugins/objones-ml/skills/pytorch/) skill. |
| [skill-builder](skill-builder/) | Creates new skills and brings existing ones up to standard, with a conformance checker, templates and a subagent that grades eval runs. |

[hooks/](hooks/) holds the five hooks `objones-core` used to turn on: guards for git, weakened tests and wording, and `ruff` on each edit. The two test guards need `DIFF_GUARD_DIR` set to `pytest-expert/scripts`.
