# Changelog

## 1.3.1, 2026-12-22

The description sends PyTorch questions to pytorch-v2, which replaced pytorch.

## 1.3.0, 2026-12-17: calling TRL, and fixes from a partial audit

Four reviewers each audited one area (TRL, post-training claims, architecture scripts, stability). Their serious findings were rechecked before anything changed. It was a partial audit: the DeepSeek-V2, V3 and MoE digests were not rechecked, nothing ran on a GPU, and the new evals have not been run against a model. One known gap: `--from-hf-config` can be off by about 0.1% for a config with `attention_bias` or `mlp_bias` set: it counts an MLP bias that Gemma 2 ignores, and misses some attention biases in DeepSeek-V2 and V3 (measured on small configs).

### Added

- `references/post-training.md`: "Calling TRL for SFT, DPO and GRPO", with the GRPO reward function's arguments, TRL's defaults against the paper's, settings for Dr. GRPO, DAPO and GSPO, and what each trainer logs. Its three code blocks were run as printed.
- `references/stability.md`: "Finding the source of a NaN".
- Four evals: a TRL reward function, GSPO's clip range, a refused config, a sudden NaN.

### Fixed in the scripts

| Problem | Fix |
|---|---|
| `spike_monitor.py` reported no problems after a NaN, gave wrong step numbers when cells were blank, and crashed on empty logs | non-finite values are reported first, rows keep their step, unreadable logs exit 2 |
| It missed loss that rose and stayed up, and misread resumed runs | loss-level check; a step going backwards is reported as a resume |
| It warned about attention logits only past 1e4, where published runs had already diverged | warns at 1,000 (`--logit-limit`) |
| It dropped loss rows that had no step and reported no problems; `global_step` and a spreadsheet's byte order mark hid the steps | a partly numbered log exits 2, trainers' step names are read, and a log with no steps says row numbers are used |
| `config_budget.py --preset llama3-8b --n-layers 4` ignored the flag and printed the full model | shape flags next to `--preset` or `--from-hf-config` exit 2 |
| `config_budget.py --from-hf-config` gave wrong totals for architectures it doesn't model (ERNIE 4.5 came out 85% low) | refuses any `model_type` it was not checked on |
| Activation memory was about 2.5 times too low, and logits were not counted | recounted, with a separate row for logits and loss |
| `reference_block.py --verify --impl` passed a RoPE with the wrong layout or direction, and an RMSNorm that squares in bf16 | two new checks |
| `post_training_losses.py` let Dr. GRPO and GSPO run with unsuitable defaults | `max_tokens` and `eps` are required; empty responses and groups of one raise |

### Corrected in the docs

| Was | Now |
|---|---|
| DPO LR 5 to 20 times below SFT | usually 6 to 40 times; start at 5e-7 to 1e-6 and sweep |
| beta 0.1 near-universal | for standard DPO; Tulu 3's length-normalized DPO uses 5 |
| Do not over-train SFT before DPO | evidence is mixed; compare after the next stage |
| k3 KL unbiased under the current policy | its value is; its gradient is that of the other KL direction |
| DAPO fixes GRPO's std bias | it keeps the group std; only Dr. GRPO drops it |
| NaN in bf16 is a norm-placement and init question | find the first bad tensor first |
| OLMo 2 found higher LRs better early on | adds that lower LRs overtook them later |
| Peri-LN measured activations past fp16 range | the paper has no such measurement |
| Interleaved RoPE is only in some from-scratch code | DeepSeek-V2 and V3 checkpoints use it |
| Example 01 fits 24 GB without checkpointing | it doesn't by the corrected estimate; it also shows what a slower card can train |

Muon's claimed savings now carry the counter-evidence. Two facts marked unread are settled: Cohere's QK-norm table and SmolLM3's NoPE layers.

## 1.2.2, 2026-12-14: shorter SKILL.md

`SKILL.md` was long enough that compaction could cut off its end. "What not to do" now comes right after the rules. The evidence behind the eight sizing decisions and the defaults table moved, unchanged, to the new `references/sizing.md`; `SKILL.md` keeps one line per decision.

The description is shorter too (500 characters at most), so that all installed skills fit the listing budget.

## 1.2.1, 2026-11-19: Pyright type fixes

No behavior change; `pyright transformer-architecture` went from 68 errors to 0 and the 182 tests still pass.

| Problem | Fix |
|---|---|
| `Config.n_kv_heads`, `head_dim` and `moe_d_ff` are `int | None` fields that `__post_init__` always resolves, so arithmetic on them was flagged | `assert ... is not None` where they are used |
| `register_buffer` attributes (`MoE.bias`, `Model.cos`, `Model.sin`) had no declared type | annotated as `torch.Tensor` |
| `.grad` and `Attention.sinks` read as optional in the self-checks | asserted non-None after `backward()` or construction |
| `importlib` spec could be None (`modern_blocks.py`, `tests/conftest.py`) | asserted; `reference_block.py --impl` now exits with a clear message instead of an `AttributeError` for a path that is not a loadable Python file |
| `residual_probe.py` hook buffer typed as a list of tuples but initialised with None | typed `list[tuple | None]` |

## 1.2.0, 2026-11-02: MoE, MLA and 2025-2026 components; audit fixes

Audit details, with the evidence for each fix, are in `AUDIT.md`.

### Fixed

| Problem | Fix |
|---|---|
| `olmo2-7b` preset off by 253,952 parameters (full-width QK-norm counted as per-head) | `qk_norm_scope`; exact |
| `--from-hf-config` dropped QK-norm (Qwen3-8B 9,216 short) | read from `model_type`; exact |
| `--verify --impl` passed an RMSNorm with eps added to the sqrt (NaN gradient on zero rows) | gradient check; detector covers both wrong placements |
| `--verify --impl` failed a reference-only property against the user's `repeat_kv` | skipped under `--impl` |
| GQA "~0.1 points" and "not a quality decision" | qualified with DeepSeek-V2's from-scratch ablation |
| WSD cooldown citation pointed at the wrong paper | 2405.18392 for the 20% result; 2508.01483 for cooldown shape |
| gpt-oss biases described as existing for the sinks | reworded per the model card |
| Optimizer consensus row out of date | Muon users listed; Muon section |
| `stability.md` cited an arXiv id missing from `sources.md` | registered; a structure test now fails on any such gap |

### Added

- `config_budget.py`: MoE, MLA, sinks, sliding-window KV, sandwich norms, active parameters under three conventions; 7 new presets; self-test checks 13 exact totals and 4 published active counts.
- Scripts: `modern_blocks.py`, `post_training_losses.py`, `spike_monitor.py`, each with tests.
- References: `moe-and-attention-variants.md`; RL section in `post-training.md`; Muon, gating, stress testing and new disagreements in `stability.md`; MoE rows in `reference-configs.md`; 16 paper digests in `references/papers/`; 27 new rows in `sources.md` with how each was checked.
- `examples/` (six worked answers, `buggy_port.py`), `assets/` (real configs, training log, two templates), `evals/evals.json` (16 cases).

### Changed

- SKILL.md: description covers MoE, MLA, Muon and GRPO-style RL; routing table; "Dense or MoE first" step; QK-norm presented as one bound among several; RL bullet; self-test excerpt from the current run.
- Verified against torch 2.15.0 and transformers 5.22.1 (was torch 2.13.0 / 2.14.1).

### Verification at release

| Check | Result |
|---|---|
| `python -m pytest tests` | 181 passed (was 38), machine not recorded; 182 passed on 2026-11-03 on macOS arm64, Python 3.13, after one added test |
| `config_budget.py --self-test` | 13 of 13 totals exact; 4 of 4 active claims matched |
| `reference_block.py --verify` | all checks passed; `--impl examples/buggy_port.py` fails exactly the 2 planted bugs |
| `modern_blocks.py --verify` | 34 of 34 checks passed (including 4 bug detectors) |
| `post_training_losses.py --verify` | 20 of 20 checks passed |
| Independent fact-check of new material | a separate agent re-read the cited papers and reran every script; 4 errors and 11 imprecisions found and fixed before release (Moonlight Table 6 pair, an activation figure attributed to the wrong model, gpt-oss window ratio, a figure number; gate variants, Kimi ablation scale, DeepSeek-V3 group routing and scaling factor, PPO library normalization, mixed active-count conventions, others); about 40 other claims confirmed |

## 1.1.0

Dense decoder-only sizing, reference block with property tests, residual probe, components, stability, post-training (SFT and DPO), reference configs, sources. Verified against torch 2.13.0 and 2.14.1.
