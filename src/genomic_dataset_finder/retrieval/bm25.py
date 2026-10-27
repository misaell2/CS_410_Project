"""BM25Okapi baseline with deterministic, case-insensitive word tokenization."""
import re
import numpy as np
from rank_bm25 import BM25Okapi


def tokenize(text: str) -> list[str]:
    return re.findall(r"\b\w+\b", text.lower())


def ranked(records: list[dict], scores, top_k: int) -> list[dict]:
    """Keep score ties in corpus order and attach source metadata."""
    if top_k < 1:
        raise ValueError("top_k must be positive")
    order = np.argsort(-np.asarray(scores), kind="stable")[:top_k]
    return [{**records[i], "rank": rank, "score": float(scores[i])} for rank, i in enumerate(order, 1)]


class BM25Search:
    def __init__(self, records: list[dict]):
        self.records = records
        tokens = [tokenize(r["search_text"]) for r in records]
        self.index = BM25Okapi(tokens) if any(tokens) else None

    def search(self, query: str, top_k: int = 10) -> list[dict]:
        """Rank all documents, including zero-score ties; score is not relevance."""
        if not query.strip():
            raise ValueError("query must not be blank")
        scores = self.index.get_scores(tokenize(query)) if self.index else np.zeros(len(self.records))
        return ranked(self.records, scores, top_k)
