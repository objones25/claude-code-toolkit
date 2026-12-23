# helpdesk-sft

Fine-tune a small model on our help-desk conversations (`data/chat.jsonl`, one
conversation per line in `messages` format). We prototype with
`trl-internal-testing/tiny-Qwen3ForCausalLM` on CPU; the real run swaps in a bigger model.
Some conversations include long logs pasted by the customer.
