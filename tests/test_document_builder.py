from patchpilot.data_processing import (
    BugsInPyLoader,
    build_documents,
    load_documents,
    save_documents,
)


def test_build_text_enriches_documents(mini_dataset):
    docs = build_documents(BugsInPyLoader(mini_dataset).iter_bugs())
    assert len(docs) == 3
    header_bug = next(d for d in docs if d.id == "demolib_1")
    assert "demolib/request.py" in header_bug.text
    assert "parse_headers" in header_bug.text
    stats_bug = next(d for d in docs if d.id == "demolib_2")
    assert "Code bugué" in stats_bug.text
    assert "Correctif" in stats_bug.text


def test_save_load_roundtrip(mini_dataset, tmp_path):
    docs = build_documents(BugsInPyLoader(mini_dataset).iter_bugs())
    path = save_documents(docs, tmp_path / "documents.jsonl")
    loaded = load_documents(path)
    assert [d.id for d in loaded] == [d.id for d in docs]
    assert loaded[0].patch == docs[0].patch
