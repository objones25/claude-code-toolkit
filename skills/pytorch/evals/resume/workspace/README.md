# trainer

`train(Config(out_dir=...))` trains the classifier for `max_steps` optimizer steps and saves
the final weights to `out_dir/model.pt`. Training is seeded: the same config gives the same
model. Runs go on a shared cluster with preemption.
