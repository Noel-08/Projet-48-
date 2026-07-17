"""Construction de l'index vectoriel à partir d'un clone de BugsInPy."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from .data_processing import BugsInPyLoader, build_documents
from .embeddings import get_embedder
from .retrieval import Retriever, VectorIndex


def build_index(
    data_path: str | Path,
    out_dir: str | Path,
    embedder_kind: str = "auto",
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    projects: Optional[list[str]] = None,
    max_bugs: Optional[int] = None,
) -> Retriever:
    """Charge BugsInPy, vectorise les bugs et persiste l'index FAISS."""
    loader = BugsInPyLoader(data_path)
    documents = build_documents(loader.iter_bugs(projects=projects, max_bugs=max_bugs))
    if not documents:
        raise RuntimeError(f"Aucun bug trouvé dans {data_path}")

    embedder = get_embedder(embedder_kind, model_name)
    texts = [doc.text for doc in documents]
    embedder.fit(texts)
    vectors = embedder.encode(texts)

    index = VectorIndex(dim=embedder.dim)
    index.add(vectors)

    retriever = Retriever(embedder, index, documents)
    retriever.save(out_dir)
    return retriever
