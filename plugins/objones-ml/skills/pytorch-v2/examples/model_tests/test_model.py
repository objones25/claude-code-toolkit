"""The model against a slow reference, and three things its output must not depend on."""

# Output-shape and falling-loss tests are smoke tests: in our test they caught
# 0 of 28 planted bugs.

import math
from typing import cast

import model as M
import pytest
import torch
import torch.nn.functional as F
from torch import Tensor

VOCAB_SIZE = 11
# Written out so that no seed can remove the hard case: unequal lengths, so left padding.
SEQUENCES = [[5, 2, 9], [1, 8, 3, 3, 6, 2, 7], [4, 4, 9, 1, 5]]


@pytest.fixture
def model() -> M.CausalLM:
    torch.manual_seed(0)
    # float64, so that atol=1e-9 separates rounding from real bugs.
    return M.CausalLM(VOCAB_SIZE, width=8, heads=2, layers=2).double().eval()


def assert_same(actual: Tensor, expected: Tensor) -> None:
    torch.testing.assert_close(actual, expected, rtol=0, atol=1e-9)


def reference_logits(model: M.CausalLM, tokens: list[int]) -> Tensor:
    """Attention from its definition: one sequence, no padding, one position and head at a time.

    It reuses the model's layers, so it cannot catch a wrongly configured one.
    """
    x = model.token(torch.tensor(tokens)) + model.position(torch.arange(len(tokens)))
    for block in cast("list[M.Block]", model.blocks):  # typing only
        q, k, v = block.qkv(block.norm(x)).chunk(3, dim=-1)
        size = x.shape[1] // block.heads
        attended = torch.empty_like(x)
        for t in range(len(tokens)):
            for head in range(block.heads):
                part = slice(head * size, (head + 1) * size)
                weights = (k[: t + 1, part] @ q[t, part] / math.sqrt(size)).softmax(0)
                attended[t, part] = weights @ v[: t + 1, part]
        x = x + block.out(attended)
    return model.head(model.norm(x))


def test_matches_slow_reference(model):
    batched = model(*M.left_pad(SEQUENCES))

    for row, tokens in zip(batched, SEQUENCES, strict=True):
        assert_same(row[-len(tokens) :], reference_logits(model, tokens))


def test_future_tokens_do_not_change_the_past(model):
    ids, mask = M.left_pad(SEQUENCES)
    before = model(ids, mask)

    # Every boundary, compared right up to it: an off-by-one mask leaks exactly one token.
    for start in range(1, ids.shape[1]):
        changed = ids.clone()
        changed[:, start:] = (changed[:, start:] + 1) % VOCAB_SIZE
        after = model(changed, mask)

        assert_same(after[:, :start], before[:, :start])
        assert not torch.allclose(after[:, start:], before[:, start:])


def test_left_padding_does_not_change_the_output(model):
    for tokens in SEQUENCES:
        ids, mask = M.left_pad([tokens])
        padded = model(F.pad(ids, (4, 0)), F.pad(mask, (4, 0)))

        assert_same(padded[:, 4:], model(ids, mask))


def test_sample_is_independent_of_its_batch(model):
    batched = model(*M.left_pad(SEQUENCES))

    for row, tokens in zip(batched, SEQUENCES, strict=True):
        assert_same(row[-len(tokens) :], model(*M.left_pad([tokens]))[0])
