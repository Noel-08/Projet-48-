#!/usr/bin/env python3
"""Micro-benchmark de l'étape de localisation RAG (leave-one-out).

Pour chaque bug indexé, on simule un ticket à partir de sa description et on
vérifie si les fichiers réellement corrigés apparaissent dans les top-k bugs
similaires récupérés (le bug lui-même est exclu des résultats).

Métriques : précision fichier top-1 / top-5, temps moyen par requête.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from patchpilot.retrieval.retriever import Retriever  # noqa: E402


def basenames(files: list[str]) -> set[str]:
    return {Path(f).name for f in files}


def run_benchmark(index_dir: str, k: int = 5, limit: int | None = None) -> dict:
    retriever = Retriever.from_directory(index_dir)
    docs = retriever.documents[: limit or len(retriever.documents)]

    top1_hits = topk_hits = evaluated = 0
    durations = []
    for doc in docs:
        if not doc.changed_files:
            continue
        evaluated += 1
        start = time.monotonic()
        results = [
            (d, s) for d, s in retriever.search(doc.description, k=k + 1)
            if d.id != doc.id
        ][:k]
        durations.append(time.monotonic() - start)

        retrieved_files = [f for d, _ in results for f in d.changed_files]
        target = basenames(doc.changed_files)
        if results and target & basenames(results[0][0].changed_files):
            top1_hits += 1
        if target & basenames(retrieved_files):
            topk_hits += 1

    return {
        "index": index_dir,
        "bugs_evalués": evaluated,
        "k": k,
        "top1_fichier": round(top1_hits / max(evaluated, 1), 4),
        f"top{k}_fichier": round(topk_hits / max(evaluated, 1), 4),
        "temps_moyen_requête_s": round(sum(durations) / max(len(durations), 1), 4),
        "temps_total_s": round(sum(durations), 2),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", default="data/index")
    parser.add_argument("-k", type=int, default=5)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args()

    metrics = run_benchmark(args.index, k=args.k, limit=args.limit)
    print(json.dumps(metrics, indent=2, ensure_ascii=False))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8"
        )
