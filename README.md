# NASA report search

[![Tests and evaluations](https://github.com/Aviral-PM/nasa-rag/actions/workflows/evals.yml/badge.svg?branch=main)](https://github.com/Aviral-PM/nasa-rag/actions/workflows/evals.yml)

This is a local search tool for looking up specific facts in 20 public NASA technical reports on Mars helicopters, Orion, the X-57 aircraft and lunar dust. It is extractive: it returns one passage copied word for word from a report (whitespace is normalized), with a link to the PDF page it came from. It does not generate an answer, and it declines when no passage scores high enough.

The [held-out evaluation](results/test.json) found the reference page for **24 of 24 answerable questions**. The system answered 23 with a passage from the correct PDF page and declined the remaining question. It also declined all 10 questions without an answer in the collection.

> **How far to trust these numbers.** Each split (development and held-out) has 34 questions: 24 answerable and 10 unanswerable. The repository's author wrote all the questions and labels, and no independent annotator checked them. The numbers measure retrieval quality over these 20 reports. They do not measure general accuracy. Read the [evaluation protocol](evals/PROTOCOL.md) for how cases were written and scored.

[![Development case 15, Orion landing requirement and the preview of PDF page 10](docs/orion.png)](results/dev.json)

## Held-out results

| Measure | Observed | Required |
| --- | ---: | ---: |
| Recall@5 | 24/24 = 1.000 | ≥ 0.85 |
| Citation validity | 23/23 = 1.000 | ≥ 0.95 |
| Correct abstentions | 10/10 | ≥ 8/10 |
| Supported answers | 23/24 = 0.958 | Tracked separately |

[Case 10](evals/test.jsonl#L10) asked what the Orion simulation used launch date to represent. The [first result](results/test.json) was [PDF page 2](https://ntrs.nasa.gov/api/citations/20140005805/downloads/20140005805.pdf#page=2), which says weather. The relevance score of 5.0768 fell below the 6.0 cutoff. That accounts for the one missed answer.

The [same run](results/test.json) measured 82.36 ms median and 149.45 ms p95 over 34 queries on macOS arm64 with Python 3.12.16. Times exclude startup and HTTP. Of 728 physical pages in [20 reports](nasa/manifest.json), 634 had at least one searchable passage, for 8,048 passages in all. The other 94 pages had none. A passage needs at least three alphabetic words ([index code](nasa/index.py)), so a page without that much extractable text produces none. The counts are the `pages`, `indexed_pages` and `passages` fields in [results/test.json](results/test.json). The repository does not list which 94 pages they are.

## What tuning changed

The development set is the set the retrieval code and the 6.0 cutoff were tuned on. Its scores show what tuning did on those questions. They are not evidence of performance on new questions.

**Measured on the development set (tuned on):**

| Run | Reference pages in top five | Valid citations | Correct abstentions |
| --- | ---: | ---: | ---: |
| [Initial development](results/baseline.json) | 23/24 | 22/27 | 6/10 |
| [Final development](results/dev.json) | 24/24 | 21/22 | 10/10 |

**Measured on the held-out set (never used for tuning):**

| Run | Reference pages in top five | Valid citations | Correct abstentions |
| --- | ---: | ---: | ---: |
| [Held out](results/test.json) | 24/24 | 23/23 | 10/10 |

On [development](results/dev.json), BM25 and MiniLM each placed 23 of 24 reference pages in the top five. Rank fusion placed 20 first. Cross-encoder reranking placed 23 first. On the [held-out split](results/test.json), all four stages reached 24/24 recall@5. This sample shows no held-out recall gain over either component alone.

Read the [scoring protocol](evals/PROTOCOL.md) before interpreting these 34 held-out cases. For example, in [development case 13](results/dev.json) the system answered "How many drogue parachutes did the Orion crew module deploy?" with a passage from a different report. The returned passage came from report 20140005805 (page 11), not the labelled report 20240000024 (page 2). It does say "two drogue parachutes", but it cites a page the labels do not accept, so the case counts as an invalid citation. The labelled page was ranked second.

## Saved outputs

These are three of the answers the system returned in the held-out run, copied from [results/test.json](results/test.json). Nothing here was re-run for this page. Questions are in [evals/test.jsonl](evals/test.jsonl).

**test-01**: What radius and solidity are given for the optimized MSH hexacopter blade?
> Figure 4 shows the optimized aerodynamic shape for the MSH hexacopter blade, with radius of R = 0.64 m and solidity = 0.142.

Citation: *Mars Science Helicopter Rotor Geometry*, [PDF page 8](https://ntrs.nasa.gov/api/citations/20240013701/downloads/msh-airfoil-rotor-geom-20250203.pdf#page=8). Relevance score 9.6434.

**test-12**: Which Orion hatch design won the weighted AoA analysis?
> The AoA analysis was performed, and results presented to the Orion community: the 10-latch pneumatic design was the clear winner based on the agreed upon weighted criteria (see Figure 5).

Citation: *Design and Test of the Orion Crew Module Launch Abort System Hatch*, [PDF page 4](https://ntrs.nasa.gov/api/citations/20240002934/downloads/Orion_LAS_Hatch_Summary_47th_AMS_Final%20Draft-3.pdf#page=4). Relevance score 6.7011.

**test-22**: How did Apollo astronauts remove dust from camera lenses?
> During the Apollo missions, special brushes were designed and used to remove dust from camera lenses.

Citation: *Lunar Dust Mitigation: A Guide and Reference: First Edition (2021)*, [PDF page 12](https://ntrs.nasa.gov/api/citations/20220018746/downloads/TP-20220018746.pdf#page=12). Relevance score 7.2239.

Titles come from [nasa/manifest.json](nasa/manifest.json). All three were scored as valid citations in the run.

## Run locally

The first setup needs internet access. `make index` downloads the 20 PDFs from ntrs.nasa.gov and two model files from Hugging Face, and checks each against a pinned SHA-256 digest. No API key or account is needed. After the index is built, search runs locally ([operator guide](OPERATIONS.md)).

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
