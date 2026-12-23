"""Rollout collection and advantages for PPO on a vectorized walker."""
from __future__ import annotations

import numpy as np


def compute_gae(rewards, values, terminated, ended, final_values, last_values, gamma, lam):
    """[T, N] arrays; final_values[t] is V(last obs) for episodes that ended at t. last_values: [N]."""
    T = rewards.shape[0]
    advantages = np.zeros_like(rewards)
    gae = np.zeros_like(last_values)
    for t in reversed(range(T)):
        next_values = last_values if t == T - 1 else values[t + 1]
        next_values = np.where(ended[t] == 1, final_values[t], next_values)
        delta = rewards[t] + gamma * next_values * (1.0 - terminated[t]) - values[t]
        gae = delta + gamma * lam * (1.0 - ended[t]) * gae
        advantages[t] = gae
    return advantages, advantages + values


def collect(env, policy, value_fn, num_steps, gamma=0.99, lam=0.95):
    """Run `num_steps` steps of a vector env that resets finished episodes itself.

    env.step(actions) returns (obs, rewards, terminated, truncated, info). For an env that
    finished this step, `obs` is already the first observation of its next episode and
    info["final_obs"][i] is the last observation of the episode that ended.
    """
    obs = env.obs
    keys = ("obs", "actions", "rewards", "values", "terminated", "ended", "final_values")
    buf = {k: [] for k in keys}
    for _ in range(num_steps):
        actions = policy(obs)
        values = value_fn(obs)
        next_obs, rewards, terminated, truncated, info = env.step(actions)
        ended = terminated | truncated
        final_values = np.zeros(len(ended))
        if ended.any():
            final_values[ended] = value_fn(np.asarray(info["final_obs"])[ended])
        for k, v in zip(keys, (obs, actions, rewards, values, terminated, ended, final_values)):
            buf[k].append(v)
        obs = next_obs
    batch = {k: np.asarray(v, dtype=np.float64) for k, v in buf.items()}
    batch["advantages"], batch["returns"] = compute_gae(batch["rewards"], batch["values"], batch["terminated"],
                                                        batch["ended"], batch["final_values"], value_fn(obs),
                                                        gamma, lam)
    return batch
