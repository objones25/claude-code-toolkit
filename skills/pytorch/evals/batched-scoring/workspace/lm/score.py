"""Sequence log-likelihoods for evaluation. See README.md."""
from __future__ import annotations

import torch
import torch.nn.functional as F


@torch.no_grad()
def score(model: torch.nn.Module, seqs: list[list[int]], batch_size: int = 32) -> list[float]:
    """Total log-probability of each sequence's tokens after the first, given the tokens before."""
    model.eval()
    out = []
    for seq in seqs:
        ids = torch.tensor([seq])
        logp = F.log_softmax(model(ids)[0, :-1], dim=-1)
        out.append(logp.gather(1, ids[0, 1:, None]).sum().item())
    return out
