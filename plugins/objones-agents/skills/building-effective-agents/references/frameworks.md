# Frameworks and SDKs

Versions below are PyPI's latest as of 2026-12-19. Loop-cap defaults were read from those releases' code, and API names were checked against each project's docs and code (`sources.md` gives the release and date each was checked on). Most of these libraries release weekly or faster (smolagents is the exception; see the notes below the table); re-check before quoting a default or an API name.

## How to choose

The loop itself is small: call the model, dispatch tool calls, append results, repeat (`scripts/agent_loop.py` is about 400 lines with resume, approval, and verification). A framework earns its place by what it saves you on the parts that are not small. Rank candidates by the questions your system will actually hit:

1. **Can I cap the loop and see why it stopped?** Every framework below has a turn or call cap; check the default, since several are high enough to burn real money (ADK 500 LLM calls, LangGraph 10,007 super-steps).
2. **Can a run pause for a human and resume later, in another process?** An in-process callback isn't enough; the paused state has to serialize. OpenAI Agents SDK (`RunState`), LangGraph (checkpointer + `interrupt`), Pydantic AI (deferred tools), ADK (resumability config) and Claude Agent SDK (`defer` + session resume) all support it; smolagents has no built-in approval pause.
3. **Where does state live, and can I own it?** Durable checkpoints, session stores, and long-term memory are three different things (`memory.md`). Check that you can put each in your own database.
4. **Can I intercept every model call and every tool call?** Middleware or hooks are how guardrails, budgets, PII filters, and verification get into the loop without forking the framework.
5. **Does tracing export to what I already run?** OpenTelemetry export avoids a second observability stack.
6. **How much of the loop can I override?** The failure mode is a requirement the abstraction didn't anticipate (per-user credentials, a custom stop condition). Read the source of the run loop before committing.

Model-vendor SDKs (Claude Agent SDK, OpenAI Agents SDK, Google ADK) are built around one vendor's models and hosted features. Model-agnostic frameworks (LangGraph, Pydantic AI, CrewAI, Microsoft Agent Framework, smolagents) support several providers, so a provider-specific feature (see below) may take extra integration work. This is the skill's judgment, not a measured comparison.

## Comparison (versions as of 2026-12-19)

| Framework (version) | Loop cap (default) | Pause for approval, resume | Durable state | Long-term memory | Multi-agent | Tracing | MCP client |
|---|---|---|---|---|---|---|---|
| Claude Agent SDK `claude-agent-sdk` 0.2.200 | `max_turns`, `max_budget_usd` (both default to no limit) | `can_use_tool` callback; `PreToolUse` hook returns `defer`, resume the session later | Sessions: `resume`, `fork_session`, `session_store` | `AgentDefinition.memory` scopes; auto compaction | `agents=` with `AgentDefinition`, invoked via the Agent tool | OpenTelemetry: the Python SDK passes the active trace context to the CLI process, which emits the spans (docs: traces in beta) | `mcp_servers`, in-process `create_sdk_mcp_server` |
| OpenAI Agents SDK `openai-agents` 0.28.0 | `max_turns` (10) | `needs_approval` on tools; `result.interruptions`, `state.approve(i)`, `Runner.run(agent, state)` | `RunState.to_json()` / `from_json()`; Sessions (SQLite, Redis, SQLAlchemy, ...) | Sandbox agents get a `Memory` capability (`agents.sandbox.capabilities`) that carries lessons across runs; Sessions hold conversation history, not long-term memory | `handoffs`, `agent.as_tool()` | Built-in traces; `add_trace_processor`. No OpenTelemetry code in the package, so OTel export needs a custom or third-party processor | Stdio / Streamable HTTP / SSE servers; `HostedMCPTool` |
| LangGraph 1.3.5 / LangChain 1.7.0 | `recursion_limit` (10,007); `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware` | `interrupt()` + `Command(resume=...)` with a checkpointer and `thread_id`; `HumanInTheLoopMiddleware` | Checkpointers (in-memory; Postgres and SQLite are separate PyPI packages) | Store (`put`, `search`) | Subagent as tool; `SubAgentMiddleware` (deepagents) | LangSmith; its `langsmith` client has an optional `otel` extra for OpenTelemetry | `langchain.mcp` adapter (beta in 1.7.0: warns on import that the API may change) |
| Google ADK `google-adk` 2.17.1 | `RunConfig.max_llm_calls` (500) | `require_confirmation` / `tool_context.request_confirmation`; `ResumabilityConfig` | `SessionService` (in-memory, database, SQLite, Vertex) | `MemoryService` + `load_memory` tool | `sub_agents`, `AgentTool`, Sequential / Parallel / Loop agents, `Workflow` graphs | OpenTelemetry (`opentelemetry-api` and `-sdk` are dependencies; `google.adk.telemetry`); OTLP and Cloud Trace exporters via the `otel` and `gcp` extras | `McpToolset` |
| CrewAI 1.15.54 | `Agent.max_iter` (25 in this release; set it explicitly), `max_execution_time` | `Task(human_input=True)`; `@human_feedback` in Flows | Flow `@persist`; checkpoints on `kickoff` | Unified `Memory` (`remember`, `recall`) | Crews with delegation (`allow_delegation`, default False), orchestrated by Flows | `opentelemetry-api`, `-sdk` and the OTLP HTTP exporter are core dependencies; whether a crew run emits spans to them is not confirmed | `Agent(mcps=[...])` |
| Pydantic AI 2.83.0 | `UsageLimits(request_limit=50, ...)` | `requires_approval` → `DeferredToolRequests` → `deferred_tool_results` | Message history, or `ConversationStore` (a persisted message log with fork support); durable execution via Temporal, DBOS, Prefect, Hatchet | Not in `pydantic-ai`; the separate `pydantic-ai-harness` package has a `memory` capability | Call an agent inside a tool; pydantic-graph | OpenTelemetry (`InstrumentationSettings`; `opentelemetry-api` is a dependency, bring your own SDK/exporter), Logfire optional | `MCPToolset` |
| smolagents 1.26.1 | `max_steps` (20) | No built-in pause; `agent.interrupt()` or a step callback, then `run(reset=False)` | In-process only | `agent.memory` (this run) | `managed_agents` | OpenTelemetry via OpenInference (`telemetry` extra, not a core dependency) | `MCPClient` |
| Microsoft Agent Framework `agent-framework` 1.29.0 | `function_invocation_configuration["max_iterations"]` (40) | `@tool(approval_mode="always_require")`; reply with an approval response on the same `AgentSession` | `AgentSession`; workflow checkpoint storage | `context_providers` | `as_tool()`, `WorkflowBuilder`, handoff and sequential orchestrations | OpenTelemetry (`configure_otel_providers`, `enable_instrumentation`; `opentelemetry-api` is a dependency) | `MCPStdioTool`, `MCPStreamableHTTPTool` |

Notes on that table:

- smolagents released 1.26.1 on 2026-12-16, its first release since 1.26.0 on 2026-05-29. Its `CodeAgent` runs model-written Python; the local executor is not a security sandbox (`security.md`).
- The MCP Python SDK (`mcp` 2.4.0) renamed `FastMCP` to `MCPServer` in v2 and supports the 2026-07-28 `input_required` flow on the client side. It is a protocol SDK, not an agent loop.
- Microsoft Learn calls Agent Framework the direct successor of AutoGen and Semantic Kernel; it has a migration guide from each.

## Hook and middleware surfaces

What each framework lets you intercept, since this is where guardrails and verification attach:

| Framework | Before tool call | After tool call | Around model call | Run level |
|---|---|---|---|---|
| Claude Agent SDK | `PreToolUse` (allow / deny / ask / defer, edit input) | `PostToolUse` (add context, replace output), `PostToolUseFailure` (add context) | None; `PreCompact` runs before a conversation is compacted, not around each call | `Stop`, `SubagentStart/Stop`, `UserPromptSubmit` (also `Notification`, `PermissionRequest`) |
| OpenAI Agents SDK | `tool_input_guardrails`, `on_tool_start` | `tool_output_guardrails`, `on_tool_end` | `on_llm_start/end` | `@input_guardrail`, `@output_guardrail` (tripwires) |
| LangChain 1.x | `wrap_tool_call` | `wrap_tool_call` | `before_model`, `after_model`, `wrap_model_call` | `before_agent`, `after_agent` |
| Google ADK | `before_tool_callback` | `after_tool_callback`, `on_tool_error_callback` | `before/after_model_callback` | Plugins: `before/after_run_callback`, `on_event_callback` |
| CrewAI | `@before_tool_call` (raise `HookAborted` to block) | `@after_tool_call` | `@before/after_llm_call` | `@before_kickoff` / `@after_kickoff` (in `crewai.project`, on the crew class) |
| Pydantic AI | `before_tool_execute`, `wrap_tool_execute` | `after_tool_execute` | `before/after/wrap_model_request` | `before/after/wrap_run` |
| Microsoft Agent Framework | `FunctionMiddleware` | `FunctionMiddleware` | `ChatMiddleware` | `AgentMiddleware` |

## Provider-side context features

These move context management from your harness into the API. Use them when you're on that provider; keep the logic portable otherwise.

- **Claude API:** context editing (`clear_tool_uses_20250919` clears old tool results; `clear_thinking_20251015` clears old thinking), server-side compaction (`compact_20260112`, default trigger 150,000 input tokens), the memory tool (`memory_20250818`), tool search (`tool_search_tool_regex_20251119` / `_bm25_20251119`, with other tools marked `defer_loading`), and programmatic tool calling (tools opt in through `allowed_callers` with a `code_execution` tool version). Beta headers vary by feature; check the docs page for each.
- **OpenAI Responses API:** server-side compaction via `context_management` with a `compact_threshold`, a standalone `/responses/compact` endpoint, and `OpenAIResponsesCompactionSession` in the Agents SDK.

## Running a framework's agent inside an eval

Inspect AI's `agent_bridge()` routes OpenAI or Anthropic client calls from an in-process agent (OpenAI Agents SDK, Pydantic AI, LangChain) to the model under test, and `sandbox_agent_bridge()` does the same for CLI agents (Claude Code, Codex CLI, Gemini CLI) running in a sandbox. That lets you grade the agent you ship rather than a re-implementation of it (`evals.md`).

## Red flags when adopting a framework

These are the skill's own heuristics, drawn from the differences in the tables above, not measured effects.

- The default turn cap is high and nobody set it.
- Approval works only as an in-process callback, so a run can't wait overnight for a human.
- Prompts and tool results are hidden; you can't print exactly what the model saw on a given turn.
- State lives in the framework's store and can't be moved.
- Upgrading the framework is the only way to get a fix you need in the loop.
