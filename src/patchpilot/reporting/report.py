"""Génération du rapport final (Markdown)."""
from __future__ import annotations

from pathlib import Path

from ..schemas import AgentReport


def render_markdown(report: AgentReport) -> str:
    lines: list[str] = []
    lines.append("# Rapport PatchPilot AI")
    lines.append("")
    lines.append(f"*Généré le {report.created_at}*")
    lines.append("")
    lines.append(f"> {report.summary}")
    lines.append("")

    # Ticket ------------------------------------------------------------- #
    lines.append("## Ticket analysé")
    lines.append("")
    if report.ticket.title:
        lines.append(f"**{report.ticket.title}**")
        lines.append("")
    lines.append(report.ticket.description)
    lines.append("")
    if report.analysis.files:
        lines.append(f"- Fichiers cités : `{', '.join(report.analysis.files)}`")
    if report.analysis.functions:
        lines.append(f"- Fonctions citées : `{', '.join(report.analysis.functions)}`")
    if report.analysis.error_types:
        lines.append(f"- Types d'erreur : `{', '.join(report.analysis.error_types)}`")
    lines.append("")

    # Localisation ------------------------------------------------------- #
    lines.append("## Localisation probable")
    lines.append("")
    if report.locations:
        lines.append("| Fichier | Fonction | Score | Justification |")
        lines.append("|---|---|---|---|")
        for loc in report.locations:
            lines.append(
                f"| `{loc.file}` | `{loc.function or '—'}` "
                f"| {loc.score:.2f} | {loc.rationale} |"
            )
    else:
        lines.append("_Aucune localisation déterminée._")
    lines.append("")

    # Bugs similaires ---------------------------------------------------- #
    lines.append("## Bugs historiques similaires (RAG)")
    lines.append("")
    if report.similar_bugs:
        lines.append("| Bug | Projet | Similarité | Fichiers corrigés |")
        lines.append("|---|---|---|---|")
        for bug in report.similar_bugs:
            files = ", ".join(f"`{f}`" for f in bug.changed_files[:3])
            lines.append(f"| `{bug.id}` | {bug.project} | {bug.score:.2f} | {files} |")
    else:
        lines.append("_Index non chargé ou aucun bug similaire._")
    lines.append("")

    # Patch final -------------------------------------------------------- #
    lines.append("## Patch recommandé")
    lines.append("")
    if report.final_patch:
        lines.append(f"*{report.final_patch.rationale}*")
        lines.append("")
        lines.append("```diff")
        lines.append(report.final_patch.diff.rstrip())
        lines.append("```")
    else:
        lines.append("_Aucun patch n'a pu être validé._")
    lines.append("")

    # Boucle de validation ----------------------------------------------- #
    if report.iterations:
        lines.append("## Boucle de validation (patch → test → critique)")
        lines.append("")
        for it in report.iterations:
            tr, cr = it.test_result, it.critic
            lines.append(
                f"### Itération {it.index} — {it.patch.strategy.value} "
                f"(statut : {tr.status.value})"
            )
            lines.append("")
            lines.append(
                f"- Tests : **{tr.passed} passés / {tr.failed} échoués** "
                f"({tr.duration_s}s)"
            )
            if tr.fixed:
                lines.append(f"- Corrigés : {', '.join(tr.fixed)}")
            if tr.regressions:
                lines.append(f"- **Régressions : {', '.join(tr.regressions)}**")
            lines.append(f"- Critique : {cr.feedback}")
            lines.append("")

    # Confiance ---------------------------------------------------------- #
    lines.append("## Score de confiance")
    lines.append("")
    lines.append(f"**{report.confidence:.0%}**")
    lines.append("")
    return "\n".join(lines)


def save_report(report: AgentReport, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(report), encoding="utf-8")
    return path
