"""Train a small classifier. See README.md."""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


@dataclass
class Config:
    out_dir: Path
    max_steps: int = 40
    schedule_steps: int = 40
    warmup_steps: int = 5
    batch_size: int = 16
    lr: float = 1e-2
    seed: int = 0
    save_every: int = 10


def make_data(seed: int = 123) -> TensorDataset:
    gen = torch.Generator().manual_seed(seed)
    x = torch.randn(200, 8, generator=gen)  # 200 samples: an epoch is 13 steps
    y = (x[:, :2].sum(1) > 0).long()
    return TensorDataset(x, y)


def make_model() -> nn.Module:
    return nn.Sequential(nn.Linear(8, 32), nn.ReLU(), nn.Dropout(0.2), nn.Linear(32, 2))


def lr_at(step: int, cfg: Config) -> float:
    if step < cfg.warmup_steps:
        return (step + 1) / cfg.warmup_steps
    progress = (step - cfg.warmup_steps) / max(1, cfg.schedule_steps - cfg.warmup_steps)
    return 0.5 * (1 + math.cos(math.pi * min(1.0, progress)))


def train(cfg: Config) -> nn.Module:
    """Train for cfg.max_steps steps and save the final model to out_dir/model.pt."""
    torch.manual_seed(cfg.seed)
    model = make_model()
    opt = torch.optim.AdamW(model.parameters(), lr=cfg.lr)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: lr_at(s, cfg))
    data_gen = torch.Generator().manual_seed(cfg.seed)
    loader = DataLoader(make_data(), batch_size=cfg.batch_size, shuffle=True, generator=data_gen)
    cfg.out_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = cfg.out_dir / "checkpoint.pt"
    step, skip, epoch_gen_state = 0, 0, data_gen.get_state()
    if ckpt_path.exists():
        ckpt = torch.load(ckpt_path, weights_only=False)
        model.load_state_dict(ckpt["model"])
        opt.load_state_dict(ckpt["opt"])
        sched.load_state_dict(ckpt["sched"])
        torch.set_rng_state(ckpt["rng"])
        step, skip, epoch_gen_state = ckpt["step"], ckpt["in_epoch"], ckpt["epoch_gen_state"]
    while step < cfg.max_steps:
        data_gen.set_state(epoch_gen_state)
        for i, (x, y) in enumerate(loader):
            if i < skip:
                continue
            if step >= cfg.max_steps:
                break
            model.train()
            loss = nn.functional.cross_entropy(model(x), y)
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            step += 1
            if step % cfg.save_every == 0:
                tmp = ckpt_path.with_suffix(".tmp")
                torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(),
                            "rng": torch.get_rng_state(), "step": step, "in_epoch": i + 1,
                            "epoch_gen_state": epoch_gen_state}, tmp)
                tmp.replace(ckpt_path)
        else:
            skip, epoch_gen_state = 0, data_gen.get_state()
    torch.save(model.state_dict(), cfg.out_dir / "model.pt")
    return model
