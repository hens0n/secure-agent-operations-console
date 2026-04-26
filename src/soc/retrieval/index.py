from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer  # type: ignore[import-untyped]
from sklearn.metrics.pairwise import cosine_similarity  # type: ignore[import-untyped]

from soc.retrieval.chunker import Chunk


@dataclass(frozen=True)
class RetrievalHit:
    chunk: Chunk
    score: float


class TfidfIndex:
    """Tiny in-memory TF-IDF index over a list of chunks."""

    def __init__(self, chunks: list[Chunk]) -> None:
        self._chunks = chunks
        self._vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        if chunks:
            self._matrix = self._vectorizer.fit_transform(c.text for c in chunks)
        else:
            self._matrix = None

    def search(self, query: str, top_k: int = 5) -> list[RetrievalHit]:
        if not self._chunks or self._matrix is None:
            return []
        q_vec = self._vectorizer.transform([query])
        scores = cosine_similarity(q_vec, self._matrix).ravel()
        top_idx = np.argsort(-scores)[:top_k]
        return [
            RetrievalHit(chunk=self._chunks[int(i)], score=float(scores[int(i)]))
            for i in top_idx
            if scores[int(i)] > 0.0
        ]
