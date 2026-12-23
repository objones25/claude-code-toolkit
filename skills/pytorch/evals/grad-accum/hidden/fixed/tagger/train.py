"""Training loop for the tagger. See README.md."""
from __future__ import annotations

from collections.abc import Iterable
from itertools import islice

import torch
import torch.nn.functional as F

Batch = tuple[torch.Tensor, torch.Tensor]


def loss_fn(logits: torch.Tensor, labels: torch.Tensor) -> torch.Tensor:
    return F.cross_entropy(logits.flatten(0, 1), labels.flatten(), ignore_index=-100)


def train_epoch(model, batches: Iterable[Batch], optimizer, *, accum_steps: int = 1,
                max_grad_norm: float | None = None) -> list[float]:
    model.train()
    losses, it = [], iter(batches)
    while window := list(islice(it, accum_steps)):
        tokens = sum(int((labels != -100).sum()) for _, labels in window)
        optimizer.zero_grad()
        total = 0.0
        for ids, labels in window:
            loss = F.cross_entropy(model(ids).flatten(0, 1), labels.flatten(), ignore_index=-100,
                                   reduction="sum") / tokens
            loss.backward()
            total += loss.item()
        if max_grad_norm is not None:
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_grad_norm)
        optimizer.step()
        losses.append(total)
    return losses
