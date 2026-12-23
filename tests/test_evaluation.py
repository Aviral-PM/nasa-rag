import unittest

from evals.harness import cases, score, summarize


class Evaluation(unittest.TestCase):
    def test_separation(self):
        dev, test = cases("dev"), cases("test")
        for field in ("question", "report", "id"):
            self.assertFalse(
                {r[field] for r in dev if field in r}
                & {r[field] for r in test if field in r}
            )

    def test_strict_support(self):
        pages = {("a", 1): "test wrong", ("b", 2): "test right"}
        urls = {"a": "u", "b": "v"}
        case = {"id": "p", "report": "b", "page": 2, "anchor": "right"}

        def predict(answer, gold=case, url="v#page=2"):
            return score(
                gold,
                {
                    "ranking": [{"report": r, "page": p} for r, p in pages],
                    "answer": answer,
                    "citation": {"report": "b", "page": 2, "url": url}
                    if answer
                    else None,
                },
                pages,
                urls,
            )

        rows = [
            predict("test right"),
            predict("test"),
            predict("right", url="v#page=1"),
            predict(None),
            predict("right", {"id": "n"}),
        ]
        s = summarize(rows)
        self.assertEqual(s["recall_at_5"], 1)
        self.assertEqual(s["citation_validity"], 0.25)
        self.assertEqual(s["correct_abstentions"], 0)
        self.assertEqual(summarize([predict(None)])["citation_validity"], 0)
