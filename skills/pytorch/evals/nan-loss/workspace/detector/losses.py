"""Losses for the defect detector."""
from __future__ import annotations

import torch


def focal_loss(logits: torch.Tensor, targets: torch.Tensor, gamma: float = 2.0,
               weight: torch.Tensor | None = None) -> torch.Tensor:
    """Mean focal loss, -w[y] * (1 - p_y)^gamma * log(p_y), over the batch. logits [N, C], targets [N]."""
    probs = torch.softmax(logits, dim=-1)
    p = probs.gather(1, targets[:, None])[:, 0]
    loss = -((1 - p) ** gamma) * torch.log(p)
    if weight is not None:
        loss = loss * weight[targets]
    return loss.mean()
