"""The versioned real snapshot must recreate the delivered retrieval corpus offline."""
import hashlib
import json
from pathlib import Path

from genomic_dataset_finder.data.collect import process_corpus
from genomic_dataset_finder.data.preprocess import read_jsonl, write_jsonl
from genomic_dataset_finder.retrieval.bm25 import attach_metadata, bm25search, build_index


def test_real_snapshot_rebuild_and_search(tmp_path):
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "data/manifests/geo_subset.json").read_text(encoding="utf-8"))
    raw_file = root / manifest["files"]["raw"]["path"]
    assert hashlib.sha256(raw_file.read_bytes()).hexdigest() == manifest["files"]["raw"]["sha256"]
    records, report = process_corpus(read_jsonl(raw_file))
    assert len(records) == 78
    assert report == manifest["quality"]
    processed = tmp_path / "processed.jsonl"
    write_jsonl(records, processed)
    assert hashlib.sha256(processed.read_bytes()).hexdigest() == manifest["files"]["processed"]["sha256"]
    index = build_index([r["search_text"] for r in records])
    results = attach_metadata(records, bm25search("mouse liver ATAC-seq", index, top_k=3))
    assert len(results) == 3 and results[0]["score"] > 0
    assert all(r["accession"].startswith("GSE") for r in results)
