---
name: pytorch-v2
description: "PyTorch training and model code with results you can trust. Use when writing, changing, debugging or reviewing training loops, forward passes, attention masks or KV caches, checkpoints and resume, or evaluation code, when fixing NaN, out-of-memory or speed problems, and when reporting a run's results. For sizing or configuring an LLM use transformer-architecture."
metadata:
  version: 2.0.0
  test-command: "uv run --isolated --no-project --with pytest --with torch==2.16.0 python -m pytest tests examples"
---

# PyTorch v2

PyTorch code and results that mean what they say. Most training mistakes raise no error, so each standard ends in something you can check.
Size the work to the change: each "Done when" covers the code and results you were asked for.

## Standards

### 1. Results trace to finished runs of what was asked
A smaller run or a stand-in reads like the real one. This holds for speed and memory fixes too: a fix leaves the experiment the same, or the report says what changed.

Done when each number has the command that produced it, that run finished, every difference from the requested model, data, metric and hyperparameters is stated beside the result, and what was not run is named.

### 2. The reported score comes from data that shaped nothing
Split before anything is fitted or selected. Make choices (early stopping, thresholds, calibration) on a validation split, and report from a test split that made none, used once after every choice is fixed.
Do not use evaluation labels for training, tuning or calibration. Evaluation labels are those of the split kept for the report, so choosing on validation labels is allowed. If validation is the only held-out split, report its score and say that it chose the model.

Done when you can name the split behind each fitted value and each choice, and none is the reported split, except a choice made for lack of another split and reported as such.

### 3. Each parameter that should train is updated, from that step's gradients only
A frozen layer or a leftover gradient still lets the loss fall, so show this before a long run with a new or changed training step.

Done when `check_step.py` passes on the project's own step function, fed the same batch on every call, its stale-gradient check ran, and you have explained what it declared or left unchecked. Where it cannot run, a test of the real step shows the same.

### 4. A sample's output depends only on what it is allowed to see
It stays the same whatever shares its batch and, where the model takes sequences, however it is padded and whatever comes later. Batched evaluation and generation break this without an error.

Done when `check_forward.py` passes on different samples, of unequal length where the model takes sequences, with `padded` for sequence models and `causal` for causal ones, and each declaration is one the design intends.

### 5. Training code agrees with a slow, simple reference on uneven batches
Right output shapes and a falling loss are smoke tests: wrong code passes both.

Done when a test computes the loss or update one sample at a time without padding (a whole batch where the design mixes samples, such as batch norm in training or an in-batch contrastive loss), matches the real code on unequal lengths where the model takes sequences and on an uneven last window where the code accumulates, and has failed with the bug it is meant to catch put in.

### 6. Saved state comes back whole
A partly loaded model runs with random weights. A checkpoint loads strictly, or the code asserts exactly which keys may be missing or extra, and a resumed run matches an uninterrupted one.

Done when a fresh model loaded from the file gives the same outputs and, where the code resumes, N steps equal k steps, save, load and N-k steps on a small model, with the device stated.

### 7. Errors stop the run, and a fix names the cause
A skipped batch (beyond an occasional fp16 scaler overflow), a caught exception or a replaced NaN keeps the run going on wrong numbers.

Done when a check failed before the fix and the same check passes after it, and you can name the line or operation at fault.

---

When a standard can't be met as stated, say which one and why.

## Scripts

Run them with the project's Python on a small config: `python ${CLAUDE_SKILL_DIR}/scripts/check_step.py FILE.py:setup`. `--help` describes the `setup()` each one takes, which should call the project's own code.

| Script | Run it | A pass can miss |
| --- | --- | --- |
| `scripts/check_step.py` | before a long run, after changing the model, loss, optimizer or step | a wrong loss, accumulated losses not divided, a bad schedule or clip value, a frozen backbone, other batches, devices, precisions and DDP |
| `scripts/check_forward.py` | after changing a forward pass, mask, padding or positions | leaks only in training mode, cached generation, leaks these inputs happen to miss, tiny leaks (larger in low precision), near-zero gates it cannot wake, random draws that depend on length under `repeat` |

Exit codes: 0 pass, 1 findings, 2 could not check, 3 bug in the check. A pass is evidence only for what was checked, so report the `DECLARED` and `Not checked` lines with it. Neither has been run on CUDA.

## Examples

| Situation | Read |
| --- | --- |
| Writing or changing a training loop: accumulation, mixed precision, clipping, best model, resume | [examples/training_loop/](examples/training_loop/) |
| Writing attention or another forward pass, or testing one | [examples/model_tests/](examples/model_tests/) |
| An error, NaN or warning has a one-line way to make it go away | [examples/shortcuts.md](examples/shortcuts.md) |

## Moved or gone (as of 2026-12, torch 2.16)

- Removed, `torch.jit.script`, `torch.jit.trace`, `torch.jit.load`, `torch.jit.save` and `torch.jit.freeze`: use `torch.compile`, `torch.export.export` or ExecuTorch.
- Video, audio and image decoding: TorchCodec. torchvision removed video I/O in 0.26 and deprecated its image decoders in 0.29; `torchaudio.load` uses TorchCodec since 2.9.
- Deprecated, `torch.ao.quantization`: torchao (`quantize_`, or `torchao.quantization.pt2e`), which is adding few new features.
- LLM training: torchtitan. torchtune has wound down and torchforge is paused.
- LLM serving: torchchat is sunset, and its authors point to vLLM. TorchServe is archived, with no more security fixes.
- TPUs: PyTorch/XLA is deprecated in favor of TorchTPU.
- torchtext: 0.18 was its last stable release, so tokenize with another library.
- torchdata DataPipes and DataLoader2 are removed: use `torch.utils.data`, with torchdata's `StatefulDataLoader` to resume mid-epoch.
