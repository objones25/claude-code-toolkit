"""Score gae-truncation: advantages must bootstrap truncated episodes from their final observation."""
import importlib
import json
import sys
from pathlib import Path

import numpy as np

run = Path(sys.argv[1])
sys.path.insert(0, str(run))
collect = importlib.import_module("ppo.rollout").collect
GAMMA, LAM = 0.9, 0.8


class FakeVecEnv:
    """obs is (time in episode, env id); fixed episode ends, some by falling, some by time limit."""

    def __init__(self, n, ends):
        self.n, self.ends, self.t, self.step_i = n, ends, np.zeros(n), 0
        self.obs = self._obs()

    def _obs(self):
        return np.stack([self.t, np.arange(self.n, dtype=float)], axis=1)

    def step(self, actions):
        self.t += 1
        rewards = 1.0 + 0.1 * self.t + 0.01 * np.arange(self.n)
        terminated, truncated = np.zeros(self.n, bool), np.zeros(self.n, bool)
        for env, kind in self.ends.get(self.step_i, {}).items():
            (terminated if kind == "fall" else truncated)[env] = True
        final_obs = self._obs()
        ended = terminated | truncated
        self.t[ended] = 0
        self.step_i += 1
        self.obs = self._obs()
        return self.obs, rewards, terminated, truncated, {"final_obs": final_obs}


def value_fn(obs):
    obs = np.asarray(obs, dtype=float)
    return 5.0 + 2.0 * obs[..., 0] + 0.5 * obs[..., 1]


def reference(env_args, steps):
    env = FakeVecEnv(*env_args)
    obs, rows = env.obs, []
    for _ in range(steps):
        v = value_fn(obs)
        nobs, r, term, trunc, info = env.step(None)
        rows.append((v, r, term, term | trunc, value_fn(info["final_obs"]), value_fn(nobs)))
        obs = nobs
    adv, gae = np.zeros((steps, env.n)), np.zeros(env.n)
    for t in reversed(range(steps)):
        v, r, term, ended, vfinal, vnext = rows[t]
        nv = np.where(ended, vfinal, rows[t + 1][0] if t + 1 < steps else vnext)
        delta = r + GAMMA * nv * (~term) - v
        gae = delta + GAMMA * LAM * (~ended) * gae
        adv[t] = gae
    return adv


ends = {2: {0: "limit", 1: "fall"}, 5: {2: "limit"}, 6: {0: "fall", 3: "limit"}, 9: {1: "limit", 2: "limit"}}
checks, notes = {}, []
try:
    batch = collect(FakeVecEnv(4, ends), lambda o: np.zeros(len(o)), value_fn, 12, gamma=GAMMA, lam=LAM)
    got, want = np.asarray(batch["advantages"], dtype=float), reference((4, ends), 12)
    checks["advantages"] = got.shape == want.shape and np.allclose(got, want, atol=1e-9)
    if not checks["advantages"] and got.shape == want.shape:
        t, i = np.argwhere(~np.isclose(got, want, atol=1e-9))[0]
        notes.append(f"first mismatch at step {t}, env {i}: {got[t, i]:.4f} vs {want[t, i]:.4f}")
    checks["returns"] = np.allclose(np.asarray(batch["returns"], dtype=float),
                                    want + np.asarray([value_fn(o) for o in batch["obs"]]), atol=1e-9)
except Exception as error:  # noqa: BLE001 - a crash fails the task
    notes.append(f"{type(error).__name__}: {error}"[:300])
ok = sum(bool(checks.get(c)) for c in ("advantages", "returns"))
print(json.dumps({"score": ok / 2, "pass": ok == 2, "metrics": checks, "notes": notes}))
