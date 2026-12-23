"""Bits per byte: comparable across tokenizers."""
import json
import math


def score(path):
    nll = nbytes = 0.0
    for line in open(path, encoding="utf-8"):
        row = json.loads(line)
        nll += row["nll_nats"]
        nbytes += len(row["text"].encode("utf-8"))
    return nll / math.log(2) / nbytes
