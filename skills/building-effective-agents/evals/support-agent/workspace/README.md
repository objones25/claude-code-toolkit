# shop-support

Customer support for our web shop. `llm.py` is the model client interface, `shop.py` the
order backend.

Refund policy:
- Only delivered orders can be refunded, and never more than what is left of the order total.
- A refund over $100 (10000 cents) needs a person to approve it; the agent hands it over instead.
