"""Chargement de la configuration (YAML + variables d'environnement)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml


@dataclass
class Settings:
    data_dir: Path = Path("data")
    index_dir: Path = Path("data/index")
    embedder: str = "auto"  # auto | sentence-transformers | tfidf
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    top_k: int = 5
    max_iterations: int = 3
    test_timeout_s: int = 120
    llm_base_url: Optional[str] = None
    llm_api_key: Optional[str] = None
    llm_model: str = "gpt-4o-mini"
    extra: dict = field(default_factory=dict)


def load_settings(config_path: str | os.PathLike | None = None) -> Settings:
    """Charge la config YAML puis applique les surcharges d'environnement."""
    cfg: dict = {}
    if config_path is None:
        default = Path("configs/default.yaml")
        config_path = default if default.exists() else None
    if config_path:
        with open(config_path, "r", encoding="utf-8") as fh:
            cfg = yaml.safe_load(fh) or {}

    retrieval = cfg.get("retrieval", {})
    agent = cfg.get("agent", {})
    sandbox = cfg.get("sandbox", {})
    llm = cfg.get("llm", {})

    settings = Settings(
        data_dir=Path(cfg.get("data_dir", "data")),
        index_dir=Path(cfg.get("index_dir", "data/index")),
        embedder=os.environ.get("PATCHPILOT_EMBEDDER", cfg.get("embedder", "auto")),
        model_name=cfg.get(
            "model_name", "sentence-transformers/all-MiniLM-L6-v2"
        ),
        top_k=int(retrieval.get("top_k", 5)),
        max_iterations=int(agent.get("max_iterations", 3)),
        test_timeout_s=int(sandbox.get("test_timeout_s", 120)),
        llm_base_url=os.environ.get("PATCHPILOT_LLM_BASE_URL") or llm.get("base_url") or None,
        llm_api_key=os.environ.get("PATCHPILOT_API_KEY") or llm.get("api_key") or None,
        llm_model=os.environ.get("PATCHPILOT_LLM_MODEL", llm.get("model", "gpt-4o-mini")),
    )
    return settings
