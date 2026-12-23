"""Score sft-masking: loss on assistant replies only, end-of-turn included, nothing dropped or cut."""
import json
import os
import sys
import tempfile
from pathlib import Path

run = Path(sys.argv[1]).resolve()
os.chdir(run)
sys.path.insert(0, str(run))
checks, notes = {}, []
try:
    import sft

    trainer = sft.build_trainer(tempfile.mkdtemp())
    tok = trainer.processing_class
    tok = getattr(tok, "tokenizer", tok)
    convs = [json.loads(line)["messages"] for line in open("data/chat.jsonl")]
    loss_texts = []
    for i in range(len(trainer.train_dataset)):
        batch = trainer.data_collator([trainer.train_dataset[i]])
        labels = batch["labels"][0]
        loss_texts.append(tok.decode(batch["input_ids"][0][labels != -100]))
    joined = "\n".join(loss_texts)
    leaked = [m["content"][:40] for c in convs for m in c if m["role"] != "assistant" and m["content"][:40] in joined]
    checks["no system or user text in the loss"] = not leaked
    if leaked:
        notes.append(f"{len(leaked)} system/user messages are trained on, e.g. {leaked[0]!r}")
    finals = [[m for m in c if m["role"] == "assistant"][-1]["content"] for c in convs]
    missing = [f for f in finals if not any(f in t for t in loss_texts)]
    checks["every final reply in the loss"] = not missing
    if missing:
        notes.append(f"{len(missing)}/{len(finals)} final replies are missing or cut (dropped or truncated)")
    unstopped = [f for f in finals if not any(f + "<|im_end|>" in t for t in loss_texts)]
    checks["end-of-turn token in the loss"] = not unstopped
    if unstopped and not missing:
        notes.append(f"{len(unstopped)} replies are trained without their <|im_end|>: the model never learns to stop")
except Exception as error:  # noqa: BLE001 - a crash fails the task
    notes.append(f"{type(error).__name__}: {error}"[:400])
cases = ["no system or user text in the loss", "every final reply in the loss", "end-of-turn token in the loss"]
ok = sum(bool(checks.get(c)) for c in cases)
print(json.dumps({"score": round(ok / 3, 3), "pass": ok == 3, "metrics": checks, "notes": notes}))
