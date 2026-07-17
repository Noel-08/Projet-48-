"""Encodeurs de texte en vecteurs.

Deux backends :
- ``SentenceTransformerEmbedder`` (all-MiniLM-L6-v2 par défaut) — sémantique ;
- ``TfidfEmbedder`` (scikit-learn) — repli 100 % local sans téléchargement.

``get_embedder("auto")`` choisit le meilleur backend disponible.
"""
from __future__ import annotations

import pickle
from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np


def _normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (vectors / norms).astype(np.float32)


class BaseEmbedder(ABC):
    name: str = "base"

    @abstractmethod
    def fit(self, texts: list[str]) -> "BaseEmbedder": ...

    @abstractmethod
    def encode(self, texts: list[str]) -> np.ndarray: ...

    @property
    @abstractmethod
    def dim(self) -> int: ...

    # Persistance ------------------------------------------------------- #
    def save(self, directory: str | Path) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        with open(directory / "embedder.pkl", "wb") as fh:
            pickle.dump(self, fh)

    @staticmethod
    def load(directory: str | Path) -> "BaseEmbedder":
        with open(Path(directory) / "embedder.pkl", "rb") as fh:
            return pickle.load(fh)


class TfidfEmbedder(BaseEmbedder):
    """TF-IDF (n-grammes de mots + caractères) — repli sans réseau."""

    name = "tfidf"

    def __init__(self, max_features: int = 60_000):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.vectorizer = TfidfVectorizer(
            max_features=max_features,
            ngram_range=(1, 2),
            sublinear_tf=True,
            token_pattern=r"(?u)\b[\w./-]{2,}\b",
        )

    def fit(self, texts: list[str]) -> "TfidfEmbedder":
        self.vectorizer.fit(texts)
        return self

    def encode(self, texts: list[str]) -> np.ndarray:
        matrix = self.vectorizer.transform(texts).toarray()
        return _normalize(matrix)

    @property
    def dim(self) -> int:
        return len(self.vectorizer.vocabulary_)


class SentenceTransformerEmbedder(BaseEmbedder):
    """Sentence-Transformers (par défaut all-MiniLM-L6-v2)."""

    name = "sentence-transformers"

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self._dim = int(self.model.get_sentence_embedding_dimension())

    def fit(self, texts: list[str]) -> "SentenceTransformerEmbedder":
        return self  # pré-entraîné, rien à ajuster

    def encode(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(
            texts, normalize_embeddings=True, show_progress_bar=False
        ).astype(np.float32)

    @property
    def dim(self) -> int:
        return self._dim


def get_embedder(
    kind: str = "auto", model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
) -> BaseEmbedder:
    """Fabrique d'embedder.

    ``auto`` : tente sentence-transformers (téléchargement autorisé), puis
    se replie sur TF-IDF en cas d'indisponibilité.
    """
    if kind in ("auto", "sentence-transformers", "st"):
        try:
            return SentenceTransformerEmbedder(model_name)
        except Exception:
            if kind != "auto":
                raise
            # repli silencieux : TF-IDF 100 % local
    return TfidfEmbedder()
