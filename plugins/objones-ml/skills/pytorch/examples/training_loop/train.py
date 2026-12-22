"""A training loop, tested in test_train.py. Python 3.12, one process on CPU or CUDA.
Under DDP also sum token counts over ranks, scale each rank's loss by the world size
and save each rank's RNG state."""

import copy
import itertools
import math
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, cast

import torch
from torch import Tensor, nn
from torch.amp import GradScaler
from torch.nn.functional import cross_entropy
from torch.nn.utils import clip_grad_norm_
from torch.optim import Optimizer
from torch.utils.data import DataLoader, Dataset

IGNORE = -100
Rows = Sequence[tuple[Tensor, Tensor]]  # (tokens, labels) of one sequence each
Batch = tuple[Tensor, Tensor]  # the same, padded to [batch, time]
Window = Sequence[Batch]  # the micro-batches of one optimizer update


@dataclass(frozen=True)
class Config:
    vocab_size: int = 32
    width: int = 32
    dropout: float = 0.1
    batch_size: int = 4
    accum_batches: int = 3
    updates_total: int = 40
    eval_every_updates: int = 2
    lr: float = 1e-2
    grad_norm_max: float = 1.0
    amp_dtype: str | None = None  # None, "bfloat16" or "float16"


class Tagger(nn.Module):
    def __init__(self, cfg: Config) -> None:
        super().__init__()
        self.embed = nn.Embedding(cfg.vocab_size, cfg.width)
        self.drop = nn.Dropout(cfg.dropout)
        self.head = nn.Linear(cfg.width, cfg.vocab_size)

    def forward(self, tokens: Tensor) -> Tensor:
        return self.head(self.drop(self.embed(tokens)))


def collate(rows: Rows) -> Batch:
    pad = nn.utils.rnn.pad_sequence
    tokens = pad([t for t, _ in rows], batch_first=True)
    return tokens, pad([y for _, y in rows], batch_first=True, padding_value=IGNORE)


def loss_sum(logits: Tensor, labels: Tensor) -> Tensor:
    return cross_entropy(logits.transpose(1, 2), labels, ignore_index=IGNORE, reduction="sum")


def windows(cfg: Config, data: Rows, seed: int, step: int) -> Iterator[Window]:
    """Yield the micro-batches of each optimizer update, starting at update `step`."""
    batches_per_epoch = math.ceil(len(data) / cfg.batch_size)
    epoch, done = divmod(step, math.ceil(batches_per_epoch / cfg.accum_batches))
    dataset = cast(Dataset, data)  # typing only: a list already works as a map-style dataset
    while True:
        # The order depends only on (seed, epoch), so a resume can rebuild it and skip ahead.
        shuffle = torch.Generator().manual_seed(seed * 100_003 + epoch)
        order = torch.randperm(len(data), generator=shuffle).tolist()
        batches = [list(b) for b in itertools.batched(order, cfg.batch_size)]
        del batches[: done * cfg.accum_batches]  # already trained on before the checkpoint
        # A private generator: a new iterator otherwise draws from the global RNG,
        # which would shift dropout in a resumed run.
        loader = DataLoader(
            dataset, batch_sampler=batches, collate_fn=collate, generator=torch.Generator()
        )
        yield from itertools.batched(loader, cfg.accum_batches)
        epoch, done = epoch + 1, 0


def backward_window(model: nn.Module, window: Window, scaler: GradScaler, cfg: Config) -> None:
    # The loss is the mean per labelled token over the whole window: a mean of
    # per-batch means would over-weight the tokens in emptier batches.
    count = sum(int((labels != IGNORE).sum()) for _, labels in window)
    if count == 0:
        raise ValueError("accumulation window has no labelled tokens")
    device = next(model.parameters()).device
    dtype = getattr(torch, cfg.amp_dtype) if cfg.amp_dtype else None
    for tokens, labels in window:
        with torch.autocast(device.type, dtype=dtype, enabled=dtype is not None):
            loss = loss_sum(model(tokens.to(device)), labels.to(device)) / count
        scaler.scale(loss).backward()


def update(
    model: nn.Module, optimizer: Optimizer, scaler: GradScaler, window: Window, cfg: Config
) -> None:
    model.train()
    optimizer.zero_grad()
    backward_window(model, window, scaler, cfg)
    scaler.unscale_(optimizer)  # or the clip threshold applies to scaled gradients
    # An fp16 overflow is routine and scaler.step skips it. Otherwise it is a bug.
    clip_grad_norm_(
        model.parameters(), cfg.grad_norm_max, error_if_nonfinite=not scaler.is_enabled()
    )
    scaler.step(optimizer)
    scaler.update()


@torch.inference_mode()
def evaluate(model: nn.Module, data: Rows, batch_size: int) -> float:
    device = next(model.parameters()).device
    was_training = model.training
    model.eval()
    total, count = 0.0, 0
    for tokens, labels in map(collate, itertools.batched(data, batch_size)):
        total += loss_sum(model(tokens.to(device)), labels.to(device)).item()
        count += int((labels != IGNORE).sum())
    model.train(was_training)
    return total / count


def snapshot(model: nn.Module) -> dict[str, Tensor]:
    # state_dict() holds the live tensors, so without a deep copy "best" follows training.
    return copy.deepcopy(model.state_dict())


def train(
    cfg: Config,
    data: Rows,
    val_data: Rows,
    path: Path,
    *,
    device: str,
    seed: int,
    stop_after: int | None = None,
) -> tuple[Tagger, dict[str, Any]]:
    """Train, or resume from `path`. Returns the model and the best {"loss", "model"}."""
    target = torch.device(device)
    torch.manual_seed(seed)
    model = Tagger(cfg).to(target)
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg.lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=cfg.updates_total)
    scaler = GradScaler(target.type, enabled=cfg.amp_dtype == "float16")
    parts = {"model": model, "optim": optimizer, "sched": scheduler, "scaler": scaler}
    run = asdict(cfg) | {"seed": seed}
    best = {"loss": math.inf, "model": None}
    step = 0
    if path.exists():
        state = torch.load(path, map_location="cpu", weights_only=True)
        if state["run"] != run:
            raise ValueError(f"checkpoint was written by {state['run']}, this run is {run}")
        for name, part in parts.items():
            part.load_state_dict(state[name])
        torch.set_rng_state(state["rng"])
        if target.type == "cuda":
            torch.cuda.set_rng_state(state["rng_cuda"], target)
        step, best = state["step"], state["best"]

    end = cfg.updates_total if stop_after is None else min(stop_after, cfg.updates_total)
    for window in itertools.islice(windows(cfg, data, seed, step), max(end - step, 0)):
        update(model, optimizer, scaler, window, cfg)
        scheduler.step()
        step += 1
        # Never evaluate because of `stop_after`: a resumed run must match.
        if step % cfg.eval_every_updates == 0 or step == cfg.updates_total:
            val_loss = evaluate(model, val_data, cfg.batch_size)
            if val_loss < best["loss"]:
                best = {"loss": val_loss, "model": snapshot(model)}
        state = {name: part.state_dict() for name, part in parts.items()}
        state |= {"step": step, "best": best, "run": run, "rng": torch.get_rng_state()}
        if target.type == "cuda":
            state["rng_cuda"] = torch.cuda.get_rng_state(target)
        # Write then rename: a crash mid-write leaves the previous checkpoint intact.
        partial = path.with_name(path.name + ".partial")
        torch.save(state, partial)  # after every update here; space these out for a real model
        partial.replace(path)
    return model, best
