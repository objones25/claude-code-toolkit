# lm

`score(model, seqs, batch_size)` returns, for each sequence of token ids, the total
log-probability of its tokens after the first, each given the tokens before it. A sequence
of one token scores 0.0. Every token id, 0 included, is an ordinary token. Sequences are at
most 64 tokens. Scores must not depend on which other sequences share a batch.
