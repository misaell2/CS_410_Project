import pytest
import math
from genomic_dataset_finder.retrieval.bm25 import (build_index, bm25search, attach_metadata, tokenize)


def test_specific_match_and_unknown_ties():
    records = [
        {"accession": "A", "search_text": "breast cancer spatial"},
        {"accession": "B", "search_text": "mouse liver atac"},
        {"accession": "C", "search_text": "brain neurons"},
        {"accession": "D", "search_text": "blood immune"}
    ]

    documents = [record["search_text"] for record in records]

    index = build_index(documents)

    results = bm25search("BREAST cancer", index, top_k=2)
    results = attach_metadata(records, results)

    assert results[0]["accession"] == "A"
    assert results[0]["score"] > 0
    assert [r["rank"] for r in results] == [1, 2]

    unknown_results = bm25search("xyz", index, top_k=99)
    unknown_results = attach_metadata(records, unknown_results)

    assert [r["accession"] for r in unknown_results] == [
        "A", "B", "C", "D"
    ]


def test_empty_corpus_and_text():
    empty_index = build_index([])

    assert bm25search("query", empty_index) == []

    tokenless_index = build_index(["", " ", "!!!"])

    assert bm25search("q", tokenless_index) == [
        [0, 0.0],
        [1, 0.0],
        [2, 0.0]
    ]


@pytest.mark.parametrize(
    "query,k", [("", 1), ("  ", 1), ("q", 0)]
)
def test_invalid_input(query, k):
    index = build_index([])

    with pytest.raises(ValueError):
        bm25search(query, index, top_k=k)


def test_biological_punctuation_and_hand_calculated_score():
    assert tokenize("RNA-seq; ATAC-seq, CD4+ BRCA1>BRCA2!") == [
        "rna-seq", "atac-seq", "cd4+", "brca1>brca2"]
    index = build_index(["cancer cancer", "liver"])
    # N=2, df=1, tf=2, length=2, avgdl=1.5; IDF=ln(2).
    result = bm25search("cancer", index, top_k=2)
    assert result[0] == [0, pytest.approx(math.log(2) * 5 / 3.875)]
    assert result[1] == [1, 0.0]


@pytest.mark.parametrize("k1", [float("nan"), float("inf"), -1.0])
def test_invalid_k1_does_not_produce_invalid_ranking(k1):
    with pytest.raises(ValueError, match="k1"):
        bm25search("cancer", build_index(["cancer"]), k1=k1)
