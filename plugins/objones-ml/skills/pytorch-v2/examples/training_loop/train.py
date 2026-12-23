"""A training loop, tested in test_train.py. Python 3.11, single process (not DDP).
Only CPU has been run: exact resume is claimed only there, and CUDA is untested."""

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
        batches = [order[i : i + cfg.batch_size] for i in range(0, len(order), cfg.batch_size)]
        del batches[: done * cfg.accum_batches]  # already trained on before the checkpoint
        # A private generator, so a new iterator leaves the global RNG (dropout) alone. It also
        # seeds any workers anew each epoch; resume does not cover random augmentation in them.
        loader = DataLoader(dataset, batch_sampler=batches, collate_fn=collate, generator=shuffle)
        micro_batches = iter(loader)
        while window := tuple(itertools.islice(micro_batches, cfg.accum_batches)):
            yield window
        epoch, done = epoch + 1, 0


def backward_window(model: nn.Module, window: Window, scaler: GradScaler, cfg: Config) -> None:
    # The loss is the mean per labelled token over the whole window: a mean of
    # per-batch means would over-weight the tokens in emptier batches.
    count = sum(int((labels != IGNORE).sum()) for _, labels in window)
    if count == 0:
        raise ValueError("accumulation window has no labelled tokens")
    device = next(model.parameters()).device
    dtype = getattr(torch, cfg.amp_dtype) if cfg.amp_dtype else None
    total = torch.zeros((), device=device)
    for tokens, labels in window:
        with torch.autocast(device.type, dtype=dtype, enabled=dtype is not None):
            loss = loss_sum(model(tokens.to(device)), labels.to(device)) / count
        scaler.scale(loss).backward()
        total += loss.detach()
    # fp16 would skip the step for this as if it were an overflow, and hide the bug.
    if not torch.isfinite(total):
        raise FloatingPointError(f"non-finite loss: {total.item()}")


def update(
    model: nn.Module, optimizer: Optimizer, scaler: GradScaler, window: Window, cfg: Config
) -> bool:
    """One optimizer step. False if the fp16 scaler skipped it because of an overflow."""
    model.train()
    optimizer.zero_grad()
    backward_window(model, window, scaler, cfg)
    scaler.unscale_(optimizer)  # or the clip threshold applies to scaled gradients
    # An occasional fp16 overflow is routine and scaler.step skips it. Otherwise it is a bug.
    clip_grad_norm_(
        model.parameters(), cfg.grad_norm_max, error_if_nonfinite=not scaler.is_enabled()
    )
    scale_before = scaler.get_scale()
    scaler.step(optimizer)
    scaler.update()
    if scaler.is_enabled() and scaler.get_scale() < 1:
        raise FloatingPointError(
            "fp16 gradients kept overflowing or were NaN with a finite loss (loss scale below 1); "
            "rerun with amp_dtype=None, which raises at the first bad gradient, or try bfloat16"
        )
    return scaler.get_scale() >= scale_before


@torch.inference_mode()
def evaluate(model: nn.Module, data: Rows, batch_size: int) -> float:
    device = next(model.parameters()).device
    was_training = model.training
    model.eval()
    total, count = 0.0, 0
    for start in range(0, len(data), batch_size):
        tokens, labels = collate(data[start : start + batch_size])
        total += loss_sum(model(tokens.to(device)), labels.to(device)).item()
        count += int((labels != IGNORE).sum())
    model.train(was_training)
    if not math.isfinite(total):
        raise FloatingPointError(f"non-finite validation loss: {total}")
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
    """Train or resume. Returns the model and the best {"loss", "model"} (None until evaluated)."""
    target = torch.device(device)
    torch.manual_seed(seed)
    model = Tagger(cfg).to(target)
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg.lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=cfg.updates_total)
    scaler = GradScaler(target.type, enabled=cfg.amp_dtype == "float16")
    parts = {"model": model, "optim": optimizer, "sched": scheduler, "scaler": scaler}
    # What a resume must not change. Only the sizes of the data sets: contents are not checked.
    run = asdict(cfg) | {"seed": seed, "device": target.type}
    run |= {"train_rows": len(data), "val_rows": len(val_data)}
    best = {"loss": math.inf, "model": None}  # this loss picks the weights: not a score to report
    step = 0
    if path.exists():
        state = torch.load(path, map_location="cpu", weights_only=True)
        if state["run"] != run:
            raise ValueError(f"checkpoint was written by another run: {state['run']}, now: {run}")
        for name, part in parts.items():
            part.load_state_dict(state[name])
        torch.set_rng_state(state["rng"])
        if target.type == "cuda":
            torch.cuda.set_rng_state(state["rng_cuda"], target)
        step, best = state["step"], state["best"]

    end = cfg.updates_total if stop_after is None else min(stop_after, cfg.updates_total)
    for window in itertools.islice(windows(cfg, data, seed, step), max(end - step, 0)):
        if update(model, optimizer, scaler, window, cfg):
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
    # last_epoch counts the updates that were applied, and is in the checkpoint: a count of 0
    # after the last update means nothing was ever trained, in this call or earlier.
    if step == cfg.updates_total and scheduler.last_epoch == 0:
        raise FloatingPointError("no update was applied: every fp16 step overflowed or was NaN")
    return model, best
