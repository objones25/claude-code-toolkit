# Post-training: SFT, preference tuning, and RL

The base model predicts likely continuations. SFT makes it respond to
instructions. Preference tuning changes how it responds. Each stage answers a
question the previous one structurally cannot.

| Stage | Signal | What it can express |
|---|---|---|
| Pretraining | next token over a corpus | what text looks like |
| SFT | next token over curated (prompt, response) pairs | "produce this" |
| Preference tuning | pairwise (chosen, rejected) | "produce this, not that" |

SFT has no way to say "do not generate that." It can only demonstrate. That is
the structural reason preference tuning is a separate stage rather than more
SFT data, and it is worth stating in exactly those terms when justifying the
pipeline.

Preference tuning does not add knowledge. If the model is factually wrong, the
SFT data is wrong. Reaching for DPO to fix facts is a category error.

## Contents

- [SFT](#sft)
- [DPO: the derivation](#dpo-the-derivation)
- [DPO hyperparameters](#dpo-hyperparameters)
- [DPO failure modes](#dpo-failure-modes)
- [Variants](#variants)
- [RL with verifiable rewards](#rl-with-verifiable-rewards-grpo-and-its-fixes)
- [Calling TRL](#calling-trl-for-sft-dpo-and-grpo)
- [Evaluation](#evaluation)
- [Ordering](#ordering-and-the-reference-model)

## SFT

**Loss masking.** Standard practice is to zero the loss on prompt tokens and
train only on the completion. Llama 2: "we utilize an autoregressive objective
and zero-out the loss on tokens from the user prompt." TRL's `SFTConfig` does
this by default only for prompt-completion datasets (`completion_only_loss`); for
chat `messages` datasets set `assistant_only_loss=True`. TRL swaps in a training
template for common models (Qwen2.5 and Qwen3 checked); other chat templates need
`{% generation %}` markers around the assistant spans.

It is not as settled as it looks. Huerta-Enochian and Ko ran a controlled study
and found a statistically significant negative quadratic relationship between
prompt-loss-weight and performance on *short-completion* data: a small non-zero
weight (0.01 to 0.5) beat both full masking and full weighting. On
long-completion data, which is what modern chat SFT is, the relationship is
weak and masking is fine. So: mask by default for chat data, and if your
completions are short (classification-style, multiple choice), try a small
prompt weight before assuming masking is optimal.

**Packing.** Concatenating short examples to fill the sequence avoids wasting
compute on padding. The risk is attention
leaking across unrelated documents. The fix is a block-diagonal document mask
so each token attends only within its own example. Llama 3 does this at
pretraining too and calls it "important" for long-context continued
pretraining. TRL's `packing=True` defaults to `packing_strategy='bfd'`, which gives
each document its own position ids: logits matched the unpacked document to 1.5e-7
with both `sdpa` and `eager` attention. `'wrapped'` cuts through documents and does
leak (logits moved by 0.3 to 0.5 on the same test). `bfd` truncates a document longer
than `max_length`; `bfd_split` splits it.

**The EOS bug.** If `pad_token == eos_token` and padding is masked from the
loss, every EOS in the batch gets masked, so the model is never trained to emit
EOS at the end of a response. Symptom: the fine-tuned model never stops, and
rambles into hallucinated follow-up turns. Fix: use a distinct pad token, or a
dedicated end-of-turn token. LIMA introduced an explicit EOT token for exactly
this reason, "to avoid conflation with any other meaning that the pretrained
model may have imbued into the preexisting EOS token." The bug lives in collators
that build labels by comparing `input_ids` with `pad_token_id`. TRL 1.20.0's SFT
collator doesn't do that: with pad equal to EOS, the real EOS was still trained. Its
`eos_token` setting covers the neighbouring case, a base tokenizer whose EOS is not
the chat template's end-of-turn token (for Qwen2.5 base, `eos_token="<|im_end|>"`).

**How much data.** LIMA got a 65B model to be judged equal-or-better than GPT-4
in 43% of a 300-prompt study using 1000 curated examples and no RLHF, and
argued for the Superficial Alignment Hypothesis: knowledge comes from
pretraining, alignment selects a format. Its own ablations show the result is
about quality and diversity, not quantity.

Real recipes use much more. Llama 2 stopped at 27,540 annotations and reports
"SFT annotations in the order of tens of thousands was enough." Tulu 3's mix has
939K prompts, and OLMo 2's two have 866K and 939K. This tension is unresolved: LIMA's result holds for its
specific setup, and revealed practice across every major open recipe is
inconsistent with 1000 examples being enough for a general-purpose assistant.

**Hyperparameters.**

| Source | LR | Batch | Epochs | Notes |
|---|---|---|---|---|
| Llama 2 | 2e-5 cosine, wd 0.1 | 64 | 2 | seq 4096, full FT |
| Llama 3 405B | 1e-5 | | | |
| Zephyr | 2e-5 cosine, 10% warmup | | 1 (optimal before DPO) | |
| OLMo 2 7B | 1e-5 or 2e-5 (swept 1e-5 to 3e-5) | 128 | 2 | sum-reduction loss. The paper disagrees with itself: 1e-5 is the best row of Table 17, the text marks 2e-5 as final |
| OLMo 2 13B | 5e-6 (swept 1e-6 to 8e-6) | 128 | | |
| Tulu 3 8B | 5.0e-6 | 128 | | full FT |
| Tulu 3 70B | 2.0e-6 | 128 | | |
| TRL default | 2e-5 | 8/device | 3.0 | `max_length=1024` |

**LoRA versus full fine-tune.** Tulu 2 tested QLoRA at the SFT stage and found
it 10% worse on average across their tasks at 7B, narrowing to 3% at 70B. The gap
was larger on AlpacaEval: 20% on average, and still 78.6 against 86.6 at 70B. They
did not attempt QLoRA for the preference stage at all. Zephyr,
Llama 2/3, Tulu 3 and OLMo 2 all use full fine-tuning for their headline
models. LoRA facts worth knowing, from LoRA Without Regret (Thinking Machines,
2025, a vendor blog rather than a paper): it wants roughly 10x the full
fine-tuning learning rate, it pays a larger penalty at large batch sizes, and
applying it to all layers, especially the MLP, beats attention-only at matched
parameters. Biderman et al. (TMLR 2024) add that LoRA forgets less but learns less.

## DPO: the derivation

Worth being able to reproduce, because it is the cleanest argument in the
alignment literature and it comes up in interviews.

**Step 1.** The RLHF objective is reward maximization with a KL leash to the
reference policy:

```
max_pi  E_{x~D, y~pi}[ r(x,y) ]  -  beta * KL( pi(y|x) || pi_ref(y|x) )
```

`pi_ref` is the frozen SFT model. `beta` sets how far the policy may drift. The
leash exists because the reward model is imperfect, so unconstrained
maximization finds the proxy's flaws rather than the objective.

**Step 2.** For a fixed reward, this objective has a closed-form maximizer:

```
pi*(y|x) = (1/Z(x)) * pi_ref(y|x) * exp( r(x,y) / beta )
```

`Z(x) = sum_y pi_ref(y|x) exp(r(x,y)/beta)` is a partition function, a sum over
every possible completion. Intractable, which is why this form cannot be
optimized directly.

**Step 3.** Take logs and solve for the reward:

```
r(x,y) = beta * log( pi*(y|x) / pi_ref(y|x) )  +  beta * log Z(x)
```

**Step 4.** Substitute into Bradley-Terry, which models a pairwise preference
as a sigmoid of a reward difference: `P(y1 > y2 | x) = sigmoid(r(x,y1) - r(x,y2))`.
Because this is a *difference* of two rewards at the same `x`, and `Z(x)`
depends only on `x`, the `beta log Z(x)` terms cancel exactly. This is the whole
trick.

**Step 5.** What remains is a preference probability written entirely in terms
of the policy and the reference. Fit it by maximum likelihood:

```
L_DPO = - E[ log sigmoid( beta*log(pi(y_w|x)/pi_ref(y_w|x))
                        - beta*log(pi(y_l|x)/pi_ref(y_l|x)) ) ]
```

No reward model, no rollouts, no value function. Two model copies instead of
PPO's four (policy, value, reward, reference). Hence the paper's title: your
language model is secretly a reward model.

The **implicit reward** is `r_hat(x,y) = beta * (log pi(y|x) - log pi_ref(y|x))`.
It is what you log to see whether training is working.

## DPO hyperparameters

Published DPO learning rates are usually 6 to 40 times below the same model's SFT
rate (comparison under the table). Llama 3 is the exception, at 1e-5 for both. Start
at 5e-7 to 1e-6 and sweep.

| Source | LR | beta | Batch | Notes |
|---|---|---|---|---|
| DPO paper | 1e-6 (RMSprop, 150-step warmup) | 0.1, 0.5 for TL;DR | 64 | beta not tuned |
| Llama 3 | 1e-5 | 0.1 | | plus NLL term, alpha 0.2 |
| Zephyr | 5e-7 linear, 10% warmup | 0.1 | 32 | 3 epochs optimal |
| Tulu 2 | 5e-7 | 0.1 | 32 | 3 epochs, seq 8192 |
| Tulu 3 8B | 5.0e-7 linear, 10% warmup | 5 | 32 | length-normalized DPO, 1 epoch |
| Tulu 3 70B | 2.0e-7 linear, 10% warmup | 5 | 128 | length-normalized DPO, 1 epoch |
| OLMo 2 7B | 1e-6 (swept 5e-7 to 1e-6) | | | |
| OLMo 2 13B | 8e-7 | | | |
| KTO paper's note | "the default learning rate for DPO at the 8B parameter scale is 5e-7" | 0.1 "works well in most cases" | 32 | |
| TRL default | 1e-6 | 0.1 | 8/device | |

Same-model comparisons, SFT to DPO: OLMo 2 13B 5e-6 to 8e-7 (6x), OLMo 2 7B 1e-5 or
2e-5 to 1e-6 (10x or 20x), Tulu 3 8B and 70B 10x, Zephyr 2e-5 to 5e-7 (40x), Tulu 2
40x (20x at 70B, whose SFT rate was 1e-5). TRL's defaults are 20x apart.

`beta = 0.1` is the usual starting point for standard DPO, which sums log-probs over
the response. It does not carry over to length-normalized objectives, where the
log-ratio is a per-token average and so much smaller: Tulu 3 uses 5. Higher keeps the
policy closer to the reference; lower lets it move further at the cost of KL.

SmolTulu found that for small models (135M to 1.7B) a *higher* LR-to-batch
ratio than Tulu 3's large-model recipe improved reasoning benchmarks, while a
lower one was better for pattern-recognition benchmarks. So scaling down a
large-model recipe is not automatically right.

## DPO failure modes

**Likelihood displacement.** The log-probability of the *chosen* response
often falls during training, even while the margin correctly increases. Razin
et al. (2024) show this can be catastrophic rather than benign: training a
model to prefer "No" over "Never" sharply increases the probability of "Yes."
In a real case, DPO-training Llama-3-8B-Instruct to prefer refusals over
compliance on unsafe prompts drove its refusal rate from 74.4% down to 33.4%.
DPO unaligned a safety-tuned model.

They trace severity to a centered hidden embedding similarity (CHES) score
between chosen and rejected: the more similar their internal representations,
the more the chosen likelihood drops. Filtering high-CHES pairs prevented the
unalignment better than adding an SFT term did.

**Both logprobs falling.** Yan et al. ("3D-Properties") show the gradient ratio
is `-pi_chosen/pi_rejected`, so as the rejected probability approaches zero its
gradient explodes relative to the chosen side, and the chosen-side gradient
vanishes. DPO degenerates from "steer toward good" into "suppress bad," and
because probability mass is conserved, it lands on responses outside the
training pairs entirely. The effect is mildest when both chosen and rejected
are on-policy, because on-policy rejected responses start with higher
probability and the collapse is delayed.

**Length exploitation.** DPO's implicit reward is an unnormalized sum of token
log-probabilities, so more tokens means more terms and longer responses are
structurally favored. SimPO's fix is to divide by response length. Their
ablation shows this is data-dependent, not universal: adding length
normalization to DPO helped a lot on Mistral-Base (LC win rate 15.1% to 21.0%)
and *hurt* on Mistral-Instruct (26.8% to 21.7%).

**Mitigations, with sources.**

| Fix | Mechanism | Source |
|---|---|---|
| Add an NLL term on the chosen response | `L = L_DPO + alpha * NLL(y_w)` | Llama 3 uses alpha 0.2; RPO / Pang et al. call it "crucial" for reasoning |
| On-policy pair generation | sample completions from the current or recent policy | Llama 3 (6 rounds), Tulu 3, OLMo 2 |
| Length normalization | reward = mean, not sum, of token logprobs | SimPO |
| CHES filtering | drop pairs whose chosen and rejected have similar hidden embeddings | Razin et al. |
| Asymmetric beta | separate beta for the chosen and rejected terms | 3D-Properties |

## Variants

| Method | Difference from DPO | When |
|---|---|---|
| IPO | replaces the logistic transform with the identity, so the optimum stays regularized toward the reference even under near-deterministic preferences | small or noisy preference sets |
| KTO | unpaired binary desirable/undesirable labels via a Kahneman-Tversky loss, no pairs needed | data is thumbs up/down, or the classes are imbalanced |
| ORPO | no reference model at all: SFT loss plus an odds-ratio contrastive penalty, one stage | skip the two-stage pipeline; half the forward passes |
| SimPO | reference-free, length-normalized average logprob, plus a target margin | maximize win rate with minimal length exploitation |
| cDPO | label smoothing on the DPO logit | known-noisy crowd labels |
| RPO | DPO plus an NLL term on the chosen chain of thought | reasoning tasks, where plain DPO degrades correctness |

The 2025-2026 direction is not a new pairwise loss. Tulu 3 and OLMo 2 keep
on-policy DPO and add RLVR (PPO or GRPO against a verifiable 0/1 correctness
reward) as a *subsequent* stage for math, code, and constrained instruction
following.

## RL with verifiable rewards: GRPO and its fixes

**The idea.** For each prompt, sample a group of G responses, score each with a verifier (0/1 for a correct final answer or passing tests), and push up the tokens of responses that beat the group's average. The group mean replaces PPO's learned value function, typically another model of similar size [DeepSeekMath §5.2].

**Notation.** `G` responses per prompt; `o_i` response i with `|o_i|` tokens; `R_i` its reward; `r_it = pi_theta(o_it) / pi_old(o_it)` the per-token importance ratio against the policy that sampled it; `A_i` the advantage given to every token of response i; `eps` the clip range.

**GRPO** [2402.03300]: `A_i = (R_i - mean R) / std R`, loss `(1/G) sum_i (1/|o_i|) sum_t min(r_it A_i, clip(r_it, 1-eps, 1+eps) A_i)`, minus a KL penalty to a reference model estimated per token with the k3 estimator (`ratio - log ratio - 1`, ratio = ref/policy). On samples from the current policy, k3's value is an unbiased estimate of KL(pi || ref), so it is right for logging. Its gradient is a different matter: used as a loss, k3 gives exactly the gradient of KL(ref || pi), the other direction (`tests/test_post_training_losses.py` checks this without sampling noise; Tang and Munos [2506.09477, preprint] make the general point). Samples from pi_old add a second bias, which DeepSeek-V3.2 corrects by multiplying by the importance ratio [DSV3.2 §3.1; `references/papers/rl-post-training.md`]. For MoE policies, DeepSeek-V3.2 also reuses the inference-time expert routes during training ("Keep Routing"), which it calls crucial for MoE RL.

Five documented problems, and the fix each paper proposes:

| Problem | Mechanism | Fix | Source |
|---|---|---|---|
| Length bias | `1/|o_i|` spreads a wrong answer's penalty over its own length, so long wrong answers are cheap and length grows without accuracy | divide by a constant (the generation budget) | Dr. GRPO [2503.20783 §3.2]. Its Table 2 and Listing 1 count length-normalized PPO losses as biased too, per response (OpenRLHF) or per batch (trl, verl), as those libraries stood in early 2025 |
| Difficulty bias | dividing by the group's std gives near-solved and near-hopeless prompts the largest weights | drop the std (Dr. GRPO), or divide by the std of the whole batch | [2503.20783 §3.1]; ScaleRL [2510.13786] |
| Zero-gradient groups | all-correct or all-wrong groups have `A_i = 0` for every response | over-sample and keep only groups with `0 < correct < G` ("dynamic sampling") | DAPO [2503.14476 Eq. 11] |
| Entropy collapse | the symmetric clip caps how fast low-probability tokens can rise | asymmetric clip, eps_low 0.2, eps_high 0.28 ("clip-higher") | DAPO [§3.1, §4.1] |
| Token-level ratios, sequence-level reward | per-token ratios add noise that accumulates with length; reported to collapse MoE RL runs | sequence ratio `s_i = exp(mean_t log r_it)`, clipped per response | GSPO [2507.18071 Eqs. 5-7] |

DAPO also averages the loss over all tokens in the group (`1 / sum_i |o_i|`), which weights every token equally, and shapes rewards for over-long responses; its ablation table credits each piece with a few AIME points on Qwen2.5-32B (30 for naive GRPO, 50 with all of them) [DAPO Table 1]. DAPO keeps GRPO's division by the group std. GSPO's clip range is far smaller than GRPO's because the ratio is defined differently [§4.1]: 3e-4 down and 4e-4 up in the paper's Qwen3-30B-A3B runs [§5.1]. Do not reuse eps = 0.2; it would never clip.

How much this matters is less settled than the table suggests. ScaleRL [2510.13786, a Meta preprint] tested the choices against each other: three ways of normalizing the advantage performed about the same, and loss aggregation and normalization "primarily modulate compute efficiency without materially shifting the asymptote". It did find that averaging per prompt, which it attributes to DAPO, reached the highest final score of the three ways it tried. Change the denominator when you see length rising with flat accuracy; the equation alone is weaker evidence.

**DAPO's training setup** [§4.1]: AdamW, constant LR 1e-6 with 20-step warmup, 512 prompts x 16 responses per rollout step, minibatch 512 (16 gradient updates per rollout step), max generation 20,480 tokens (16,384 expected plus a 4,096-token soft-penalty zone).

Most of these papers drop the KL term (beta = 0) for verifier rewards, since there is no learned reward model to drift away from [Dr. GRPO §3]. With a learned reward model, keep it.

`scripts/post_training_losses.py --verify` shows each property above (the 10x per-token penalty gap, equal weights under Dr. GRPO and DAPO, clip-higher keeping a ratio of 1.25, whole-sequence clipping in GSPO, k3 being non-negative with the right mean). The tests compare every variant with a token-by-token version of the papers' equations. `--explain` prints the mechanisms.

**Two cross-stage rules from the 2025-2026 papers.** Keep the optimizer the same through post-training when the base was pretrained with Muon (Moonlight Table 6, MMLU after SFT: Muon base with Muon SFT 55.7, the same base with AdamW SFT 50.2, an AdamW base with AdamW SFT 52.0; other benchmarks in the table are mixed). And judge architecture shortcuts after post-training, not on pretraining loss alone: Qwen3.8-Next's NoPE global layers and sparse residual reads looked fine in pretraining and failed only after post-training [§2.1.1, §2.2].

**What to log.** Mean response length and accuracy together (length up with flat accuracy is the length bias), the fraction of zero-variance groups, policy entropy, clip fraction, and for MoE models the router load.

## Calling TRL for SFT, DPO and GRPO

Everything here ran on trl 1.20.0 with transformers 5.27.1, torch 2.15.0 and peft 0.22.0, on a CPU with a tiny random model (Dec 16, 2026). vLLM, multi-GPU, FlashAttention packing and vision models were not run. TRL renames options often, so read the installed signature (`inspect.signature(GRPOConfig)`) before copying.

Common to all three: `model` takes a Hub id, a local path or a loaded model. The tokenizer is loaded from the model's path, or passed as `processing_class=`; `tokenizer=` raises a `TypeError`. `SFTConfig(max_seq_length=)` is now `max_length=`. `gradient_checkpointing` is on by default. On a machine with no GPU, pass `use_cpu=True, bf16=False`.

### SFT

```python
from trl import SFTConfig, SFTTrainer

trainer = SFTTrainer(model=base_model, args=SFTConfig(output_dir="sft"), train_dataset=dataset)
trainer.train()
```

The dataset's columns decide what is trained:

| Columns | Trained tokens |
|---|---|
| `text` | all |
| `prompt`, `completion` (strings or message lists) | the completion and its EOS |
| `messages` | all, including system and user turns |
| `messages` with `assistant_only_loss=True` | assistant turns and their end-of-turn token |

Print one batch from `trainer.get_train_dataloader()` and decode the tokens whose label is not -100. It is the only check that covers your template, your tokenizer and your columns together. Rows whose trained part is cut off by `max_length` are dropped with no error until none are left, and then `train()` fails with `num_samples=0`.

### DPO

```python
from trl import DPOConfig, DPOTrainer

trainer = DPOTrainer(model=sft_model, args=DPOConfig(output_dir="dpo", learning_rate=5e-7, beta=0.1),
                     train_dataset=preferences)       # columns: prompt, chosen, rejected
trainer.train()
```

The reference model, when you don't pass `ref_model`:

| Setup | Reference |
|---|---|
| full fine-tuning | a second copy, loaded from the model's own path |
| `peft_config=` (TRL adds a new adapter) | none in memory; the adapter is switched off to get reference log-probs, so the reference is the model you passed |
| `model` is already a `PeftModel` | a frozen copy of its adapter, named `"ref"`, so the reference is the model as you passed it, SFT adapter included (peft 0.20 or later) |
| `precompute_ref_log_probs=True` | none in memory during training; log-probs are computed once before it |

After SFT with LoRA, either load the result as a `PeftModel` and pass it without `peft_config`, or merge the adapter and pass `peft_config` for a new one. Passing the bare base model with a `peft_config` makes the untrained base the reference.

`loss_type` is a list, combined by `loss_weights`: `["sigmoid"]` is DPO, `["ipo"]` is IPO, and `loss_type=["sigmoid", "sft"], loss_weights=[1.0, 0.2]` adds the NLL term that `rpo_alpha` used to set. TRL's IPO divides by completion length, unlike the plain form in the table above.

### GRPO

```python
from trl import GRPOConfig, GRPOTrainer


def exact_answer(completions, answer, **kwargs) -> list[float]:
    """1.0 when the completion ends with its prompt's answer."""
    return [float(c.strip().endswith(a)) for c, a in zip(completions, answer, strict=True)]


trainer = GRPOTrainer(
    model=sft_model,
    reward_funcs=exact_answer,
    args=GRPOConfig(output_dir="grpo", num_generations=8, max_completion_length=512),
    train_dataset=questions,                          # columns: prompt, answer
)
trainer.train()
```

**The reward function.** TRL calls it with keyword arguments and expects one float per completion, in order:

| Argument | Contents |
|---|---|
| `prompts`, `completions`, `completion_ids` | one entry per completion. Strings for string prompts; for message-list prompts, `completions[i]` is `[{"role": "assistant", "content": ...}]` |
| every other dataset column | a list with each prompt's value repeated `num_generations` times, so `answer[i]` belongs to `completions[i]` |
| `trainer_state`, `log_extra`, `log_metric` | training step, and hooks to log your own values |

- Always take `**kwargs`. Without it the first call fails with `unexpected keyword argument 'prompts'`.
- A list of the wrong length raises a `ValueError`. Returning `None` for a completion means "this function does not apply": it is left out of the group's mean and std. If every function returns `None`, the completion gets advantage 0 and a warning.
- Several functions go in a list, with `reward_weights=[...]` of the same length; `reward` logs the weighted sum. `async def` functions work and can be mixed with ordinary ones.
- Test the function by hand on a right answer, a wrong one, an empty string and a cut-off completion before training. A reward that is 0 for every completion trains nothing and raises nothing; it shows up as `frac_reward_zero_std` at 1.0 [inference].

**Defaults that differ from the GRPO paper.** `GRPOTrainer` with default settings is mostly DAPO's loss:

| Option | Default | Paper's GRPO |
|---|---|---|
| `loss_type` | `"dapo"` | `"grpo"` |
| `beta` | 0.0, no reference model is loaded | 0.04 |
| `num_generations` | 8 | 64 |
| `scale_rewards` | `"group"`, divides by the group's std | the same |
| `epsilon`, `epsilon_high` | 0.2, None (same as `epsilon`) | symmetric |

The loss weight each token got for two wrong answers of 2 and 8 tokens, with `max_completion_length=16`:

| `loss_type` | 2-token answer | 8-token answer | Divides by |
|---|---|---|---|
| `"grpo"` | 0.2500 | 0.0625 | the response's own length (the length bias) |
| `"bnpo"` | 0.1000 | 0.1000 | tokens in the local batch |
| `"dapo"` | 0.1000 | 0.1000 | tokens in the whole generation batch, across processes |
| `"dr_grpo"` | 0.0313 | 0.0313 | `max_completion_length` |

**Settings for each variant.**

| Variant | Settings |
|---|---|
| Dr. GRPO | `loss_type="dr_grpo", scale_rewards="none"`. Both: the loss type alone keeps the std division |
| DAPO | `epsilon_high=0.28, mask_truncated_completions=True`, plus `trl.rewards.get_soft_overlong_punishment(max_completion_len, soft_punish_cache)` in `reward_funcs`. Dynamic sampling is not implemented |
| GSPO | `loss_type="grpo", importance_sampling_level="sequence", epsilon=3e-4, epsilon_high=4e-4` (the paper's range, not TRL's default). With the default `"dapo"` TRL warns, because summing over tokens weights each response by its length |

GSPO's ratio and clip do something only when the policy has changed since the responses were sampled. That happens when `gradient_accumulation_steps` is not a multiple of `steps_per_generation * num_iterations`; otherwise TRL uses the current log-probs as the old ones and every ratio is 1. With the defaults (all 1) there is nothing to clip.

**Batch size.** `num_generations` must be at least 2 and must divide the generation batch, which is `per_device_train_batch_size` times the number of processes times `steps_per_generation` (1 by default) unless you set `generation_batch_size`; otherwise the constructor raises.

### What each trainer logs

| Question | Metric |
|---|---|
| DPO: is the chosen log-prob falling? | `logps/chosen`, `logps/rejected` (sums over tokens) |
| DPO: margin and accuracy | `rewards/margins`, `rewards/accuracies` |
| GRPO: length against accuracy | `completions/mean_length` with `rewards/<function name>/mean` |
| GRPO: answers cut off | `completions/clipped_ratio` |
| GRPO: groups with no signal | `frac_reward_zero_std` |
| GRPO: entropy, clipping, KL | `entropy`, `clip_ratio/region_mean`, `kl` (only when `beta > 0`) |

No router-load metric for MoE models was found in GRPO's logs.

## Evaluation

**Training health.** Log the implicit reward accuracy (fraction of pairs where
chosen scores above rejected) and the reward margin. TRL emits these as
`rewards/accuracies`, `rewards/chosen`, `rewards/rejected`, `rewards/margins`.
Also watch both raw logprobs (`logps/chosen`, `logps/rejected`), because the failure
mode above is invisible in the margin alone: the margin can look healthy while both
are falling.

**Quality.** The DPO paper's own evaluation tool is the reward-versus-KL
frontier, because "achieving slightly higher reward but with much higher KL is
not necessarily desirable." Sweep beta, plot both.

**Win rate.** AlpacaEval 2 length-controlled and Arena-Hard. Use the
length-controlled number. The raw one conflates quality with verbosity, which
the DPO paper itself hit in 2023: GPT-4 "prefers longer, more repetitive
summaries than humans do," and they had to switch to a "concise" judging prompt.

## Ordering and the reference model

**Choose the SFT length by the final score.** Zephyr's ablation (Mistral-7B,
UltraChat, MT-Bench) found 1 epoch of SFT then 3 epochs of DPO was optimal, and that
"if the SFT model is trained for more than one epoch, the DPO step actually induces a
performance regression with longer training." Later preprints are mixed. One, on
vulnerability detection, found more SFT epochs helped DPO and ORPO but shrank what
GRPO added [2602.14012]; another found 8 SFT epochs beat 2 on the SFT score and then
gave a "visibly worse outcome after RL" [2510.01624]. So keep checkpoints from several
epochs and compare them after the next stage, since the SFT score alone can mislead.

**Do not skip SFT.** Zephyr tested DPO straight on the base model: MT-Bench
4.76 versus 7.00 for SFT-then-DPO. They report that models without an SFT step could
not learn from the feedback at all, and the model never learns the chat template.

**Do not run DPO on pairs whose chosen response the SFT stage already saturated.**
This is the 3D-Properties mechanism applied to pipeline design: if the chosen
response already has probability near 1, the chosen-side gradient vanishes and
the update degenerates into pure suppression, which is the engine of likelihood
displacement.

**The reference model is conventionally the SFT checkpoint**, and the DPO
paper's own dialogue experiment constructs it that way so the completions are
in-distribution. It is a strong default, not a theoretical requirement. TR-DPO
updates the reference during training, either by mixing in the policy's weights or by
replacing it every few steps. Llama 3 used the moving-average form for its vision
post-training, reporting better human evaluations. In TRL's DPO and GRPO configs it is
`sync_ref_model` (off by default), `ref_model_mixup_alpha` (0.6) and
`ref_model_sync_steps` (512). `DPOTrainer` rejects it with PEFT and with
`precompute_ref_log_probs`.

**Iterative is the frontier default.** Llama 3 runs six full SFT-then-DPO
rounds, each collecting fresh preferences sampled from the latest model,
explicitly so the training data matches the current policy's distribution. That
is a mitigation for the off-policy failure modes above, not just a performance
optimization.
