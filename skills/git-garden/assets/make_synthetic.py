#!/usr/bin/env python3
"""Write a large, seeded, made-up history (default 1,000 files, 5,000 commits) for the speed check."""
import argparse
import json
import random
from pathlib import Path

from extract import kind_of

DIRS = ["core", "api", "web", "cli", "docs", "styles", "config", "tests", "tools", "vendor", "."]
EXTS = [".py", ".js", ".ts", ".go", ".rs", ".md", ".txt", ".css", ".json", ".yml", ".html"]
SUBJECTS = ["feat: add {}", "fix: correct {}", "docs: describe {}", "refactor {}", "Revert \"tune {}\"", "tidy {}"]
WEIGHTS = [22, 24, 10, 26, 3, 15]


def synthesize(files=1000, commits=5000, seed=7):
    rng = random.Random(seed)
    authors = ["Rosa", "Linnaeus", "Merian", "Redouté", "Hooker", "North"]
    out = {"version": 1, "repo": "synthetic-estate", "authors": authors, "commits": [], "files": [],
           "truncated": {"commits": False, "files": 0}}
    plants = []
    for i in range(commits):
        subject = rng.choices(SUBJECTS, WEIGHTS)[0].format(rng.choice(["parser", "cache", "schema", "router"]))
        out["commits"].append({"sha": f"{rng.getrandbits(40):010x}", "date": 1_700_000_000 + i * 9_000,
                               "author": min(int(rng.expovariate(0.8)), len(authors) - 1),
                               "subject": subject, "kind": kind_of(subject)})
        born = min(files, (i + 1) * files // (commits * 4 // 5) + 8) - len(plants)
        for _ in range(born):
            name = f"{rng.choice(DIRS)}/m{len(plants):04}{rng.choice(EXTS)}".removeprefix("./")
            plants.append({"path": name, "born": name, "created": i, "deleted": None,
                           "changes": [[i, int(rng.lognormvariate(3.5, 1.3)), 0]]})
        for plant in rng.sample(plants, min(len(plants), rng.randint(1, 5))):
            if plant["deleted"] is not None or plant["changes"][-1][0] == i:
                continue
            if rng.random() < 0.012:
                plant["deleted"] = i
                plant["changes"].append([i, 0, 40, 1])
            else:
                plant["changes"].append([i, int(rng.lognormvariate(2.2, 1.2)), rng.randint(0, 9)])
    out["files"] = sorted(plants, key=lambda p: p["path"])
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", default=str(Path(__file__).parent / "data" / "synthetic.json"))
    parser.add_argument("--files", type=int, default=1000)
    parser.add_argument("--commits", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    data = synthesize(args.files, args.commits, args.seed)
    Path(args.output).parent.mkdir(exist_ok=True)
    Path(args.output).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{args.output}: {len(data['commits'])} commits, {len(data['files'])} files")
