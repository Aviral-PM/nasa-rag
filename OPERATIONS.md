# Operator guide

Run from the repository root. The reference machine uses Python 3.12 on Apple silicon. Use a Python version with matching wheels for the [locked environment](requirements.lock). Make and Node are needed for the full check suite. No API key is needed.

## Build the local collection

1. Run `make setup` to install packages into `.venv`. Use `make setup PYTHON=/path/to/python3.12` if needed.
2. Run `make index` to fetch the pinned public PDFs and models, validate SHA-256 digests, extract pages, and replace the local index. Files in `data/` stay outside Git. A mismatched cache file stops the build. Move that specific file aside and retry only after checking the origin. Never update a digest simply to bypass a mismatch.
3. Start `make serve`. Open [the local app](http://127.0.0.1:8765/). Use Ctrl+C to stop. This is a single-user loopback service. Keep it off public networks. Search and previews use the local index, models and PDFs. Following a NASA link opens the external source.

For new discovery, run `make discover`. [The importer](nasa/corpus.py) requests the [NTRS search API](https://ntrs.nasa.gov/api/citations/search?q=Orion&size=50) once for each of four terms. It keeps the first non-draft STI PDF per public report in the configured publication types. There is no pagination in this snapshot. Discovery reuses cached search JSON. Move the four search JSON files from `data/raw/` aside for a fresh sample. Inspect `data/candidate.json` separately from the evaluated [manifest](nasa/manifest.json). New releases need a new index and an independent evaluation.

Quality estimates text readability. The score is 70% the share of pages containing at least 25 alphabetic words of three or more letters, plus 30% the share of alphanumeric or whitespace characters. It does not judge scientific merit. No OCR runs. Scans, equations, diagrams, tables, ligatures and broken word spacing are weaknesses. Source PDFs remain viewable even if a page has no searchable text.

## Retrieval and evidence

[PDFium extraction](nasa/corpus.py) normalizes whitespace, removes control characters and joins lower-case line-break hyphenation. [Windowing](nasa/index.py) splits on sentence boundaries within each physical page, protects common abbreviations and overlaps long sections. Page one includes the cover. Printed page numbers can differ.

[The engine](nasa/search.py) retrieves passages with BM25 and an exact NumPy dot product over unit-normalized MiniLM vectors. Each path contributes up to 64 ranks to reciprocal rank fusion with offset 20. The MS MARCO cross-encoder scores the first 24 fused candidates. The best passage per distinct page determines the ranking. Below a top logit of 6.0 the system declines to answer. Above the cutoff it returns the extracted passage unchanged. Relevance alone can mistake a related statement for an answer. Cross-page reasoning and free-form synthesis are outside the scope of this release.

Both [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and [ms-marco-MiniLM-L-6-v2](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2) run with the CPU backend in ONNX Runtime. [Artifact pins](nasa/models.py) include both tokenizers. Use the reference architecture when comparing logits. Small differences near the cutoff can change decisions. The interface uses the Brahman OS kit and [Geist fonts](nasa/web/GEIST-OFL.txt).

## API

```sh
curl -sS http://127.0.0.1:8765/api/reports
curl -sS http://127.0.0.1:8765/api/search \
  -H 'Content-Type: application/json' \
  -d '{"question":"How close to the landing target was Orion required to land?"}'
```

Supply a nonempty question up to 500 characters. The response includes an answer, citation with NTRS ID, physical page and PDF link, ranked page candidates, and a raw score. On abstention both answer and citation are null. Candidate pages are diagnostics. Do not treat them as citations. The same object is available with `.venv/bin/python -m nasa ask --json "question"`.

## Verification

- `make check` runs Ruff, JavaScript syntax checks, mypy, unit and local integration tests and the wheel build. Index first. The archive test re-scores saved predictions against PDF text without asking the questions again.
- With the server running, `make browser` uses Chrome and a resolvable Playwright module. Set `NODE_PATH` to an existing module directory when needed. The optional test writes screenshots to `data/screens/`.
- `make dev` evaluates only the development file. `make held-out` explicitly reproduces the frozen test run. Both write timestamped JSON outside the release evidence. Preserve the [original decisions](results/test.json) and use a fresh split for future tuning.
