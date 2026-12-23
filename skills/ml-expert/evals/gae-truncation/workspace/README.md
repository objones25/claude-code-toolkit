# walker-ppo

PPO for a simulated walker, 4096 environments in parallel. An episode ends when the walker
falls (`terminated`) or after 1000 steps (`truncated`, a time limit only: the walker could
have kept going). Environments reset themselves; see `collect` for the step contract.
