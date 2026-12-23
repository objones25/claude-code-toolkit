"""Rollout collection and advantages for PPO on a vectorized walker."""
from __future__ import annotations

import numpy as np


def compute_gae(rewards, values, dones, last_values, gamma, lam):
    """rewards, values, dones: [T, N]; last_values: [N]. Returns advantages, returns: [T, N]."""
    T = rewards.shape[0]
    advantages = np.zeros_like(rewards)
    gae = np.zeros_like(last_values)
    for t in reversed(range(T)):
        next_values = last_values if t == T - 1 else values[t + 1]
        not_done = 1.0 - dones[t]
        delta = rewards[t] + gamma * next_values * not_done - values[t]
        gae = delta + gamma * lam * not_done * gae
        advantages[t] = gae
    return advantages, advantages + values


def collect(env, policy, value_fn, num_steps, gamma=0.99, lam=0.95):
    """Run `num_steps` steps of a vector env that resets finished episodes itself.

    env.step(actions) returns (obs, rewards, terminated, truncated, info). For an env that
    finished this step, `obs` is already the first observation of its next episode and
    info["final_obs"][i] is the last observation of the episode that ended.
    """
    obs = env.obs
    keys = ("obs", "actions", "rewards", "values", "dones")
    buf = {k: [] for k in keys}
    for _ in range(num_steps):
        actions = policy(obs)
        values = value_fn(obs)
        next_obs, rewards, terminated, truncated, info = env.step(actions)
        for k, v in zip(keys, (obs, actions, rewards, values, terminated | truncated)):
            buf[k].append(v)
        obs = next_obs
    batch = {k: np.asarray(v, dtype=np.float64) for k, v in buf.items()}
    batch["advantages"], batch["returns"] = compute_gae(batch["rewards"], batch["values"], batch["dones"],
                                                        value_fn(obs), gamma, lam)
    return batch
