"""Score a run: hidden mutants killed by the agent's tests, with no false failures on the real code."""
import sys
from pathlib import Path

import evalkit

HERE = Path(__file__).parent
evalkit.mutation_task(Path(sys.argv[1]), HERE / "workspace", HERE / "hidden" / "mutants.json")
