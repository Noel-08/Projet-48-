"""Schémas de données partagés par tous les composants de PatchPilot AI."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------- #
# Dataset                                                                      #
# --------------------------------------------------------------------------- #
class BugDocument(BaseModel):
    """Un bug historique indexé (issu de BugsInPy)."""

    id: str
    project: str
    bug_id: str
    test_file: str = ""
    changed_files: list[str] = Field(default_factory=list)
    buggy_code: str = ""
    fixed_code: str = ""
    patch: str = ""
    description: str = ""
    text: str = ""  # texte effectivement indexé (description + code)


# --------------------------------------------------------------------------- #
# Entrées                                                                      #
# --------------------------------------------------------------------------- #
class Ticket(BaseModel):
    """Ticket / rapport de bug soumis par un utilisateur."""

    title: str = ""
    description: str
    project: Optional[str] = None
    # Chemin vers un projet Python local à réparer (active la boucle test réelle)
    target_path: Optional[str] = None


class TicketAnalysis(BaseModel):
    """Extraction structurée issue du ticket."""

    files: list[str] = Field(default_factory=list)
    functions: list[str] = Field(default_factory=list)
    error_types: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Sorties des agents                                                           #
# --------------------------------------------------------------------------- #
class Location(BaseModel):
    file: str
    function: Optional[str] = None
    score: float = 0.0
    rationale: str = ""


class SimilarBug(BaseModel):
    id: str
    project: str
    score: float
    changed_files: list[str] = Field(default_factory=list)
    patch_excerpt: str = ""


class PatchStrategy(str, Enum):
    REFERENCE = "reference_patch"  # patch historique réutilisé tel quel
    RULE = "rule_based"            # transformation locale guidée par règles
    LLM = "llm"                    # synthèse par LLM (si configuré)


class PatchCandidate(BaseModel):
    diff: str
    strategy: PatchStrategy
    source_bug_id: Optional[str] = None
    rationale: str = ""


class TestStatus(str, Enum):
    __test__ = False  # évite la collecte par pytest

    SUCCESS = "success"          # tous les tests passent après patch
    FAILURE = "failure"          # des échecs subsistent
    REGRESSION = "regression"    # de nouveaux tests échouent
    PATCH_ERROR = "patch_error"  # patch non applicable
    TEST_ERROR = "test_error"    # erreur / timeout pendant les tests


class TestResult(BaseModel):
    __test__ = False  # évite la collecte par pytest

    status: TestStatus
    passed: int = 0
    failed: int = 0
    failures: list[str] = Field(default_factory=list)
    regressions: list[str] = Field(default_factory=list)
    fixed: list[str] = Field(default_factory=list)
    duration_s: float = 0.0
    output: str = ""


class CriticVerdict(BaseModel):
    accept: bool
    status: TestStatus
    feedback: str


class Iteration(BaseModel):
    index: int
    patch: PatchCandidate
    test_result: TestResult
    critic: CriticVerdict


class AgentReport(BaseModel):
    """Rapport final produit par l'orchestrateur."""

    ticket: Ticket
    analysis: TicketAnalysis
    locations: list[Location] = Field(default_factory=list)
    similar_bugs: list[SimilarBug] = Field(default_factory=list)
    iterations: list[Iteration] = Field(default_factory=list)
    final_patch: Optional[PatchCandidate] = None
    confidence: float = 0.0
    summary: str = ""
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
