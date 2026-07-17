"""Retriever : couple embedder + index vectoriel + documents."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np

from ..data_processing.document_builder import load_documents
from ..embeddings.embedder import BaseEmbedder
from ..schemas import BugDocument, SimilarBug
from .index import VectorIndex

_PATCH_EXCERPT_CHARS = 600


class Retriever:
    def __init__(
        self,
        embedder: BaseEmbedder,
        index: VectorIndex,
        documents: list[BugDocument],
    ):
        self.embedder = embedder
        self.index = index
        self.documents = documents

    # ------------------------------------------------------------------ #
    @classmethod
    def from_directory(cls, directory: str | Path) -> "Retriever":
        directory = Path(directory)
        embedder = BaseEmbedder.load(directory)
        index = VectorIndex.load(directory)
        documents = load_documents(directory / "documents.jsonl")
        return cls(embedder, index, documents)

    def save(self, directory: str | Path) -> None:
        from ..data_processing.document_builder import save_documents

        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.embedder.save(directory)
        self.index.save(directory)
        save_documents(self.documents, directory / "documents.jsonl")

    # ------------------------------------------------------------------ #
    def search(
        self, query: str, k: int = 5, project: Optional[str] = None
    ) -> list[tuple[BugDocument, float]]:
        """Top-k des bugs les plus similaires à la requête."""
        vector = self.embedder.encode([query])
        # sur-échantillonnage si un filtre projet est demandé
        fetch = k * 4 if project else k
        scores, indices = self.index.search(vector, fetch)
        results: list[tuple[BugDocument, float]] = []
        for score, idx in zip(scores, indices):
            if idx < 0 or idx >= len(self.documents):
                continue
            doc = self.documents[int(idx)]
            if project and doc.project != project:
                continue
            results.append((doc, float(score)))
            if len(results) >= k:
                break
        return results

    def get(self, bug_id: str) -> Optional[BugDocument]:
        for doc in self.documents:
            if doc.id == bug_id:
                return doc
        return None


def to_similar_bugs(results: list[tuple[BugDocument, float]]) -> list[SimilarBug]:
    """Convertit les résultats bruts en SimilarBug (résumé pour l'API)."""
    return [
        SimilarBug(
            id=doc.id,
            project=doc.project,
            score=round(score, 4),
            changed_files=doc.changed_files,
            patch_excerpt=doc.patch[:_PATCH_EXCERPT_CHARS],
        )
        for doc, score in results
    ]
