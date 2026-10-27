import pytest
from genomic_dataset_finder.retrieval.bm25 import BM25Search


def test_specific_match_and_unknown_ties():
    records = [{"accession": a, "search_text": t} for a, t in
               [("A", "breast cancer spatial"), ("B", "mouse liver atac"),
                ("C", "brain neurons"), ("D", "blood immune")]]
    engine = BM25Search(records)
    results = engine.search("BREAST cancer", 2)
    assert results[0]["accession"] == "A"
    assert results[0]["score"] > 0
    assert [r["rank"] for r in results] == [1, 2]
    assert [r["accession"] for r in engine.search("xyz", 99)] == ["A", "B", "C", "D"]


def test_empty_corpus_and_text():
    assert BM25Search([]).search("query") == []
    assert BM25Search([{"accession": "A", "search_text": ""}]).search("q")[0]["score"] == 0


@pytest.mark.parametrize("query,k", [("", 1), ("  ", 1), ("q", 0)])
def test_invalid_input(query, k):
    with pytest.raises(ValueError):
        BM25Search([]).search(query, k)
