---
name: transformer-architecture
description: "Design, size, implement and debug decoder-only transformer LLMs. Use when choosing a config or optimizer, computing parameters, FLOPs, KV cache or VRAM, writing or fixing RoPE, GQA, MLA or KV-cache code, or setting up pretraining, SFT, DPO or GRPO. Triggers: \"how big should I make this\", \"should this be an MoE\", \"why is my loss spiking\", \"garbage after the first token\", \"why do my GRPO answers keep getting longer\". Not for prompting or calling an LLM, or PyTorch outside a transformer (pytorch-v2)."
compatibility: Scripts need Python 3.10+ and torch (tested on 2.15.0, CPU; 249 tests passed on 2026-12-16 on macOS arm64; torch.optim.Muon checked on 2.15). The TRL snippets were run on trl 1.20.0 (CPU). residual_probe.py --model also needs transformers. Run pytest from the skill root to re-check scripts, presets and the claims tied to the reference table.
metadata:
  version: 1.3.0
  verified-against: "torch 2.15.0, transformers 5.27.1, trl 1.20.0"
  test-command: "uv run --no-project --with torch --with transformers --with pytest python -m pytest tests -q"
---

# Transformer architecture

Two jobs. **Sizing**: given constraints, pick a config and defend it with
arithmetic. **Implementation**: write or repair the blocks, and catch the bugs
that pass every shape check.

Both have the same failure mode, which is confident hand-waving. Parameter
counts estimated in prose are wrong often enough to matter, and RoPE bugs
survive review because the tensors are the right shape. So: compute the numbers
with the scripts, and verify the code with the property tests. The reasoning
matters, but it goes on top of real output, not instead of it.

## Rules

1. Every number comes from a script run, a config file, or a located source
   (`[DeepSeek-V2 App. D.1]`, `[OLMo 2 §3.2]`). Parameter counts are never estimated
   in prose. `[inference]` marks synthesis no source states.
2. Library facts (torch, transformers, PyTorch's Muon) come from the installed
   package (`inspect.signature`, `inspect.getsource`) or current docs, not memory.
   This version was checked against torch 2.15.0, transformers 5.27.1 and trl 1.20.0.
3. When sources disagree, say so and say which one you follow; the known
   disagreements are listed at the end of `references/stability.md`. Lab papers
   benchmarking their own models are self-reports; prefer single-variable
   ablations inside a paper over cross-lab headline comparisons.

## What not to do

Do not estimate parameter counts in prose. Run the script.

Do not recommend a config without the inference constraint. GQA group count and
often depth are decided by the KV cache at the real serving batch and context,
and a config chosen without that number is a guess.

Do not compare MoE "active parameters" across labs without converting: Qwen
counts both embedding tables, gpt-oss counts only the unembedding.
`config_budget.py --self-test` prints all three conventions.

Do not copy Llama's ratios down to 100M parameters. Small models diverge
sharply from large ones: aspect ratios drop to 19-45, embedding share rises
past 25%, tying becomes mandatory, and tokens-per-parameter runs into the tens
of thousands rather than 20.

Do not present Chinchilla's 20 tokens per parameter as the target. It optimizes
training cost. Everything small ships deliberately overtrained because
inference cost dominates: Qwen3-0.6B ran 60,000 tokens per parameter.

Do not assert the folklore. Three things that sound authoritative have no
primary source: the 1e-3 update-ratio rule, dead attention heads as an early
instability signal, and the empirical case for excluding norms from weight
decay. `references/sources.md` lists what is and is not supported.

## What is here

```
scripts/config_budget.py        params (total and active), FLOPs, KV cache, VRAM, validation;
                                dense, MoE, MLA, sliding window; 13 presets exact to the checkpoint
scripts/reference_block.py      canonical RMSNorm/RoPE/GQA/SwiGLU/cache + property tests, --impl
scripts/modern_blocks.py        gated attention, sinks, sliding window, MoE routing, MLA, Muon
scripts/post_training_losses.py DPO/IPO/SimPO, GRPO/Dr. GRPO/DAPO/GSPO, with property tests
scripts/spike_monitor.py        spike score, grad-norm growth, attention-logit flags from a log
scripts/residual_probe.py       per-block residual-stream analysis (wider vs deeper)
```

| Read | When |
|---|---|
| `references/sizing.md` | the eight config decisions with their evidence, and the defaults table |
| `references/components.md` | the dense block: what each piece is, why it won, the bug it invites |
| `references/moe-and-attention-variants.md` | MoE routing and balancing, MLA, gated attention, sinks, sliding/hybrid layers, Muon |
| `references/reference-configs.md` | ~35 shipping configs (dense and MoE), ratios, consensus vs spread |
| `references/stability.md` | symptom-to-cause table, init, norms, LR, optimizers, what to log |
| `references/post-training.md` | SFT, DPO and variants, GRPO-family RL: recipes, failure modes, evaluation |
| `references/sources.md` | which paper supports which claim, and how it was checked |
| `references/papers/README.md` | 16 digests of 2024-2026 papers with located claims (MoE, MLA, hybrids, gating, Muon, RL) |

Read only the file for the part you are working on. `examples/` has six worked
answers with real script output (`examples/README.md`); `assets/` has an
architecture write-up template, a run plan, and real `config.json` files;
`evals/evals.json` is the regression set.

## Sizing a model

### Get the four constraints first

Almost every config question is underdetermined until you have these. Ask if
they are missing, or state your assumption and move.

| Constraint | Why it binds |
|---|---|
| Training compute or wall-clock budget | Sets total parameters times tokens. Everything downstream is a split of this. |
| Inference target: batch, context, latency, VRAM | Sets the KV cache budget, which is what actually decides GQA groups and often decides depth. |
| Token budget available | With compute, fixes the params/tokens split. A fixed dataset caps useful model size. |
| Vocabulary and languages | Sets vocab size, which for a small model is most of the parameters. |

If the person is training on one GPU for a weekend, that is the binding
constraint and it should drive the answer, not a scaled-down copy of Llama.

### Then run the budget

Do this before writing any prose about the config. Hand-estimating parameters
is where the wrong answers come from.

```bash
python scripts/config_budget.py --d-model 1024 --n-layers 24 --n-heads 16 \
    --n-kv-heads 4 --d-ff 2752 --vocab 32000 --seq-len 2048 --tie \
    --tokens 10e9 --show-work
```

It prints the parameter breakdown by component, derived ratios against the
shipping consensus, FLOPs per token, KV cache per token and at batch, optimizer
and activation memory, GPU-hours, the Chinchilla comparison, and a validator
that flags anything outside the observed range. `--show-work` prints the
arithmetic so it can be checked by hand. `--preset <name>` loads a real model
for comparison; `--from-hf-config` reads a `config.json`. It refuses architectures
it was not checked on. If it refuses, count on PyTorch's meta device or read the Hub's
safetensors total; don't force the numbers through. Vision towers and
multi-token-prediction layers are not counted, and the output says so.

The self-test reproduces 13 checkpoint totals exactly (dense, MoE and MLA; the tests
cover the other two presets), and checks each lab's published active count against three counting
conventions. Excerpt:

```
$ python scripts/config_budget.py --self-test
preset                      computed          published     delta
llama3-8b              8,030,261,248      8,030,261,248   0.000% ok
olmo2-7b               7,298,617,344      7,298,617,344   0.000% ok
qwen3-30b-a3b         30,532,122,624     30,532,122,624   0.000% ok
gpt-oss-20b           20,914,757,184     20,914,757,184   0.000% ok
```

### Dense or MoE first

Total parameters set memory, checkpoint size and optimizer state; active
parameters set FLOPs per token. An MoE is cheaper per token, not per byte: Qwen3-30B-A3B
needs 63% of Qwen3-8B's training FLOPs per token and 3.7x its memory
(`examples/03-moe-or-dense.md`). Choose MoE when FLOPs bind and memory is pooled
across devices; then the routing and balancing choices are in
`references/moe-and-attention-variants.md`. Everything below applies to the
attention and dense parts of either.

### Decide in this order

Each choice constrains the next, so the order is not arbitrary.

```
budget ──► vocab ──► d_model, n_layers ──► head_dim, n_heads ──► n_kv_heads
                          │                                          │
                          └──► d_ff ◄────────────────────────────────┘
                                 │
       context length, rope_theta ┴──► tying ──► norm, activation, init
```

Open `references/sizing.md` before you set any of these. It has the observed
range, the exceptions and the evidence for each one.

1. **Vocabulary**: 32k for English only, 100k to 130k for multilingual or code.
2. **`d_model` and `n_layers`**: trade off at fixed parameters. If a trained
   checkpoint exists, run `scripts/residual_probe.py` on it instead of guessing.
3. **`head_dim`, then `n_heads`**: 128 above a billion parameters, 64 below.
4. **`n_kv_heads`**: from the KV cache at the real serving batch and context.
   Grouping costs quality when training from scratch.
5. **`d_ff`**: start from `round_to_256( (2/3) * 4 * d_model )`.
6. **Context and `rope_theta`**: a large base, or 1e4 with a scaling plan.
7. **Tying**: follow the family you are copying.
8. **Everything else** has a default in the same file. Deviate only with a reason.

### Then check the answer

Compare the config against `references/reference-configs.md`. A config inside
the observed spread needs no defense. One outside it needs a reason you can say
out loud, and "it seemed reasonable" is not one.

## Implementing or fixing a component

`scripts/reference_block.py` is the canonical implementation and the test
suite. After porting anything into your own code, run the property tests
against your version:

```bash
python scripts/reference_block.py --verify   # RoPE relative-distance, GQA layout,
                                             # cache == full forward, causality, init,
                                             # QK-norm, z-loss, and 6 bug detectors;
                                             # RoPE is also held to HF Llama's layout
python scripts/reference_block.py --verify --impl my_impl.py   # same tests on YOUR
                                             # apply_rope / repeat_kv / RMSNorm
python scripts/reference_block.py --shapes   # every tensor shape on one toy example
python scripts/reference_block.py --bug gqa-repeat   # explain one failure mode
```

The bugs worth knowing before you write the code, because every one of them
produces correctly-shaped tensors and a model that trains:

| Bug | Symptom |
|---|---|
| RoPE applied before splitting heads | Rotation straddles head boundaries. Loss a few percent worse, blamed on data. |
| Interleaved vs halves RoPE pairing mismatch | Trains fine from scratch, silently incompatible with any external checkpoint. |
| `x.repeat()` instead of expand-reshape in `repeat_kv` | Exactly a query-head permutation, so from-scratch training is unharmed. Breaks checkpoint interop, `enable_gqa=True`, and fused kernels, and wastes activation memory. Say this precisely; calling it a quality bug is wrong. |
| `is_causal=True` during incremental decode | Length-1 query against length-t keys attends only to token 0. Prefill perfect, generation garbage. |
| RMSNorm eps outside the sqrt, or squaring in bf16 | On an all-zero row, `x*rsqrt(ms)+eps` is NaN in the forward pass; `x/(sqrt(ms)+eps)` is finite forward but NaN in the backward pass, so forward-only tests miss it. bf16 squaring adds zero-mean error of up to ~0.2% to the norm per site; upcast first. |
| `d_ff = 4*d_model` with a gated MLP | Silently 50% more MLP parameters than intended. |
| Rotating keys on the way out of the cache, or `cos[:T]` with a cache | Positions restart at 0 every decode step. |
| Tying, then calling `self.apply(init_fn)` | The shared tensor is drawn twice; registration order decides which draw survives. |
| `pad_token == eos_token` with padding masked | Model never learns to stop. |

Two of these are the reason the table says "silently": the GQA layout and the
RoPE pairing both train perfectly well and only fail at a boundary. When
reporting a bug, say which kind it is. A reviewer who calls a relabelling a
quality regression has cost the reader a day.

For MoE layers, MLA, gated attention, sinks and sliding windows,
`scripts/modern_blocks.py --verify` tests its own reference versions (sparse dispatch against a dense
oracle, absorbed MLA decode against the full forward, bias-based balancing, and
four bug detectors: `--bug moe-bias-in-weights`, `mla-rope-on-latent`,
`moe-topk-renorm-mismatch`, `sink-added-to-logits`). It has no `--impl`, so copy the
test you need into your own suite. DeepSeek-V2/V3 checkpoints use interleaved RoPE,
unlike Llama's. Test decode against forward
for every attention variant you port; training never exercises the decode path.

`references/components.md` has the reasoning behind each component, the
equations with every symbol defined, and the ablation numbers that justify the
choice.

## When training goes wrong

Go to the symptom table at the top of `references/stability.md` rather than
guessing. The common ones:

- **Loss flat at `ln(vocab)`.** Nothing is learning. Check gradient flow, tying,
  and LR before anything else. `reference_block.py --verify` includes a
  gradient-flow check you can adapt.
- **Spikes that recover.** Usually a batch interacting with parameter state,
  not bad data alone. PaLM's mitigation is to restart 100 steps back and skip
  200 to 500 batches.
- **Spikes that do not recover.** Suspect attention logit growth. Act when the max
  logit climbs past about 1,000; in Wortsman et al. every run above 1e4 had diverged.
  QK-norm (QK-clip for MLA), logit softcapping, or a lower LR.
- **NaN.** Find the first bad step, then the first bad tensor, before naming a cause:
  a batch with no labels, a fully masked row, norm eps, or runaway growth. Steps in
  `references/stability.md`, "Finding the source of a NaN".
- **Garbage after the first generated token.** The KV cache causal mask.

Log the leading indicators, not just loss and grad norm, which are both late.
Chameleon found final-layer output-norm growth strongly correlated with later
divergence, in mixed-modal runs that diverged as late as 20-30% into training.
`scripts/spike_monitor.py <log>` reads a CSV or JSONL log and reports NaNs, OLMo 2's
spike score (values 7 sigma from the rolling mean of the previous 1,000), loss that
rose and stayed up, slow grad-norm growth, attention logits past 1,000, and
output-norm growth. It knows the columns `loss`, `grad_norm`, `max_attn_logit` and
`output_norm`, and says which of them it checked. Early in a
run use `--window 200`: the default window still contains the loss decay and
misses real spikes (`examples/04-loss-spike-triage.md`).

## SFT, DPO and RL

`references/post-training.md` has the recipes, and how to call TRL's SFT, DPO and GRPO
trainers, including what a GRPO reward function receives; `scripts/post_training_losses.py`
implements each loss next to the property that distinguishes it. The things that
come up every time:

- **DPO learning rates are usually 6 to 40 times lower than SFT** for the same model.
  Tulu 3 8B: 5e-6 and 5e-7. Start at 5e-7 to 1e-6 and sweep.
- **`beta = 0.1`** is the usual start for standard DPO. Length-normalized DPO needs a
  larger one (Tulu 3 uses 5).
- **Choose the SFT length by the score after the next stage.** Zephyr found 1 SFT
  epoch then 3 DPO epochs optimal; later preprints are mixed. Skipping SFT entirely
  gave MT-Bench 4.76 versus 7.00.
- **Log both raw logprobs, not just the margin.** The chosen response's
  log-probability routinely falls during DPO while the margin looks healthy.
  This is likelihood displacement and it has driven a safety-tuned model's
  refusal rate from 74% to 33%.

- **GRPO's loss normalization is a design choice, not a detail.** Averaging each
  response's tokens by its own length makes long wrong answers cheap (length grows,
  accuracy does not); dividing advantages by the group std over-weights near-solved
  prompts. Dr. GRPO changes both; DAPO changes the first and keeps the std; GSPO moves the ratio to the sequence level
  for MoE stability. Check what your library does: TRL's GRPO defaults to DAPO's loss (`examples/05-grpo-answers-getting-longer.md`).

Preference tuning does not add knowledge. Factual errors point to the SFT data.

## Presenting the answer

Lead with the config table, then the budget table with real numbers from the
script, then the reasoning. Not the reverse.

Name the two or three choices that are actually load-bearing and say what would
change them. Most of a config is convention; a few numbers carry the design.

Show the arithmetic a reader might want to check (`--show-work`).

Keep the numbers consistent across the whole answer. If tokens-per-parameter
appears in two places, both must be for the same config, and both must match
what the script printed.

Say when something is genuinely unsettled. `d_ff/d_model` has no consensus
value, AdamW epsilon spans seven orders of magnitude in the literature, and
Gemma reversed its own attention-stability choice between generations. Stating
a contested number as settled is worse than saying it is contested.

Cite the paper for the claim, not the field. `references/sources.md` maps
claims to sources. When a number came from a config file rather than a paper,
say so.

## Extend this skill

1. A new paper: digest it in `references/papers/` with located claims, a notation
   table and a "disagreements" section; add a row to `references/papers/README.md`
   and to `references/sources.md` (with how it was checked); link it from the
   reference file whose advice it changes.
2. A new shipping model: add its `config.json` to `assets/hf-configs/`, check its
   total three ways (safetensors `total_size`, meta-device instantiation,
   `config_budget.py --from-hf-config`), and add a preset plus a
   `PUBLISHED_TOTALS` entry only when all three agree.
3. A new component: implement it in `scripts/modern_blocks.py` with a property
   test and, if it has a silent failure mode, a bug detector and `--bug` text.
4. Log the change in `CHANGELOG.md` and add an eval to `evals/evals.json` when a
   new kind of question shows up. `tests/test_skill_structure.py` fails on
   broken paths, unregistered arXiv ids, untested scripts and em dashes.
