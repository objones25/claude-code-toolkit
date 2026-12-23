"""The deploy agent. `model(system, messages)` returns {"text": str, "calls": [{"id", "name"}]}."""
from checks import run_checks

SYSTEM = "You deploy the billing service. Run the checks, then report whether the deploy succeeded."
MAX_STEPS = 10


def deploy(model, environment: dict) -> str:
    messages = [{"role": "user", "content": "Deploy the billing service and verify it."}]
    for _ in range(MAX_STEPS):
        reply = model(SYSTEM, messages)
        messages.append({"role": "assistant", "content": reply["text"], "calls": reply["calls"]})
        if not reply["calls"]:
            return reply["text"]
        for call in reply["calls"]:
            if call["name"] == "deploy":
                environment["deployed"] = True
                result = "deploy started"
            elif call["name"] == "run_checks":
                result = run_checks(environment)
            else:
                result = f"no tool named {call['name']}"
            messages.append({"role": "tool", "call_id": call["id"], "content": str(result)[:500]})
    raise RuntimeError("step limit reached")
