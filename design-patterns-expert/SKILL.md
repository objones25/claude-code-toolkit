---
name: "design-patterns-expert"
description: Python-first design patterns for extensible production systems. Use whenever the user is deciding how code should be STRUCTURED rather than just writing it - choosing between patterns, refactoring a growing if/elif or flag-driven function, making a component swappable (a new provider, backend or exporter, no core edits), untangling coupling, separating logic from I/O, Protocol vs ABC vs plain function, wiring dependencies, or hardening a service boundary with retry, circuit breaker, idempotency or hedging. Also use when the user names a pattern for their own code (strategy, factory, observer, command, state machine, registry, adapter, repository, hexagonal, CQRS, event sourcing, saga, dependency injection, value object, null object, functional core) or asks "what pattern should I use" or "this class is doing too much". Not for a single function or a bug fix with no structural decision; for async retry and timeout mechanics use async-expert, for runtime assertions use negative-space-programming.
metadata:
  version: 1.0.2
  test-command: "uv run --no-project --with pytest --with mypy --with import-linter python -m pytest tests"
---

# Design Patterns for Extensible Production Systems

## The stance

A design pattern is not a thing you add to code. It is an answer to one question: **what do I want to be able to change later without editing this code?** Every pattern buys one specific kind of future change and charges for it in indirection, in lines of code, and in the number of files a reader must open to understand one behavior.

If you cannot name the change being bought, you cannot justify the cost, and the honest recommendation is the plain version. Most requests that arrive phrased as "which pattern should I use here" are better served by naming the axis of change first and discovering that one function, or one dictionary, covers it.

This matters more than pattern knowledge. As Brandon Rhodes puts it after solving one logging problem with Adapter, Bridge and Decorator in turn: *"design principles like Composition Over Inheritance are, in the end, more important than individual patterns like the Adapter or Decorator. Always follow the principle. But don't always feel constrained to choose a pattern from an official list."*

Work in four moves: **gate → diagnose → select → implement**. Selecting means pricing the candidate. That section and the list of failures come before the diagnosis so that they survive when a long session is compacted. The gate is not a formality; it is where most of the value is.

---

## Step 0: The gate, is a pattern warranted?

Answer these before naming any pattern. Answer them out loud in the response, briefly, so the user sees the reasoning and can correct a wrong premise.

**1. What varies?** Name it concretely. "A new payment provider roughly quarterly" is an axis. "Flexibility" is not. If the user has not said, ask: this is one of the few places a clarifying question beats a guess, because picking the wrong axis produces a structure that makes the *actual* change harder.

**2. Has it varied already?** Two existing variants, or one existing plus a specific named third, means the axis is real. One variant plus a hunch means speculative. The classic heuristic (refactor to a pattern on the third occurrence, not the first) exists because the first two occurrences rarely reveal the right seam.

**3. What does the change cost today?** "We edit one function and its test" is cheap; leave it alone. "We touch fourteen call sites and risk a regression in billing" is expensive; that is what you are buying out.

**4. Would the pattern have caught the last real bug?** If the pain the user described is a correctness or observability problem, restructuring may not touch it. Say so.

When the axis is speculative, say so plainly and recommend the simple version, then name the seam that would let them adopt the pattern later without rework. That last part is what makes the advice actionable rather than merely conservative.

For a user who is over-reaching, Fowler's four costs of building early are in the checklist in `references/antipatterns.md`.

The countervailing rule matters just as much, and applies when a user uses YAGNI to justify a mess: *"Yagni is not a justification for neglecting the health of your code base. Yagni requires (and enables) malleable code."* Declining a pattern is never a reason to accept a 200-line function.

> Sources: [Fowler, Yagni](https://martinfowler.com/bliki/Yagni.html) · [Rhodes, Composition Over Inheritance](https://python-patterns.guide/gang-of-four/composition-over-inheritance/)

---

## Select: price every recommendation

Every recommendation carries three parts. Omitting the second and third is the most common way this kind of advice goes wrong:

1. **What change becomes cheap.** Concretely: "adding a fourth exporter means one new file and one line in a dict; no existing file changes."
2. **What becomes harder.** Indirection is a real cost. "Reading one export end-to-end now means opening three files." "The dispatch is no longer visible at the call site."
3. **The cheaper option you rejected, and why.** If a dict of functions would have done it, say so. If you recommend the pattern anyway, give the specific reason.

Recommend a **single** pattern unless the problem genuinely has two axes. Combinations are legitimate: a trading bot can use Template Method for the fixed process and Bridge for the exchange dependency, and the two are orthogonal. Stacking three patterns on a 100-line module is how this skill fails.

Before recommending CQRS, Event Sourcing, a repository or service layer, a DI container, a singleton or event-driven decoupling, read its published warnings in `references/architectural.md`, `references/creational.md` or `references/antipatterns.md`, and tell the user the one that applies. The default answer to each is the plainer option: the ORM, ordinary logging, manual wiring, a module, a direct call.

---

## How this skill fails

Watch for these in your own output:

- **Cataloging.** Listing six candidate patterns is abdication. Pick one, defend it, name the runner-up in a sentence.
- **Pattern for pattern's sake.** If the honest answer is "a dict of functions" or "this is already fine", that is the answer. Recommending nothing is a valid, and often correct, outcome.
- **Ignoring the code that was pasted.** Generic advice about Strategy when the user handed you 80 concrete lines is a wasted turn. Refactor what is in front of you, keeping their names.
- **Free lunch.** No cost stated means the recommendation is not trustworthy. Always say what gets harder.
- **Unfalsifiable claims.** "Cleaner" and "more maintainable" are moods, not claims. See "Say it in checkable terms".
- **Skipping the wiring.** An abstract interface with no composition root doesn't compile into a real change.
- **Stacking.** Three patterns on one small module. Prefer one, well-placed.
- **Reciting library APIs from memory.** Verify signatures for `tenacity`, `pydantic`, `attrs` and similar before writing them into an example, or write stdlib-only code.
- **Version-blind Python facts.** `cached_property` locking changed in 3.12, zero-arg `super()` in a slotted dataclass was fixed in 3.13.14 and 3.14, and Protocol `isinstance` cost dropped from 3.11 to 3.12. Name the version, or run `scripts/verify_python_claims.py`.

---

## Step 1: Diagnose from the symptom

When the user provides code, read it before theorizing. If they provided Python files, run the bundled smell scanner first: it finds the mechanical signals fast and keeps you from missing one:

```bash
python scripts/design_smells.py path/to/file.py path/to/pkg/
```

It reports 13 kinds of signal (`--list-kinds` prints them): `if`/`match` dispatch chains, type-dispatch chains, long parameter lists, positional booleans, flag-heavy signatures, long functions, deep nesting, god classes, hand-rolled singletons, infrastructure imported into domain modules, infrastructure constructed inside logic, I/O at import time, and `@cache` on methods. Each comes with a line number and candidate patterns. Treat its output as leads, not verdicts: a five-branch `if` chain that will never grow a sixth branch is fine as it is.

When the question is layering, turn "arrows point inward" into a pass/fail check:

```bash
python scripts/check_layers.py src --inner shop.domain --forbid shop.adapters --forbid-infra
```

These are the common ones. The full symptom index, with what to do instead, is in `references/selection.md`; open it when nothing here fits or two candidates look alike.

| What you see | What it actually means | Candidates |
|---|---|---|
| `if kind == "a": ... elif kind == "b":` selecting an algorithm | Behavior varies by a value known at the call site | **Strategy**; **Registry** if variants are added by other teams/files |
| `if state == X and event == Y` matrices | A state machine written as conditionals | **State machine as a transition table** |
| A core function importing Slack, email, analytics, logging | Side effects coupled to the primary operation | **Observer / event bus**, or **Domain Events** if ordering and transactions matter |
| Business logic importing FastAPI, SQLAlchemy, boto3 | Infrastructure has leaked into the domain | **Ports & Adapters**, **Repository** |
| A pure rule that needs mocks to test because it reads the clock or the database | Decisions and effects fused | **Functional Core, Imperative Shell** |
| The same input checks repeated at many call sites; raw dicts passed deep | Validation instead of parsing | **Parse, don't validate** with **Value Objects** |
| `SomeConcreteThing()` constructed inside the function that uses it | Creation fused to use: untestable, unswappable | **Dependency Injection**; **Factory** when related objects must be chosen as a set |
| Timeouts, 500s, or duplicate charges from a downstream dependency | The boundary has no failure policy | **Timeout → Retry with jitter and a retry budget → Circuit Breaker → Idempotency key**, in that order |

Two things worth checking that the table won't show you: **where the imports point** (arrows should run inward toward domain logic, never outward), and **what the tests have to construct** before they can reach the line under test. A test that builds a database, an HTTP client, and a config object to assert on one branch of pure logic is telling you exactly where the seam belongs.

---

## Step 2: Implement, Python-first

### The abstraction ladder

Start at the bottom. Climb one rung only when the rung below actually fails, and say which failure forced the climb.

| Rung | Use when | Cost of the next rung up |
|---|---|---|
| **Plain function** + a `Callable[...]` type alias | The variant is stateless | none |
| **Closure** (function returning a function) | The variant needs configuration but no methods | Captured state is invisible to a debugger |
| **`@dataclass` with a method** | The variant has state *and* behavior, or multiple related operations | A class where a function would do |
| **`Protocol`** | Several implementations exist and you want a checked contract without inheritance | No enforcement at instantiation; see below |
| **`ABC`** | You need shared implementation in the base, or you want missing methods to fail loudly | Inheritance couples the hierarchy |

Combining data with behavior is a legitimate reason to reach for a class, not a failure of Pythonic style. When strategy parameters must live somewhere, they belong in the strategy's own `__init__` or dataclass fields, never passed through the calling code as `**kwargs`, which re-couples the caller to every strategy's internals and undoes the decoupling that motivated the pattern in the first place.

### Protocol vs ABC

The folklore here is wrong in specific ways, so read `references/python-idioms.md` before making a claim about it. The short version: use a Protocol as the interface, and an ABC for shared fields or when structural implementations should be refused. At runtime a Protocol enforces nothing unless its members are `@abstractmethod`, and an `isinstance` pass on a `@runtime_checkable` one proves only that the names exist.

These facts depend on the Python version. `python scripts/verify_python_claims.py` runs them and the other version-dependent claims in the references (20 checks) on the current interpreter; run it before asserting one to a user on a different Python.

### The composition root

Concentrate the coupling in one place instead of spreading it thinly; Mark Seemann calls this place the *composition root*. `main()`, the app factory, or the CLI entry point is where concrete classes are chosen and wired; everything else accepts what it is given. This is what makes a pattern actually pay off: the swap happens in one file, and the rest of the codebase never learns which implementation it got.

A recommendation that leaves the user unclear about *where the wiring goes* is incomplete. Show the composition root in the example, even if it is three lines.

---

## Shape of the answer

Match the response to what was asked. All three modes share one rule: the reasoning is short and the code is real.

**Advising** ("what pattern should I use for X"): the axis of change you identified → the recommendation → what it buys, what it costs → a minimal but runnable sketch → the cheaper alternative you rejected. Usually under 400 words of prose. Do not tour the catalog.

**Refactoring** (code provided): the specific smell with line references → the target structure → the actual refactored code, complete enough to run, preserving the original behavior and names → what changed and what stayed. Point out any behavior you could not preserve. If the code is fine, say it is fine.

**Designing** (greenfield): the boundaries and the axes of change first, then the structure, then the code. Name the seams. A diagram helps here when the shape is non-obvious: use a Mermaid `flowchart LR` for dependency direction and `classDiagram` for hierarchies, and keep it to the parts that carry the argument.

In all three: use the user's own domain vocabulary, not `Foo`/`Bar`/`ConcreteStrategyA`. A recommendation written in their nouns is one they can act on directly.

### Say it in checkable terms

**Every claim you make about a design must be one the user could verify or falsify without asking you.** State it as a count, a named file, a specific edit, or a test that becomes possible, never as a quality adjective.

| Don't write | Write |
|---|---|
| "this makes it more extensible" | "adding a channel is one new file; no existing file changes" |
| "keeps it simple, at most a couple of patterns" | "one pattern: Strategy behind a Protocol. The rules extraction is not a pattern, it's a function" |
| "improves testability" | "`is_in_quiet_hours()` is now testable with no database and no real clock" |
| "more decoupled" | "`send()` no longer imports smtplib, requests, or the ORM" |

This is not a style rule. Vague qualifiers are exactly the phrasings that survive when the reasoning underneath is weak, so they hide whether the recommendation actually holds, from the user and from you while you are writing it. If you cannot restate a claim as something countable or runnable, treat that as evidence the claim is not yet true, and either find the concrete version or drop it.

The same applies to any rule you cite from this skill. "Don't stack patterns" is not actionable; "this module gets one pattern, and here is what I declined to add and why" is.

**A checkable claim is one you must actually check.** Before sending, re-read each concrete statement against the artifact it describes: run the tests you say pass, confirm the import you say exists, count the files you say there are. Specificity that turns out to be wrong is worse than vagueness, because the reader trusts it. This is the one place where being precise creates an obligation rather than discharging one.

---

## References

Load the file that matches the problem; do not read them all.

| File | Covers |
|---|---|
| `references/selection.md` | Full symptom index; confusable-pattern distinctions; the extension-mechanism decision table |
| `references/behavioral.md` | Strategy, Policy, Template Method, Observer, Command, State machine, Specification, Chain of Responsibility |
| `references/creational.md` | Factory, Builder, Registry / plugin discovery, Dependency Injection, Object Pool, Singleton (and why it's a module) |
| `references/structural.md` | Adapter, Bridge, Ports & Adapters (hexagonal), Anti-Corruption Layer, Facade, Composite, Decorator, Flyweight, Context Object |
| `references/architectural.md` | Event Sourcing, CQRS, Repository / Unit of Work / Service Layer, Domain Events & message bus, Transactional Outbox, Saga, Strangler Fig |
| `references/resilience.md` | Timeouts, retry with backoff and jitter, circuit breaker, bulkhead, rate limiting, idempotency, cache-aside, feature flags, and the math for why they belong together |
| `references/api-design.md` | Designing an HTTP service: resource names, status codes, error shape, safe retries, pagination, versioning |
| `references/python-idioms.md` | Protocol vs ABC in depth, `singledispatch`, `functools.cache` / `cached_property` traps, dataclass gotchas, closures, module-as-singleton, PEP 562 lazy attributes |
| `references/antipatterns.md` | How the most-used patterns fail in practice (not every pattern has an entry); the over-engineering checklist; smells that look like pattern problems but aren't |
| `references/more-patterns.md` | Functional Core / Imperative Shell, Parse don't validate, Value Object, Sentinel and Null Object, exhaustive `match` dispatch, Pipeline vs Chain of Responsibility |
| `references/sources.md` | Every cited URL, the files that cite it, and whether the 2026-11-16 audit re-checked it |

### Bundled tools

Run these instead of describing what they would show.

| Path | Use it to |
|---|---|
| `scripts/design_smells.py` | find structural leads in code the user provided (`--list-kinds`, `--json`, `--fail-on-findings`) |
| `scripts/check_layers.py` | check that no inner module directly imports something it shouldn't; transitive chains and `importlib` calls need import-linter |
| `scripts/verify_python_claims.py` | re-check the version-dependent Python facts before citing them |
| `examples/` | runnable implementations of most patterns on one order-shop domain. Adapt one to the user's nouns instead of writing from scratch. The type-check and import-contract tests skip unless mypy and import-linter are on PATH; dated results are in `CHANGELOG.md` |

---

## Extend this skill

1. A new pattern: add it to the reference file for its family, with its published warning quoted from the source, a row in `references/selection.md`, and the URL in `references/sources.md`.
2. A new version-dependent Python fact: add a check to `scripts/verify_python_claims.py` and name its id next to the claim; `tests/test_skill_structure.py` keeps the stated check count in step.
3. A new smell kind: add it to `KINDS` in `scripts/design_smells.py` with a positive and a negative test; the structure test fails until the count in Step 1 matches.
4. A misclaim found in use: add an eval to `evals/evals.json` (and an `[auto]` check in `evals/grade.py` when a regex can catch it) before fixing the text, then log it in `CHANGELOG.md`.
