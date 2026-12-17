"""residual_probe.py: hook plumbing, and position 0 excluded by default."""
from __future__ import annotations

import contextlib
import io
import math

import pytest
import torch


def test_self_test_captures_every_block(probe):
    with contextlib.redirect_stdout(io.StringIO()):
        assert probe.self_test() == 0


def test_first_token_is_excluded_by_default(probe, block):
    model = block.Model(block.Cfg()).eval()
    ids = torch.randint(0, 128, (1, 6))
    with torch.no_grad():
        model.embed.weight[ids[0, 0]] *= 1000.0        # a massive activation at position 0
    kept = probe.probe_blocks(model, ids, blocks=list(model.blocks), skip_first=0)
    skipped = probe.probe_blocks(model, ids, blocks=list(model.blocks))
    assert skipped[0]["norm_in"] < kept[0]["norm_in"] / 10


class AddAndTurn(torch.nn.Module):
    """Two blocks on a 2-dimensional stream with writes worked out by hand."""

    def __init__(self, writes):
        super().__init__()
        self.layers = torch.nn.ModuleList(_Write(w) for w in writes)

    def forward(self, input_ids):
        x = torch.tensor([3.0, 0.0]).expand(*input_ids.shape, 2)
        for layer in self.layers:
            x = layer(x)
        return x


class _Write(torch.nn.Module):
    def __init__(self, write):
        super().__init__()
        self.write = torch.tensor(write)

    def forward(self, x):
        return x + self.write


def test_cosine_write_and_norm_match_hand_computed_values(probe):
    stats = probe.probe_blocks(AddAndTurn([[0.0, 4.0], [3.0, 4.0]]), torch.zeros(1, 4, dtype=torch.long))
    first, second = stats
    assert first["cos_in_out"] == pytest.approx(0.6)               # (3,0) against (3,4)
    assert first["rel_write"] == pytest.approx(4 / 3)
    assert (first["norm_in"], first["norm_out"]) == pytest.approx((3.0, 5.0))
    assert second["cos_in_out"] == pytest.approx(1.0)              # (3,4) against (6,8)
    assert second["rel_write"] == pytest.approx(1.0)


def test_growth_exponent_is_the_mean_log_growth_per_layer(probe):
    blocks = [{"norm_in": math.e ** i, "norm_out": math.e ** (i + 1)} for i in range(4)]
    assert probe.growth_exponent(blocks) == pytest.approx(1.0)


def stack(cos, rel, growth=1.0, n=9):
    return [{"block": i, "cos_in_out": cos, "cos_p05": cos, "rel_write": rel,
             "norm_in": growth ** i, "norm_out": growth ** (i + 1)} for i in range(n)]


@pytest.mark.parametrize(("cos", "rel", "reading"), [
    (0.999, 0.01, "close to an identity map"),
    (0.999, 0.20, "still writing"),
    (0.992, 0.01, "still writing"),
    (0.95, 0.20, "Depth is being used"),
])
def test_reading_follows_the_documented_thresholds(probe, cos, rel, reading):
    assert reading in probe.render(stack(cos, rel))


def test_fast_norm_growth_is_called_out(probe):
    assert "the residual norm grows fast" in probe.render(stack(0.95, 0.2, growth=1.5))
    assert "the residual norm grows fast" not in probe.render(stack(0.95, 0.2, growth=1.3))
