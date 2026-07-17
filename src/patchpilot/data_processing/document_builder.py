"""Construction des documents RAG (texte indexé) à partir des bugs."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable

from ..schemas import BugDocument

_MAX_CODE_CHARS = 1500  # borne l'extrait de code indexé par bug
_IDENT_RE = re.compile(r"[A-Za-z_]\w*")


def _exploded_keywords(doc: BugDocument) -> list[str]:
    """Mots-clés normalisés : noms de fichiers et identifiants éclatés
    (``parse_headers`` -> ``parse headers``) pour rapprocher le vocabulaire
    du code de celui des tickets en langage naturel."""
    tokens: list[str] = []
    for path in [doc.test_file, *doc.changed_files]:
        if not path:
            continue
        p = Path(path)
        tokens += [p.name, p.stem, *p.stem.lower().split("_")]
    code = f"{doc.buggy_code}\n{doc.fixed_code}"
    for ident in _IDENT_RE.findall(code):
        if "_" in ident:
            tokens += ident.lower().split("_")
    return sorted(set(t for t in tokens if len(t) > 1))


def build_text(doc: BugDocument) -> str:
    """Texte riche mais compact : description + fichiers + patch + mots-clés."""
    parts = [
        doc.description,
        f"Projet : {doc.project}.",
    ]
    if doc.test_file:
        parts.append(f"test_file {doc.test_file}.")
    if doc.changed_files:
        parts.append(" ".join(doc.changed_files))
    if doc.buggy_code:
        parts.append("Code bugué :\n" + doc.buggy_code[:_MAX_CODE_CHARS])
    if doc.fixed_code:
        parts.append("Correctif :\n" + doc.fixed_code[:_MAX_CODE_CHARS])
    if doc.patch:
        # le patch complet fournit le contexte (noms de fonctions, commentaires)
        parts.append("Patch :\n" + doc.patch[:_MAX_CODE_CHARS])
    keywords = _exploded_keywords(doc)
    if keywords:
        parts.append("Mots-clés : " + " ".join(keywords))
    return "\n".join(parts)


def build_documents(bugs: Iterable[BugDocument]) -> list[BugDocument]:
    docs = []
    for doc in bugs:
        doc.text = build_text(doc)
        docs.append(doc)
    return docs


def save_documents(docs: Iterable[BugDocument], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for doc in docs:
            fh.write(doc.model_dump_json() + "\n")
    return path


def load_documents(path: str | Path) -> list[BugDocument]:
    docs = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                docs.append(BugDocument(**json.loads(line)))
    return docs
