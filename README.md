# NASA report search

[![Tests and evaluations](https://github.com/Aviral-PM/nasa-rag/actions/workflows/evals.yml/badge.svg?branch=main)](https://github.com/Aviral-PM/nasa-rag/actions/workflows/evals.yml)

The [held-out evaluation](results/test.json) found the reference page for **24 of 24 questions**. The system answered 23 with a passage from the correct PDF page and declined the remaining question. It also declined all 10 questions without an answer in the collection.

[![Development case 15, Orion landing requirement and the preview of PDF page 10](docs/orion.png)](results/dev.json)

## Held-out results

| Measure | Observed | Required |
| --- | ---: | ---: |
| Recall@5 | 24/24 = 1.000 | ≥ 0.85 |
| Citation validity | 23/23 = 1.000 | ≥ 0.95 |
| Correct abstentions | 10/10 | ≥ 8/10 |
| Supported answers | 23/24 = 0.958 | Tracked separately |

[Case 10](evals/test.jsonl#L10) asked what the Orion simulation used launch date to represent. The [first result](results/test.json) was [PDF page 2](https://ntrs.nasa.gov/api/citations/20140005805/downloads/20140005805.pdf#page=2), which says weather. The relevance score of 5.0768 fell below the 6.0 cutoff. That accounts for the one missed answer.

The [same run](results/test.json) measured 82.36 ms median and 149.45 ms p95 over 34 queries on macOS arm64 with Python 3.12.16. Times exclude startup and HTTP. Of 728 physical pages in [20 reports](nasa/manifest.json), 634 contributed 8,048 searchable passages. The other 94 yielded no eligible text.

## What tuning changed

| Run | Reference pages in top five | Valid citations | Correct abstentions |
| --- | ---: | ---: | ---: |
| [Initial development](results/baseline.json) | 23/24 | 22/27 | 6/10 |
| [Final development](results/dev.json) | 24/24 | 21/22 | 10/10 |
| [Held out](results/test.json) | 24/24 | 23/23 | 10/10 |

On [development](results/dev.json), BM25 and MiniLM each placed 23 of 24 reference pages in the top five. Rank fusion placed 20 first. Cross-encoder reranking placed 23 first. On the [held-out split](results/test.json), all four stages reached 24/24 recall@5. This sample shows no held-out recall gain over either component alone.

Read the [scoring protocol](evals/PROTOCOL.md) before interpreting these 34 held-out cases. For example, [development case 13](results/dev.json) failed the single-page rule even though the returned passage also says two drogue parachutes.

## Run locally

Use Python 3.12 and Make. For a different interpreter path, set `PYTHON` when running setup.

```sh
make setup
make index
make serve
```

Open [report search](http://127.0.0.1:8765/) or ask from the repository root.

```sh
.venv/bin/python -m nasa ask "How close to the landing target was Orion required to land?"
make check
make dev
```

See the [operator guide](OPERATIONS.md) for setup, source selection, API usage, checks and reproduction.
