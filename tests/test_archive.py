"""Re-score archived decisions without issuing new queries or loading models."""

import json
import unittest
from pathlib import Path

from evals.harness import cases, score, summarize
from nasa.corpus import MANIFEST, catalog, digest, verified_pages


class Archive(unittest.TestCase):
    def test_evidence(self):
        pages = verified_pages()
        urls = {r["id"]: r["url"] for r in catalog()}
        for name in ["baseline", "dev", "test"]:
            run = json.loads(Path(f"results/{name}.json").read_text())
            split = run["split"]
            self.assertEqual(run["manifest_sha256"], digest(MANIFEST))
            self.assertEqual(
                run["dataset_sha256"], digest(Path(f"evals/{split}.jsonl"))
            )
            for filename, expected in run.get("files", {}).items():
                self.assertEqual(digest(Path(filename)), expected, filename)
            rescored = []
            for row, case in zip(run["rows"], cases(split), strict=True):
                answer = {key: row[key] for key in ("ranking", "citation", "answer")}
                checked = score(case, answer, pages, urls)
                for field, value in checked.items():
                    self.assertEqual(row[field], value, (name, case["id"], field))
                rescored.append(checked)
            self.assertEqual(run["summary"], summarize(rescored))
