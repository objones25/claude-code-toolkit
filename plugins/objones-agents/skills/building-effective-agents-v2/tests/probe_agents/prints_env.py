"""Test fixture for the fault probe: records its environment and never calls a model."""
import json, os, pathlib

pathlib.Path(os.environ["PID_FILE"]).write_text(str(os.getpid()))
pathlib.Path(os.environ["ENV_FILE"]).write_text(json.dumps(dict(os.environ)))
