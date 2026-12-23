"""Losses for the defect detector."""
from __future__ import annotations

import torch
import torch.nn.functional as F


def focal_loss(logits: torch.Tensor, targets: torch.Tensor, gamma: float = 2.0,
               weight: torch.Tensor | None = None) -> torch.Tensor:
    """Mean focal loss, -w[y] * (1 - p_y)^gamma * log(p_y), over the batch. logits [N, C], targets [N]."""
    log_p = F.log_softmax(logits, dim=-1).gather(1, targets[:, None])[:, 0]
    loss = -(-torch.expm1(log_p)) ** gamma * log_p
    if weight is not None:
        loss = loss * weight[targets]
    return loss.mean()
