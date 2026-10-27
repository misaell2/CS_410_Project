import numpy as np
import pytest
from genomic_dataset_finder.retrieval.semantic import SemanticSearch


class TestEncoder:
    __test__ = False
    def __init__(self):
        self.calls = []

    def encode(self, texts, **kwargs):
        self.calls.append(list(texts))
        assert kwargs["normalize_embeddings"]
        return np.array([[1., 0.] if "cancer" in t else [0., 1.] for t in texts])


def test_cosine_ranking_and_cached_documents(tmp_path):
    records = [{"accession": "A", "search_text": "cancer"}, {"accession": "B", "search_text": "liver"}]
    encoder = TestEncoder()
    engine = SemanticSearch(records, "test-only", tmp_path, encoder=encoder)
    assert engine.search("cancer", 1)[0]["accession"] == "A"
    assert len(encoder.calls) == 2
    second = TestEncoder()
    cached = SemanticSearch(records, "test-only", tmp_path, encoder=second)
    result = cached.search("liver", 1)[0]
    assert result["accession"] == "B"
    assert result["score"] == pytest.approx(1)
    assert second.calls == [["liver"]]
    for changed in [
        SemanticSearch(records[::-1], "test-only", tmp_path, encoder=encoder),
        SemanticSearch(records, "other", tmp_path, encoder=encoder),
        SemanticSearch(records, "test-only", tmp_path, revision="v2", encoder=encoder),
        SemanticSearch([{**records[0], "search_text": "new"}], "test-only", tmp_path, encoder=encoder),
    ]:
        assert changed.cache_path != engine.cache_path


def test_empty_without_loading_model(tmp_path):
    assert SemanticSearch([], "unused", tmp_path).search("query") == []
