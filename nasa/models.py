"""Pinned public models. Only the explicit setup path can download artifacts."""

import numpy as np
import onnxruntime as ort
from tokenizers import Padding, Tokenizer, Truncation

from nasa.corpus import DATA, digest, fetch

ort.disable_telemetry_events()
MODELS = {
    "embed": (
        "sentence-transformers/all-MiniLM-L6-v2",
        "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
        "4278337fd0ff3c68bfb6291042cad8ab363e1d9fbc43dcb499fe91c871902474",
    ),
    "rank": (
        "cross-encoder/ms-marco-MiniLM-L-6-v2",
        "233902d25c440f23af6f7d6e94d2946bac0bee0a",
        "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
        "3573b6b9593cb2f75987a31815d409ca3dd8808629118fd20451bb1a5d90cec7",
    ),
}
WEIGHTS = "model_qint8_arm64.onnx"


class Model:
    def __init__(self, name: str, download: bool = False):
        repo, revision, tok_hash, model_hash = MODELS[name]
        for remote, sha in (
            ("tokenizer.json", tok_hash),
            ("onnx/" + WEIGHTS, model_hash),
        ):
            local = DATA / (name + "-" + remote.split("/")[-1])
            if download:
                fetch(
                    f"https://huggingface.co/{repo}/resolve/{revision}/{remote}",
                    local,
                    sha,
                )
            if digest(local) != sha:
                raise ValueError(f"Invalid model: {local}")
        tokenizer = Tokenizer.from_file(str(DATA / f"{name}-tokenizer.json"))
        tokenizer.padding = Padding()
        tokenizer.truncation = Truncation(max_length=224)
        self.tokenizer = tokenizer.compile()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.session = ort.InferenceSession(
            str(DATA / f"{name}-{WEIGHTS}"), options, providers=["CPUExecutionProvider"]
        )

    def run(self, texts: list[str], query: str | None = None) -> np.ndarray:
        encoded = self.tokenizer.encode_batch(
            texts if query is None else [(query, t) for t in texts]
        )
        ids = np.asarray([e.ids for e in encoded], dtype=np.int64)
        mask = np.asarray([e.attention_mask for e in encoded], dtype=np.int64)
        types = np.asarray([e.type_ids for e in encoded], dtype=np.int64)
        out = self.session.run(
            None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": types}
        )[0]
        if query is not None:
            return out.ravel()
        sums = (out * mask[:, :, None].astype(np.float32)).sum(axis=1)
        return sums / np.maximum(1e-9, np.linalg.norm(sums, axis=1, keepdims=True))
