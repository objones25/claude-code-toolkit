"""Training loop for the tagger. See README.md."""
from __future__ import annotations

from collections.abc import Iterable

import torch
import torch.nn.functional as F

Batch = tuple[torch.Tensor, torch.Tensor]  # ids [B, T], labels [B, T] with -100 at padding


def loss_fn(logits: torch.Tensor, labels: torch.Tensor) -> torch.Tensor:
    return F.cross_entropy(logits.flatten(0, 1), labels.flatten(), ignore_index=-100)


def train_epoch(model: torch.nn.Module, batches: Iterable[Batch], optimizer: torch.optim.Optimizer, *,
                max_grad_norm: float | None = None) -> list[float]:
    """One pass over `batches`, one optimizer step per batch. Returns the loss of each step."""
    model.train()
    losses = []
    for ids, labels in batches:
        optimizer.zero_grad()
        loss = loss_fn(model(ids), labels)
        loss.backward()
        if max_grad_norm is not None:
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_grad_norm)
        optimizer.step()
        losses.append(loss.item())
    return losses
