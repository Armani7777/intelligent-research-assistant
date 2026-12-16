"""bge-small-en-v1.5 sentence embeddings (the dense half of the paper-2 text channel), run with ONNX Runtime.

Matches the experiment encoder (thesis/stage9/encode_oa.py: sentence-transformers, max_seq_length 512,
normalize_embeddings=True): same weights (the official ONNX export in the model repo, pinned revision), the
repo's sentence-transformers modules Transformer -> Pooling(cls) -> Normalize, input "title [SEP] abstract".
Numerical parity with a sentence-transformers run is NOT measured here (torch is not installable in this
environment and no recorded vectors were kept); see docs/DECISIONS.md D-041.

The model (MIT licence, about 133 MB) is not in git. `python manage.py fetch_embedding_model` downloads the pinned
revision into IRA_EMBED_MODEL_DIR and checks its SHA-256. Without it, `get()` returns None and the algorithm
falls back to BM25 only, which it records in the run log.
"""

import hashlib
import threading
from collections import OrderedDict
from pathlib import Path

import numpy as np
from django.conf import settings

REPO = "BAAI/bge-small-en-v1.5"
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
FILES = {
    "onnx/model.onnx": "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
}
MAX_LEN = 512
BATCH = 32
CACHE_SIZE = 20000

_lock = threading.Lock()
_encoder = None
_load_failed = False


def model_dir() -> Path:
    return Path(settings.IRA_EMBED_MODEL_DIR)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class Encoder:
    name = f"{REPO}@{REVISION[:7]} (onnx, cls, l2)"

    def __init__(self, directory: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.tok = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tok.enable_truncation(MAX_LEN)
        self.tok.enable_padding()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = settings.IRA_EMBED_THREADS
        self.sess = ort.InferenceSession(
            str(directory / "onnx" / "model.onnx"), opts, providers=["CPUExecutionProvider"]
        )
        self.inputs = {i.name for i in self.sess.get_inputs()}
        self.cache: OrderedDict[str, np.ndarray] = OrderedDict()

    def _run(self, texts: list[str]) -> np.ndarray:
        enc = self.tok.encode_batch(texts)
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": np.array([e.attention_mask for e in enc], dtype=np.int64)}
        if "token_type_ids" in self.inputs:
            feed["token_type_ids"] = np.zeros_like(ids)
        cls = self.sess.run(None, feed)[0][:, 0].astype(np.float32)
        return cls / np.maximum(np.linalg.norm(cls, axis=1, keepdims=True), 1e-12)

    def encode_private(self, text: str) -> np.ndarray:
        """One vector for user text (the project description): computed, never cached or stored."""
        return self._run([text])[0]

    def encode(self, texts: list[str]) -> np.ndarray:
        """Unit vectors, one row per text. Vectors are cached by SHA-256 of (model revision, text): in process (LRU)
        and in the database (EmbeddingCache), so the same OpenAlex work is encoded once per installation."""
        from .models import EmbeddingCache

        keys = [hashlib.sha256(f"{REVISION}\n{t}".encode()).hexdigest() for t in texts]
        with _lock:
            missing = {k: t for k, t in zip(keys, texts, strict=True) if k not in self.cache}
        if missing:
            stored = EmbeddingCache.objects.filter(key__in=list(missing)).values_list("key", "vector")
            with _lock:
                for k, v in stored:
                    self.cache[k] = np.frombuffer(bytes(v), dtype=np.float32)
                    missing.pop(k, None)
        todo = sorted(missing.items(), key=lambda kt: len(kt[1]))
        for i in range(0, len(todo), BATCH):  # length-sorted batches pad less
            chunk = todo[i : i + BATCH]
            vecs = self._run([t for _, t in chunk])
            EmbeddingCache.objects.bulk_create(
                [EmbeddingCache(key=k, vector=v.tobytes()) for (k, _), v in zip(chunk, vecs, strict=True)],
                ignore_conflicts=True,
            )
            with _lock:
                for (k, _), v in zip(chunk, vecs, strict=True):
                    self.cache[k] = v
        with _lock:
            while len(self.cache) > CACHE_SIZE:
                self.cache.popitem(last=False)
        with _lock:
            out = np.stack([self.cache[k] for k in keys]) if keys else np.zeros((0, 384), np.float32)
            for k in keys:
                self.cache.move_to_end(k)
        return out


def paper_text(title: str, abstract: str) -> str:
    return f"{title or ''} [SEP] {abstract or ''}"


def get() -> Encoder | None:
    """The shared encoder, or None when the model files are missing or embeddings are switched off."""
    global _encoder, _load_failed
    if not settings.IRA_EMBEDDINGS or _load_failed:
        return None
    if _encoder is None:
        d = model_dir()
        if not all((d / f).is_file() for f in FILES):
            return None
        with _lock:
            if _encoder is None:
                try:
                    _encoder = Encoder(d)
                except Exception:  # noqa: BLE001 - a broken model must not break recommendations
                    _load_failed = True
                    return None
    return _encoder
