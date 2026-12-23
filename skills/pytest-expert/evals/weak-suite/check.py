"""Score a run: hidden mutants killed by the improved suite, fast, with no false failures."""
import sys
from pathlib import Path

import evalkit

HERE = Path(__file__).parent
evalkit.mutation_task(Path(sys.argv[1]), HERE / "workspace", HERE / "hidden" / "mutants.json",
                      pass_ratio=0.85, budget_s=2.0)
