import sys
from pathlib import Path

# The eval imports the loop example, which is a sibling folder and not a package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "agent_loop"))
