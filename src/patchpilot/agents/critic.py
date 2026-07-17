"""Agent 4 — Critique : évalue le résultat des tests après application
d'un patch et décide de la poursuite de la boucle."""
from __future__ import annotations

from ..schemas import CriticVerdict, PatchCandidate, TestResult, TestStatus


def _names(failures: list[str]) -> set[str]:
    return {f.split(" — ")[0] for f in failures}


class CriticAgent:
    def evaluate(
        self,
        before: TestResult,
        after: TestResult,
        candidate: PatchCandidate,
    ) -> CriticVerdict:
        if after.status == TestStatus.PATCH_ERROR:
            return CriticVerdict(
                accept=False,
                status=TestStatus.PATCH_ERROR,
                feedback=(
                    "Patch non applicable au projet cible "
                    f"({after.output[:200]}). Essayer un autre candidat."
                ),
            )
        if after.status == TestStatus.TEST_ERROR:
            return CriticVerdict(
                accept=False,
                status=TestStatus.TEST_ERROR,
                feedback=f"Exécution des tests en échec : {after.output[:200]}",
            )

        failing_before = _names(before.failures)
        failing_after = _names(after.failures)
        after.fixed = sorted(failing_before - failing_after)
        after.regressions = sorted(failing_after - failing_before)

        if after.status == TestStatus.SUCCESS:
            after.status = TestStatus.SUCCESS
            return CriticVerdict(
                accept=True,
                status=TestStatus.SUCCESS,
                feedback=(
                    f"Tous les tests passent ({after.passed} OK, "
                    f"{len(after.fixed)} corrigé(s), aucune régression)."
                ),
            )
        if after.regressions:
            after.status = TestStatus.REGRESSION
            return CriticVerdict(
                accept=False,
                status=TestStatus.REGRESSION,
                feedback=(
                    "Régressions détectées : "
                    + "; ".join(after.regressions)
                    + ". Patch rejeté, essayer une autre stratégie."
                ),
            )
        if after.fixed:
            return CriticVerdict(
                accept=False,
                status=TestStatus.FAILURE,
                feedback=(
                    f"Progrès partiel : {len(after.fixed)} test(s) corrigé(s), "
                    f"reste {after.failed} échec(s) : "
                    + "; ".join(after.failures[:3])
                ),
            )
        return CriticVerdict(
            accept=False,
            status=TestStatus.FAILURE,
            feedback=(
                "Aucun effet sur les échecs existants : "
                + "; ".join(after.failures[:3] or ["(aucun détail)"])
            ),
        )
