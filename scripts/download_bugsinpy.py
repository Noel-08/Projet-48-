#!/usr/bin/env python3
"""Télécharge le benchmark BugsInPy dans data/ (clonage shallow)."""
import argparse
import os
import subprocess
import sys

DATA_PATH = "data"
REPO_URL = "https://github.com/soarsmu/BugsInPy"


def download_dataset(data_path: str = DATA_PATH) -> str:
    os.makedirs(data_path, exist_ok=True)
    path = os.path.join(data_path, "BugsInPy")

    if not os.path.exists(path):
        subprocess.run(
            ["git", "clone", "--depth", "1", REPO_URL, path],
            check=True,
        )
        print("Dataset BugsInPy téléchargé ->", path)
    else:
        print("Dataset déjà présent ->", path)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Télécharge BugsInPy")
    parser.add_argument("--data-path", default=DATA_PATH)
    args = parser.parse_args()
    try:
        download_dataset(args.data_path)
    except subprocess.CalledProcessError as exc:
        print(f"Échec du clonage : {exc}", file=sys.stderr)
        sys.exit(1)
