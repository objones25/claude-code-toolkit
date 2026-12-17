"""Tests for assets/conftest_ml.py and for the code blocks in references/ml-testing.md that use it.

The skill's test command has no PyTorch, so the tests that need it skip there and say so.
Run them with: uv run --no-project --with pytest --with numpy --with torch python -m pytest selftest/test_conftest_ml.py
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SKILL_ROOT = Path(__file__).resolve().parents[1]
ML_DOC = SKILL_ROOT / "references" / "ml-testing.md"
DOC_IMPORTS = "import pytest\nimport torch\nfrom torch.utils.data import DataLoader, Dataset\n\n\n"


def run_pytest(tmp_path: Path, test_source: str) -> subprocess.CompletedProcess[str]:
    """Run one test file beside the ML conftest, with warnings as errors like the shipped config."""
    (tmp_path / "pytest.ini").write_text("[pytest]\nfilterwarnings = error\nmarkers =\n    slow: slow\n    gpu: gpu\n", encoding="utf-8")
    shutil.copy(SKILL_ROOT / "assets" / "conftest_ml.py", tmp_path / "conftest.py")
    (tmp_path / "test_inner.py").write_text(test_source, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PYTEST_ADDOPTS"}
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-rs", "-p", "no:randomly", "-p", "no:cacheprovider", "-m", "not gpu"],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=300, check=False,
    )


def doc_block(name: str) -> str:
    """The python block of the reference that defines `name`."""
    blocks = [b for b in re.findall(r"```python\n(.*?)```", ML_DOC.read_text(encoding="utf-8"), re.DOTALL) if f"def {name}(" in b]
    assert len(blocks) == 1, f"{len(blocks)} blocks define {name}"
    return blocks[0]


def test_a_test_that_does_not_use_torch_runs_without_torch_installed(tmp_path):
    run = run_pytest(tmp_path, "def test_pure():\n    assert 1 + 1 == 2\n")

    assert "1 passed" in run.stdout, run.stdout


@pytest.mark.parametrize(
    ("name", "passed"),
    [
        ("test_forward_output_shape", 2),
        ("test_all_parameters_receive_gradients", 2),
        ("test_one_step_updates_parameters_and_lowers_loss", 1),
        ("test_model_can_overfit_a_single_batch", 1),
        ("test_dataloader_workers_are_reproducible", 1),
    ],
)
def test_the_references_example_passes_as_printed(tmp_path, name, passed):
    pytest.importorskip("torch")

    run = run_pytest(tmp_path, DOC_IMPORTS + doc_block(name))

    assert f"{passed} passed" in run.stdout, run.stdout + run.stderr
    assert "failed" not in run.stdout


def test_determinism_fixture_restores_the_settings_it_found(tmp_path):
    pytest.importorskip("torch")
    source = (
        "import pytest\nimport torch\n\n\n"
        "@pytest.fixture(scope='module', autouse=True)\n"
        "def _project_settings():\n"
        "    torch.use_deterministic_algorithms(True)\n"
        "    torch.backends.cudnn.benchmark = True\n"
        "    yield\n"
        "    assert torch.are_deterministic_algorithms_enabled()\n"
        "    assert not torch.is_deterministic_algorithms_warn_only_enabled()\n"
        "    assert torch.backends.cudnn.benchmark\n\n\n"
        "def test_inside():\n"
        "    assert torch.is_deterministic_algorithms_warn_only_enabled()\n"
        "    assert not torch.backends.cudnn.benchmark\n"
    )

    run = run_pytest(tmp_path, source)

    assert run.returncode == 0, run.stdout + run.stderr
    assert "1 passed" in run.stdout
