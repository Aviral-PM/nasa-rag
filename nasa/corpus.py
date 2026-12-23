"""Create a catalog from NTRS responses, then reproduce it from pinned PDFs."""

import hashlib
import json
import re
import ssl
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import certifi
import pypdfium2 as pdf

DATA = Path("data")
RAW = DATA / "raw"
MANIFEST = Path(__file__).with_name("manifest.json")
QUERIES = ("Mars helicopter", "Orion", "X-57", "lunar dust")
TYPES = {
    "TECHNICAL_MEMORANDUM",
    "TECHNICAL_PUBLICATION",
    "CONFERENCE_PAPER",
    "CONTRACTOR_REPORT",
}
Record = dict[str, Any]


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(url: str, path: Path, expected: str | None = None) -> None:
    if path.exists():
        if expected and digest(path) != expected:
            raise ValueError(f"Checksum mismatch: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    context = ssl.create_default_context(cafile=certifi.where())
    with (
        urllib.request.urlopen(url, timeout=120, context=context) as src,
        tmp.open("wb") as out,
    ):
        while block := src.read(1024 * 1024):
            out.write(block)
    if expected and digest(tmp) != expected:
        raise ValueError(f"Checksum mismatch: {tmp}")
    tmp.replace(path)


def discover() -> list[Record]:
    records: dict[str, Record] = {}
    for query in QUERIES:
        term = urllib.parse.quote(query)
        cache = RAW / f"{term}.json"
        fetch(f"https://ntrs.nasa.gov/api/citations/search?q={term}&size=50", cache)
        for item in json.loads(cache.read_text())["results"]:
            if item["distribution"] != "PUBLIC" or item["stiType"] not in TYPES:
                continue
            rid = str(item["id"])
            for file in item.get("downloads", []):
                if (
                    file["draft"]
                    or file["type"] != "STI"
                    or not file["name"].lower().endswith(".pdf")
                ):
                    continue
                path = urllib.parse.unquote(file["links"]["original"])
                if not rid.isdecimal() or not path.startswith(
                    f"/api/citations/{rid}/downloads/"
                ):
                    raise ValueError("Unexpected NTRS path")
                records.setdefault(
                    rid,
                    {
                        "id": rid,
                        "query": query,
                        "title": item["title"].strip(),
                        "kind": item["stiType"],
                        "url": "https://ntrs.nasa.gov" + urllib.parse.quote(path),
                    },
                )
                break
    return list(records.values())


def read_pdf(path: Path) -> list[str]:
    pages = []
    with pdf.PdfDocument(path) as document:
        for page in document:
            layer = page.get_textpage()
            s = layer.get_text_bounded()
            layer.close()
            page.close()
            s = re.sub(r"([a-z])-\r?\n([a-z])", r"\1\2", s)
            pages.append(re.sub(r"[\s\x00-\x1f]+", " ", s).strip())
    return pages


def quality(pages: list[str]) -> Record:
    # Heuristics on text extraction only. No relevance labels enter this score.
    legible = sum(len(re.findall(r"[a-zA-Z]{3,}", p)) >= 25 for p in pages)
    chars = sum(map(len, pages))
    clean = sum(c.isalnum() or c.isspace() for p in pages for c in p)
    return {
        "pages": len(pages),
        "text_pages": legible,
        "characters": chars,
        "quality": round(0.7 * legible / len(pages) + 0.3 * clean / max(chars, 1), 4),
    }


def catalog() -> list[Record]:
    return json.loads(MANIFEST.read_text())


def ingest(records: list[Record]) -> tuple[list[Record], dict[tuple[str, int], str]]:
    manifest = []
    pages = {}
    for r in records:
        path = RAW / (r["id"] + ".pdf")
        fetch(r["url"], path, r.get("sha256"))
        texts = read_pdf(path)
        manifest.append({**r, **quality(texts), "sha256": digest(path)})
        pages.update({(r["id"], i): s for i, s in enumerate(texts, 1)})
    return manifest, pages


def verified_pages() -> dict[tuple[str, int], str]:
    manifest, pages = ingest(catalog())
    if manifest != catalog():
        raise ValueError(
            "PDF extraction changed. Check the environment against requirements.lock."
        )
    return pages


if __name__ == "__main__":
    # Candidate manifests never overwrite the evaluated release.
    snapshot, _ = ingest(discover())
    (DATA / "candidate.json").write_text(
        json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n"
    )
