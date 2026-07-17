"""Chargement du benchmark BugsInPy.

Structure attendue (https://github.com/soarsmu/BugsInPy) :

    <path>/projects/<projet>/bugs/<id>/
        bug.info        # variables shell : test_file, buggy_commit_id, ...
        bug_patch.txt   # diff unifié du correctif
        run_test.sh
        setup.sh
        requirements.txt
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Iterator, Optional

from ..schemas import BugDocument

_INFO_RE = re.compile(r'^(\w+)="([^"]*)"', re.MULTILINE)


def parse_bug_info(text: str) -> dict:
    """Parse un fichier bug.info (format shell cle="valeur")."""
    return {m.group(1): m.group(2) for m in _INFO_RE.finditer(text)}


def parse_patch(patch: str) -> tuple[list[str], str, str]:
    """Extrait (fichiers modifiés, lignes supprimées, lignes ajoutées) d'un diff."""
    files: list[str] = []
    buggy_lines: list[str] = []
    fixed_lines: list[str] = []
    for line in patch.splitlines():
        if line.startswith("diff --git"):
            m = re.search(r"a/(\S+)\s+b/(\S+)", line)
            if m and m.group(2) not in files:
                files.append(m.group(2))
        elif line.startswith("---") or line.startswith("+++"):
            continue
        elif line.startswith("-"):
            buggy_lines.append(line[1:])
        elif line.startswith("+"):
            fixed_lines.append(line[1:])
    return files, "\n".join(buggy_lines), "\n".join(fixed_lines)


class BugsInPyLoader:
    """Itère sur les bugs d'un clone local de BugsInPy."""

    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"Dépôt BugsInPy introuvable : {self.path}")

    # ------------------------------------------------------------------ #
    def load_projects(self) -> list[str]:
        projects_dir = self.path / "projects"
        if not projects_dir.is_dir():
            return []
        return sorted(
            p.name for p in projects_dir.iterdir() if (p / "bugs").is_dir()
        )

    # ------------------------------------------------------------------ #
    def load_bug_files(self) -> list[str]:
        """Tous les fichiers .py du dépôt (utilitaire de compatibilité)."""
        return [str(p) for p in self.path.rglob("*.py")]

    # ------------------------------------------------------------------ #
    def iter_bugs(
        self, projects: Optional[list[str]] = None, max_bugs: Optional[int] = None
    ) -> Iterator[BugDocument]:
        """Produit un BugDocument par bug du benchmark."""
        wanted = projects or self.load_projects()
        count = 0
        for project in wanted:
            bugs_dir = self.path / "projects" / project / "bugs"
            if not bugs_dir.is_dir():
                continue
            for bug_dir in sorted(
                (d for d in bugs_dir.iterdir() if d.is_dir()),
                key=lambda d: int(d.name) if d.name.isdigit() else d.name,
            ):
                patch_file = bug_dir / "bug_patch.txt"
                info_file = bug_dir / "bug.info"
                if not patch_file.exists():
                    continue
                patch = patch_file.read_text(encoding="utf-8", errors="replace")
                info = (
                    parse_bug_info(info_file.read_text(encoding="utf-8", errors="replace"))
                    if info_file.exists()
                    else {}
                )
                files, buggy_code, fixed_code = parse_patch(patch)
                bug_id = bug_dir.name
                description = self._describe(project, bug_id, info, files)
                yield BugDocument(
                    id=f"{project}_{bug_id}",
                    project=project,
                    bug_id=bug_id,
                    test_file=info.get("test_file", ""),
                    changed_files=files,
                    buggy_code=buggy_code,
                    fixed_code=fixed_code,
                    patch=patch,
                    description=description,
                )
                count += 1
                if max_bugs is not None and count >= max_bugs:
                    return

    # ------------------------------------------------------------------ #
    @staticmethod
    def _describe(project: str, bug_id: str, info: dict, files: list[str]) -> str:
        """Synthétise une description textuelle du bug pour l'indexation."""
        parts = [f"Bug #{bug_id} du projet Python {project}."]
        if info.get("test_file"):
            parts.append(f"Test associé : {info['test_file']}.")
        if files:
            parts.append("Fichiers corrigés : " + ", ".join(files) + ".")
        return " ".join(parts)
