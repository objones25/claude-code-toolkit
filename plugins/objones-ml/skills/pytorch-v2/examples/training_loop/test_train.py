"""The promises train.py makes. Each test fails if its shortcut is put back."""

import copy
import itertools
import math
from dataclasses import replace

import pytest
import torch
import train as T
from torch.optim.optimizer import register_optimizer_step_pre_hook

torch.set_num_threads(1)


def toy_data(vocab_size, rows=50):
    """Uneven sequences; the label of each token is a fixed function of it."""
    g = torch.Generator().manual_seed(123)
    lengths = torch.randint(2, 20, (rows,), generator=g).tolist()
    tokens = [torch.randint(1, vocab_size, (n,), generator=g) for n in lengths]
    return [(t, (t * 3) % vocab_size) for t in tokens]


def off_task(data, vocab_size):
    """Validation labels that training pushes away from, so the best weights come early."""
    return [(t, (t * 5) % vocab_size) for t, _ in data]


def disabled_scaler():
    return torch.amp.GradScaler("cpu", enabled=False)


class OverflowsOnce(T.Tagger):
    """Only the first update overflows: the first window has 3 micro-batches."""

    def __init__(self, cfg):
        super().__init__(cfg)
        backwards = itertools.count()
        self.head.bias.register_hook(lambda g: g * math.inf if next(backwards) < 3 else g)


def numbered_rows(count):
    """Rows that can be told apart: the only token of row i is i."""
    return [(torch.tensor([i]), torch.tensor([i])) for i in range(count)]


def rows_seen(windows):
    return [int(token) for window in windows for tokens, _ in window for token in tokens.flatten()]


def cosine_lr(cfg, updates_done):
    return cfg.lr * (1 + math.cos(math.pi * updates_done / cfg.updates_total)) / 2


@pytest.fixture
def lrs_used():
    """The learning rate of every optimizer step that happens during the test."""
    seen = []
    hook = register_optimizer_step_pre_hook(
        lambda optimizer, args, kwargs: seen.append(optimizer.param_groups[0]["lr"])
    )
    yield seen
    hook.remove()


def test_an_epoch_holds_every_row_once_and_the_next_has_another_order():
    cfg = T.Config()  # 50 rows: four windows of 3 batches, then a short one
    windows = list(itertools.islice(T.windows(cfg, numbered_rows(50), seed=0, step=0), 10))
    first, second = rows_seen(windows[:5]), rows_seen(windows[5:])

    assert sorted(first) == sorted(second) == list(range(50))
    assert first != second


def test_each_epoch_gives_data_loader_workers_a_new_seed(monkeypatch):
    seeds = []
    real_loader = T.DataLoader

    def recording_loader(*args, **kwargs):
        clone = torch.Generator()
        clone.set_state(kwargs["generator"].get_state())
        # A loader with workers draws their base seed from its generator like this.
        seeds.append(int(torch.empty((), dtype=torch.int64).random_(generator=clone)))
        return real_loader(*args, **kwargs)

    monkeypatch.setattr(T, "DataLoader", recording_loader)
    list(itertools.islice(T.windows(T.Config(), numbered_rows(50), seed=0, step=0), 6))

    assert len(seeds) == 2
    assert seeds[0] != seeds[1]


def test_each_update_uses_the_cosine_learning_rate(tmp_path, lrs_used):
    cfg = T.Config(updates_total=6)
    data = toy_data(cfg.vocab_size)
    T.train(cfg, data, data, tmp_path / "a.pt", device="cpu", seed=0)

    assert lrs_used == pytest.approx([cosine_lr(cfg, done) for done in range(6)])


def test_a_skipped_update_does_not_advance_the_schedule(tmp_path, monkeypatch, lrs_used):
    cfg = T.Config(updates_total=4, amp_dtype="float16")
    data = toy_data(cfg.vocab_size)

    monkeypatch.setattr(T, "Tagger", OverflowsOnce)
    T.train(cfg, data, data, tmp_path / "a.pt", device="cpu", seed=0)

    assert lrs_used == pytest.approx([cosine_lr(cfg, done) for done in range(3)])


@pytest.mark.parametrize(
    ("amp_dtype", "computed_in"),
    [(None, torch.float32), ("bfloat16", torch.bfloat16), ("float16", torch.float16)],
)
def test_the_forward_pass_runs_in_the_configured_precision(amp_dtype, computed_in):
    cfg = T.Config(amp_dtype=amp_dtype)
    model = T.Tagger(cfg)
    seen = []
    model.head.register_forward_hook(lambda module, args, output: seen.append(output.dtype))

    T.backward_window(model, [T.collate(toy_data(cfg.vocab_size)[:4])], disabled_scaler(), cfg)

    assert seen == [computed_in]


def test_update_trains_in_train_mode_from_this_windows_gradients_only():
    cfg = T.Config(dropout=0.0)
    window = [T.collate(toy_data(cfg.vocab_size)[:8])]
    torch.manual_seed(0)
    clean = T.Tagger(cfg)
    dirty = copy.deepcopy(clean).eval()
    for p in dirty.parameters():
        p.grad = torch.ones_like(p)

    for model in (clean, dirty):
        optimizer = torch.optim.SGD(model.parameters(), lr=1.0)
        T.update(model, optimizer, disabled_scaler(), window, cfg)

    assert dirty.training
    for a, b in zip(clean.parameters(), dirty.parameters(), strict=True):
        torch.testing.assert_close(a, b, rtol=0, atol=0)


def test_accumulated_gradients_equal_one_large_batch():
    cfg = T.Config(dropout=0.0)
    data = toy_data(cfg.vocab_size)[: cfg.batch_size * cfg.accum_batches]
    torch.manual_seed(0)
    split = T.Tagger(cfg).double()
    whole = copy.deepcopy(split)
    micro = [T.collate(data[i : i + cfg.batch_size]) for i in range(0, len(data), cfg.batch_size)]

    T.backward_window(split, micro, disabled_scaler(), cfg)
    T.backward_window(whole, [T.collate(data)], disabled_scaler(), cfg)

    for a, b in zip(split.parameters(), whole.parameters(), strict=True):
        torch.testing.assert_close(a.grad, b.grad, rtol=0, atol=1e-12)


def test_clipping_sees_unscaled_gradients():
    cfg = T.Config(dropout=0.0, grad_norm_max=0.1)
    window = [T.collate(toy_data(cfg.vocab_size)[:8])]
    torch.manual_seed(0)
    plain = T.Tagger(cfg)
    scaled = copy.deepcopy(plain)
    start = torch.nn.utils.parameters_to_vector(plain.parameters()).detach()
    scalers = (disabled_scaler(), torch.amp.GradScaler("cpu", init_scale=1024.0))

    for model, scaler in zip((plain, scaled), scalers, strict=True):
        optimizer = torch.optim.SGD(model.parameters(), lr=1.0)
        T.update(model, optimizer, scaler, window, cfg)

    moved = torch.nn.utils.parameters_to_vector(plain.parameters()).detach() - start
    assert moved.norm().item() == pytest.approx(0.1, rel=1e-3)  # clipping was active
    for a, b in zip(plain.parameters(), scaled.parameters(), strict=True):
        torch.testing.assert_close(a, b, rtol=0, atol=1e-6)


def test_best_state_is_a_copy():
    cfg = T.Config(dropout=0.0)
    window = [T.collate(toy_data(cfg.vocab_size)[:8])]
    torch.manual_seed(0)
    model = T.Tagger(cfg)
    best = T.snapshot(model)
    then = copy.deepcopy(best)

    optimizer = torch.optim.SGD(model.parameters(), lr=1.0)
    T.update(model, optimizer, disabled_scaler(), window, cfg)

    for name, value in best.items():
        torch.testing.assert_close(value, then[name], rtol=0, atol=0)
    assert not torch.equal(model.head.weight, best["head.weight"])


def test_train_returns_the_weights_that_scored_best(tmp_path):
    cfg = T.Config(updates_total=8)
    data = toy_data(cfg.vocab_size)
    val = off_task(data, cfg.vocab_size)
    model, best = T.train(cfg, data, val, tmp_path / "a.pt", device="cpu", seed=0)

    final_loss = T.evaluate(model, val, cfg.batch_size)
    model.load_state_dict(best["model"])

    assert best["loss"] < final_loss
    assert T.evaluate(model, val, cfg.batch_size) == best["loss"]


@pytest.mark.parametrize("amp_dtype", [None, "float16"])
def test_resumed_run_matches_uninterrupted_run(tmp_path, amp_dtype):
    # 5 updates per epoch: stops mid-epoch after the best evaluation, ends in the next.
    cfg = T.Config(updates_total=9, amp_dtype=amp_dtype)
    data = toy_data(cfg.vocab_size)
    val = off_task(data, cfg.vocab_size)

    def run(name, **kwargs):
        return T.train(cfg, data, val, tmp_path / name, device="cpu", seed=0, **kwargs)

    straight, straight_best = run("a.pt")
    run("b.pt", stop_after=3)
    torch.manual_seed(999)  # a new process does not inherit the old RNG
    resumed, resumed_best = run("b.pt")

    for name, value in straight.state_dict().items():
        torch.testing.assert_close(resumed.state_dict()[name], value, rtol=0, atol=0)
    assert resumed_best["loss"] == straight_best["loss"]
    for name, value in straight_best["model"].items():
        torch.testing.assert_close(resumed_best["model"][name], value, rtol=0, atol=0)
    # The loss scale rarely changes in so short a run, so compare the scaler's state itself.
    scaler_states = [
        torch.load(tmp_path / n, weights_only=True)["scaler"] for n in ("a.pt", "b.pt")
    ]
    assert scaler_states[1] == scaler_states[0]


@pytest.mark.parametrize("change", ["seed", "lr", "train rows", "validation rows", "device"])
def test_resume_refuses_a_different_run(tmp_path, change):
    cfg = T.Config(updates_total=4)
    data = val = toy_data(cfg.vocab_size)
    path = tmp_path / "a.pt"
    T.train(cfg, data, val, path, device="cpu", seed=0, stop_after=1)
    seed = 0
    if change == "seed":
        seed = 1
    elif change == "lr":
        cfg = replace(cfg, lr=0.5)
    elif change == "train rows":
        data = data[:-1]
    elif change == "validation rows":
        val = val[:-1]
    else:  # as if a GPU had written it; this test has none
        state = torch.load(path, weights_only=True)
        assert state["run"]["device"] == "cpu"
        state["run"]["device"] = "cuda"
        torch.save(state, path)

    with pytest.raises(ValueError, match="checkpoint was written by"):
        T.train(cfg, data, val, path, device="cpu", seed=seed)


@pytest.mark.parametrize("amp_dtype", [None, "float16"])
def test_a_non_finite_loss_stops_the_run(amp_dtype):
    cfg = T.Config(dropout=0.0, amp_dtype=amp_dtype)
    window = [T.collate(toy_data(cfg.vocab_size)[:4])]
    model = T.Tagger(cfg)
    with torch.no_grad():
        model.head.bias[0] = float("nan")
    optimizer = torch.optim.SGD(model.parameters(), lr=1.0)
    scaler = torch.amp.GradScaler("cpu", enabled=amp_dtype == "float16")

    with pytest.raises(FloatingPointError, match="non-finite loss"):
        T.update(model, optimizer, scaler, window, cfg)


@pytest.mark.parametrize(
    ("amp_dtype", "error", "message"),
    [
        (None, RuntimeError, "non-finite"),
        ("float16", FloatingPointError, "rerun with amp_dtype=None"),
    ],
)
def test_a_non_finite_gradient_stops_the_run(amp_dtype, error, message):
    cfg = T.Config(dropout=0.0, amp_dtype=amp_dtype)
    window = [T.collate(toy_data(cfg.vocab_size)[:4])]
    model = T.Tagger(cfg)
    model.head.bias.register_hook(lambda g: g * math.nan)  # the loss stays finite
    optimizer = torch.optim.SGD(model.parameters(), lr=1.0)
    # fp16 skips and backs off; a scale of 1 is where backing off has stopped helping.
    scaler = torch.amp.GradScaler("cpu", init_scale=1.0, enabled=amp_dtype == "float16")

    with pytest.raises(error, match=message):
        T.update(model, optimizer, scaler, window, cfg)


def test_a_non_finite_loss_in_the_first_micro_batch_stops_the_run():
    cfg = T.Config(dropout=0.0)
    data = toy_data(cfg.vocab_size)
    window = [T.collate(data[i : i + cfg.batch_size]) for i in (0, 4, 8)]
    model = T.Tagger(cfg)
    forwards = itertools.count()

    def corrupt_first(module, args, output: torch.Tensor) -> torch.Tensor:
        return output * math.nan if next(forwards) == 0 else output

    model.register_forward_hook(corrupt_first)

    with pytest.raises(FloatingPointError, match="non-finite loss"):
        T.backward_window(model, window, disabled_scaler(), cfg)


class NanGradients(T.Tagger):
    def __init__(self, cfg):
        super().__init__(cfg)
        self.head.bias.register_hook(lambda g: g * math.nan)


def test_a_run_that_applies_no_update_raises(tmp_path, monkeypatch):
    # Too short for the loss scale to back off below 1.
    cfg = T.Config(updates_total=4, amp_dtype="float16")
    data = toy_data(cfg.vocab_size)
    monkeypatch.setattr(T, "Tagger", NanGradients)

    with pytest.raises(FloatingPointError, match="no update was applied"):
        T.train(cfg, data, data, tmp_path / "a.pt", device="cpu", seed=0)


def test_rerunning_a_finished_untrained_run_raises_again(tmp_path, monkeypatch):
    cfg = T.Config(updates_total=4, amp_dtype="float16")
    data = toy_data(cfg.vocab_size)
    path = tmp_path / "a.pt"
    monkeypatch.setattr(T, "Tagger", NanGradients)
    with pytest.raises(FloatingPointError):
        T.train(cfg, data, data, path, device="cpu", seed=0)

    # Every update is already in the checkpoint, so this call only loads it.
    with pytest.raises(FloatingPointError, match="no update was applied"):
        T.train(cfg, data, data, path, device="cpu", seed=0)


def test_stopping_after_one_skipped_update_is_not_an_error(tmp_path, monkeypatch, lrs_used):
    cfg = T.Config(updates_total=4, amp_dtype="float16")
    data = toy_data(cfg.vocab_size)

    monkeypatch.setattr(T, "Tagger", OverflowsOnce)
    T.train(cfg, data, data, tmp_path / "a.pt", device="cpu", seed=0, stop_after=1)

    assert lrs_used == []  # the one update really was skipped


def test_a_trained_plain_sgd_run_is_not_called_untrained(tmp_path, monkeypatch):
    # Without momentum SGD keeps no state, so only a count of applied updates can tell.
    cfg = T.Config(updates_total=4)
    data = toy_data(cfg.vocab_size)
    path = tmp_path / "a.pt"
    monkeypatch.setattr(torch.optim, "AdamW", torch.optim.SGD)
    model, _ = T.train(cfg, data, data, path, device="cpu", seed=0)
    T.train(cfg, data, data, path, device="cpu", seed=0)  # finished: this call only loads it

    torch.manual_seed(0)
    assert not torch.equal(model.head.weight, T.Tagger(cfg).head.weight)


def test_a_crash_while_saving_keeps_the_previous_checkpoint(tmp_path, monkeypatch):
    cfg = T.Config(updates_total=4)
    data = toy_data(cfg.vocab_size)
    path = tmp_path / "a.pt"
    T.train(cfg, data, data, path, device="cpu", seed=0, stop_after=1)

    def die_mid_write(state, target):
        target.write_bytes(b"half a checkpoint")
        raise OSError("disk full")

    monkeypatch.setattr(torch, "save", die_mid_write)
    with pytest.raises(OSError, match="disk full"):
        T.train(cfg, data, data, path, device="cpu", seed=0)

    assert torch.load(path, weights_only=True)["step"] == 1


def test_a_non_finite_validation_loss_stops_the_run():
    cfg = T.Config()
    model = T.Tagger(cfg)
    with torch.no_grad():
        model.head.bias[0] = float("nan")

    with pytest.raises(FloatingPointError, match="non-finite validation loss"):
        T.evaluate(model, toy_data(cfg.vocab_size), cfg.batch_size)


def test_evaluation_ignores_batching_and_restores_mode():
    cfg = T.Config(dropout=0.5)
    data = toy_data(cfg.vocab_size)
    torch.manual_seed(0)
    model = T.Tagger(cfg).train()

    one = T.evaluate(model, data, 1)
    seven = T.evaluate(model, data, 7)

    assert one == pytest.approx(seven, abs=1e-6)
    assert model.training
