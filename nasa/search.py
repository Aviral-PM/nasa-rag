"""First-stage passage search, cross-encoder reranking, then page deduplication."""

import json
import math
import re
from collections import Counter, defaultdict

import numpy as np

from nasa.corpus import Record, catalog
from nasa.index import INDEX, signature
from nasa.models import Model

MIN_LOGIT = 6.0
STOP = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "did",
    "do",
    "does",
    "for",
    "from",
    "had",
    "has",
    "have",
    "how",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "then",
    "this",
    "to",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
}


def terms(text: str) -> list[str]:
    return [
        s for s in re.findall(r"[^\W_]+(?:\.\d+)?", text.casefold()) if s not in STOP
    ]


class BM25:
    def __init__(self, texts: list[str]):
        self.n = len(texts)
        counts = [Counter(terms(t)) for t in texts]
        avg = sum(map(Counter.total, counts)) / self.n
        freq = Counter(k for c in counts for k in c)
        self.postings: dict[str, list[tuple[int, float]]] = defaultdict(list)
        for i, c in enumerate(counts):
            k = 1.2 * (0.25 + 0.75 * c.total() / avg)
            for term, f in c.items():
                idf = math.log((self.n + 1) / (freq[term] + 0.5))
                self.postings[term].append((i, idf * f * 2.2 / (f + k)))

    def score(self, q: str) -> np.ndarray:
        scores = np.zeros(self.n)
        for term in dict.fromkeys(terms(q)):
            for i, s in self.postings.get(term, []):
                scores[i] += s
        return scores


def top(scores: np.ndarray, k: int = 64) -> list[int]:
    return np.argsort(-scores, kind="stable")[:k].tolist()


def fuse(*lists: list[int]) -> list[int]:
    rrf: dict[int, float] = defaultdict(float)
    for ranking in lists:
        for rank, i in enumerate(ranking, 1):
            rrf[i] += 1 / (20 + rank)
    return sorted(rrf, key=rrf.__getitem__, reverse=True)


class Engine:
    def __init__(self):
        with np.load(INDEX, allow_pickle=False) as store:
            if str(store["signature"]) != signature():
                raise ValueError("Stale index. Run make index.")
            self.rows = json.loads(str(store["rows"]))
            self.vectors = store["vectors"]
        self.docs = {r["id"]: r for r in catalog()}
        self.lex = BM25([t for _, _, t in self.rows])
        self.embed = Model("embed")
        self.rank = Model("rank")

    def unique(self, ids: list[int]) -> list[int]:
        seen = set()
        result = []
        for i in ids:
            key = tuple(self.rows[i][:2])
            if key not in seen:
                seen.add(key)
                result.append(i)
                if len(result) == 5:
                    break
        return result

    def pages(self, ids: list[int]) -> list[Record]:
        return [
            {"report": self.rows[i][0], "page": self.rows[i][1]}
            for i in self.unique(ids)
        ]

    def ask(self, question: str, audit: bool = False) -> Record:
        q = " ".join(question.split())
        if not q or len(q) > 500:
            raise ValueError("Enter a question between 1 and 500 characters.")
        sparse = self.lex.score(q)
        bm = [i for i in top(sparse) if sparse[i] > 0]
        similarity = self.vectors @ self.embed.run([q])[0]
        dense = top(similarity)
        hybrid = fuse(bm, dense)
        candidates = hybrid[:24]
        scores = self.rank.run([self.rows[i][2] for i in candidates], q)
        ranked = [candidates[i] for i in top(scores)]
        best = ranked[0]
        rid, page, text = self.rows[best]
        score = float(scores.max())
        accepted = score >= MIN_LOGIT
        result: Record = {
            "ranking": self.pages(ranked),
            "score": round(score, 4),
            "answer": text if accepted else None,
            "citation": {
                "report": rid,
                "page": page,
                "url": f"{self.docs[rid]['url']}#page={page}",
            }
            if accepted
            else None,
        }
        if audit:
            result["stages"] = {
                name: self.pages(ids)
                for name, ids in (("bm25", bm), ("dense", dense), ("fusion", hybrid))
            }
        return result
