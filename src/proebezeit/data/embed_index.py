"""ESCO label index for shortlisting (DECISION_LOG D17, D24).

The encoder is injected; ``load_e5`` loads ``intfloat/multilingual-e5-small`` lazily (optional extra
``embed``) so nothing heavy is imported unless the index is used. Vectors are L2-normalised float32;
the index is stored as ``vectors.npy`` + ``ids.json``.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np

E5_MODEL = "intfloat/multilingual-e5-small"
TOP_K = 10


class Encoder(Protocol):
    def __call__(self, texts: Sequence[str]) -> np.ndarray: ...


def load_e5(model: str = E5_MODEL) -> Encoder:
    from sentence_transformers import SentenceTransformer  # noqa: PLC0415 - lazy, optional extra

    st = SentenceTransformer(model, device="cpu")

    def enc(texts: Sequence[str]) -> np.ndarray:
        out: np.ndarray = np.asarray(st.encode(list(texts), normalize_embeddings=True), np.float32)
        return out

    return enc


def _norm(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float32)
    n = np.linalg.norm(v, axis=1, keepdims=True)
    n[n == 0] = 1.0
    out: np.ndarray = v / n
    return out


class LabelIndex:
    def __init__(self, ids: list[str], vectors: np.ndarray) -> None:
        if len(ids) != vectors.shape[0]:
            raise ValueError("ids and vectors differ in length")
        self.ids, self.vectors = ids, _norm(vectors)

    @classmethod
    def build(cls, items: Sequence[tuple[str, str]], encoder: Encoder) -> LabelIndex:
        """``items`` = (uri, label); one row per label, so a URI may appear several times."""
        ids = [u for u, _ in items]
        return cls(ids, encoder([f"passage: {label}" for _, label in items]))

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "vectors.npy", self.vectors)
        (folder / "ids.json").write_text(json.dumps(self.ids), encoding="utf-8")

    @classmethod
    def load(cls, folder: Path) -> LabelIndex:
        ids = json.loads((folder / "ids.json").read_text(encoding="utf-8"))
        return cls(ids, np.load(folder / "vectors.npy"))

    def search(self, query: str, encoder: Encoder, k: int = TOP_K) -> list[tuple[str, float]]:
        q = _norm(encoder([f"query: {query}"]))[0]
        sims = self.vectors @ q
        order = np.lexsort((np.arange(sims.size), -sims))  # ties: lower row first
        out: list[tuple[str, float]] = []
        seen: set[str] = set()
        for i in order:
            uri = self.ids[int(i)]
            if uri not in seen:
                seen.add(uri)
                out.append((uri, float(sims[int(i)])))
            if len(out) == k:
                break
        return out
