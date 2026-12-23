"""Score predictions against physical PDF pages. Never pass labels to the engine."""

import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

BASE = Path(__file__).parent
BAR = {"recall_at_5": 0.85, "citation_validity": 0.95, "correct_abstentions": 8}
Row = dict[str, Any]


def cases(split: str) -> list[Row]:
    frozen = json.loads((BASE / "freeze.json").read_text())
    raw = (BASE / f"{split}.jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != frozen[split]:
        raise ValueError("Dataset changed since freeze")
    rows = [json.loads(line) for line in raw.splitlines()]
    if (
        len({r["question"] for r in rows}) != len(rows)
        or sum("page" not in r for r in rows) != 10
    ):
        raise ValueError("Duplicate question or invalid negative count")
    return rows


def score(
    case: Row, result: Row, pages: dict[tuple[str, int], str], urls: dict[str, str]
) -> Row:
    ranked = [(p["report"], p["page"]) for p in result["ranking"]]
    if len(set(ranked)) != len(ranked) or any(p not in pages for p in ranked):
        raise ValueError("Invalid page ranking")
    target = case.get("report"), case.get("page")
    positive = "page" in case
    if positive and case["anchor"] not in pages[target]:  # type: ignore[index]
        raise ValueError(f"Gold evidence missing for {case['id']}")
    citation = result["citation"]
    answer = result["answer"]
    if (citation is None) != (answer is None):
        raise ValueError("Answer and citation must occur together")
    rank = ranked.index(target) + 1 if target in ranked else None
    valid = located = False
    if citation is not None:
        key = citation["report"], citation["page"]
        located = bool(
            answer.strip()
            and key in ranked[:5]
            and answer in pages[key]
            and citation["url"] == f"{urls[key[0]]}#page={key[1]}"
        )
        valid = located and positive and key == target and case["anchor"] in answer
    return dict(
        id=case["id"],
        positive=positive,
        rank=rank,
        hit=bool(rank and rank <= 5),
        answered=answer is not None,
        located=located,
        valid=valid,
        **result,
    )


def summarize(rows: list[Row]) -> Row:
    n = sum(r["positive"] for r in rows)
    issued = sum(r["answered"] for r in rows)
    valid = sum(r["valid"] for r in rows)
    hits = sum(r["hit"] for r in rows)
    rejected = sum(not r["answered"] and not r["positive"] for r in rows)
    scores = dict(
        recall_at_5=hits / n,
        citation_validity=valid / issued if issued else 0,
        correct_abstentions=rejected,
    )
    return dict(
        **scores,
        bar=BAR,
        passed={k: scores[k] >= v for k, v in BAR.items()},
        answerable=n,
        unanswerable=len(rows) - n,
        hits=hits,
        citations=issued,
        located=sum(r["located"] for r in rows),
        valid=valid,
        supported_answer_rate=valid / n,
        top1=sum(r["rank"] == 1 for r in rows) / n,
        answered_positives=sum(r["positive"] and r["answered"] for r in rows),
    )


def evaluate(
    split: str,
    ask: Callable[[str], Row],
    pages: dict[tuple[str, int], str],
    urls: dict[str, str],
) -> Row:
    predictions = []
    for case in cases(split):
        start = time.perf_counter()
        result = ask(case["question"])
        elapsed = round(1000 * (time.perf_counter() - start), 2)
        predictions.append(dict(**score(case, result, pages, urls), ms=elapsed))
    return dict(split=split, summary=summarize(predictions), rows=predictions)
