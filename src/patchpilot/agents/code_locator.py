"""Agent 2 — Localisation du code fautif.

Combine :
- les fichiers corrigés par les bugs historiques similaires (vote pondéré) ;
- les fichiers explicitement cités dans le ticket ;
- le recouvrement lexical entre le ticket et les fichiers du projet cible
  (quand un chemin de projet est fourni).
"""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Optional

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_TEST_FILE_RE = re.compile(r"(^test_|_test\.py$|/tests?/)")

from ..schemas import BugDocument, Location, Ticket, TicketAnalysis

_MAX_CONTENT_CHARS = 20_000


class CodeLocator:
    def locate(
        self,
        ticket: Ticket,
        analysis: TicketAnalysis,
        similar: list[tuple[BugDocument, float]],
        target_path: Optional[str] = None,
        max_locations: int = 3,
    ) -> list[Location]:
        votes: dict[str, float] = {}
        sources: dict[str, list[str]] = {}

        # 1) votes issus des bugs similaires
        for rank, (doc, score) in enumerate(similar):
            weight = max(score, 0.0) / (rank + 1)
            for path in doc.changed_files:
                votes[path] = votes.get(path, 0.0) + weight
                sources.setdefault(path, []).append(doc.id)

        # 2) fichiers cités dans le ticket
        for path in analysis.files:
            votes[path] = votes.get(path, 0.0) + 1.0
            sources.setdefault(path, []).append("ticket")

        # 3) si un projet cible est fourni : recouvrement lexical local
        if target_path:
            return self._locate_in_target(
                analysis, votes, sources, Path(target_path), max_locations
            )
        return self._rank(votes, sources, max_locations)

    # ------------------------------------------------------------------ #
    def _rank(
        self,
        votes: dict[str, float],
        sources: dict[str, list[str]],
        max_locations: int,
    ) -> list[Location]:
        if not votes:
            return []
        best = max(votes.values())
        ranked = sorted(votes.items(), key=lambda kv: -kv[1])[:max_locations]
        return [
            Location(
                file=path,
                score=round(score / best, 4),
                rationale="bugs similaires : " + ", ".join(sources[path][:3]),
            )
            for path, score in ranked
        ]

    # ------------------------------------------------------------------ #
    def _locate_in_target(
        self,
        analysis: TicketAnalysis,
        votes: dict[str, float],
        sources: dict[str, list[str]],
        root: Path,
        max_locations: int,
    ) -> list[Location]:
        keywords = set(analysis.keywords)
        candidates: dict[str, float] = {}
        why: dict[str, list[str]] = {}

        for py_file in root.rglob("*.py"):
            if any(part.startswith((".", "_")) for part in py_file.parts):
                continue
            rel = str(py_file.relative_to(root))
            try:
                content = py_file.read_text(
                    encoding="utf-8", errors="replace"
                )[:_MAX_CONTENT_CHARS]
            except OSError:
                continue
            tokens = set(_TOKEN_RE.findall((rel + " " + content).lower()))
            overlap = len(keywords & tokens) / max(len(keywords), 1)
            # pénalise les fichiers de test : on répare la source, pas les tests
            if _TEST_FILE_RE.search(rel):
                overlap *= 0.3
            # votes historiques sur le même nom de fichier
            historical = sum(
                v for path, v in votes.items() if Path(path).name == py_file.name
            )
            ticket_mention = 1.0 if py_file.name in {
                Path(f).name for f in analysis.files
            } else 0.0
            score = 2.0 * overlap + historical + ticket_mention
            if score > 0:
                candidates[rel] = score
                why[rel] = [
                    f"recouvrement={overlap:.2f}",
                    f"historique={historical:.2f}",
                ] + (["ticket"] if ticket_mention else [])

        if not candidates:
            return []
        best = max(candidates.values())
        ranked = sorted(candidates.items(), key=lambda kv: -kv[1])[:max_locations]
        locations = []
        for rel, score in ranked:
            locations.append(
                Location(
                    file=rel,
                    function=self._find_function(root / rel, analysis),
                    score=round(score / best, 4),
                    rationale="; ".join(why[rel]),
                )
            )
        return locations

    # ------------------------------------------------------------------ #
    @staticmethod
    def _find_function(path: Path, analysis: TicketAnalysis) -> Optional[str]:
        """Fonction citée dans le ticket si elle existe dans le fichier."""
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except (SyntaxError, OSError):
            return None
        functions = {
            node.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        for name in analysis.functions:
            if name in functions:
                return name
        return None
