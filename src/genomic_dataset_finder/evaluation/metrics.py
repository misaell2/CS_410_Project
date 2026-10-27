"""Metrics: positive grades are relevant, unjudged documents have grade zero."""
import csv
import math


def _cut(ranking: list[str], k: int) -> list[str]:
    if k < 1:
        raise ValueError("k must be positive")
    if len(ranking) != len(set(ranking)):
        raise ValueError("Rankings must contain unique accessions")
    return ranking[:k]


def precision_at_k(ranking: list[str], judgments: dict[str, int], k: int) -> float:
    """Relevant retrieved / k; short rankings retain the k denominator."""
    return sum(judgments.get(a, 0) > 0 for a in _cut(ranking, k)) / k


def recall_at_k(ranking: list[str], judgments: dict[str, int], k: int) -> float:
    """Recall relative to supplied judgments; zero if no relevant documents."""
    hits = sum(judgments.get(a, 0) > 0 for a in _cut(ranking, k))
    total = sum(grade > 0 for grade in judgments.values())
    return hits / total if total else 0.0


def ndcg_at_k(ranking: list[str], judgments: dict[str, int], k: int) -> float:
    """Graded nDCG with gain 2**grade - 1 and log2(rank + 1) discount."""
    if any(g < 0 for g in judgments.values()):
        raise ValueError("Relevance grades must be nonnegative")
    actual = [judgments.get(a, 0) for a in _cut(ranking, k)]
    ideal = sorted(judgments.values(), reverse=True)[:k]
    def dcg(grades):
        return sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(grades))
    denominator = dcg(ideal)
    return dcg(actual) / denominator if denominator else 0.0


def load_qrels(path) -> dict[str, dict[str, int]]:
    """Read query_id,accession,relevance CSV; fail on duplicate judgments."""
    output = {}
    with open(path, encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            query_id, accession = row["query_id"].strip(), row["accession"].strip()
            grade = int(row["relevance"])
            if not query_id or not accession or grade < 0:
                raise ValueError("Invalid relevance judgment")
            group = output.setdefault(query_id, {})
            if accession in group:
                raise ValueError(f"Duplicate judgment: {query_id}/{accession}")
            group[accession] = grade
    return output
