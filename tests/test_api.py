from fastapi.testclient import TestClient

from patchpilot.agents.orchestrator import PatchPilotOrchestrator
from patchpilot.api.main import create_app
from patchpilot.config import Settings


def _client(mini_retriever) -> TestClient:
    orchestrator = PatchPilotOrchestrator(
        retriever=mini_retriever,
        settings=Settings(max_iterations=3, test_timeout_s=60),
    )
    return TestClient(create_app(orchestrator=orchestrator))


def test_health(mini_retriever):
    client = _client(mini_retriever)
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["indexed_bugs"] == 3


def test_similar_endpoint(mini_retriever):
    client = _client(mini_retriever)
    response = client.get("/similar", params={"query": "header empty crash", "k": 2})
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    assert {"id", "project", "score"} <= set(body[0])


def test_submit_ticket_end_to_end(mini_retriever, demo_project):
    client = _client(mini_retriever)
    response = client.post(
        "/tickets",
        json={
            "title": "Crash when request header is empty",
            "description": (
                "parse_headers() raises TypeError: NoneType object "
                "is not iterable when the request has no headers."
            ),
            "target_path": str(demo_project),
        },
    )
    assert response.status_code == 200
    report = response.json()
    assert report["final_patch"] is not None
    assert "if not raw_headers" in report["final_patch"]["diff"]
    assert report["iterations"][0]["test_result"]["status"] == "success"
    assert report["confidence"] >= 0.7


def test_submit_ticket_invalid_target(mini_retriever):
    client = _client(mini_retriever)
    response = client.post(
        "/tickets",
        json={"description": "bug", "target_path": "/chemin/inexistant"},
    )
    assert response.status_code == 400
