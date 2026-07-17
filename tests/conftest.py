from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def mini_dataset() -> Path:
    return FIXTURES / "bugsinpy_mini"


@pytest.fixture(scope="session")
def mini_retriever(mini_dataset, tmp_path_factory):
    """Retriever TF-IDF construit sur le mini-dataset de test."""
    from patchpilot.index_builder import build_index

    out_dir = tmp_path_factory.mktemp("index")
    return build_index(mini_dataset, out_dir, embedder_kind="tfidf")


@pytest.fixture(scope="session")
def demo_project() -> Path:
    return ROOT / "examples" / "demo_project"


@pytest.fixture(scope="session")
def demo_ticket_description() -> str:
    return (
        "parse_headers() raises TypeError: NoneType object is not iterable "
        "when the request has no headers."
    )
