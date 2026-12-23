"""Models for check_forward.py: `ok_*` are correct, `bug_*` have one planted bug.

Each returns the spec dict a user's setup() would.
"""

import torch
import torch.nn.functional as F
from torch import nn

torch.set_num_threads(1)
V, T, D, H = 30, 8, 16, 4


def ids(seed=1, n=3, t=T):
    g = torch.Generator().manual_seed(seed)
    return torch.randint(1, V, (n, t), generator=g)


def pad_right(x, k=4, value: float = 0):
    return F.pad(x, (0, k), value=value)


class Attn(nn.Module):
    def __init__(self, causal=True, bug=None):
        super().__init__()
        self.emb = nn.Embedding(V, D, padding_idx=0)
        self.pos = nn.Embedding(64, D)
        self.qkv, self.out = nn.Linear(D, 3 * D), nn.Linear(D, V)
        self.causal, self.bug = causal, bug

    def positions(self, mask):
        return torch.arange(mask.shape[1])

    def forward(self, ids, mask):
        B, L = ids.shape
        x = self.emb(ids) + self.pos(self.positions(mask))
        q, k, v = self.qkv(x).chunk(3, -1)
        if self.bug == "view":  # reshape without the transpose
            q, k, v = (t.reshape(B * H, L, D // H) for t in (q, k, v))
        else:
            q, k, v = (
                t.view(B, L, H, D // H).transpose(1, 2).reshape(B * H, L, D // H)
                for t in (q, k, v)
            )
        a = q @ k.transpose(1, 2) / (D // H) ** 0.5
        if self.bug != "nopad":
            a = a.masked_fill(~mask.repeat_interleave(H, 0)[:, None, :], float("-inf"))
        if self.causal:
            diagonal = 1 if self.bug == "off_by_one" else 0
            keep = torch.ones(L, L, dtype=torch.bool).tril(diagonal)
            a = a.masked_fill(~keep, float("-inf"))
        a = a.softmax(1 if self.bug == "softmax_dim" else -1)
        h = a @ v
        if self.bug == "view":
            h = h.reshape(B, L, D)
        else:
            h = h.view(B, H, L, D // H).transpose(1, 2).reshape(B, L, D)
        if self.bug == "fdropout":
            h = F.dropout(h, 0.1)  # training defaults to True
        if self.bug == "batch_mean":
            h = h - h.mean(0, keepdim=True)
        return self.out(h)


def lm(bug=None, causal=True, long=4):
    torch.manual_seed(0)
    x = ids()
    spec = {"model": Attn(causal, bug), "inputs": {"ids": x, "mask": x != 0}}
    y = pad_right(x, long)
    spec["padded"] = {"ids": y, "mask": y != 0}
    if causal:
        spec["causal"] = ("ids", V)
    return spec


class Encoder(nn.Module):
    def __init__(self, pool):
        super().__init__()
        self.emb = nn.Embedding(V, D)
        layer = nn.TransformerEncoderLayer(D, H, 32, batch_first=True)
        self.enc = nn.TransformerEncoder(layer, 2)
        self.pool = pool

    def forward(self, ids, pad):
        h = self.enc(self.emb(ids), src_key_padding_mask=pad)
        if self.pool == "none":
            return h
        if self.pool == "all":  # averages the padding in
            return h.mean(1)
        keep = (~pad)[:, : h.shape[1], None]
        return (h * keep).sum(1) / keep.sum(1)


def encoder(pool):
    torch.manual_seed(0)
    x = ids()
    y = pad_right(x)
    return {
        "model": Encoder(pool),
        "inputs": {"ids": x, "pad": x == 0},
        "padded": {"ids": y, "pad": y == 0},
    }


class Wrap(nn.Module):
    def __init__(self, inner):
        super().__init__()
        self.inner = inner

    def forward(self, x):
        return self.inner(x)


# ---- correct
def ok_causal_lm():
    return lm()


def ok_bidirectional():
    return lm(causal=False)


def ok_cnn_bn():
    torch.manual_seed(0)
    net = nn.Sequential(
        nn.Conv2d(3, 8, 3), nn.BatchNorm2d(8), nn.ReLU(), nn.Dropout(0.5),
        nn.Flatten(), nn.Linear(8 * 36, 4),
    )
    return {"model": Wrap(net), "inputs": {"x": torch.randn(4, 3, 8, 8)}}


def ok_torch_encoder():
    return encoder("real")


class Counting(nn.Module):
    """Intended: a buffer that counts forward calls."""

    def __init__(self):
        super().__init__()
        self.linear = nn.Linear(8, 8)
        self.register_buffer("calls", torch.zeros(1))

    def forward(self, x):
        self.calls += 1
        return self.linear(x)


def ok_lazy_cache():
    torch.manual_seed(0)
    return {"model": Counting(), "inputs": {"x": torch.randn(3, 8)}}


class AcrossBatch(nn.Module):
    """Intended: attention across the batch, as in in-batch contrastive losses."""

    def __init__(self):
        super().__init__()
        self.linear = nn.Linear(8, 8)

    def forward(self, x):
        z = self.linear(x)
        return (z @ z.T).softmax(1)


def ok_transductive():
    torch.manual_seed(0)
    return {"model": AcrossBatch(), "inputs": {"x": torch.randn(3, 8)}}


# ---- bugs
def bug_view_heads():
    return lm("view")


def bug_no_pad_mask():
    return lm("nopad", causal=False)


def bug_off_by_one_causal():
    return lm("off_by_one")


def bug_softmax_dim():
    return lm("softmax_dim")


def bug_functional_dropout():
    return lm("fdropout")


def bug_batch_mean():
    return lm("batch_mean")


def bug_mean_pool_over_padding():
    return encoder("all")


class ReshapeNotTranspose(nn.Module):
    def __init__(self):
        super().__init__()
        self.linear = nn.Linear(8, 1)

    def forward(self, x):  # [B, 5, 8] goes to [5, B, 1] and comes back by reshape
        return self.linear(x.transpose(0, 1)).reshape(x.shape[0], 5)


def bug_reshape_instead_of_transpose():
    torch.manual_seed(0)
    return {"model": ReshapeNotTranspose(), "inputs": {"x": torch.randn(3, 5, 8)}}


def bug_bn_running_stats_off():
    torch.manual_seed(0)
    model = Wrap(nn.BatchNorm1d(8, track_running_stats=False))
    return {"model": model, "inputs": {"x": torch.randn(4, 8)}}


# the check runs eval mode, so it cannot see this one
class TrainOnlyLeak(nn.Module):
    def __init__(self):
        super().__init__()
        self.linear = nn.Linear(8, 8)

    def forward(self, x):
        h = self.linear(x)
        return h - h.mean(0) if self.training else h


def bug_train_only_leak():
    torch.manual_seed(0)
    return {"model": TrainOnlyLeak(), "inputs": {"x": torch.randn(3, 8)}}
