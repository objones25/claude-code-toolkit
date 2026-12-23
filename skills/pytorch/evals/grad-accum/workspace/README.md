# tagger

Tags every token of a sentence. Batches are `(ids, labels)`, both `[batch, time]`, with
sentences right-padded and labels set to -100 at padding.

The training loss of a step is the mean cross-entropy over every labelled token in that
step's batch. `max_grad_norm` clips the gradient of each optimizer step.
