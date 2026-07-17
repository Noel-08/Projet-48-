"""Interface Streamlit de PatchPilot AI.

Lancement : streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from patchpilot.agents.orchestrator import PatchPilotOrchestrator  # noqa: E402
from patchpilot.config import load_settings  # noqa: E402
from patchpilot.reporting import render_markdown  # noqa: E402
from patchpilot.schemas import Ticket  # noqa: E402

st.set_page_config(page_title="PatchPilot AI", page_icon="🛠️", layout="wide")


@st.cache_resource
def get_orchestrator() -> PatchPilotOrchestrator:
    settings = load_settings(ROOT / "configs" / "default.yaml")
    try:
        return PatchPilotOrchestrator.from_index(ROOT / settings.index_dir, settings)
    except Exception:
        return PatchPilotOrchestrator(settings=settings)


orch = get_orchestrator()

st.title("🛠️ PatchPilot AI")
st.caption(
    "Agent de recommandation de correctifs Python — RAG sur BugsInPy, "
    "boucle patch → test → critique."
)

with st.sidebar:
    st.header("État du système")
    indexed = len(orch.retriever.index) if orch.retriever else 0
    st.metric("Bugs indexés", indexed)
    st.write(
        "Mode RAG :",
        "✅ activé" if orch.retriever else "⚠️ désactivé (index absent)",
    )
    st.write("LLM :", "✅ configuré" if orch.llm else "— (mode local)")

with st.form("ticket_form"):
    title = st.text_input("Titre du ticket", "Crash when request header is empty")
    description = st.text_area(
        "Description du bug",
        "parse_headers() raises TypeError: NoneType object is not iterable "
        "when the request has no headers.",
        height=120,
    )
    col1, col2 = st.columns(2)
    with col1:
        project = st.text_input("Projet (optionnel, filtre RAG)", "")
    with col2:
        target = st.text_input(
            "Projet cible à réparer (chemin local, optionnel)",
            str(ROOT / "examples" / "demo_project"),
        )
    submitted = st.form_submit_button("🚀 Analyser et proposer un patch")

if submitted:
    ticket = Ticket(
        title=title,
        description=description,
        project=project or None,
        target_path=target or None,
    )
    if target and not Path(target).is_dir():
        st.error(f"Chemin cible introuvable : {target}")
        st.stop()

    with st.spinner("Analyse en cours (localisation → patch → tests → critique)…"):
        report = orch.run(ticket)

    st.success(report.summary)
    st.metric("Score de confiance", f"{report.confidence:.0%}")

    tab_patch, tab_loc, tab_rag, tab_loop = st.tabs(
        ["🩹 Patch", "📍 Localisation", "🔎 Bugs similaires", "🔁 Boucle de validation"]
    )

    with tab_patch:
        if report.final_patch:
            st.caption(report.final_patch.rationale)
            st.code(report.final_patch.diff, language="diff")
        else:
            st.warning("Aucun patch validé.")

    with tab_loc:
        if report.locations:
            st.dataframe(
                [
                    {
                        "fichier": loc.file,
                        "fonction": loc.function,
                        "score": loc.score,
                        "justification": loc.rationale,
                    }
                    for loc in report.locations
                ],
                use_container_width=True,
            )
        else:
            st.info("Aucune localisation déterminée.")

    with tab_rag:
        if report.similar_bugs:
            st.dataframe(
                [
                    {
                        "bug": b.id,
                        "projet": b.project,
                        "similarité": b.score,
                        "fichiers": ", ".join(b.changed_files[:3]),
                    }
                    for b in report.similar_bugs
                ],
                use_container_width=True,
            )
            for bug in report.similar_bugs[:2]:
                with st.expander(f"Patch de référence — {bug.id}"):
                    st.code(bug.patch_excerpt, language="diff")
        else:
            st.info("Index non chargé ou aucun bug similaire.")

    with tab_loop:
        if report.iterations:
            for it in report.iterations:
                icon = "✅" if it.critic.accept else "❌"
                with st.expander(
                    f"{icon} Itération {it.index} — {it.patch.strategy.value} "
                    f"({it.test_result.status.value})"
                ):
                    st.write(
                        f"Tests : **{it.test_result.passed} passés / "
                        f"{it.test_result.failed} échoués** en {it.test_result.duration_s}s"
                    )
                    if it.test_result.fixed:
                        st.write("Corrigés :", ", ".join(it.test_result.fixed))
                    if it.test_result.regressions:
                        st.error("Régressions : " + ", ".join(it.test_result.regressions))
                    st.info("Critique : " + it.critic.feedback)
        else:
            st.info("Pas de validation exécutée (aucun projet cible fourni).")

    st.download_button(
        "📄 Télécharger le rapport Markdown",
        render_markdown(report),
        file_name="rapport_patchpilot.md",
        mime="text/markdown",
    )
