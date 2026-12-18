# Audit, 2026-12-17 (second run)

Version audited: 1.3.0. Audit report: `audits/pytorch/2026-12-17-2.md` in this repository
(gitignored, kept locally). It checked only text that no earlier audit had checked: 180 of
1913 inventoried items (9%), all in text written by the 1.3.0 fixes. 153 confirmed, 2 wrong,
1 stale, and 24 disputed after a 3-round blind review. In 7 of the disputed items, auditor
and reviewer agreed the claim was wrong and disagreed only about the evidence. The other
1733 items were not checked in this run and are not vouched for here.

## Errors fixed in 1.3.1

| Items | File | Was | Now |
|---|---|---|---|
| I-P2-0042 | `00` | both changed defaults "reported by `verify_api.py` on 2.16.0" | reported when it runs on 2.15.0 or earlier; on 2.16.0 it prints no drift |
| I-L-0007 | `00` | the CuTeDSL backend, GEMM and RMSNorm, is not new in 2.13 | the GEMM code is in 2.12.1; the Quack-based RMSNorm kernel is new in 2.13 |
| I-P2-0058 | `00` | PyTorchKR page is a partial translation through Core Features | a translation of the whole blog |
| I-W4-R1-01 | `04` | RetinaNet defaults to L1 | `retinanet_resnet50_fpn` uses L1, `retinanet_resnet50_fpn_v2` GIoU |
| I-P2-0098 | `04` | Muon 1.4x at 0.1B | Muon 1.3x; 1.4x is the best of the matrix-based optimizers |
| I-P3-0026 | `09` | 1e-6 in "the Hugging Face config" | the llama-7b config; llama-65b has 1e-5 |
| I-P4-0041 | `13` | torch.compile 1.24x to 1.91x in the PyTorch 2 paper | that range is the HuggingFace suite; other suites reach 2.77x |
| I-P4-0039, I-P4-0040 | `13` | bf16 about 2x over TF32; 42% less transformer memory | up to 2x (A100 peak ratio); about 40% for a large block on CPU |
| I-W5-R1-06, I-P4-0048, I-P4-0049 | `14` | grouping makes int4 usable at all; the causes of the decode shortfall as fact; prefill barely benefits | GPTQ's ungrouped 4-bit is within 0.25 perplexity at 175B; causes marked as likely; prefill can be about 10% slower (LLMC) |
| I-P1-0117, I-P1-0118, I-W5-R1-07 | `sources.md` | LinearCrossEntropyOptions saves 16x and 5x to 21x, shapes unrecorded | the earlier figures could not be reproduced; four recorded shapes give 2.5x to 5.2x |
| I-P4-0070, I-P1-0048 | `16` | first compile 3.5 to 4.6 s, one run on 2.15.0 | 3.2 to 6.1 s over repeated runs on 2.15.0 and 2.16.0 |
| I-L-0004, I-L-0005 | `SKILL.md` | quantization examples last run on 2.15.0; tests check "every claim" | they run on 2.16.0; tests check the claims they pin |
| suggestion | `SKILL.md`, `11` | `strict=False` default dated 2.13 to 2.15 (or 2.16) | `False` from 2.8.0 on, `True` on 2.7.1 and earlier, by introspection |

`AUDIT.md`'s 1.3.0 table below says decode is bandwidth-bound for "single-stream decode only"
(I-P1-0043). That is too narrow: small batches are memory-bound too. The table is a dated
record and is left as written; `14-quantization.md` does not repeat the error.

## Known, not fixed

- Disputed items not listed above were disputes about evidence quality (a vendor source, a
  quote that was a table caption) where both sides agreed the claim holds.
- Nothing was run on CUDA or NCCL.
- One round-3 reviewer saw the auditor's verdict for I-P4-0039 by opening a worker script.
- The fixes above were not re-audited by a fresh reviewer; the test runs in `CHANGELOG.md`
  are their evidence.

# Audit, 2026-12-17

Version audited: 1.2.5. Audit report: `audits/pytorch/2026-12-17.md` in this repository
(gitignored, kept locally). It checked 438 of 1702 inventoried items (26%), chosen for
hallucination risk (citations, numbers, empirical claims) and for torch 2.16.0, released
the same day: 362 confirmed, 33 wrong, 9 stale, 28 disputed after a 3-round blind review,
6 could not be verified. No cited paper was invented. The other 1264 items were not
checked and are not vouched for here.

The test `test_shipped_references_have_no_doc_findings` failed under `uv run --isolated`
because uv installed torch 2.16.0, whose defaults differ from the 2.15 references. It passes
on torch 2.15.0, which a run without `--isolated` picks up from the repository's `.venv`.
The repository's test command now pins torch.

## Errors fixed in 1.3.0

| Items | File | Was | Now |
|---|---|---|---|
| I-A-0232, I-E-0052, I-X5-002 | `01`, `verify_api.py` | `GradScaler` device default `'cuda'` | `None` on 2.16 |
| I-C-0208 | `11` | TorchScript is legacy | removed in 2.16 |
| I-C-0323 | `13` | `with_modules` default `False` | `None` on 2.16 |
| I-A-0186, I-C-0307, I-D-0260, I-L-013 | `00`, `12`, example 04 | `nccl-legacy` and `TORCH_DIST_USE_NCCL2=0` go away "next release"; `nccl-lazy` makes every communicator lazily | both removed in 2.16; only point-to-point communicators are lazy unless `lazy_init` is set |
| I-A-0034 | `SKILL.md` | `LinearCrossEntropyOptions` changed in 2.15 | changed in 2.14 only |
| I-A-0163, I-A-0163b | `00` | 2.13 added the CuTeDSL backend and torchcomms | announced in 2.13; the code is already in 2.12 |
| I-A-0189 | `00` | allowing `_rebuild_njt` loads a nested checkpoint | jagged needs `NestedTensor` too; strided needs `_rebuild_nested_tensor` |
| I-A-0174c, I-N-0067 | `00`, example 04 | `verify_api.py` output claims | what it reports on 2.13.0 and 2.14.1; it covers only pinned names |
| I-D-0211 | example 01 | the head does no better than the baseline | 1.3212 against 1.3750: slightly better |
| I-A-0288, I-C-0433 | `02`, `14` | dead docs links | working links |
| I-B-0099 | `04` | excluding norm gains from decay is untested | OLMoE tested it; including them was slightly better |
| I-B-0104, I-B-0104c | `04` | SGD generalizes better on CNNs; needs more tuning | the studies conflict; compare on the task |
| I-B-0117 | `04` | smooth L1 is the default for box regression | per detector: RetinaNet L1, FCOS GIoU |
| I-B-0178 | `06` | `CUBLAS_WORKSPACE_CONFIG` is required | required through 2.9; the check was removed in 2.10 |
| R3-1700, I-L-014, I-L-015, I-B-0202c, I-B-0200b | `06` | TensorBoard built in; prune when trials are cheap; LR range test details | needs the `tensorboard` package; pruning pays when trials are long; Smith's linear and fastai's exponential ramp |
| I-N-0082 | `07` | Tinker is 20-100x | about 10x |
| I-B-0293 | `08` | ImageNet mean/std for every torchvision model | not all (EfficientNet_V2_L uses 0.5) |
| I-C-0039, I-C-0039c, I-N-0084 | `09` | dense patterns favor SDPA; in-place `score_mod` always raises | the SDPA statement is about MPS; raises only with `fullgraph=True` |
| I-C-0018, I-C-0048 | `09` | LLaMA-1 eps 1e-6 | attributed to its `params.json`; the code default is 1e-5 |
| I-C-0113, I-C-0113b, I-C-0113c, I-C-0134, I-C-0140c | `10` | fp16 NaN only under AMP, fixed by GradScaler; "most NaNs"; norm 1e3 is exploding | plain fp16 overflows too, GradScaler skips the step; a list of causes; healthy models can exceed 1e3 |
| I-C-0201, I-C-0217 | `11` | TorchTitan order; compile 1.3-2x | TorchTitan v0.2.0; the PyTorch 2 paper's 1.24x to 1.91x |
| I-C-0271 | `12` | ZeRO bf16 layout | fp16, as in the paper |
| I-C-0322, I-C-0322b, I-C-0322c, I-C-0346, I-C-0360 | `13` | trace-reading rules; MFU thresholds; bf16 up to 2x | gaps mean launch overhead; intensity decides memory- vs compute-bound; published MFU figures; 2x is against TF32 |
| I-C-0377, I-C-0398, I-C-0410, I-C-0429b | `14` | inference nearly always bandwidth-bound; float8 needs Hopper; int4 quarters decode time; QLoRA is the standard | single-stream decode only; compute capability 8.9+; 1.14x to 1.95x measured; what QLoRA showed |
| I-D-0113b, I-D-0130, I-D-0162, I-D-0173 | `16` | plain-attribute tensor learns less; `allclose` ignores dtype; first compile 18 s | trains the same but is left out of `state_dict`; raises on dtype mismatch; 3.5 to 4.6 s |
| I-L-007 to I-L-011 | `01`, `09`, `14`, `16` | "Related" links promising content the target lacks | dropped or redirected |
| I-A-0291, I-A-0297, I-A-0306, I-N-0093b, I-N-0093c, I-A-0211, I-A-0213 | `sources.md`, `00` | what each source says or how it was read | corrected per source |

## Known, not fixed

- 28 items stayed disputed. Most were narrowed above; I-L-016 and I-L-017 (the
  `test_diagnose.py` tests do what their names say) were left as they are, because the
  dispute was about bundling, not correctness.
- Claims about NCCL, CUDA kernels and GPU speedups rest on release notes and papers; nothing
  was run on a GPU.
- torchao facts were not re-checked on torch 2.16.
- The fixes above were not re-audited by a fresh reviewer; the test runs in `CHANGELOG.md`
  are their evidence.

# Audit, 2026-11-16

Version audited: 1.2.1. Audit report (read-only fact-check by the `audit-skill` skill, risk
scope): `audits/pytorch/2026-11-16.md` in this repository (gitignored, kept locally). It
checked 162 of 1547 inventoried items (10%): 132 confirmed, 18 wrong, 12 disputed after a
3-round blind review. The other 1385 items were not checked and are not vouched for here.

## Errors fixed in 1.2.2

| Item | Claim | Evidence | Fix |
|---|---|---|---|
| I-E-0019 | `diagnose.py`'s label-smoothing floor | took classes from `out.shape[-1]`, so `(N, C, d1)` logits got the wrong floor (0.1985 instead of 0.8507 at C=200) and a memorized batch was called "stuck" | classes from dim 1; regression test |
| I-R1-0002 | overfit thresholds and the no-trainable guard were tested | `mutate_check`: 12 of 46 `overfit` mutants killed | thresholds moved into `judge()`, 14 boundary cases, a frozen-model test; `judge` 15/15 mutants killed |
| I-R1-0003 | `memory_budget.py` bf16 branch and `muon_split` were tested | 6 bf16 and 2 `muon_split` mutants survived | three tests for the pure-bf16 layout and the embedding / non-2-D split |
| I-A-0157, I-B-0089, I-C-0366 | linear cross entropy chunks the vocab and cuts memory ~4x | the chunked path processes the batch dimension, and the default `options=None` saves nothing (6.11 vs 6.18 GB on CPU); only `LinearCrossEntropyOptions()` cuts it (0.38 GB) | `00`, `04`, `13` say chunking is opt-in, the `04` example passes `options`, the ~4x is attributed to the release blog as not reproduced; pinned in `tests/test_claims.py` |
| I-B-0137 | `torch.load("x.safetensors")` needs no extra library | it calls `safetensors.torch.load_file`; without the package it raises `RuntimeError` | `00`, `05` corrected; pinned |
| I-B-0165, I-D-0258 | allowing `_rebuild_njt` loads a nested checkpoint on 2.15 | still fails, naming `NestedTensor`; strided nested tensors need `torch._utils._rebuild_nested_tensor` | `05` and example 04 corrected; pinned |
| I-B-0037 | `nn.RMSNorm(eps=None)` uses the input dtype's epsilon | fp16 and bf16 use `torch.finfo(torch.float32).eps` (docstring and run) | `03` and the linter message corrected; pinned for three dtypes |
| I-B-0221 | DenseNet's `classifier` is a `Sequential` | it is a `Linear`; `classifier[-1]` raises `TypeError` | `07` corrected; pinned |
| I-B-0017 | LSTM/GRU documented args list | skipped `bias`, the 4th positional argument | `bias=True` added; pass `batch_first` by keyword |
| I-A-0008 | AdamW's `weight_decay` as a default that moved | 0.01 on 1.13 through 2.15 | example removed from `SKILL.md` |
| I-A-0017, I-A-0069 | `--docs` resolves every / ~190 names | 217 distinct names, and only the listed prefixes | `SKILL.md` names the prefixes; this file corrected |
| I-C-0103 | `diagnose.py ... --model file.py:factory` | no such flag; a positional file with `make_model()`/`make_batch()` | `10` corrected |
| I-C-0138 | deprecated collectives warn as `UserWarning` | `FutureWarning` on 2.13/2.14, silent on 2.15 | `10` corrected; the unverified SDPA-fallback part removed |
| I-C-0408, I-C-0409 | bf16 7B "needs two 80 GiB cards"; decoding "about 2 FLOPs per byte" | 13.0 GiB fits one card; one multiply-add per 2-byte weight is 1 FLOP/byte | `14` corrected |
| I-D-0111 | the `once_differentiable` sentence is in `Function.backward`'s docstring | it is in `FunctionCtx.save_for_backward`'s | `15` corrected |
| I-E-0057 | 2.14 added `preserve_rng_state` | 2.13.0 already accepted it through `**kwargs` | `verify_api.py` note corrected |
| I-B-0228, I-B-0235, I-B-0237, I-C-0059 | LoRA works because the change is low rank; LoRA learning rate; forgetting; RMSNorm "ablations found" | Hu et al. hypothesize; Biderman et al. find full fine-tuning changes 10-100x higher rank and a task-dependent forgetting tradeoff; Zhang and Sennrich hypothesize, with no ablation | `07`, `09` reworded to what the papers say; Biderman et al. cited for the LoRA LR |
| I-C-0044 | `score_mod` must not return an alias | the release notes say this for `mask_mod`; an aliasing `score_mod` compiled fine | `09` narrowed |
| I-D-0246 | example 04 header | the script prints a torchvision line, and the macOS wheel has no `+cpu` tag | header matches the script |
| I-R1-0008, I-R1-0009, I-A-0069 | claims in this file | see the corrections marked 2026-11-16 below | corrected in place |

## Known, not fixed

- `tests/test_ddp_template.py`'s disjoint-shards test checks only that the two ranks' sample
  sums add up, which is necessary but does not prove disjointness. Strengthening it means
  changing what `assets/ddp_template.py` prints, an asset users copy; left for a later change.
- The fixes above were not re-audited by a fresh reviewer; the tests listed are their evidence.

# Audit, 2026-11-02

Previous version: 1.1.0 (verified against torch 2.13.0 and re-checked on 2.14.1). SKILL.md,
15 reference files, 2 scripts, 1 asset, 32 tests; no evals, examples, AUDIT, CHANGELOG,
sources file, or structural tests. Its 32 tests still passed on torch 2.15.0, and its
`verify_api.py` reported 4 drifted signatures there (3 known from 2.14, plus DDP's new
`lazy_bucket_allocation`).

## Errors found in the previous version

| Claim | Evidence | Fix |
|---|---|---|
| "`torch.accelerator` gains `initial_seed`, `get_rng_state`, `get_rng_state_all`" (2.14 table) | `torch.accelerator.initial_seed` is an `AttributeError` on 2.14.1 and 2.15.0; the functions are in `torch.accelerator.random`, and they raise `RuntimeError` when no accelerator is present | path and the raise documented in `00` and `01`; pinned in `verify_api.py` PRESENCE (both the real path and the absent one) |
| "`@dynamic_spec` / `ShapesSpec` ... prefer it over per-call `Dim` dicts", listed next to `torch.export` | `torch.export.dynamic_spec` does not exist on 2.14.1 or 2.15.0; both live in `torch.fx.experimental.dynamic_spec` | location stated in `00` and `11`; pinned absent in PRESENCE |
| `RandomErasing` "needs a **float** tensor - place after `ToDtype`" (`08`, three places) | `v2.RandomErasing(p=1.0)` erased a uint8 image without error on torchvision 0.29.2 | reworded: works on either; placing it after `ToDtype` is a convention about fill units |
| Muon's 1-D parameters "stay on AdamW in a separate param group" (`04`) | `torch.optim.Muon([1-D param])` raises `ValueError: Muon only supports 2D parameters`; a param group inside Muon would raise. It must be a separate `AdamW` optimizer | rewritten; the `ValueError` is in the `10` symptom table and in an eval |
| "Muon (in `torch.optim` as of 2.13)" | no 2.13 install was available to confirm the version it arrived in (corrected 2026-11-16: torch 2.13.0 installs from PyPI and has `torch.optim.Muon`, as does 2.12.1, so the original wording was true) | now "present in 2.12.1 through 2.15.0" |
| Signature tables omitted parameters the skill's own `verify_api.py` listed: `AdamW` without `differentiable`, `SGD` without `maximize` and `differentiable`, `F.linear_cross_entropy` without `options`, `BatchNorm2d` without `track_running_stats` | `inspect.signature` on 2.14.1 and 2.15.0 | tables completed; `verify_api.py --docs` now checks table rows against the install |
| `nn.LSTM` / `nn.GRU` row presented as an introspected signature | the Python signature is `(*args, **kwargs)`; `inspect` cannot read the documented parameters | row says so |
| `checkpoint(use_reentrant=...)`: "`None` - must be passed explicitly" | omitting it warns and falls back to the reentrant path on 2.13 through 2.15; the 2.14 docs say "In version 2.9 we will raise an exception", which 2.15.0 does not do | rewritten as the docs-versus-code disagreement, following the code |
| Python 3.15 wheels: "`torch.compile` unsupported there" | true for 2.13; the 2.15 release notes say `torch.compile` works on 3.15 | qualified |
| Fused optimizer devices "cuda, cpu, mps, xpu, hpu, mtia" | `_get_fused_kernels_supported_devices()` on 2.15.0 also returns `privateuseone` | updated with the call that produced it |

## Gaps found

- No version newer than 2.14: torch 2.15.0 (released 2026-10-28) changed the `nccl` backend,
  FSDP2's gradient dtype, the profiler's CUPTI monitor name, `torch.compiler.precompile`, and
  the `weights_only` allowlist, and dropped Python 3.10. None of it was in the skill.
- Three walkthroughs did not exercise the API they document: `08` did the transform math by
  hand without calling `transforms.v2`, and `12` and `14` were arithmetic only.
- The debugging protocol ("overfit one batch first") had no tool; nothing ran a user's model
  and named the failing layer.
- Nothing checked user code for the non-negotiables the skill lists.
- No coverage of custom `autograd.Function`, `torch.library.custom_op`, `torch.func`, hooks, or
  of testing PyTorch code.
- No multi-process test of distributed code; the DDP skeleton was never run.
- `verify_api.py` checked only its own pinned tables, not the reference text, so a wrong
  default typed into a reference could not be caught.
- No evals, worked examples, sources file, AUDIT, CHANGELOG, or structural tests.

## Added

- `scripts/lint_pytorch.py`: stdlib AST linter with 24 codes; every code has a triggering and
  a near-miss test (133 tests). Its runtime claims (set-of-params `FutureWarning`, checkpoint
  warning, deprecated AMP names, `batch_first` and `eps` defaults) were reproduced on 2.15.0
  and 2.14.1 (corrected 2026-11-16: the set-of-params `FutureWarning` is 2.15 only; 2.14.1
  accepts a set silently).
- `scripts/diagnose.py`: `overfit`, `grads`, `nan` on any file defining `make_model()` and
  `make_batch()`. It classifies all five planted-bug models in `examples/models/` correctly,
  including a stray `.detach()` that the linter cannot see.
- `scripts/memory_budget.py`: per-rank weights, gradients and optimizer state for DDP or FSDP2;
  `--measure` takes a real optimizer step and matches the formula exactly for AdamW, Adam, SGD
  with momentum, Muon (with AdamW for 1-D params and embeddings), and Adafactor, including
  conv weights and frozen layers (after the fact-check fixes below).
- `scripts/verify_api.py`: rebased on 2.15.0; 68 defaults, 20 presence checks, 39 full
  signatures; `--docs` resolves the API names in `references/` (corrected 2026-11-16: 217 distinct names
  with a `torch.`, `nn.`, `F.`, `v2.`, `dist.`, `dcp.`, `torchvision.` or `torchao.` prefix, not
  ~190, and `optim.`/`Tensor.` shorthand is not resolved) and checks signature claims;
  `--json`; known-change notes so a 2.14 user sees which drift is expected.
- `assets/ddp_template.py` (DDP or FSDP2 under `torchrun`, runs on CPU gloo; the test launches 2
  ranks and checks identical replicas and disjoint shards), `assets/test_model_template.py` and
  `assets/conftest_torch.py` (10 tests a user copies next to a model; the suite plants six bugs
  and checks each is caught).
- `references/15-custom-ops-autograd.md`, `references/16-testing-pytorch-code.md`,
  `references/sources.md`; a "What changed in 2.15" section in `00`; 2.15 material in `01`,
  `04`, `05`, `09`, `10`, `11`, `12`, `13`; real API walkthroughs in `08`, `12` and `14`.
- `examples/`: six worked answers with real output, five planted-bug models, a buggy script.
- `evals/evals.json` (17 cases); `tests/test_skill_structure.py`.
- Tests: 32 to 376 on torch 2.15.0 (375 pass, 1 skip, machine not recorded; see `CHANGELOG.md` for later results by machine); on 2.14.1, 372 pass and 4 skip
  (torchao walkthrough, the 2.15-only docs scan, and two 2.15-only claims).

## How things were checked

- **inspect**: every signature and default in the references and in `verify_api.py` was read
  with `inspect.signature` on installed torch 2.15.0 and 2.14.1; behavior that a signature does
  not show was read from source (`torch/optim/_muon.py` `_adjust_lr`, `torch/amp/grad_scaler.py`
  for the MPS path) or reproduced by running it. `verify_api.py --docs` reports no findings on
  2.15.0.
- **Context7**: PyTorch 2.14 docs for `torch.utils.checkpoint` and `torch.optim.Muon`, and the
  torchao docs (config table, int4 packing by device). Two disagreements with the code were
  found and resolved in favor of the code (`references/sources.md`).
- **Firecrawl**: the v2.15.0 GitHub release notes, read with direct quotes for the FSDP2
  `reduce_dtype`, DCP stride, nested-tensor `weights_only` and `torch.foreach` entries. This
  second reading corrected a summary taken from a first WebFetch pass, which had left the
  direction of the FSDP2 change ambiguous: on 2.15, fp32 parameters with `param_dtype=bf16`
  reduce in fp32, not bf16. The Firecrawl connection to the user's computer dropped several
  times; the official pytorch.org 2.15 blog page timed out and was not read.
- **WebFetch / WebSearch**: the dev-discuss 2.15 key-dates post (release date) and the
  PyTorchKR summary of the 2.15 blog, as corroboration; CPython gh-84559 for the Python 3.14
  `forkserver` default.
- Every walkthrough, script and template was executed on both versions by the test suite.
- An independent fact-check pass by a separate agent that had not written the material
  (results below).

## Independent fact-check

A separate agent that had not written the material re-read the 2.15 release notes, reran
every example command, introspected the cited APIs on both versions, and tried to make
each script give a wrong answer. It found 14 errors and 20 imprecisions or nits in this
version's new material. All were fixed; each fix was re-run.

| Finding | Fix |
|---|---|
| The renamed collectives were said to emit `FutureWarning`; on 2.15.0 they are silent aliases (release notes: "Stop emitting a `FutureWarning`") | stated per version; pinned in `tests/test_claims.py` for 2.14 and 2.15 |
| `get_rng_state_all` said to raise without an accelerator; it returns `[]` | corrected; pinned |
| `torch.accelerator.max_memory_allocated(device=None)`: the parameter is positional-only `device_index` | corrected; `verify_api.py --docs` now catches this class of error |
| `07`: "autograd still backpropagates through frozen early layers": backward; a frozen prefix records no graph | rewritten |
| Example 04: "all nine are additions"; `torch.compiler.precompile` stopped being callable and `CuspyConfig` replaces names without alias | 7 additions, 2 breaking changes (`precompile` reproduced on both versions); nested-tensor `weights_only` and nccl device binding added |
| `11`: higher-order-op mutation "since 2.15 ... a graph break otherwise"; `torch.cond` already raised on 2.14.1 | rewritten with FlexAttention `score_mod` as the 2.15 change |
| `verify_api.py --docs` missed a two-keyword misquote (`AdamW(params, lr=0.001, weight_decay=0)`) and unknown keywords in spans it read as usage examples | unknown keywords always reported (unless the callable takes `**kwargs`); defaults compared when at least half of two or more comparable keywords match; docstring lists the remaining blind spots; four regression tests |
| `verify_api.py`: `"torchao".startswith("torch")` produced false "unresolved" lines when torchao is absent; missing attributes reported as `ModuleNotFoundError` | exact package roots; `AttributeError` reported as such |
| `memory_budget.py`: Adafactor formula wrong for tensors with 3 or more dims; `--measure` dropped 1-element moment tensors; frozen parameters counted for gradients and state; Muon split sent embeddings to Muon | all four fixed; 13 edge-case tests (conv, 1-element bias, frozen layer, embedding plus head, each for three optimizers) |
| `diagnose.py overfit`: false "stuck" under label smoothing; false "memorized" for a network that only learned the target mean | label-smoothing floor computed, `--floor` for other cases, constant-prediction baseline required; three regression tests |
| `lint_pytorch.py`: `ASSIGN_BEFORE_SUPER` flagged `self.half = math.ceil(d / 2)` at error severity; `DISCARDED_TO` flagged `inputs = tokenizer(...); inputs.to(device)` | narrowed to `torch.nn.*` and local module classes; a name assigned from a non-torch call is unknown; regression rows |

Imprecisions fixed: `ddp.finalize_backward()` needs `require_manual_backward_finalization`
(pinned); the rewritten `nccl` binds to `device_id` and ignores `set_device`;
`get_backend_impl` wording and `nccl-lazy`; the FSDP2 communication-volume formula now
depends on dtype; the FSDP2 `reduce_dtype` change is now marked reproduced (re-run here:
bf16 reduce-scatter on 2.14.1, fp32 on 2.15.0, bf16 on 2.15.0 with `reduce_dtype` set);
`param_dtype_override_fn` is keyword-only; the overfit claim is qualified for label
smoothing; `diagnose.py`'s documented `--lr` matched to its default; `check_env.py` now
reports `is_bf16_supported()` and says `torch.compile` presence is not a test compile;
float `(B,)` targets raise rather than switching to soft targets; the checkpoint warning
history; the `shapes_spec` and `preserve_rng_state` claims now cite the pinned 2.13.0
signature list; the nested-tensor global is named; `.view()` errors only on incompatible
strides; Muon's third `adjust_lr_fn`; the transport API is private; `antialias` is
already the default; a log-uniform weight-decay range cannot include 0; the
double-softmax floor has other possible causes; ZeRO, DTensor and MFU defined at first use.

## Not verified

- Anything needing CUDA, MPS or multiple GPUs: the rewritten NCCL backend, FSDP2's 2.15
  gradient dtype in practice, attention backend selection, fp16 `GradScaler` on MPS, int4 CUDA
  kernels, CUDA graphs. These come from release notes and docs and are marked "not run here".
- Speed and memory figures quoted from release blogs.
- The papers and vendor posts listed as "carried" in `references/sources.md` were not re-read.
