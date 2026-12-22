"""The promises train.py makes. Each test fails if its shortcut is put back."""

import copy
from dataclasses import replace

import pytest
import torch
import train as T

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


@pytest.mark.parametrize("change", [{"seed": 1}, {"lr": 0.5}])
def test_resume_refuses_a_different_run(tmp_path, change):
    cfg = T.Config(updates_total=4)
    data = toy_data(cfg.vocab_size)
    T.train(cfg, data, data, tmp_path / "a.pt", device="cpu", seed=0, stop_after=1)
    seed = change.pop("seed", 0)

    with pytest.raises(ValueError, match="checkpoint was written by"):
        T.train(replace(cfg, **change), data, data, tmp_path / "a.pt", device="cpu", seed=seed)


def test_a_non_finite_gradient_stops_the_run():
    cfg = T.Config(dropout=0.0)
    window = [T.collate(toy_data(cfg.vocab_size)[:4])]
    model = T.Tagger(cfg)
    with torch.no_grad():
        model.head.bias[0] = float("nan")
    optimizer = torch.optim.SGD(model.parameters(), lr=1.0)

    with pytest.raises(RuntimeError, match="non-finite"):
        T.update(model, optimizer, disabled_scaler(), window, cfg)


def test_evaluation_ignores_batching_and_restores_mode():
    cfg = T.Config(dropout=0.5)
    data = toy_data(cfg.vocab_size)
    torch.manual_seed(0)
    model = T.Tagger(cfg).train()

    one = T.evaluate(model, data, 1)
    seven = T.evaluate(model, data, 7)

    assert one == pytest.approx(seven, abs=1e-6)
    assert model.training
