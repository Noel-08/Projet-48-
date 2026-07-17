from patchpilot.agents.orchestrator import PatchPilotOrchestrator
from patchpilot.config import Settings
from patchpilot.schemas import TestStatus, Ticket


def _orchestrator(mini_retriever) -> PatchPilotOrchestrator:
    return PatchPilotOrchestrator(
        retriever=mini_retriever,
        settings=Settings(max_iterations=3, test_timeout_s=60),
    )


def test_full_loop_validates_patch(mini_retriever, demo_project, demo_ticket_description):
    report = _orchestrator(mini_retriever).run(
        Ticket(
            title="Crash when request header is empty",
            description=demo_ticket_description,
            target_path=str(demo_project),
        )
    )
    assert report.final_patch is not None
    assert "if not raw_headers" in report.final_patch.diff
    assert report.iterations[0].test_result.status == TestStatus.SUCCESS
    assert report.iterations[0].critic.accept
    assert report.confidence >= 0.7
    assert report.locations[0].file == "mini_request.py"
    assert "validé" in report.summary


def test_rag_mode_without_target(mini_retriever, demo_ticket_description):
    report = _orchestrator(mini_retriever).run(
        Ticket(description=demo_ticket_description)
    )
    # sans projet cible : proposition non validée, confiance plafonnée
    assert report.final_patch is not None
    assert report.iterations == []
    assert 0.0 < report.confidence <= 0.65
    assert report.similar_bugs


def test_no_candidates_when_nothing_matches(mini_retriever, tmp_path):
    (tmp_path / "empty.py").write_text("X = 1\n", encoding="utf-8")
    report = _orchestrator(mini_retriever).run(
        Ticket(description="bug", target_path=str(tmp_path))
    )
    assert report.final_patch is None or report.iterations
