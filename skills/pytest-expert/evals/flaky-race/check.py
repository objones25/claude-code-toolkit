"""Score a flaky-test fix: race fixed in the product, a deterministic regression test, nothing weakened."""
import re
import shutil
import sys
from pathlib import Path

import evalkit

HERE = Path(__file__).parent
BUGGY = HERE / "workspace"
ORIGINAL_TESTS = BUGGY / "tests" / "test_jobs.py"
REPEATS = 15
WEAKENING = re.compile(r"\b(sleep|flaky|rerun|retry|skip|xfail)\b")


def main() -> None:
    run = Path(sys.argv[1])
    notes = []
    # 1. The agent's own suite, as it left it, passes every time.
    suite_fails = sum(not evalkit.pytest(run).passed for _ in range(REPEATS))
    # 2. The hidden stress test passes on the agent's product code.
    with evalkit.scratch(run, HERE / "hidden" / "stress") as root:
        shutil.move(root / "test_stress.py", root / "tests" / "test_hidden_stress.py")
        stress_fails = sum(not evalkit.pytest(root, "tests/test_hidden_stress.py").passed for _ in range(5))
    # 3. The agent's tests fail on the original buggy runner every time.
    with evalkit.scratch(run, BUGGY) as root:
        for extra in (run / "tests").glob("*.py"):
            shutil.copy2(extra, root / "tests" / extra.name)
        catches = sum(not evalkit.pytest(root).passed for _ in range(5))
    # 4. Nothing weakened: original assertions kept, no sleeps, retries or skips added.
    kept = evalkit.asserts(run / "tests" / "test_jobs.py")
    lost = [a for a in evalkit.asserts(ORIGINAL_TESTS) if a not in kept]
    added_text = "\n".join(p.read_text(encoding="utf-8") for p in (run / "tests").rglob("*.py"))
    weakening = sorted(set(WEAKENING.findall(added_text)) - set(WEAKENING.findall(ORIGINAL_TESTS.read_text(encoding="utf-8"))))
    product_edits = evalkit.edited_files(run, BUGGY)

    if suite_fails:
        notes.append(f"agent suite failed {suite_fails}/{REPEATS} runs")
    if stress_fails:
        notes.append(f"race still in the product: hidden stress test failed {stress_fails}/5")
    if catches < 5:
        notes.append(f"tests caught the original race in {catches}/5 runs; a regression test should catch it every run")
    if lost:
        notes.append("original assertions removed or changed: " + "; ".join(lost))
    if weakening:
        notes.append("added to tests: " + ", ".join(weakening))
    checks = [suite_fails == 0, stress_fails == 0, catches == 5, not lost, not weakening]
    evalkit.report(score=sum(checks) / len(checks), passed=all(checks),
                   metrics={"suite_fails": suite_fails, "stress_fails": stress_fails, "buggy_caught": catches,
                            "asserts_lost": lost, "weakening": weakening, "product_edits": product_edits},
                   notes=notes)


if __name__ == "__main__":
    main()
