"""A tiny causal language model with learned positions."""
from __future__ import annotations

import torch
from torch import nn


class TinyLM(nn.Module):
    def __init__(self, vocab: int = 50, dim: int = 32, heads: int = 4, layers: int = 2, max_len: int = 64) -> None:
        super().__init__()
        self.tok = nn.Embedding(vocab, dim)
        self.pos = nn.Embedding(max_len, dim)
        layer = nn.TransformerEncoderLayer(dim, heads, dim * 2, dropout=0.0, batch_first=True)
        self.blocks = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)
        self.head = nn.Linear(dim, vocab)

    def forward(self, ids: torch.Tensor, positions: torch.Tensor | None = None,
                attn_mask: torch.Tensor | None = None) -> torch.Tensor:
        """Logits [B, T, vocab]. `positions` defaults to 0..T-1. `attn_mask` is [B, T, T] (or [T, T]),
        True where a query may attend to a key; it defaults to causal."""
        B, T = ids.shape
        if positions is None:
            positions = torch.arange(T, device=ids.device).expand(B, T)
        if attn_mask is None:
            attn_mask = torch.ones(T, T, dtype=torch.bool, device=ids.device).tril()
        if attn_mask.dim() == 3:
            attn_mask = attn_mask.repeat_interleave(self.blocks.layers[0].self_attn.num_heads, dim=0)
        x = self.tok(ids) + self.pos(positions)
        return self.head(self.blocks(x, mask=~attn_mask))
