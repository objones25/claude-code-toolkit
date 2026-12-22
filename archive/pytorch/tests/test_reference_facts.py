"""Facts the references state about library behaviour, each checked against the installed
library and against the reference text, so the text cannot drift from what the code does."""
from __future__ import annotations

import inspect
import subprocess
import sys
from pathlib import Path

import pytest
import torch

SKILL_ROOT = Path(__file__).resolve().parent.parent


def _text(relpath: str) -> str:
    return (SKILL_ROOT / relpath).read_text(encoding="utf-8")


def test_export_strict_defaults_to_false_and_the_references_date_it_from_2_8():
    assert inspect.signature(torch.export.export).parameters["strict"].default is False
    for relpath in ("SKILL.md", "references/11-compile-export.md"):
        text = _text(relpath)
        assert "2.13 through 2.15" not in text and "2.13\n  through 2.16" not in text, relpath
        assert "2.8" in text, relpath


def test_retinanet_v2_uses_giou_and_the_loss_table_says_so():
    detection = pytest.importorskip("torchvision.models.detection")
    v1 = detection.retinanet_resnet50_fpn(weights=None, weights_backbone=None)
    v2 = detection.retinanet_resnet50_fpn_v2(weights=None, weights_backbone=None)
    assert v1.head.regression_head._loss_type == "l1"
    assert v2.head.regression_head._loss_type == "giou"
    row = next(line for line in _text("references/04-losses-optimizers.md").splitlines()
               if line.startswith("| `nn.SmoothL1Loss`") and "bbox regression" in line)
    assert "retinanet_resnet50_fpn_v2" in row and "GIoU" in row


@pytest.mark.skipif(tuple(int(p) for p in torch.__version__.split("+")[0].split(".")[:2]) < (2, 16),
                    reason="the changed defaults are drift only relative to a 2.16 install")
def test_verify_api_reports_no_drift_on_2_16_and_the_module_map_does_not_say_otherwise():
    out = subprocess.run([sys.executable, str(SKILL_ROOT / "scripts/verify_api.py"), "--docs"],
                         capture_output=True, text=True, timeout=120, check=True).stdout
    assert "no drift" in out
    assert "reported by `verify_api.py` on 2.16.0" not in _text("references/00-module-map.md")
