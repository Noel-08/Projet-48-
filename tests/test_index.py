import numpy as np
import pytest

from patchpilot.retrieval import VectorIndex


@pytest.mark.parametrize("use_faiss", [True, False])
def test_add_search_returns_nearest(use_faiss):
    index = VectorIndex(dim=2, use_faiss=use_faiss)
    index.add(np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32))
    scores, indices = index.search(np.array([[0.9, 0.1]], dtype=np.float32), k=2)
    assert indices[0] == 0
    assert scores[0] > scores[1]


@pytest.mark.parametrize("use_faiss", [True, False])
def test_save_load_roundtrip(use_faiss, tmp_path):
    index = VectorIndex(dim=2, use_faiss=use_faiss)
    index.add(np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32))
    index.save(tmp_path)
    loaded = VectorIndex.load(tmp_path)
    assert len(loaded) == 2
    scores, indices = loaded.search(np.array([[0.0, 1.0]], dtype=np.float32), k=1)
    assert indices[0] == 1


def test_empty_index_search():
    index = VectorIndex(dim=4, use_faiss=False)
    scores, indices = index.search(np.zeros(4, dtype=np.float32), k=3)
    assert len(scores) == 0
