import pytest
from genomic_dataset_finder.retrieval.hybrid import reciprocal_rank_fusion


def test_rrf_union_scores_and_duplicates():
    results = reciprocal_rank_fusion([
        [{"accession": "A"}, {"accession": "B"}],
        [{"accession": "B"}, {"accession": "C"}]], top_k=3)
    assert [r["accession"] for r in results] == ["B", "A", "C"]
    assert results[0]["score"] == pytest.approx(1 / 61 + 1 / 62)
    duplicated = reciprocal_rank_fusion([[{"accession": "A"}, {"accession": "A"}]])
    assert duplicated[0]["score"] == pytest.approx(1 / 61)
