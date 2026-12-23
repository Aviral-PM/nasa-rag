"""Keep all windows within a physical page and preserve source text."""

import hashlib
import json
import re

import numpy as np

from nasa.corpus import DATA, MANIFEST, verified_pages
from nasa.models import MODELS, Model

INDEX = DATA / "index.npz"


def signature() -> str:
    return hashlib.sha256(
        MANIFEST.read_bytes() + json.dumps(MODELS).encode() + b"windows-v2"
    ).hexdigest()


def windows(page: str):
    # Split long paragraphs/tables with overlap. Recombine tiny fragments.
    for sentence in re.split(
        r"(?<!vs\.)(?<!Ref\.)(?<!Fig\.)(?<!Eq\.)(?<!No\.)(?<![A-Z]\.)(?<=[.?!]) (?=[A-Z0-9])",
        page,
    ):
        while len(sentence) > 540:
            end = sentence.rfind(" ", 360, 540)
            if end < 0:
                end = 540
            yield sentence[:end]
            sentence = sentence[end - 135 :].lstrip()
        if sentence:
            yield sentence


def passages(page: str):
    parts = list(windows(page))
    for i, text in enumerate(parts):
        if len(re.findall("[A-Za-z]{2,}", text)) < 3:
            continue
        if len(text) < 65:
            if i + 1 < len(parts) and text + " " + parts[i + 1] in page:
                text = text + " " + parts[i + 1][:320]
            elif i and parts[i - 1] + " " + text in page:
                text = parts[i - 1][-320:] + " " + text
        yield text


def build() -> None:
    pages = verified_pages()
    model = Model("embed", download=True)
    Model("rank", download=True)
    rows = [
        (rid, num, t)
        for (rid, num), page in pages.items()
        for t in dict.fromkeys(passages(page))
    ]
    rows.sort(key=lambda row: len(row[2]))
    vectors = []
    for start in range(0, len(rows), 32):
        vectors.append(model.run([r[2] for r in rows[start : start + 32]]))
        if start % 1024 == 0:
            print(f"Encoded {start} / {len(rows)}", flush=True)
    temp = INDEX.with_suffix(".tmp.npz")
    np.savez_compressed(
        temp,
        rows=json.dumps(rows, ensure_ascii=False),
        vectors=np.vstack(vectors),
        signature=signature(),
    )
    temp.replace(INDEX)
    print(f"{len(rows)} passages from {len(pages)} pages")


if __name__ == "__main__":
    build()
