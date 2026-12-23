"""A small token tagger: one label per token."""
from __future__ import annotations

import torch
from torch import nn


class Tagger(nn.Module):
    def __init__(self, vocab: int = 100, dim: int = 32, tags: int = 5) -> None:
        super().__init__()
        self.embed = nn.Embedding(vocab, dim, padding_idx=0)  # id 0 is padding
        self.mix = nn.Conv1d(dim, dim, kernel_size=3, padding=1)
        self.out = nn.Linear(dim, tags)

    def forward(self, ids: torch.Tensor) -> torch.Tensor:
        x = self.embed(ids)
        x = torch.relu(self.mix(x.transpose(1, 2))).transpose(1, 2)
        return self.out(x)
