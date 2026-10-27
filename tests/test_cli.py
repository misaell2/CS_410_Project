import json
import subprocess
import sys
from genomic_dataset_finder.data.preprocess import normalize, write_jsonl


def test_search_and_evaluate_end_to_end(tmp_path):
    corpus = tmp_path / "data.jsonl"
    write_jsonl([normalize({"accession": a, "title": t}) for a, t in
                 [("A", "breast cancer"), ("B", "mouse liver"), ("C", "brain neurons")]], corpus)
    base = [sys.executable, "-m", "genomic_dataset_finder.cli"]
    result = subprocess.run(base + ["search", "--data", str(corpus), "--query", "breast", "--top-k", "1"],
                            text=True, capture_output=True, check=True)
    assert json.loads(result.stdout)[0]["accession"] == "A"
    queries, qrels = tmp_path / "queries.json", tmp_path / "qrels.csv"
    queries.write_text('{"Q": "breast"}', encoding="utf-8")
    qrels.write_text("query_id,accession,relevance\nQ,A,2\n", encoding="utf-8")
    result = subprocess.run(base + ["evaluate", "--data", str(corpus), "--queries", str(queries),
                                   "--qrels", str(qrels), "--top-k", "1"],
                            text=True, capture_output=True, check=True)
    assert json.loads(result.stdout)["macro_average"] == {"precision": 1, "recall": 1, "ndcg": 1}
