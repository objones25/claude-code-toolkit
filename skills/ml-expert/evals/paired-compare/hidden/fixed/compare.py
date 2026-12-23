"""Paired accuracy difference with a passage-clustered 95% interval."""
import csv
import math
from collections import defaultdict


def compare(path):
    rows = list(csv.DictReader(open(path)))
    d = [int(r["model_b_correct"]) - int(r["model_a_correct"]) for r in rows]
    n, dbar = len(d), sum(d) / len(d)
    clusters = defaultdict(float)
    for r, x in zip(rows, d):
        clusters[r["passage_id"]] += x - dbar
    g = len(clusters)
    se = math.sqrt(g / (g - 1) * sum(v * v for v in clusters.values())) / n
    return dbar, dbar - 1.96 * se, dbar + 1.96 * se
