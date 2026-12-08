"""Command-line indexing, search, and evaluation; JSON output supports later UIs."""
import argparse
import json
import logging
from pathlib import Path
import yaml
from .data.preprocess import read_jsonl
from .evaluation.metrics import load_qrels, ndcg_at_k, precision_at_k, recall_at_k
from .retrieval.bm25 import build_index, bm25search, attach_metadata
from .retrieval.hybrid import reciprocal_rank_fusion
from .retrieval.semantic import SemanticSearch

DEFAULTS = {"data_path": "data/processed/datasets.jsonl", "cache_dir": ".cache/embeddings",
            "embedding_model": "sentence-transformers/all-MiniLM-L6-v2", "model_revision": None,
            "batch_size": 32, "rrf_k": 60, "candidate_k": 100, "bm25_k1": 1.5, "bm25_b": 0.75}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("search", "index", "evaluate"):
        command = commands.add_parser(name)
        command.add_argument("--config", default="config/default.yaml")
        command.add_argument("--data")
        command.add_argument("--model")
        command.add_argument("--method", choices=("bm25", "semantic", "hybrid"), default="bm25")
        command.add_argument("--top-k", type=int, default=10)
        if name == "search":
            command.add_argument("--query", required=True)
        if name == "evaluate":
            command.add_argument("--queries", required=True, help="JSON mapping query IDs to text")
            command.add_argument("--qrels", required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        config = DEFAULTS.copy()
        path = Path(args.config)
        if path.exists():
            config.update(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
        elif args.config != "config/default.yaml":
            raise ValueError(f"Configuration does not exist: {path}")
        if args.top_k < 1:
            raise ValueError("top-k must be positive")
        records = read_jsonl(args.data or config["data_path"])
        if not records and args.command != "search":
            raise ValueError("Corpus is empty; load and preprocess metadata first")
        if any(not isinstance(r.get("search_text"), str) for r in records):
            raise ValueError("Corpus requires search_text; run preprocessing first")
        if args.method != "semantic":
            documents = [record["search_text"] for record in records]
            lexical_index = build_index(documents)
        else:
            lexical_index = None
        model = args.model or config["embedding_model"]
        revision = config["model_revision"] if model == config["embedding_model"] else None
        semantic = SemanticSearch(records, model, config["cache_dir"],
                                  revision, config["batch_size"]) if args.method != "bm25" else None
        def search(query):
            if args.method == "bm25":
                results = bm25search(
                    query, lexical_index, top_k=args.top_k, k1=config["bm25_k1"], b=config["bm25_b"])
                return attach_metadata(records, results)
            if args.method == "semantic":
                return semantic.search(query, args.top_k)
            depth = max(args.top_k, int(config["candidate_k"]))
            bm25_results = bm25search(
                query, lexical_index, top_k=depth, k1=config["bm25_k1"], b=config["bm25_b"])
            lexical_results = attach_metadata(records, bm25_results)
            semantic_results = semantic.search(query, depth)
            return reciprocal_rank_fusion([lexical_results, semantic_results], args.top_k, config["rrf_k"])
        if args.command == "index":
            if semantic:
                semantic.build_index()
            print(json.dumps({"documents": len(records), "method": args.method,
                              "bm25_persistence": "rebuilt in memory on each invocation"}))
        elif args.command == "search":
            results = [{k: v for k, v in r.items() if k not in ("raw_metadata", "search_text")}
                       for r in search(args.query)]
            print(json.dumps(results, indent=2, ensure_ascii=False))
        else:
            queries = json.loads(Path(args.queries).read_text(encoding="utf-8-sig"))
            qrels = load_qrels(args.qrels)
            if not qrels:
                raise ValueError("No judgments available; evaluation requires nonempty qrels")
            corpus_ids = {record["accession"] for record in records}
            absent = {accession for judgments in qrels.values() for accession in judgments} - corpus_ids
            if absent:
                raise ValueError(f"Judged accessions absent from corpus: {sorted(absent)}; use matching corpus/qrels")
            missing = set(qrels) - set(queries)
            if missing:
                raise ValueError(f"Missing query text for judged IDs: {sorted(missing)}")
            per_query = {}
            for qid, judgments in qrels.items():
                ranking = [r["accession"] for r in search(queries[qid])]
                per_query[qid] = {"precision": precision_at_k(ranking, judgments, args.top_k),
                                  "recall": recall_at_k(ranking, judgments, args.top_k),
                                  "ndcg": ndcg_at_k(ranking, judgments, args.top_k)}
            macro = {key: sum(v[key] for v in per_query.values()) / len(per_query)
                     for key in ("precision", "recall", "ndcg")}
            print(json.dumps({"k": args.top_k, "method": args.method, "per_query": per_query,
                              "macro_average": macro, "unjudged_queries_skipped": sorted(set(queries) - set(qrels))}, indent=2))
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
