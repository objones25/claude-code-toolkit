"""Sequence log-likelihoods for evaluation. See README.md."""
from __future__ import annotations

import torch
import torch.nn.functional as F


@torch.no_grad()
def score(model: torch.nn.Module, seqs: list[list[int]], batch_size: int = 32) -> list[float]:
    model.eval()
    out = []
    for start in range(0, len(seqs), batch_size):
        chunk = seqs[start:start + batch_size]
        lengths = torch.tensor([len(s) for s in chunk])
        T = int(lengths.max())
        ids = torch.zeros(len(chunk), T, dtype=torch.long)
        for i, s in enumerate(chunk):
            ids[i, :len(s)] = torch.tensor(s)
        real = torch.arange(T)[None] < lengths[:, None]
        mask = torch.ones(T, T, dtype=torch.bool).tril()[None] & real[:, None, :]
        mask |= torch.eye(T, dtype=torch.bool)[None]  # padded queries attend to themselves, never NaN
        logp = F.log_softmax(model(ids, attn_mask=mask)[:, :-1], dim=-1).gather(2, ids[:, 1:, None])[..., 0]
        out += (logp * real[:, 1:]).sum(1).tolist()
    return out
