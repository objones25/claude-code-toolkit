import sys
from pathlib import Path

# The scripts are run by path, not installed, so the tests import them the same way.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
