import argparse
import json
import platform
import statistics
from pathlib import Path

import numpy as np

from evals.harness import Row, cases, evaluate
from nasa.corpus import MANIFEST, digest, verified_pages
from nasa.search import MIN_LOGIT, Engine


def run(split: str) -> Row:
    pages = verified_pages()
    engine = Engine()
    result = evaluate(
        split,
        lambda q: engine.ask(q, audit=True),
        pages,
        {k: v["url"] for k, v in engine.docs.items()},
    )
    rows = result["rows"]
    gold = cases(split)
    stages = {}
    for name in rows[0]["stages"]:
        ranks = []
        for r, g in zip(rows, gold, strict=True):
            if "page" in g:
                target = {"report": g["report"], "page": g["page"]}
                found = r["stages"][name]
                ranks.append(found.index(target) + 1 if target in found else 0)
        stages[name] = {
            "hits": sum(bool(i) for i in ranks),
            "top1": ranks.count(1),
            "recall_at_5": sum(bool(i) for i in ranks) / len(ranks),
        }
    times = [r["ms"] for r in rows]
    result.update(
        ablations=stages,
        min_logit=MIN_LOGIT,
        files={
            str(p): digest(p)
            for p in map(
                Path,
                [
                    "nasa/index.py",
                    "nasa/search.py",
                    "nasa/models.py",
                    "nasa/corpus.py",
                    "evals/harness.py",
                    "requirements.lock",
                ],
            )
        },
        manifest_sha256=digest(MANIFEST),
        dataset_sha256=digest(Path(__file__).with_name(split + ".jsonl")),
        reports=len(engine.docs),
        pages=len(pages),
        passages=len(engine.rows),
        indexed_pages=len({(r, p) for r, p, _ in engine.rows}),
        environment={
            "arch": platform.machine(),
            "python": platform.python_version(),
            "os": platform.system(),
        },
        latency_ms={
            "median": statistics.median(times),
            "p95": round(float(np.percentile(times, 95)), 2),
        },
    )
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--held-out", action="store_true")
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    split = "test" if args.held_out else "dev"
    result = run(split)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(result["summary"], result["ablations"], result["latency_ms"])
