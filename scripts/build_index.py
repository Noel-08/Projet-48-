#!/usr/bin/env python3
"""Construit l'index vectoriel PatchPilot à partir de BugsInPy.

Usage : python scripts/build_index.py [--data data/BugsInPy] [--out data/index]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from patchpilot.index_builder import build_index  # noqa: E402


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="data/BugsInPy")
    parser.add_argument("--out", default="data/index")
    parser.add_argument("--embedder", default="auto")
    parser.add_argument("--model", default="sentence-transformers/all-MiniLM-L6-v2")
    parser.add_argument("--projects", nargs="*", default=None)
    parser.add_argument("--max-bugs", type=int, default=None)
    args = parser.parse_args()

    retriever = build_index(
        data_path=args.data,
        out_dir=args.out,
        embedder_kind=args.embedder,
        model_name=args.model,
        projects=args.projects,
        max_bugs=args.max_bugs,
    )
    print(f"Index construit : {len(retriever.documents)} bugs -> {args.out}")
