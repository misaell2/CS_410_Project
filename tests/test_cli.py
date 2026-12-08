import json
import subprocess
import sys
import numpy as np
import pytest
from genomic_dataset_finder import cli
from genomic_dataset_finder.data.preprocess import normalize, write_jsonl
from genomic_dataset_finder.retrieval.semantic import SemanticSearch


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


@pytest.mark.parametrize("method", ["semantic", "hybrid"])
def test_semantic_and_hybrid_cli_integration(tmp_path, monkeypatch, capsys, method):
    class Encoder:
        def encode(self, texts, **kwargs):
            return np.array([[1., 0.] if "cancer" in t else [0., 1.] for t in texts])

    corpus = tmp_path / "corpus.jsonl"
    write_jsonl([normalize({"accession": "A", "title": "cancer"}),
                 normalize({"accession": "B", "title": "liver"})], corpus)
    monkeypatch.setattr(cli, "SemanticSearch", lambda records, model, cache, revision, batch:
                        SemanticSearch(records, model, tmp_path / "cache", revision, batch, encoder=Encoder()))
    monkeypatch.setattr(sys, "argv", ["gdf", "search", "--data", str(corpus), "--method", method,
                                     "--query", "cancer", "--top-k", "1"])
    cli.main()
    result = json.loads(capsys.readouterr().out)
    assert result[0]["accession"] == "A" and result[0]["rank"] == 1
    assert "raw_metadata" not in result[0]


def test_evaluation_rejects_qrels_for_another_corpus(tmp_path, monkeypatch, capsys):
    corpus, queries, qrels = (tmp_path / name for name in ("data.jsonl", "queries.json", "qrels.csv"))
    write_jsonl([normalize({"accession": "GSE1", "title": "cancer"})], corpus)
    queries.write_text('{"Q":"cancer"}', encoding="utf-8")
    qrels.write_text("query_id,accession,relevance\nQ,SYNTHETIC_001,2\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["gdf", "evaluate", "--data", str(corpus), "--queries", str(queries),
                                     "--qrels", str(qrels)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    assert "Judged accessions absent from corpus" in capsys.readouterr().err


def test_model_override_does_not_inherit_another_models_revision(tmp_path, monkeypatch, capsys):
    corpus = tmp_path / "data.jsonl"
    write_jsonl([normalize({"accession": "GSE1", "title": "cancer"})], corpus)
    received = []

    class Engine:
        def __init__(self, records, model, cache, revision, batch):
            received.append((model, revision))

        def search(self, query, k):
            return []

    monkeypatch.setattr(cli, "SemanticSearch", Engine)
    config = tmp_path / "pinned.yaml"
    config.write_text("embedding_model: original-model\nmodel_revision: original-commit\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["gdf", "search", "--data", str(corpus), "--config", str(config),
                                     "--method", "semantic", "--model", "new-model", "--query", "cancer"])
    cli.main()
    assert received == [("new-model", None)]
