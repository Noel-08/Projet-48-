"""Orchestrateur — boucle agentique complète :

analyse du ticket -> récupération RAG -> localisation -> génération de
patchs -> [sandbox : appliquer -> tester -> critiquer] x N -> rapport.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from ..config import Settings
from ..llm.backend import LLMBackend
from ..retrieval.retriever import Retriever, to_similar_bugs
from ..sandbox.runner import SandboxRunner
from ..schemas import (
    AgentReport,
    Iteration,
    PatchCandidate,
    TestResult,
    TestStatus,
    Ticket,
)
from .bug_analyzer import BugAnalyzer
from .code_locator import CodeLocator
from .critic import CriticAgent
from .patch_generator import PatchGenerator


class PatchPilotOrchestrator:
    def __init__(
        self,
        retriever: Optional[Retriever] = None,
        settings: Optional[Settings] = None,
        llm: Optional[LLMBackend] = None,
    ):
        self.settings = settings or Settings()
        self.retriever = retriever
        self.llm = llm
        self.analyzer = BugAnalyzer()
        self.locator = CodeLocator()
        self.generator = PatchGenerator(llm)
        self.critic = CriticAgent()

    # ------------------------------------------------------------------ #
    @classmethod
    def from_index(
        cls, index_dir: str | Path, settings: Optional[Settings] = None
    ) -> "PatchPilotOrchestrator":
        settings = settings or Settings()
        retriever = Retriever.from_directory(index_dir)
        llm = LLMBackend.from_settings(settings)
        return cls(retriever=retriever, settings=settings, llm=llm)

    # ------------------------------------------------------------------ #
    def run(self, ticket: Ticket) -> AgentReport:
        analysis = self.analyzer.analyze(ticket)
        query = f"{ticket.title}\n{ticket.description}".strip()

        similar_raw = (
            self.retriever.search(query, k=self.settings.top_k, project=ticket.project)
            if self.retriever is not None
            else []
        )
        similar = to_similar_bugs(similar_raw)
        locations = self.locator.locate(
            ticket, analysis, similar_raw, ticket.target_path
        )
        candidates = self.generator.generate(
            ticket, analysis, locations, similar_raw, ticket.target_path
        )

        iterations: list[Iteration] = []
        final_patch: Optional[PatchCandidate] = None
        validated = False

        if ticket.target_path:
            validated = True
            with SandboxRunner(
                ticket.target_path, timeout_s=self.settings.test_timeout_s
            ) as sandbox:
                baseline = sandbox.run_tests()
                for idx, candidate in enumerate(candidates[: self.settings.max_iterations]):
                    sandbox.reset()
                    try:
                        sandbox.apply_patch(candidate.diff)
                        test_result = sandbox.run_tests()
                    except Exception as exc:  # patch non applicable
                        test_result = TestResult(
                            status=TestStatus.PATCH_ERROR, output=str(exc)
                        )
                    verdict = self.critic.evaluate(baseline, test_result, candidate)
                    iterations.append(
                        Iteration(
                            index=idx + 1,
                            patch=candidate,
                            test_result=test_result,
                            critic=verdict,
                        )
                    )
                    if verdict.accept:
                        final_patch = candidate
                        break
        elif candidates:
            final_patch = candidates[0]  # proposition non validée

        confidence = self._confidence(similar_raw, iterations, final_patch, validated)
        summary = self._summary(iterations, final_patch, validated)
        return AgentReport(
            ticket=ticket,
            analysis=analysis,
            locations=locations,
            similar_bugs=similar,
            iterations=iterations,
            final_patch=final_patch,
            confidence=confidence,
            summary=summary,
        )

    # ------------------------------------------------------------------ #
    @staticmethod
    def _confidence(similar, iterations, final_patch, validated) -> float:
        sim = max(0.0, min(1.0, similar[0][1])) if similar else 0.0
        if validated:
            applied = any(
                it.test_result.status != TestStatus.PATCH_ERROR for it in iterations
            )
            success = final_patch is not None and any(it.critic.accept for it in iterations)
            conf = 0.25 * sim + 0.15 * float(applied) + 0.55 * float(success)
            return round(min(conf, 0.99), 2)
        conf = 0.45 * sim + 0.10 * float(final_patch is not None)
        return round(min(conf, 0.65), 2)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _summary(iterations, final_patch, validated) -> str:
        if not validated:
            if final_patch:
                return (
                    "Patch proposé à partir de bugs historiques similaires "
                    "(non validé : aucun projet cible fourni)."
                )
            return "Aucun patch candidat trouvé."
        if final_patch is not None:
            last = next(
                it for it in reversed(iterations) if it.patch == final_patch
            )
            return (
                f"Patch validé par les tests en {last.index} itération(s) "
                f"({last.test_result.passed} tests passés, "
                f"{len(last.test_result.fixed)} corrigé(s), "
                f"{len(last.test_result.regressions)} régression(s))."
            )
        return (
            f"Aucun patch validé après {len(iterations)} itération(s) : "
            + (iterations[-1].critic.feedback if iterations else "")
        )
