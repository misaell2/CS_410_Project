"""Reciprocal Rank Fusion over the union of lexical and semantic candidates."""
from collections import defaultdict


def reciprocal_rank_fusion(rankings: list[list[dict]], top_k: int = 10, rrf_k: int = 60) -> list[dict]:
    """Sum 1/(rrf_k + one-based rank); ignore duplicate IDs within a ranking."""
    if top_k < 1 or rrf_k < 1:
        raise ValueError("top_k and rrf_k must be positive")
    scores = defaultdict(float)
    documents = {}
    for ranking in rankings:
        seen = set()
        for rank, record in enumerate(ranking, 1):
            accession = record["accession"]
            if accession not in seen:
                scores[accession] += 1 / (rrf_k + rank)
                documents[accession] = record
                seen.add(accession)
    ordered = sorted(scores, key=lambda a: (-scores[a], a))[:top_k]
    return [{**documents[a], "rank": i, "score": scores[a]} for i, a in enumerate(ordered, 1)]
