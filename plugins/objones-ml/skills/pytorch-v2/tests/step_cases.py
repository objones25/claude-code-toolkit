"""Training steps for check_step.py: `ok_*` are correct, `bug_*` have one planted bug.

Each returns (model, optimizer, step) with a fresh, seeded model.
"""

import torch
import torch.nn.functional as F
from torch import nn

torch.set_num_threads(1)


def data(n=8, d=8, c=3, seed=1):
    g = torch.Generator().manual_seed(seed)
    return torch.randn(n, d, generator=g), torch.randint(0, c, (n,), generator=g)


class Net(nn.Module):
    def __init__(self, act: type[nn.Module] = nn.GELU):
        super().__init__()
        self.body = nn.Sequential(nn.Linear(8, 16), act(), nn.Linear(16, 16), act())
        self.head = nn.Linear(16, 3)

    def forward(self, x):
        return self.head(self.body(x))


def std(model=None, opt=None, loss=None, sched=None, clip=None, zero=True, batch=None):
    torch.manual_seed(0)
    model = model or Net()
    opt = opt or torch.optim.AdamW(model.parameters(), lr=1e-2)
    x, y = batch or data()
    scheduler = sched(opt) if sched else None

    def step():
        if zero:
            opt.zero_grad()
        out = loss(model, x, y) if loss else F.cross_entropy(model(x), y)
        out.backward()
        if clip:
            torch.nn.utils.clip_grad_norm_(model.parameters(), clip)
        opt.step()
        if scheduler:
            scheduler.step()
        return out.detach()

    return model, opt, step


# ---- correct
def ok_plain():
    return std()

def ok_zero_at_end():
    torch.manual_seed(0)
    m = Net()
    o = torch.optim.SGD(m.parameters(), lr=0.1, momentum=0.9)
    x, y = data()
    def step():
        loss = F.cross_entropy(m(x), y)
        loss.backward()
        o.step()
        o.zero_grad()
        return loss.detach()
    return m, o, step

def ok_accumulate_clip():
    torch.manual_seed(0)
    m = Net()
    o = torch.optim.AdamW(m.parameters(), lr=1e-2)
    x, y = data()
    def step():
        o.zero_grad()
        for xs, ys in zip(x.chunk(4), y.chunk(4)):
            (F.cross_entropy(m(xs), ys) / 4).backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0)
        o.step()
    return m, o, step

def ok_grad_scaler():
    torch.manual_seed(0)
    m = Net()
    o = torch.optim.AdamW(m.parameters(), lr=1e-2)
    x, y = data()
    s = torch.amp.GradScaler("cpu")
    def step():
        o.zero_grad()
        with torch.autocast("cpu", dtype=torch.bfloat16):
            loss = F.cross_entropy(m(x), y)
        s.scale(loss).backward()
        s.unscale_(o)
        torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0)
        s.step(o)
        s.update()
    return m, o, step

def ok_dropout_bn():
    m = nn.Sequential(nn.Linear(8, 16), nn.BatchNorm1d(16), nn.ReLU(), nn.Dropout(0.3), nn.Linear(16, 3))
    return std(m)

def ok_warmup_from_zero():
    return std(sched=lambda o: torch.optim.lr_scheduler.LambdaLR(o, lambda s: min(1.0, s / 10)))

def ok_zero_init_head():
    m = Net(); nn.init.zeros_(m.head.weight); nn.init.zeros_(m.head.bias)
    return std(m)

class Gated(nn.Module):
    """adaLN-Zero style: zero gate in front of a zero head."""
    def __init__(self):
        super().__init__()
        self.inp, self.block, self.head = nn.Linear(8, 8), nn.Linear(8, 8), nn.Linear(8, 3)
        self.gate = nn.Parameter(torch.zeros(8))
        nn.init.zeros_(self.head.weight)
    def forward(self, x):
        h = self.inp(x)
        return self.head(h + self.gate * self.block(h).tanh())

def ok_zero_gate():
    return std(Gated())

def ok_frozen_backbone():
    m = Net(); m.body.requires_grad_(False)
    return std(m, torch.optim.AdamW(m.head.parameters(), lr=1e-2))

class Tied(nn.Module):
    def __init__(self):
        super().__init__()
        self.emb, self.out = nn.Embedding(20, 16), nn.Linear(16, 20, bias=False)
        self.out.weight = self.emb.weight
    def forward(self, x):
        return self.out(torch.tanh(self.emb(x)))

def ok_tied():
    torch.manual_seed(0); m = Tied(); o = torch.optim.AdamW(m.parameters(), lr=1e-2)
    x = torch.randint(0, 20, (4, 6))
    def step():
        o.zero_grad(); F.cross_entropy(m(x).flatten(0, 1), x.roll(-1, 1).flatten()).backward(); o.step()
    return m, o, step

# correct, but only once the unused experts are declared
class MoE(nn.Module):
    def __init__(self):
        super().__init__()
        self.gate, self.experts = nn.Linear(8, 8), nn.ModuleList(nn.Linear(8, 3) for _ in range(8))
    def forward(self, x):
        pick = self.gate(x).argmax(1)
        w = self.gate(x).softmax(1)
        out = x.new_zeros(len(x), 3)
        for i, e in enumerate(self.experts):
            if (pick == i).any():
                out = out + (pick == i)[:, None] * w[:, i : i + 1] * e(x)
        return out

def ok_moe_unused_expert():
    return std(MoE(), batch=data(n=4))

def ok_stochastic_data():
    torch.manual_seed(0); m = Net(); o = torch.optim.AdamW(m.parameters(), lr=1e-2)
    g = torch.Generator().manual_seed(3)  # private generator: step not repeatable
    def step():
        x, y = torch.randn(8, 8, generator=g), torch.randint(0, 3, (8,), generator=g)
        o.zero_grad(); F.cross_entropy(m(x), y).backward(); o.step()
    return m, o, step


# ---- bugs
def bug_no_zero_grad():
    return std(zero=False)

def bug_head_replaced_after_optimizer():
    torch.manual_seed(0); m = Net(); o = torch.optim.AdamW(m.parameters(), lr=1e-2)
    m.head = nn.Linear(16, 3)
    return std(m, o)

def bug_layers_in_list():
    class L(nn.Module):
        def __init__(self):
            super().__init__(); self.layers = [nn.Linear(8, 8), nn.Linear(8, 8)]; self.head = nn.Linear(8, 3)
        def forward(self, x):
            for l in self.layers:
                x = l(x).tanh()
            return self.head(x)
    return std(L())

def bug_detach():
    class D(Net):
        def forward(self, x):
            return self.head(self.body(x).detach())
    return std(D())

def bug_unused_layer():
    class U(Net):
        def __init__(self):
            super().__init__(); self.norm = nn.LayerNorm(16)
        def forward(self, x):
            return self.head(self.body(x))
    return std(U())

def bug_only_head_in_optimizer():
    m = Net()
    return std(m, torch.optim.AdamW(m.head.parameters(), lr=1e-2))

def bug_no_optimizer_step():
    m, o, _ = std(); x, y = data()
    def step():
        o.zero_grad(); F.cross_entropy(m(x), y).backward()
    return m, o, step

def bug_dead_relu():
    m = Net(act=nn.ReLU)
    with torch.no_grad():
        nn.init.constant_(m.body.get_parameter("2.bias"), -100.0)
    return std(m)

def bug_nan():
    return std(loss=lambda m, x, y: (m(x).log()).mean())

def bug_reparam_lazy_tensor():
    class P(Net):
        def __init__(self):
            super().__init__(); self.scale = nn.Parameter(torch.ones(1))
        def forward(self, x):
            return self.head(self.body(x)) * self.scale.item()
    return std(P())

def bug_clip_to_nothing():
    return std(clip=1e-12)

def bug_requires_grad_left_off():
    m = Net(); m.body.requires_grad_(False)
    return std(m)

# from here down: bugs the check cannot see, or only mentions
def bug_double_softmax():
    return std(loss=lambda m, x, y: F.cross_entropy(m(x).softmax(1), y))

def bug_scheduler_every_batch_too_fast():
    return std(sched=lambda o: torch.optim.lr_scheduler.StepLR(o, 1, 0.5))

def bug_loss_not_divided_in_accumulation():
    torch.manual_seed(0)
    m = Net()
    o = torch.optim.AdamW(m.parameters(), lr=1e-2)
    x, y = data()
    def step():
        o.zero_grad()
        for xs, ys in zip(x.chunk(4), y.chunk(4)):
            F.cross_entropy(m(xs), ys).backward()
        o.step()
    return m, o, step
