"""A small causal attention model that takes left-padded batches. Tested in test_model.py."""

import math
from collections.abc import Sequence

import torch
from torch import Tensor, nn


def left_pad(sequences: Sequence[Sequence[int]]) -> tuple[Tensor, Tensor]:
    """Token ids and a mask that is True on real tokens, both [batch, time]."""
    rows = [torch.tensor(tokens) for tokens in sequences]
    ids = nn.utils.rnn.pad_sequence(rows, batch_first=True, padding_side="left")
    real = [torch.ones_like(row, dtype=torch.bool) for row in rows]
    return ids, nn.utils.rnn.pad_sequence(real, batch_first=True, padding_side="left")


class Block(nn.Module):
    def __init__(self, width: int, heads: int) -> None:
        super().__init__()
        if width % heads:
            raise ValueError(f"width {width} does not split into {heads} heads")
        self.heads = heads
        self.norm = nn.LayerNorm(width)
        self.qkv = nn.Linear(width, 3 * width)
        self.out = nn.Linear(width, width)

    def forward(self, x: Tensor, mask: Tensor) -> Tensor:
        batch, time, width = x.shape
        q, k, v = (
            part.view(batch, time, self.heads, -1).transpose(1, 2)
            for part in self.qkv(self.norm(x)).chunk(3, dim=-1)
        )
        causal = torch.ones(time, time, dtype=torch.bool, device=x.device).tril()
        # A padding position must still attend to something, or its softmax is NaN and
        # that NaN reaches the gradients. It attends to itself; real tokens never see it.
        itself = torch.eye(time, dtype=torch.bool, device=x.device)
        allowed = causal & mask[:, None, None, :] | itself
        # Written out to show the mask and the softmax axis. Faster, and the same result:
        # F.scaled_dot_product_attention(q, k, v, attn_mask=allowed)
        scores = q @ k.mT / math.sqrt(q.shape[-1])
        out = scores.masked_fill(~allowed, -math.inf).softmax(-1) @ v
        return x + self.out(out.transpose(1, 2).reshape(batch, time, width))


class CausalLM(nn.Module):
    def __init__(
        self, vocab_size: int, *, width: int, heads: int, layers: int, length_max: int = 64
    ) -> None:
        super().__init__()
        self.token = nn.Embedding(vocab_size, width)
        self.position = nn.Embedding(length_max, width)
        self.blocks = nn.ModuleList(Block(width, heads) for _ in range(layers))
        self.norm = nn.LayerNorm(width)
        self.head = nn.Linear(width, vocab_size)

    def forward(self, ids: Tensor, mask: Tensor) -> Tensor:
        """Logits [batch, time, vocab]. Those at padding positions mean nothing."""
        # Count real tokens, so that padding does not shift a sequence's positions.
        x = self.token(ids) + self.position((mask.cumsum(-1) - 1).clamp(min=0))
        for block in self.blocks:
            x = block(x, mask)
        return self.head(self.norm(x))
