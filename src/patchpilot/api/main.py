"""API FastAPI de PatchPilot AI.

Endpoints :
- ``GET  /health``   : état du service et de l'index ;
- ``POST /tickets``  : soumet un ticket, retourne le rapport complet ;
- ``GET  /similar``  : top-k des bugs similaires pour une requête.
"""
from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, HTTPException, Query

from ..agents.orchestrator import PatchPilotOrchestrator
from ..config import Settings, load_settings
from ..retrieval.retriever import to_similar_bugs
from ..schemas import AgentReport, SimilarBug, Ticket


def _default_orchestrator(settings: Settings) -> PatchPilotOrchestrator:
    """Charge l'index si disponible, sinon démarre en mode dégradé."""
    try:
        return PatchPilotOrchestrator.from_index(settings.index_dir, settings)
    except Exception:
        return PatchPilotOrchestrator(settings=settings)


def create_app(
    orchestrator: Optional[PatchPilotOrchestrator] = None,
    settings: Optional[Settings] = None,
) -> FastAPI:
    settings = settings or load_settings()
    if orchestrator is None:
        orchestrator = _default_orchestrator(settings)

    app = FastAPI(
        title="PatchPilot AI",
        version="1.0.0",
        description="Agent de recommandation de correctifs Python (RAG + sandbox)",
    )
    app.state.orchestrator = orchestrator

    @app.get("/health")
    def health() -> dict:
        orch: PatchPilotOrchestrator = app.state.orchestrator
        indexed = len(orch.retriever.index) if orch.retriever else 0
        return {
            "status": "ok",
            "indexed_bugs": indexed,
            "retrieval_enabled": orch.retriever is not None,
        }

    @app.post("/tickets", response_model=AgentReport)
    def submit_ticket(ticket: Ticket) -> AgentReport:
        orch: PatchPilotOrchestrator = app.state.orchestrator
        if ticket.target_path:
            from pathlib import Path

            if not Path(ticket.target_path).is_dir():
                raise HTTPException(
                    status_code=400,
                    detail=f"target_path introuvable : {ticket.target_path}",
                )
        return orch.run(ticket)

    @app.get("/similar", response_model=list[SimilarBug])
    def similar(
        query: str = Query(..., min_length=3),
        k: int = Query(5, ge=1, le=50),
        project: Optional[str] = None,
    ) -> list[SimilarBug]:
        orch: PatchPilotOrchestrator = app.state.orchestrator
        if orch.retriever is None:
            raise HTTPException(status_code=503, detail="Index non chargé")
        return to_similar_bugs(orch.retriever.search(query, k=k, project=project))

    return app


app = create_app()
