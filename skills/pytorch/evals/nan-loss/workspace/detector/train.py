"""Training loop for the defect detector."""
from __future__ import annotations

import torch

from detector.losses import focal_loss


def train(model, loader, optimizer, *, epochs: int = 1, class_weight=None, log=print) -> list[float]:
    losses = []
    for epoch in range(epochs):
        for step, (x, y) in enumerate(loader):
            loss = focal_loss(model(x), y, weight=class_weight)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            losses.append(loss.item())
            if step % 100 == 0:
                log(f"epoch {epoch} step {step} loss {loss.item():.4f}")
    return losses
