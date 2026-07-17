"""Index vectoriel FAISS (cosinus via produit scalaire sur vecteurs normalisés).

Repli NumPy automatique si FAISS n'est pas installé.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

try:
    import faiss  # type: ignore

    _HAS_FAISS = True
except ImportError:  # pragma: no cover
    _HAS_FAISS = False


class VectorIndex:
    """Index de similarité cosinus avec persistance disque."""

    def __init__(self, dim: int, use_faiss: bool = True):
        self.dim = dim
        self.use_faiss = use_faiss and _HAS_FAISS
        if self.use_faiss:
            self._index = faiss.IndexFlatIP(dim)
            self._matrix: np.ndarray | None = None
        else:
            self._index = None
            self._matrix = np.zeros((0, dim), dtype=np.float32)

    # ------------------------------------------------------------------ #
    def __len__(self) -> int:
        if self.use_faiss:
            return int(self._index.ntotal)
        return int(self._matrix.shape[0])

    def add(self, vectors: np.ndarray) -> None:
        vectors = np.asarray(vectors, dtype=np.float32)
        if self.use_faiss:
            self._index.add(vectors)
        else:
            self._matrix = np.vstack([self._matrix, vectors])

    def search(self, query: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        """Retourne (scores, indices) des k plus proches voisins."""
        query = np.asarray(query, dtype=np.float32).reshape(1, -1)
        k = min(k, len(self))
        if k == 0:
            return np.array([]), np.array([])
        if self.use_faiss:
            scores, idx = self._index.search(query, k)
            return scores[0], idx[0]
        sims = (self._matrix @ query[0]).astype(np.float32)
        idx = np.argsort(-sims)[:k]
        return sims[idx], idx

    # Persistance ------------------------------------------------------- #
    def save(self, directory: str | Path) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        if self.use_faiss:
            faiss.write_index(self._index, str(directory / "index.faiss"))
        else:
            np.save(directory / "index.npy", self._matrix)
        (directory / "index.meta").write_text(
            f"dim={self.dim}\nfaiss={int(self.use_faiss)}\n", encoding="utf-8"
        )

    @classmethod
    def load(cls, directory: str | Path) -> "VectorIndex":
        directory = Path(directory)
        meta = dict(
            line.split("=")
            for line in (directory / "index.meta").read_text().splitlines()
        )
        obj = cls(dim=int(meta["dim"]), use_faiss=bool(int(meta["faiss"])))
        if obj.use_faiss:
            obj._index = faiss.read_index(str(directory / "index.faiss"))
        else:
            obj._matrix = np.load(directory / "index.npy")
        return obj
