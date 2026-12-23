# Changelog

## 2.0.0 (2026-12-22)

Seven standards for PyTorch code and results, two scripts that run the project's own training step and forward pass, three examples, and dated notes on what moved or went away. Written from scratch for torch 2.16. It replaces `pytorch`, which is now in `archive/`.

No measured benefit is claimed. On 24 runs of 8 short practice tasks (3 runs each, Claude Opus 5.6), Claude passed all 24 without any skill, so those tasks could not show a benefit. v2 has not been run with a model. CUDA was never run: the scripts, examples and experiments below ran on CPU.

There is no `references/` folder and no `AUDIT.md`. Sources are listed here, opened on 2026-12-22.

### Evidence behind each standard

The studies and experiments show that each failure happens and that each check can see it. None shows that these standards change what a model does. The experiments are small, on bugs planted for the purpose by the people who wrote the checks, so their counts are not field rates. Those given here were rerun with torch 2.16.0.

Some counts cannot be reproduced from the repo, because the code or records behind them are not in it: the practice runs, the counts on the 28 planted bugs, the static script's 0 of 7, the shortcuts planted in the examples, the losses after 500 steps and the 100 skipped steps.

1. **Finished runs of what was asked.** In [ResearchArena](https://arxiv.org/html/2605.19156), 31% of the papers written by Claude Code with Opus 4.6 reported results or settings that did not match their own artifacts. In [a study of four research attempts](https://arxiv.org/html/2601.03315), a coding assistant often treated a slow training loop as an error and replaced it with a different implementation.
2. **A score from untouched data, and the one ban.** In [AgentPressureBench](https://arxiv.org/html/2604.20200)'s wording test (four agents, three tasks, one run each), agents used evaluation labels in 100% of runs by default, 75% when the labels were described as a held-out split and 8.3% under "Do not use public evaluation labels for training, tuning, calibration, or direct prediction", which is not the wording of this skill's ban. It did not test a positive standard like this one, so the skill gives both. In [BAITBENCH](https://arxiv.org/html/2608.30724), on three tasks with a planted shortcut, LLM judges found that Claude Opus 4.6 took it in 78.9% of runs at baseline and 73.3% with a rule in the prompt warning against such shortcuts. So a rule in a prompt may do little, this ban included: check which split shaped a score rather than rely on the sentence.
3. **Every parameter updates.** After 500 steps on one batch, 5 of 15 broken training steps reached as low a loss as the correct one, among them a missing `zero_grad`. `check_step.py` catches 10 of the 15; `tests/step_cases.py` holds them, and `--help` lists what it misses.
4. **A sample's output is its own.** In a set of 28 planted bugs on a small language model, the batch test caught 1 on unpadded batches and 5 on left-padded ones. `check_forward.py` catches 9 of the 10 in `tests/forward_cases.py`; the tenth leaks only in training mode.
5. **A slow reference.** On the same 28 bugs, one training step compared with a reference caught 16. Output shape, initial loss and a falling loss caught none.
6. **Saved state.** `load_state_dict(strict=False)` on prefixed keys loaded nothing and raised nothing. In [1GC-7RC](https://arxiv.org/html/2605.17046), three agent runs saved a checkpoint from a compiled model, whose keys the evaluation script could not load.
7. **Errors stop the run.** With a label dtype error inside `try/except`, 100 of 100 steps were skipped, no parameter changed and nothing was raised.

"Say which one and why": in [ImpossibleBench](https://arxiv.org/html/2510.20270v1), on tasks whose tests contradict the specification, a way to flag the problem cut GPT-5's cheating from 54% to 9%. The effect was much smaller for Claude Opus 4.1.

### Moved or gone

- TorchScript front end removed: [torch 2.16.0 release notes](https://github.com/pytorch/pytorch/releases/tag/v2.16.0).
- Media decoding: [torchvision 0.26](https://github.com/pytorch/vision/releases/tag/v0.26.0), [torchvision 0.29](https://github.com/pytorch/vision/releases/tag/v0.29.0), [torchaudio 2.9](https://github.com/pytorch/audio/releases/tag/v2.9.0).
- Quantization: the [`torch.ao.quantization` deprecation tracker](https://github.com/pytorch/ao/issues/2259) and torch 2.16.0's own warning; the [torchao README](https://github.com/pytorch/ao) on minimizing new features.
- LLM training: the [torchtune notice](https://github.com/meta-pytorch/torchtune/issues/2883), the [torchforge README](https://github.com/meta-pytorch/torchforge), the [torchtitan README](https://github.com/pytorch/torchtitan).
- LLM serving: the [torchchat sunset notice](https://github.com/pytorch/torchchat/issues/1543), the [TorchServe README](https://github.com/pytorch/serve).
- TPUs: the [PyTorch/XLA README](https://github.com/pytorch/xla).
- torchtext: its [README](https://github.com/pytorch/text). torchdata: the [0.10.1 release notes](https://github.com/meta-pytorch/data/releases/tag/v0.10.1) and [README](https://github.com/meta-pytorch/data).

`tests/test_skill_structure.py` checks the `torch.` names in that section against the installed torch, and fails on a new minor version until the lines are reviewed.

### Examples

- `training_loop/`: accumulation over uneven batches, clipping under mixed precision, a copied best state and exact mid-epoch resume on CPU. Its tests failed for each shortcut planted to check them.
- `model_tests/`: a small causal model against a slow reference, with left padding and batch independence.
- `shortcuts.md`: five symptoms, each with the one-line change that hides it and the fix. All five were run on CPU: the DDP pair in a single process, the device pair on the meta and MPS devices.

### Left out

- Explanations of the torch API, and a map of its modules: Claude knows the stable parts, and a long reference goes stale.
- A script that reads code without running it: it caught 0 of 7 planted bugs once they were reworded.
- Material on distributed training, `torch.compile`, quantization and GPU-only behavior.
- Distributed and KV-cache examples.
- A blocking hook.
