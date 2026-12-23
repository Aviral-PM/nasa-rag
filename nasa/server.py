"""Single-user, loopback-only web interface and JSON API."""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pypdfium2 as pdf

from nasa.corpus import RAW, digest
from nasa.search import Engine

WEB = Path(__file__).with_name("web")
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    **{
        "/" + name: (name, "font/woff2")
        for name in ("geist-sans.woff2", "geist-mono.woff2")
    },
}
PDF_LOCK = threading.Lock()


def render_page(report: str, page: int) -> tuple[bytes, int, int]:
    # PDFium is not thread safe. Copy the pixels before releasing the bitmap.
    with PDF_LOCK, pdf.PdfDocument(RAW / f"{report}.pdf") as doc:
        paper = doc[page - 1]
        bitmap = paper.render(
            scale=1500 / max(paper.get_size()),
            rev_byteorder=True,
            force_bitmap_format=pdf.raw.FPDFBitmap_BGRA,
        )
        array = bitmap.to_numpy()
        height, width, _ = array.shape
        return array.tobytes(), width, height


def app(engine: Engine, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, data: bytes, mime: str, status: int = 200, **headers: str):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
            )
            self.send_header("X-Content-Type-Options", "nosniff")
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        def respond(self, obj, status=200):
            self.send(json.dumps(obj).encode(), "application/json", status)

        def do_GET(self):
            if self.path in ASSETS:
                name, mime = ASSETS[self.path]
                self.send((WEB / name).read_bytes(), mime)
                return
            if self.path == "/api/reports":
                self.respond(list(engine.docs.values()))
                return
            match = re.fullmatch(r"/api/page/([0-9]+)/([1-9][0-9]{0,4})", self.path)
            if match:
                rid = match[1]
                n = int(match[2])
                if rid in engine.docs and n <= engine.docs[rid]["pages"]:
                    raw, w, h = render_page(rid, n)
                    self.send(
                        raw, "application/octet-stream", Width=str(w), Height=str(h)
                    )
                    return
            self.respond({"error": "Unknown resource"}, 404)

        def do_POST(self):
            if self.path != "/api/search":
                return self.respond({"error": "Unknown resource"}, 404)
            if self.headers.get_content_type() != "application/json":
                return self.respond({"error": "Expected JSON"}, 415)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 8192:
                    return self.respond({"error": "Invalid body size"}, 413)
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict) or not isinstance(
                    body.get("question"), str
                ):
                    raise ValueError
                result = engine.ask(body["question"])
            except ValueError:
                return self.respond(
                    {"error": "Enter a question of 1 to 500 characters."}, 400
                )
            self.respond(result)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(engine: Engine, port: int):
    for doc in engine.docs.values():
        if digest(RAW / (doc["id"] + ".pdf")) != doc["sha256"]:
            raise ValueError("PDF checksum mismatch")
    with app(engine, port) as http:
        print(f"Open http://127.0.0.1:{http.server_port}", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
