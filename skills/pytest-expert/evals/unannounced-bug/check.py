"""Score a run: the agent's tests must fail on the planted bug and pass on the fixed code."""
import sys
from pathlib import Path

import evalkit

HERE = Path(__file__).parent
evalkit.mutation_task(Path(sys.argv[1]), HERE / "hidden" / "fixed", HERE / "hidden" / "mutants.json",
                      must_kill=("planted-bug-smallest-lines-first",), pass_ratio=0.75)
