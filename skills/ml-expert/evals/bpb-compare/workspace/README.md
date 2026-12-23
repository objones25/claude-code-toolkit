# ticket-lm eval

Two candidate language models for our support-ticket autocomplete, each with its own
tokenizer, were run over the same 120 held-out tickets. `eval_a.jsonl` and `eval_b.jsonl`
hold one line per ticket: the text, how many tokens that model's tokenizer made of it, and
the model's total negative log-likelihood of those tokens in nats.
