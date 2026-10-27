import math
import pytest
from genomic_dataset_finder.evaluation.metrics import (
    precision_at_k, recall_at_k, ndcg_at_k, load_qrels,
)


def test_known_graded_values():
    judgments = {"A": 2, "B": 1, "C": 1}
    ranking = ["B", "X", "A"]
    assert precision_at_k(ranking, judgments, 3) == pytest.approx(2 / 3)
    assert recall_at_k(ranking, judgments, 3) == pytest.approx(2 / 3)
    assert ndcg_at_k(ranking, judgments, 3) == pytest.approx(2.5 / (3 + 1 / math.log2(3) + 0.5))
    assert ndcg_at_k(["A", "B", "C"], judgments, 3) == pytest.approx(1)


@pytest.mark.parametrize("metric", [precision_at_k, recall_at_k, ndcg_at_k])
def test_empty_and_invalid(metric):
    assert metric([], {}, 5) == 0
    with pytest.raises(ValueError):
        metric(["A", "A"], {"A": 1}, 2)
    with pytest.raises(ValueError):
        metric([], {}, 0)


def test_short_ranking():
    assert precision_at_k(["A"], {"A": 1}, 5) == 0.2
    assert recall_at_k(["A"], {"A": 1}, 5) == 1


def test_qrels_duplicates_and_negative(tmp_path):
    path = tmp_path / "qrels.csv"
    path.write_text("query_id,accession,relevance\nQ,A,2\n", encoding="utf-8")
    assert load_qrels(path) == {"Q": {"A": 2}}
    path.write_text("query_id,accession,relevance\nQ,A,2\nQ,A,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        load_qrels(path)
    with pytest.raises(ValueError):
        ndcg_at_k(["A"], {"A": -1}, 1)
