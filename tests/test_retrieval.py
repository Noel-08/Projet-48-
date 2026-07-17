def test_retriever_finds_header_bug(mini_retriever):
    results = mini_retriever.search(
        "crash when request header is empty, None not iterable", k=3
    )
    assert results, "aucun résultat retourné"
    top_ids = [doc.id for doc, _ in results]
    assert "demolib_1" in top_ids[:2]


def test_retriever_project_filter(mini_retriever):
    results = mini_retriever.search("timeout config", k=3, project="webutils")
    assert all(doc.project == "webutils" for doc, _ in results)


def test_retriever_scores_are_sorted(mini_retriever):
    results = mini_retriever.search("division by zero average", k=3)
    scores = [score for _, score in results]
    assert scores == sorted(scores, reverse=True)
    assert results[0][0].id == "demolib_2"
