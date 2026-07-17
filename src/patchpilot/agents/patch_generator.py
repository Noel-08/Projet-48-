"""Agent 3 — Génération de patchs candidats.

Trois stratégies, combinées et ordonnées :
1. ``rule_based``      : transformations locales guidées par l'analyse du
                         ticket (garde None/vide, accès dict sûr...) ;
2. ``reference_patch`` : réutilisation du patch historique d'un bug similaire ;
3. ``llm``             : synthèse few-shot par LLM (si un backend est configuré).
"""
from __future__ import annotations

import ast
import difflib
import re
from pathlib import Path
from typing import Optional

from ..llm.backend import LLMBackend
from ..schemas import (
    BugDocument,
    Location,
    PatchCandidate,
    PatchStrategy,
    Ticket,
    TicketAnalysis,
)

_MAX_REFERENCE = 2


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #
def _make_diff(old: str, new: str, rel_path: str) -> str:
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
        )
    )


def _pick_function(
    tree: ast.Module, analysis: TicketAnalysis, location: Optional[Location]
) -> Optional[ast.FunctionDef]:
    funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    if not funcs:
        return None
    wanted = list(analysis.functions)
    if location and location.function:
        wanted.insert(0, location.function)
    for name in wanted:
        for func in funcs:
            if func.name == name:
                return func
    keywords = set(analysis.keywords)
    return max(
        funcs,
        key=lambda f: len(set(f.name.lower().split("_")) & keywords),
    )


def _default_return(func: ast.FunctionDef) -> str:
    """Devine une valeur de retour de repli plausible pour la garde."""
    ann = ast.unparse(func.returns) if func.returns is not None else ""
    lowered = ann.lower()
    if "dict" in lowered or "mapping" in lowered:
        return "{}"
    if "list" in lowered or "tuple" in lowered or "set" in lowered:
        return "[]"
    if "str" in lowered:
        return '""'
    if "int" in lowered or "float" in lowered:
        return "0"
    if "bool" in lowered:
        return "False"
    name = func.name.lower()
    if any(tok in name for tok in ("parse", "header", "dict", "mapping", "config")):
        return "{}"
    if any(tok in name for tok in ("list", "collect", "all")):
        return "[]"
    return "None"


def _guard_insert_index(func: ast.FunctionDef) -> int:
    """Index (0-based) où insérer la garde : après le def / la docstring."""
    first = func.body[0]
    if (
        isinstance(first, ast.Expr)
        and isinstance(first.value, ast.Constant)
        and isinstance(first.value.value, str)
    ):
        return first.end_lineno  # juste après la docstring
    return func.lineno  # juste après la ligne "def ...:"


# --------------------------------------------------------------------------- #
# Générateur                                                                   #
# --------------------------------------------------------------------------- #
class PatchGenerator:
    def __init__(self, llm: Optional[LLMBackend] = None):
        self.llm = llm

    # ------------------------------------------------------------------ #
    def generate(
        self,
        ticket: Ticket,
        analysis: TicketAnalysis,
        locations: list[Location],
        similar: list[tuple[BugDocument, float]],
        target_path: Optional[str] = None,
    ) -> list[PatchCandidate]:
        candidates: list[PatchCandidate] = []

        if target_path:
            candidates += self._rule_based(analysis, locations, Path(target_path))

        candidates += self._reference(similar)

        if self.llm is not None:
            llm_candidate = self._llm_candidate(ticket, locations, similar, target_path)
            if llm_candidate is not None:
                candidates.append(llm_candidate)

        # dédoublonnage par contenu du diff
        seen: set[str] = set()
        unique: list[PatchCandidate] = []
        for cand in candidates:
            key = re.sub(r"\s+", " ", cand.diff).strip()
            if cand.diff and key not in seen:
                seen.add(key)
                unique.append(cand)
        return unique

    # ------------------------------------------------------------------ #
    def _reference(
        self, similar: list[tuple[BugDocument, float]]
    ) -> list[PatchCandidate]:
        out = []
        for doc, score in similar[:_MAX_REFERENCE]:
            if doc.patch.strip():
                out.append(
                    PatchCandidate(
                        diff=doc.patch,
                        strategy=PatchStrategy.REFERENCE,
                        source_bug_id=doc.id,
                        rationale=(
                            f"Patch historique de {doc.id} "
                            f"(similarité {score:.2f})"
                        ),
                    )
                )
        return out

    # ------------------------------------------------------------------ #
    def _rule_based(
        self,
        analysis: TicketAnalysis,
        locations: list[Location],
        root: Path,
    ) -> list[PatchCandidate]:
        out: list[PatchCandidate] = []
        for location in locations:
            path = root / location.file
            if not path.is_file():
                continue
            source = path.read_text(encoding="utf-8", errors="replace")
            try:
                tree = ast.parse(source)
            except SyntaxError:
                continue
            func = _pick_function(tree, analysis, location)
            if func is None:
                continue
            if "none_guard" in analysis.error_types or not analysis.error_types:
                out += self._none_guard(source, location.file, func)
            if "key_error" in analysis.error_types:
                candidate = self._key_error(source, location.file, func)
                if candidate is not None:
                    out.append(candidate)
        return out

    # ------------------------------------------------------------------ #
    @staticmethod
    def _none_guard(
        source: str, rel_path: str, func: ast.FunctionDef
    ) -> list[PatchCandidate]:
        """Insère « if not <param>: return <défaut> » en tête de fonction."""
        params = [
            a.arg for a in func.args.args if a.arg not in ("self", "cls")
        ]
        if not params:
            return []
        lines = source.splitlines(keepends=True)
        insert_at = _guard_insert_index(func)
        body_line = lines[min(insert_at, len(lines) - 1)]
        indent = body_line[: len(body_line) - len(body_line.lstrip())] or "    "
        default = _default_return(func)

        out = []
        for param in params:
            guard = [
                f"{indent}if not {param}:\n",
                f"{indent}    return {default}\n",
            ]
            new_lines = lines[:insert_at] + guard + lines[insert_at:]
            out.append(
                PatchCandidate(
                    diff=_make_diff(source, "".join(new_lines), rel_path),
                    strategy=PatchStrategy.RULE,
                    rationale=(
                        f"Garde contre {param} None/vide dans {func.name}()"
                    ),
                )
            )
        return out

    # ------------------------------------------------------------------ #
    @staticmethod
    def _key_error(
        source: str, rel_path: str, func: ast.FunctionDef
    ) -> Optional[PatchCandidate]:
        """Remplace d[clé] par d.get(clé) dans le corps de la fonction."""
        lines = source.splitlines(keepends=True)
        start, end = func.lineno - 1, func.end_lineno
        body = "".join(lines[start:end])
        new_body, n = re.subn(
            r"(\w+)\[((?:'[^']*')|(?:\"[^\"]*\"))\]", r"\1.get(\2)", body
        )
        if n == 0:
            return None
        new_source = "".join(lines[:start]) + new_body + "".join(lines[end:])
        return PatchCandidate(
            diff=_make_diff(source, new_source, rel_path),
            strategy=PatchStrategy.RULE,
            rationale=f"Accès dict sécurisé (.get) dans {func.name}()",
        )

    # ------------------------------------------------------------------ #
    def _llm_candidate(
        self,
        ticket: Ticket,
        locations: list[Location],
        similar: list[tuple[BugDocument, float]],
        target_path: Optional[str],
    ) -> Optional[PatchCandidate]:
        examples = []
        for doc, _ in similar[:2]:
            examples.append(
                f"### Bug similaire {doc.id}\n{doc.description}\n"
                f"Patch :\n```diff\n{doc.patch}\n```"
            )
        source_excerpt = ""
        if target_path and locations:
            path = Path(target_path) / locations[0].file
            if path.is_file():
                source_excerpt = (
                    f"### Fichier {locations[0].file}\n```python\n"
                    + path.read_text(encoding="utf-8", errors="replace")[:4000]
                    + "\n```"
                )
        user = (
            "Tu es un expert en correction de bugs Python. Propose un patch "
            "au format diff unifié (bloc ```diff), sans autre commentaire.\n\n"
            + "\n\n".join(examples)
            + f"\n\n### Ticket\n{ticket.title}\n{ticket.description}\n\n"
            + source_excerpt
        )
        try:
            answer = self.llm.complete(
                system="Tu génères uniquement des diffs unifiés valides.",
                user=user,
            )
        except Exception:
            return None
        match = re.search(r"```diff\s*(.*?)```", answer, re.DOTALL)
        if not match:
            return None
        return PatchCandidate(
            diff=match.group(1).strip() + "\n",
            strategy=PatchStrategy.LLM,
            rationale="Synthèse few-shot par LLM",
        )
