import tempfile
import unittest
from pathlib import Path

from nasa.corpus import catalog, fetch, quality, verified_pages
from nasa.index import passages
from nasa.search import BM25, Engine, fuse


class Search(unittest.TestCase):
    def test_measurement_survives_split(self):
        text = "Compare a density of 0.1 vs. 0.2 kg at the surface in Fig. 2 for those cases."
        self.assertEqual(list(passages(text)), [text])

    def test_long_text(self):
        text = "Technical report sample sentence " * 100
        for fragment in passages(text):
            self.assertIn(fragment, text)
            self.assertLessEqual(len(fragment), 540)

    def test_fusion(self):
        self.assertEqual(fuse([2, 3], [1, 3])[0], 3)
        self.assertEqual(
            BM25(["module", "module monitor"]).score("monitor").argmax(), 1
        )

    def test_quality(self):
        self.assertEqual(quality([""])["quality"], 0)
        self.assertGreater(
            quality(["nozzle " * 50])["quality"], quality(["/!" * 50])["quality"]
        )

    def test_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample"
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Checksum"):
                fetch("unused", path, "0" * 64)

    def test_manifest(self):
        reports = catalog()
        self.assertEqual(len(reports), len({d["id"] for d in reports}))
        for doc in reports:
            self.assertTrue(
                doc["url"].startswith(
                    "https://ntrs.nasa.gov/api/citations/" + doc["id"] + "/downloads/"
                )
            )
            self.assertRegex(doc["sha256"], "^[0-9a-f]{64}$")
            self.assertTrue(0 <= doc["quality"] <= 1)


class LocalIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine()

    engine: Engine

    def test_all_chunks_are_on_page(self):
        pages = verified_pages()
        for rid, num, text in self.engine.rows:
            self.assertIn(text, pages[rid, num])
        self.assertEqual(len(self.engine.rows), len(self.engine.vectors))

    def test_bad_query(self):
        for q in [" ", "q" * 501]:
            with self.assertRaises(ValueError):
                self.engine.ask(q)

    def test_page_and_abstention(self):
        hit = self.engine.ask(
            "How close to the landing target was Orion required to land?"
        )
        self.assertIn("5.4 nmi", hit["answer"])
        self.assertEqual(hit["citation"]["page"], 10)
        self.assertTrue(hit["citation"]["url"].endswith("#page=10"))
        miss = self.engine.ask("What is the capital of France?")
        self.assertIsNone(miss["answer"])
        self.assertIsNone(miss["citation"])
