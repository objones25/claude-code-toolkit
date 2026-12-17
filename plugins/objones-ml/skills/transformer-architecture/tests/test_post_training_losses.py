"""post_training_losses.py: properties that separate the objectives."""
from __future__ import annotations

import contextlib
import io
import math

import pytest
import torch


def test_verify_passes(losses):
    with contextlib.redirect_stdout(io.StringIO()):
        assert losses.verify() == 0


def test_dpo_at_initialization_is_log_two(losses):
    z = torch.zeros(3)
    assert losses.dpo_loss(z, z, z, z)[0].item() == pytest.approx(math.log(2))


@pytest.mark.parametrize(("rewards", "keep"), [([1, 1, 1, 1], False), ([0, 0, 0, 0], False),
                                              ([1, 0, 0, 0], True)])
def test_dynamic_sampling_keeps_only_mixed_groups(losses, rewards, keep):
    assert losses.keep_group(torch.tensor(rewards, dtype=torch.float32)) is keep


def test_grpo_per_token_penalty_scales_inversely_with_length(losses):
    g = losses._token_grad("grpo", [10, 100], [-1.0, -1.0])
    assert (g[0, 0] / g[1, 0]).item() == pytest.approx(10.0)


def test_dr_grpo_weights_tokens_equally(losses):
    g = losses._token_grad("dr_grpo", [10, 100], [-1.0, -1.0], max_tokens=128)
    assert g[0, 0].item() == pytest.approx(g[1, 0].item())


def test_unknown_variant_is_rejected(losses):
    with pytest.raises(ValueError, match="ppo2"):
        losses.policy_loss(torch.zeros(1, 2), torch.zeros(1, 2), torch.ones(1), torch.ones(1, 2), "ppo2")


def test_every_explanation_names_a_mechanism(losses):
    assert all(len(text.split()) > 40 for text in losses.EXPLAIN.values())


# --- the losses against a token-by-token implementation of the papers' equations -----

VARIANTS = {"grpo": {"eps": 0.2}, "dapo": {"eps": 0.2, "eps_high": 0.28},
            "dr_grpo": {"eps": 0.2, "max_tokens": 9}, "gspo": {"eps": 0.02, "eps_high": 0.05}}


def loop_loss(variant, logp, old, A, lengths, eps, eps_high=None, max_tokens=None):
    hi = eps if eps_high is None else eps_high

    def surrogate(ratio, a):
        return torch.minimum(ratio * a, ratio.clamp(1 - eps, 1 + hi) * a)

    total = torch.zeros((), dtype=logp.dtype)
    for i, n in enumerate(lengths):
        diffs = [logp[i, t] - old[i, t] for t in range(n)]
        if variant == "gspo":
            total = total + surrogate((sum(diffs) / n).exp(), A[i]) / len(lengths)
            continue
        weight = {"grpo": 1 / (len(lengths) * n), "dapo": 1 / sum(lengths),
                  "dr_grpo": 1 / (len(lengths) * (max_tokens or 1))}[variant]
        for d in diffs:
            total = total + weight * surrogate(d.exp(), A[i])
    return -total


def ragged_group(dtype=torch.float64):
    """Four responses of different lengths, with junk in the padded slots."""
    lengths = [3, 7, 1, 5]
    logp = -torch.rand(4, 7, dtype=dtype) * 3
    old = logp + 0.3 * torch.randn(4, 7, dtype=dtype)
    mask = (torch.arange(7) < torch.tensor(lengths)[:, None]).to(dtype)
    return lengths, logp, old, torch.randn(4, dtype=dtype), mask


@pytest.mark.parametrize("variant", VARIANTS)
def test_policy_loss_equals_the_equation_written_as_a_loop(losses, variant):
    for _ in range(20):
        lengths, logp, old, A, mask = ragged_group()
        ours, theirs = logp.clone().requires_grad_(), logp.clone().requires_grad_()
        a = losses.policy_loss(ours, old, A, mask, variant, **VARIANTS[variant])
        b = loop_loss(variant, theirs, old, A, lengths, **VARIANTS[variant])
        a.backward()
        b.backward()
        assert a.item() == pytest.approx(b.item(), abs=1e-12)
        assert ours.grad is not None and theirs.grad is not None
        assert torch.allclose(ours.grad, theirs.grad, atol=1e-12)


@pytest.mark.parametrize("variant", VARIANTS)
def test_a_step_on_the_loss_makes_the_better_response_more_likely(losses, variant):
    logp = torch.zeros(2, 4, requires_grad=True)
    losses.policy_loss(logp, torch.zeros(2, 4), torch.tensor([1.0, -1.0]), torch.ones(2, 4),
                       variant, **VARIANTS[variant]).backward()
    assert logp.grad is not None
    assert (logp.grad[0] < 0).all() and (logp.grad[1] > 0).all()


def test_no_gradient_reaches_the_sampling_policy_or_the_advantage(losses):
    _, logp, old, A, mask = ragged_group()
    logp.requires_grad_()
    old.requires_grad_()
    A.requires_grad_()
    losses.policy_loss(logp, old, A, mask, "grpo").backward()
    assert logp.grad is not None and old.grad is None and A.grad is None


def test_simpo_matches_its_equation(losses):
    got = losses.simpo_loss(torch.tensor([-20.0]), torch.tensor([-60.0]), torch.tensor([10.0]),
                            torch.tensor([20.0]), beta=2.0, gamma=0.5)
    margin = 2.0 * (-20 / 10) - 2.0 * (-60 / 20) - 0.5
    assert got.item() == pytest.approx(math.log(1 + math.exp(-margin)))


# --- inputs that used to give a wrong number or NaN --------------------------------------

def test_dr_grpo_needs_the_token_budget(losses):
    """Falling back to the padded width would bring back a length-dependent denominator."""
    _, logp, old, A, mask = ragged_group()
    with pytest.raises(ValueError, match="max_tokens"):
        losses.policy_loss(logp, old, A, mask, "dr_grpo")


def test_gspo_needs_its_own_clip_range(losses):
    _, logp, old, A, mask = ragged_group()
    with pytest.raises(ValueError, match="eps"):
        losses.policy_loss(logp, old, A, mask, "gspo")


@pytest.mark.parametrize("variant", VARIANTS)
def test_an_empty_response_is_rejected(losses, variant):
    _, logp, old, A, mask = ragged_group()
    mask[2] = 0
    with pytest.raises(ValueError, match="empty response"):
        losses.policy_loss(logp, old, A, mask, variant, **VARIANTS[variant])


def test_a_group_needs_two_responses(losses):
    with pytest.raises(ValueError, match="at least 2"):
        losses.group_advantages(torch.tensor([1.0]))


# --- k3 -----------------------------------------------------------------------------------

def test_k3_value_is_the_reverse_kl_but_its_gradient_is_the_forward_kl(losses):
    """Exact expectation over five tokens, so there is no sampling noise."""
    logits = torch.tensor([2.0, 0.5, -1.0, 0.0, 1.0], dtype=torch.float64, requires_grad=True)
    ref = torch.tensor([-1.0, 1.5, 0.5, 0.0, -0.5], dtype=torch.float64).log_softmax(-1)
    logp = logits.log_softmax(-1)
    p = logp.exp()
    expected_k3 = (p.detach() * losses.k3_kl(logp, ref)).sum()
    reverse = (p * (logp - ref)).sum()
    forward = (ref.exp() * (ref - logp)).sum()
    assert expected_k3.item() == pytest.approx(reverse.item())

    def grad(x):
        return torch.autograd.grad(x, logits, retain_graph=True)[0]
    assert torch.allclose(grad(expected_k3), grad(forward))
    assert not torch.allclose(grad(expected_k3), grad(reverse), atol=0.05)
