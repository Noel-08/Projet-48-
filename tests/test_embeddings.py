import numpy as np

from patchpilot.embeddings import TfidfEmbedder, get_embedder


TEXTS = [
    "parse headers request empty none crash",
    "division by zero in average function",
    "config missing key error timeout",
]


def test_tfidf_fit_encode_shapes():
    embedder = TfidfEmbedder().fit(TEXTS)
    vectors = embedder.encode(TEXTS)
    assert vectors.shape == (3, embedder.dim)
    assert vectors.dtype == np.float32
    norms = np.linalg.norm(vectors, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)


def test_tfidf_semantic_proximity():
    embedder = TfidfEmbedder().fit(TEXTS)
    query = embedder.encode(["header none crash"])
    matrix = embedder.encode(TEXTS)
    sims = matrix @ query[0]
    assert int(np.argmax(sims)) == 0


def test_embedder_pickle_roundtrip(tmp_path):
    embedder = TfidfEmbedder().fit(TEXTS)
    embedder.save(tmp_path)
    from patchpilot.embeddings.embedder import BaseEmbedder

    loaded = BaseEmbedder.load(tmp_path)
    assert np.allclose(loaded.encode(TEXTS), embedder.encode(TEXTS))


def test_get_embedder_tfidf_explicit():
    assert isinstance(get_embedder("tfidf"), TfidfEmbedder)
