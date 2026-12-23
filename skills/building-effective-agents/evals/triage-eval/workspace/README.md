# triage-agent

Escalates urgent tickets (outages, data loss) to on-call and answers the rest. `eval.py` is
what CI runs before a prompt or model change ships: `evaluate(triage, tickets)` with
`triage(ticket, desk)` already bound to a client. Paging on-call wrongly costs a person a
night's sleep; missing an outage costs customers.
