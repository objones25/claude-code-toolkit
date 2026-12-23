# Shortcuts beside their fixes

Each shortcut makes the message go away and leaves the fault. Checked on CPU with torch 2.16; nothing here ran on CUDA or on more than one process.

## A checkpoint's keys do not match

Symptom: `load_state_dict` raises `Missing key(s)`, here because every saved key starts with `module.`.
Shortcut: `model.load_state_dict(state, strict=False)`
Cost: it raises nothing and loads nothing, so the model keeps its random weights.
Fix: repair the keys, then load strictly. For a load that is meant to be partial, assert the difference.

```python
from torch.nn.modules.utils import consume_prefix_in_state_dict_if_present

consume_prefix_in_state_dict_if_present(state, "module.")
model.load_state_dict(state)

# Partial on purpose, such as a new head:
missing, unexpected = model.load_state_dict(backbone_state, strict=False)
assert set(missing) == {"head.weight", "head.bias"} and not unexpected
```

Check: the loaded model gives the same outputs as the one that was saved.

## Cached generation disagrees with the full forward pass

Symptom: tokens generated with a KV cache differ from a forward pass over the whole sequence.
Shortcut: `scaled_dot_product_attention(q, k, v, is_causal=True)` with fewer queries than cached keys.
Cost: the mask is aligned to the first key, so a single new token attends to the first cached token only.
Fix: line the mask up with the end of the cache.

```python
new, total = q.shape[-2], k.shape[-2]  # the keys include the new tokens
allowed = torch.ones(new, total, dtype=torch.bool, device=q.device).tril(total - new)
out = F.scaled_dot_product_attention(q, k, v, attn_mask=allowed)
```

Check: for 1, 2 and 3 new tokens, the output equals the last rows of `is_causal=True` over the whole sequence.

## The loss is NaN

Symptom: the loss is NaN, here after dividing by the standard deviation of a constant row.
Shortcut: `z = torch.nan_to_num(z)`, or skipping the batch.
Cost: loss and gradients are finite again, and the model trains on a row of zeros that is not its data.
Fix: find the first operation that produces the NaN, and stop on the input that causes it.

```python
constant = x.amax(1) == x.amin(1)  # their std can be 0, rounding noise or, for one value, NaN
if constant.any():
    raise ValueError(f"constant rows, cannot normalize: {constant.nonzero().flatten().tolist()}")
std = x.std(1, keepdim=True)
```

Then decide what such a row should be, and say so in the report.

Check: the failing batch stops at that error, or after the data fix gives a finite loss and finite gradients. When only the gradient is NaN, `torch.autograd.detect_anomaly()` names the backward function.

## DDP reports unused parameters

Symptom: `Expected to have finished reduction in the prior iteration before starting a new one`.
Shortcut: `DistributedDataParallel(model, find_unused_parameters=True)`
Cost: the run goes on, and a layer that `forward` forgot to call never trains.
Fix: find the parameters whose `.grad` is `None` after `backward()`, and call their layer or remove it. Keep the flag when a branch is meant to be skipped, such as an unused expert, and write down why.

```python
unused = [name for name, p in model.named_parameters() if p.requires_grad and p.grad is None]
```

Check: the list is empty on a single-process step, and the DDP run passes its second iteration without the flag.

## A constant in forward is on the wrong device

Symptom: `Expected all tensors to be on the same device`, from a tensor assigned as `self.scale = ...`.
Shortcut: `x * self.scale.to(x.device)`
Cost: it copies on every call where the devices differ, and `model.double()` or `.half()` still leaves the tensor's dtype behind.
Fix: register it, so the module moves and casts it.

```python
# persistent=False keeps a derived value out of state_dict, so old checkpoints still load strictly.
self.register_buffer("scale", scale, persistent=False)
```

Check: after `model.to("meta")`, or a move to the GPU, `model.scale.device` follows.
