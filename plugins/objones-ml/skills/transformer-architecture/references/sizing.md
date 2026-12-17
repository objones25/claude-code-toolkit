# Sizing decisions: ranges, exceptions and evidence

Work through these in order, because each choice constrains the next. Get the
four constraints and run `scripts/config_budget.py` first, as `SKILL.md` says.
The shipping configs behind the ranges are in
`references/reference-configs.md`.

## The decisions

**1. Vocabulary.** 32k for English-only, 100k to 130k for multilingual or code,
up to 262k if following Gemma. Round to a multiple of 64. Check the embedding
share the budget script reports: above 25% you are building a lookup table with
a transformer attached, and either the vocab is too big or the model is too
small.

**2. `d_model` and `n_layers`.** These trade off at fixed parameters. The
observed aspect ratio `d_model / n_layers` runs 19 to 128 in the reference table,
and above a billion parameters it still spans 33 to 128: Llama and OLMo sit at
100-128, Qwen, Gemma and SmolLM at 55-90. Width is cheaper per FLOP (bigger GEMMs,
better tensor-core utilization, parallelizes across devices) and depth buys
serial computation. Both `d_model` and `d_ff` should be multiples of 128.

If a trained checkpoint exists, do not guess: run
`scripts/residual_probe.py --model <path>`. It reports, per block, the cosine
similarity between what the block received and what it returned, the relative
size of its write to the residual stream, and the stream's norm across depth.
Blocks in the last third with cosine above 0.995 and a relative write below
0.05 are close to identity functions, which is the concrete argument for moving
parameters from depth into width. Confirm with a matched-parameter val-loss run
before committing, because the probe is evidence, not proof.

**3. `head_dim` and `n_heads`.** `head_dim` is 128 almost everywhere above a
billion parameters, 64 below, 256 in the Gemma family. Pick `head_dim` first,
then `n_heads = d_model / head_dim`. Decoupling them is legal and deliberate
in Qwen3 and Gemma, but it means attention capacity no longer tracks backbone
width, so do it on purpose or not at all.

**4. `n_kv_heads`.** Mostly an inference decision, but not free in quality.
Compute the KV cache at your real serving batch and context, then pick the
group size that fits. The "~0.1 points" folklore comes from uptraining T5 and
scoring with ROUGE; DeepSeek-V2's from-scratch 7B ablation (1.33T tokens, layers
adjusted to match parameters) scored MMLU 45.2 for MHA, 41.2 for GQA-8 and 37.9
for MQA [DeepSeek-V2 App. D.1, Table 8], and MLA beat MHA with 4-14% of its cache
[Table 9]. If the cache budget is tight, MLA or sliding-window / hybrid layers are
alternatives to more aggressive grouping. 4x is modal; the range is 1x (OLMo 2 skips GQA entirely,
even at 13B) to 8x (Llama-3-70B). `n_heads` must be divisible by `n_kv_heads`.

**5. `d_ff`.** Start from `round_to_256( (2/3) * 4 * d_model )`, which holds
parameters fixed against a plain 4x MLP given SwiGLU's three matrices. At
`d_model = 4096` that gives 11008, which is Llama-2-7B's actual value. Shipping
models span 2.67x to 6.0x `d_model`, so this is a starting point.

**6. Context length and `rope_theta`.** Two strategies, and reading theta alone
misleads. Either train natively long with a large base (Llama 5e5, Qwen 1e6),
or keep 1e4 and add explicit scaling later (Mistral plus sliding window,
DeepSeek plus YaRN x40). A third pattern drops RoPE in the global layers and
gets local position from RoPE'd sliding-window or linear-attention layers (Cohere,
Kimi Linear); Qwen3.8-Next reports endless generation after post-training with
NoPE global layers, so the sources disagree (`references/papers/rope-to-nope.md`).
Do not use 1e4 with an 8k+ native context and no scaling plan.

**7. Tying.** Every model in the reference table with an embedding share above
21% ties. Below that, a plain size rule (tie under ~5B parameters) predicts 28 of
32 configs, better than a 10% share threshold (25 of 32). The exceptions are
family choices: Gemma ties at 9B and 12B (shares 9.9% and 8.5%), while OLMo2-1B
and Phi-3-mini untie. Follow the convention of the family you are copying.

**8. Everything else** has a default (below). Deviate only with a reason.

## Defaults that need a reason to change

| Choice | Default | Why |
|---|---|---|
| Normalization | RMSNorm, eps 1e-5 or 1e-6 | Same convergence, 7-9% faster in the paper's Transformer tests, fewer parameters |
| Placement | pre-norm | Trains without warmup; post-norm needs it |
| Position | RoPE | Relative distance exactly inside the QK dot product, zero parameters |
| MLP | SwiGLU, no bias | With GEGLU, best log-perplexity at matched parameters, and best on most (not all) fine-tuning tasks in Shazeer 2020 |
| Attention | GQA, FlashAttention | Cuts the cache 4x; costs quality from scratch (step 4). Candidate at 1B+: a per-head sigmoid output gate (`moe-and-attention-variants.md`) |
| Linear biases | none | Universal since Llama, outside Qwen2's QKV bias |
| Init | `N(0, 0.02)`, output projections scaled `1/sqrt(2*n_layers)` | Keeps residual variance flat with depth |
| Precision | bf16 compute, fp32 master and Adam state | 16 bytes per parameter |
| Optimizer | AdamW, betas (0.9, 0.95), grad clip 1.0, wd 0.1 excluding embeddings | Excluding embeddings cut OLMo 2's spike score from 0.16 to 0.092. Muon for 2D weights (AdamW for the rest) is a shipping alternative; refit the LR |
| Schedule | WSD, ~10% of steps in decay | Same quality as cosine without pre-committing a token budget |

Above roughly a billion parameters, add QK-norm (it does not fit MLA; use QK-clip there). Per head (Qwen3, Gemma 3) it
costs `2*head_dim` parameters per layer; over the full projection (OLMo 2, OLMoE)
it costs `n_heads*head_dim + n_kv_heads*head_dim`. Either is cheap insurance against the
attention logit growth that ends runs, but not the only one: DeepSeek-V3 reports
no irrecoverable spikes without mentioning QK-norm, and Qwen3.8-Next credits gated
residuals plus Muon. Pick one bound and say which. See `references/stability.md`.
