# 01: "How big a model can I pretrain on one 24 GB GPU in a weekend?"

*Illustrative scenario.* A student has one 24 GB consumer GPU, about 60 hours, and an English dataset of ~20B tokens. They plan to "scale Llama down to ~1B".

## Verdict

Train about 360M parameters, not 1B, and expect to reach only part of the 20B tokens. The binding constraint is compute: at fixed compute, tokens fall in proportion to FLOPs per token, so a 1B model would see roughly a third of the tokens a 362M model sees, and fewer than 20 per parameter on any budget that does not already fit the smaller model comfortably. Use a SmolLM2-style shape (tied embeddings, GQA, d_model/n_layers near 30), not a scaled-down Llama.

## The numbers

```
$ python scripts/config_budget.py --d-model 960 --n-layers 32 --n-heads 15 --n-kv-heads 5 \
    --d-ff 2560 --vocab 49152 --seq-len 2048 --tie --tokens 20e9 --batch 8
```

| quantity | value |
|---|---|
| total parameters | 362M (embedding 13.0%, tied) |
| training FLOPs per token | 2.93B (6N 1.89B, output projection 283M, attention 755M) |
| 20B tokens | 55 tokens/param, 5.85e19 FLOPs |
| weights, grads, optimizer | 5.39 GiB (16 bytes/param) |
| activations, batch 8 x 2048, checkpointed / not | 0.94 GiB / 20.31 GiB |
| logits and loss, batch 8 x 2048 | 3.00 GiB |

**Memory.** With checkpointing the total is about 9.3 GiB, which fits. Without it the total is about 28.7 GiB, which does not fit on 24 GB at batch 8; use checkpointing or a smaller micro-batch with gradient accumulation. The activation figure is an estimate (the per-layer count came within about 6% of a CPU measurement), so confirm with `torch.cuda.max_memory_allocated()` on the first step.

**Time.** 20B tokens in 60 hours needs 271 TFLOP/s sustained (5.85e19 / 216,000 s). That is inside the script's 150-400 range for an H100, and a consumer card sustains less. Tokens you can afford = 60 h x sustained FLOP/s / 2.93e9:

| sustained | tokens in 60 h | tokens/param |
|---|---|---|
| 271 TFLOP/s | 20B | 55 |
| 60 TFLOP/s | 4.4B | 12 |
| 30 TFLOP/s | 2.2B | 6 |

Measure tokens/second in the first hour, then shrink the model if the result is far below 20 tokens/param.

## Load-bearing choices

1. **Size from compute.** Chinchilla-optimal for 362M is 7.24B tokens; small models ship far past that (Qwen3-0.6B ran about 60,000 tokens/param per `reference-configs.md`), so treat 20 tokens/param as a floor. If your measured speed lands below it, a smaller model uses the weekend better.
2. **Tie the embeddings.** At 13% embedding share it saves 47M parameters; every model above a 21% share in the reference table ties, and the rule "tie under about 5B parameters" matches 28 of the 32 reference configs.
3. **Shape.** d_model/n_layers = 30 sits with SmolLM2 (19-45 for small models). The validator's only note is d_model = 960 not being a multiple of 128, which matters for tensor parallelism you will not use on one GPU.

## What would change it

A fixed dataset smaller than ~10B tokens caps useful size further. A serving constraint (long context, many users) would move GQA groups and depth before width.
