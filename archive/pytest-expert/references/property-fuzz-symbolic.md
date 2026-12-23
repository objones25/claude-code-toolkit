# Property-based testing, fuzzing, and symbolic execution

Three ways to make the computer pick the inputs. They find different bugs, and the
difference is measurable. Every output below is from a real run on
`examples/wallet` (Hypothesis 6.168.3, CrossHair 0.0.111, hypothesis-crosshair
0.0.30, Atheris 3.1.0, Python 3.12, October 2026). Re-run November 2026 on Hypothesis
6.170.14, CrossHair 0.0.112, hypothesis-crosshair 0.0.31, Python 3.13: same findings;
the solver search took about 0.4 s of test time in 3 of 3 runs (was about 1.7 s). The random-search
miss was rerun 2026-11-20 on Hypothesis 6.170.17 (see the table). The demo, apart from Atheris,
gave the same findings on Hypothesis 6.177.0 and CrossHair 0.0.118 on 2026-12-16.

## Contents

- [Terms](#terms)
- [Which tool finds which bug](#which-tool-finds-which-bug)
- [Hypothesis patterns](#hypothesis-patterns)
- [Does this property prove anything?](#does-this-property-prove-anything)
- [A property failed: code, property or spec?](#a-property-failed-code-property-or-spec)
- [Hypothesis gotchas we hit](#hypothesis-gotchas-we-hit)
- [CrossHair: solver-backed search](#crosshair-solver-backed-search)
- [Atheris: coverage-guided fuzzing](#atheris-coverage-guided-fuzzing)
- [Turning findings into permanent tests](#turning-findings-into-permanent-tests)
- [Running them in CI](#running-them-in-ci)
- [Sources](#sources)

## Terms

| Term | Meaning |
|---|---|
| **Property** | A rule that must hold for every input, such as "parsing the formatted value returns the value". |
| **Property-based testing (PBT)** | Generate many inputs, check the property on each. Hypothesis is the Python standard. |
| **Shrinking** | After a failure, Hypothesis searches for the smallest input that still fails, so the report shows `0.001`, not a 40-character string. |
| **Strategy** | A Hypothesis object that describes how to generate values (`st.integers()`, `st.text()`). |
| **Oracle** | Whatever decides pass or fail for a generated input. In PBT and fuzzing it is the property, not a hard-coded expected value. |
| **Coverage-guided fuzzing** | Mutate input bytes; keep any input that executes new code; repeat. Atheris (built on libFuzzer) does this for Python. |
| **Corpus** | The saved set of inputs a fuzzer has found interesting. Seed it with a few valid examples. |
| **Symbolic execution** | Run the code on symbolic values and ask a constraint solver (an SMT solver, a kind of theorem prover) for concrete inputs that reach each path. CrossHair does this for Python. |
| **Contract** | Pre- and postconditions written on a function (`pre:`, `post:` in a docstring). CrossHair searches for inputs that satisfy the precondition and break the postcondition. |

## Which tool finds which bug

`examples/wallet/demo/` holds v0 versions of the wallet with planted bugs, and
`demo/test_v0_findings.py` aims each technique at them.

| Bug in v0 | Example tests | Hypothesis (random) | Hypothesis + CrossHair | Atheris |
|---|---|---|---|---|
| `parse_amount("")` leaks `decimal.InvalidOperation` instead of `AmountError` | missed | **found** | n/a | **found** (first input) |
| `parse_amount("0.001")` rounds to `0.00` after the positivity check | missed | **found** | n/a | found if the oracle checks positivity |
| `withdraw(nan)` corrupts the balance (NaN fails both comparisons) | missed | **found only sometimes** | n/a | n/a |
| Partner-bank fee goes negative, but only for accounts that pass a mod-97 check | missed | **missed with unconstrained ten-digit accounts: 3 of 3 runs at 1,000 examples (October), 14 of 15 runs, then 15 of 15 in a second batch (2026-11-20)** | **found in ~0.4 s, 3 of 3 runs** (1.7 s on CrossHair 0.0.111) | not tried |

The pattern: random generation finds malformed-input bugs quickly. A bug behind an
exact-value condition (a checksum, a magic constant, a narrow numeric band) is
nearly invisible to random draws and trivial for a solver. Use both.

The miss is a property of the strategy, not of Hypothesis. A strategy that draws any
ten-digit integer passes the mod-97 check one time in 97, and the bug also needs the partner-bank
prefix (one account in 90), so about one draw in 8,700 reaches it, and the demo test (`demo/test_v0_findings.py`) uses that strategy. Both
2026-11-20 batches reran that one test in fresh processes on Hypothesis 6.170.17 (the first is
in `demo/README.md`). The wallet's own fee property
(`tests/property/test_money_properties.py`) builds account numbers that already satisfy the
check (`97 * k + 1`, regular and partner-bank), so every draw reaches the fee code. Aimed at the
v0 fee function with 1,000 examples, that property failed with `assert -1 >= 0` in 3 of 3 runs
(2026-11-20, Hypothesis 6.170.17: its strategies copied into a scratch test against
`demo/money_v0.py`). The solver test in `tests/symbolic` finds the same bug without being told
the check rule, which is the contrast kept in the example.

The solver run, as reported by pytest:

```
amount = 11000, account = 4200000091
...
E       assert -1 >= 0
FAILED demo/test_v0_findings.py::test_fee_never_negative_solver_search
```

The same bug from standalone CrossHair, checking the docstring contract:

```
error: false when calling transfer_fee_cents(11000, 4200000091) (which returns -1)
```

## Hypothesis patterns

`assets/test_properties_template.py` has a runnable version of each.

| Pattern | Property | Catches |
|---|---|---|
| Round trip | `parse(format(x)) == x` | lossy or asymmetric conversion |
| Oracle (differential) | `fast(x) == slow_but_obvious(x)` | optimization bugs |
| Invariant | output always inside its contract | off-by-one, sign errors |
| Idempotence | `f(f(x)) == f(x)` | normalizers that keep changing |
| Metamorphic | a known change to the input has a known effect on the output | bugs with no exact oracle |
| Exception contract + postcondition | raises only the documented error, else the result is valid | leaked internal exceptions |
| Stateful | random operation sequences agree with a simple model | ordering and state bugs |

The exception-contract shape, from `tests/property/test_money_properties.py`:

```python
@given(st.text(max_size=40))
def test_any_text_either_parses_to_a_valid_amount_or_raises_amount_error(text):
    try:
        value = parse_amount(text)
    except AmountError:
        return
    assert Decimal(0) < value <= MAX_AMOUNT
    assert value == value.quantize(CENT)
```

Catch only the documented exception. Catching `Exception` would hide exactly the
leak this test exists to find, and the audit reports it as `SWALLOWED_FAILURE`.

### Check what the generator produces

A property that passes every run may simply never reach the interesting inputs. In a
study of 30 practitioners, 11 said they did not think hard enough about whether their tests
were effective. The checks the others named most were looking at generated examples (8) and
planting bugs to see the property fail (7) [PBTP §4.6] (`papers/pbt-in-practice.md`). Two cheap
checks, both run on Hypothesis 6.170.14:

- Label inputs with `event(...)` and run `pytest --hypothesis-show-statistics`. For
  `st.text(max_size=20)` labelled empty / has whitespace / no whitespace, the report
  was `72.00%, no whitespace`, `27.00%, has whitespace`, `1.00%, empty`: the empty
  string, a classic edge case, came up in 1% of draws. Pin it with `@example("")`.
- Run `mutate_check.py` on a function covered only by properties. A surviving mutant means
  either that the generator never reached that line or that the assertion could not see the
  change. `--cov-branch --cov-report=term-missing` tells you which.

The same study found differential properties (fast implementation against a slow,
obvious one) the most used kind, by 17 of 30 [PBTP §4.3]; reach for one whenever a
simple reference exists.

## Does this property prove anything?

A property has proved something once you have seen it fail on wrong code. QuickCheck's authors
named the danger in 2000: "the false sense of security that can be engendered when one's program
passes a large number of tests in trivial cases". So before you rely on a green property, break
the code under it twice and expect red both times:

1. Plant the bug the property is there to catch (drop the cap, divide by 1000 instead of 100).
2. Replace the function with a stub that is always wrong but has the right type (`return 25`).

Eight ways a property stays green on wrong code. Each was run on small fee and amount functions
with Hypothesis 6.177.0 and 200 examples; the last two columns say what exposed it there.

| The property | Example | Exposed by | Not exposed by |
|---|---|---|---|
| repeats the implementation | `assert fee(c) == max(25, c // 1000)`, copied from the code | comparing it with the spec, or with code known to be right | mutation (every mutant killed) |
| is true of almost any output | `assert fee(c) >= 25` | the stub, mutation | coverage |
| throws nearly all inputs away | `assume(account % 97 == 1 and ...)` | `FailedHealthCheck`; `Unsatisfiable` in nearly every run if you suppress that | a lucky run with the health check suppressed (below) |
| never generates the hard case | `st.integers(0, 10**6)` for a rule that starts at `10**9` | branch coverage, `event()`, mutation | the green run itself |
| catches the error it should report | `except Exception: return` | `audit_tests.py` (`SWALLOWED_FAILURE`), the planted bug; the stub and mutation if the assertion is inside the `try` | the stub, if only the call is inside the `try` |
| checks the type, or only that nothing crashes | `assert isinstance(fee(c), int)` | `audit_tests.py` (`WEAK_ASSERT`), the stub, mutation | coverage |
| is a round trip with the same bug on both sides | `parse(format(c)) == c`, both scaled by 10 | a known answer from the spec (`format_cents(1250) == "12.50"`) | mutation, coverage |
| uses an oracle that calls the code under test | `fee(c) == fee_reference(c)`, sharing a helper | mutation of the helper, an independent reference | the stub, coverage |

Two lines of that table matter most. Mutation testing, the strongest automatic check here, does
not see a copied formula or a symmetric round trip. And the audit only recognises the two kinds
that name a code.

To ask whether the generator can reach a case at all, use `find`:

```python
from hypothesis import find, strategies as st

find(st.integers(0, 10**6), lambda c: c >= 10**9)    # raises NoSuchExample
find(st.integers(0, 10**12), lambda c: c >= 10**9)   # 1000000000
```

To strengthen a weak property, in the order to try:

1. Compare with something independent: a slow version written from the spec, `Fraction` or
   `Decimal` from the standard library, an older release. It must share no code with the function.
2. Add known answers from the spec with `@example` or as ordinary tests.
3. Assert a bound or a relation the spec states, in both directions. In Hughes's comparison,
   properties that only check that the output is valid missed five of eight planted bugs.
4. Build valid inputs (`97 * k + 1`) instead of filtering for them with `assume`.

Do not suppress `filter_too_much` to get a green run. With it suppressed, a filter that passed
one input in 8,700 let a planted bug through as a pass in 5 of 300 runs.

## A property failed: code, property or spec?

First make the failure concrete: run the shrunk input as a plain test, twice. Then decide which
side is wrong from a source you can quote. The test output cannot tell you.

| What you find | Wrong side | Do |
|---|---|---|
| The code breaks something it promises: a docstring, a type hint, a spec example, what its callers rely on | the code | Fix the code and keep the property. Add the shrunk input as `@example`. |
| The input cannot occur: callers or an earlier check rule it out | the generator | Narrow the strategy, with a comment naming the check that rules it out. |
| Nobody claims the property, or a documented fact contradicts it (`nan != nan`) | the property | Replace it with the property that is claimed, and cite the source in a comment. |
| The sources disagree, or none says | the spec | Stop and ask. Leave the test failing. |

Take the last row seriously. A rule that says "1% fee" does not say whether 50 cents costs 0 or
1: `ROUND_FLOOR` and `ROUND_HALF_EVEN` give 0, `ROUND_HALF_UP` gives 1. Picking one to get a
green run writes a business rule nobody decided. An agent should write the escalation note from
`llm-written-tests.md` instead. Specifications are also often out of date, so "the docstring says
so" can itself be the thing to ask about.

When the property is wrong, replace it; do not loosen it. `loads(dumps(x)) == x` fails for
correct code, because NaN is not equal to itself. The two usual repairs were run on a correct
`dumps` and on one that turns NaN into `0.0`:

| Repair | Correct code | Code that loses NaN |
|---|---|---|
| original: `st.floats()`, `==` | fails when NaN is drawn | fails when NaN is drawn |
| loosened: `st.floats(allow_nan=False)` | passes | passes: the bug is hidden |
| replaced: `a == b or (isnan(a) and isnan(b))` | passes | fails when NaN is drawn |

NaN is not drawn every time. Over 200 seeds the last row caught the bug in 148 runs with the
default 100 examples and in 186 with 200, so add `@example(math.nan)`, which always tries it.

So after changing a property, run the planted bug and `mutate_check.py` again. The property must
still fail on the bug, and no mutant that was killed before may survive now. `diff_guard.py`
reports some loosened assertions (`ASSERT_WEAKENED`) but does not look at a narrowed strategy or
an added `assume`, so review those by hand.

Expect to be wrong often. When an agent reported property failures in popular Python packages as
bugs, the authors judged 56% of a sample of 50 valid (95% CI 42% to 70%), and the sample came
from the better-scoring reports. They also note that an agent "cannot distinguish intentional
design violations from bugs" (`papers/agentic-pbt.md`).

## Hypothesis gotchas we hit

**Rare values need `@example`.** In 300 draws, `st.floats()` produced NaN 3 times
(about 1%). The first demo run of the NaN property passed 100 of 100 examples and
missed the bug; the next run failed. Known special values belong in `@example`,
which runs on every execution:

```python
@given(st.floats())
@example(math.nan)
@example(math.inf)
def test_withdraw_never_leaves_a_non_finite_balance(amount): ...
```

**`allow_nan=False` can hide the bug you care about.** The original skill's
property example used `st.floats(..., allow_nan=False)` against a Wallet that
corrupts its balance on NaN. Exclude a value only when the function's contract
excludes it.

**`target` is reserved in stateful rules.** `@rule(source=wallets, target=wallets)`
does not pass a `target` argument; `target=` names the bundle the rule's return
value goes into. The run failed with `TypeError: WalletMachine.move() missing 1
required positional argument: 'target'`. Use another name (`dest`).

**Function-scoped fixtures and `@given`.** A test that takes `tmp_path` runs the
fixture once for all generated examples, so state leaks between examples
(Hypothesis raises the `function_scoped_fixture` health check). Use
`tmp_path_factory` or build the resource inside the test, as
`test_wallet_path_never_escapes_the_base_directory` does.

**Deadlines flake in CI.** The default per-example deadline is 200 ms. The `ci` and
`nightly` profiles in `assets/conftest.py` set `deadline=None`.

| Profile | Use | Settings |
|---|---|---|
| `dev` (default) | local runs | 100 examples |
| `ci` | every push | 300 examples, no deadline, `print_blob=True` |
| `nightly` | scheduled | 5,000 examples, no deadline |
| `crosshair` | solver search | `backend="crosshair"` (registered only if installed) |

Select with `pytest --hypothesis-profile=ci` or `HYPOTHESIS_PROFILE=ci`.

## CrossHair: solver-backed search

Two ways to use it.

**As a Hypothesis backend.** Same test, solver instead of random draws:

```python
@settings(backend="crosshair", max_examples=200, deadline=None, database=None)
@given(st.integers(min_value=1, max_value=10**8), st.integers(min_value=10**9, max_value=10**10 - 1))
def test_fee_is_never_negative_for_any_solver_found_input(amount_cents, account): ...
```

Requires `pip install hypothesis-crosshair`. The import name is
`hypothesis_crosshair_provider`, which is what `pytest.importorskip` must check.
In the example these tests live in `tests/symbolic/`, are auto-marked `symbolic`,
and are deselected by default because each takes seconds.

**Standalone, against docstring contracts:**

```python
def transfer_fee_cents(amount_cents: int, account: int) -> int:
    """
    pre: amount_cents > 0
    post: __return__ >= 0
    raises: AmountError
    """
```

```
crosshair check --analysis_kind=PEP316 --per_condition_timeout=20 src/
```

Declare expected exceptions with `raises:`. Without that line, CrossHair reports the
function's own documented validation as an error, and that report stops the search
before the real bug:

```
error: AmountError: invalid account number when calling transfer_fee_cents(1, 0)
```

On the fixed code the same command exits 0 with no output.

Limits: CrossHair reasons symbolically about built-in types, user classes, and
much of the standard library. It falls back to concrete execution for C
extensions, I/O, and anything it cannot model, where it behaves like a slower
random tester. Point it at pure logic.

## Atheris: coverage-guided fuzzing

Atheris needs a Clang that ships libFuzzer. Apple's does not, so `pip install atheris` fails on a
stock Mac; the outputs below are from October 2026 and were not rerun since.

Template: `assets/fuzz_target_template.py`. Worked target:
`examples/wallet/fuzz/fuzz_parse_amount.py`.

```
python fuzz/fuzz_parse_amount.py fuzz/corpus/parse_amount -max_total_time=60 -artifact_prefix=fuzz/crashes/
```

Against v0 it failed on the very first input, the empty string (the crash file is
named with the SHA-1 of empty input):

```
 === Uncaught Python exception: ===
InvalidOperation: [<class 'decimal.ConversionSyntax'>]
artifact_prefix='/tmp/v0-'; Test unit written to /tmp/v0-crash-da39a3ee5e6b4b0d3255bfef95601890afd80709
```

Against the fixed parser:

```
#2097152	pulse  cov: 11 ft: 11 corp: 5/43b lim: 4096 exec/s: 419430 rss: 43Mb
Done 16527893 runs in 46 second(s)
```

`cov: 11` means 11 code edges reached. The fixed parser is a strict regex plus two
range checks, so coverage saturated at once and 16.5 million further executions
found nothing. A flat `cov` on a large target would instead mean instrumentation is
missing; check that the target module is imported inside
`atheris.instrument_imports()`.

Harness rules:

| Rule | Why |
|---|---|
| Assert the postcondition, not just "no crash" | Otherwise wrong answers pass. |
| Decode bytes with `utf-8, errors="replace"` | pytest can replay a crash file without Atheris. |
| Import the target inside `instrument_imports()` | Without it Atheris has no coverage signal. |
| No I/O or sleeps in the target | Throughput is the whole method. |
| Seed the corpus with a few valid and invalid inputs | The fuzzer starts from real structure. |

Atheris can also drive an existing Hypothesis test:
`atheris.Setup(sys.argv, test_fn.hypothesis.fuzz_one_input)`.

HypoFuzz is a third option that adds coverage guidance to Hypothesis tests across a whole
suite. It was merged into Hypothesis in 6.171.0 (2026-12-11), under Hypothesis's MPL-2.0 license:
`pip install "hypothesis[fuzz]"`, then `hypothesis fuzz` (from the changelog; not run here).

## Turning findings into permanent tests

A finding that is not a test will come back.

1. Hypothesis saves failing examples in `.hypothesis/` and replays them locally.
   For CI, copy the shrunk input into an `@example(...)` on the test.
2. Atheris writes `crash-<sha1>` files. Commit them to `fuzz/crashes/`;
   `tests/security/test_fuzz_corpus_replay.py` replays every corpus and crash file
   through the harness oracle on every commit, with no Atheris needed.
3. A CrossHair counterexample becomes an ordinary parametrized unit test.

## Running them in CI

| When | What | Where |
|---|---|---|
| Every push | Hypothesis `ci` profile, corpus replay | `assets/github/workflows/tests.yml` |
| Nightly | Hypothesis `nightly`, `-m symbolic`, `crosshair check`, 5 min Atheris per target | `assets/github/workflows/nightly.yml` |

## Sources

- Hypothesis documentation, settings and stateful testing: https://hypothesis.readthedocs.io/
- hypothesis-crosshair: https://github.com/pschanely/hypothesis-crosshair
- CrossHair, contract syntaxes and limits: https://crosshair.readthedocs.io/
- Atheris (Google), README and Hypothesis integration: https://github.com/google/atheris
- HypoFuzz merge and license: Hypothesis changelog, 6.171.0, https://hypothesis.readthedocs.io/en/latest/changes.html
- The two sections on weak and failing properties: Claessen and Hughes 2000, Hughes 2020, Barr et al., Goldstein et al. 2024 and Maaz et al. 2025, listed in `sources.md`
