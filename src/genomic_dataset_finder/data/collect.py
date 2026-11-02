"""Collect a topic-bounded GEO corpus or rebuild it offline from saved raw JSONL."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import re

from .geo_fetch import NCBIClient, fetch_summaries, search_ids
from .preprocess import normalize, read_jsonl, write_jsonl


def load_config(path: str | Path) -> dict:
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    topics = config.get("topics", [])
    if not topics or not 1 <= config.get("per_topic", 0) <= 500:
        raise ValueError("Collection requires topics and per_topic between 1 and 500")
    if not 1 <= config.get("max_records", 0) <= 500:
        raise ValueError("max_records must be between 1 and 500")
    names = [topic.get("name") for topic in topics]
    if any(not name for name in names) or len(set(names)) != len(names):
        raise ValueError("Topic names must be nonempty and unique")
    if any(not topic.get("query", "").strip() for topic in topics):
        raise ValueError("Each topic needs a nonempty query")
    return config


def collect_geo(config: dict, email: str = "", cache_dir: str | Path = ".cache/geo",
                selection: dict | None = None) -> tuple[list[dict], dict]:
    """Deduplicate query results before fetching Series-only SOFT enrichment."""
    with NCBIClient(email, cache_dir) as client:
        if selection is not None:
            ids = selection["selected_uids"]
            queries = selection["queries"]
            if not ids or len(ids) > 500 or len(ids) != len(set(ids)):
                raise ValueError("Frozen selection requires 1–500 unique UIDs")
            if any(not isinstance(uid, str) or not uid.isdigit() for uid in ids):
                raise ValueError("Frozen UIDs must be numeric strings")
        else:
            queries, ids = [], []
            for topic in config["topics"]:
                query = topic["query"]
                if config.get("date_filter"):
                    query = f"({query}) AND ({config['date_filter']})"
                found, details = search_ids(client, query, config["per_topic"])
                details["topic"] = topic["name"]
                queries.append(details)
                ids.extend(uid for uid in found if uid not in ids)
            ids = ids[:config["max_records"]]
        if not ids:
            raise ValueError("No GEO Series matched the collection queries")
        summaries, summary_sources = [], {}
        for start in range(0, len(ids), 50):
            batch = fetch_summaries(client, ids[start:start + 50])
            summaries.extend(batch)
            for summary in batch:
                summary_sources[summary["accession"]] = client.last_source.copy()
        if len(summaries) != len(ids):
            raise RuntimeError("Selected records include missing/non-Series summaries")
        raw, seen = [], set()
        for summary in summaries:
            accession = summary["accession"]
            if accession in seen:
                raise ValueError(f"Duplicate GEO accession: {accession}")
            if selection and selection["accessions_by_uid"].get(summary["uid"]) != accession:
                raise ValueError("Frozen UID/accession mapping changed")
            seen.add(accession)
            soft = client.series(accession)
            raw.append({"accession": accession, "esummary": summary, "soft_series": soft,
                        "provenance": {"esummary": summary_sources[accession],
                                       "series_soft": client.last_source.copy(),
                                       "sampling_topics": [q["topic"] for q in queries
                                                           if summary["uid"] in q["uids"]]}})
            logging.info("Enriched %s (%d/%d)", accession, len(raw), len(summaries))
    return raw, {"schema_version": 1, "collection_config": config,
                 "queries": queries, "selected_uids": ids,
                 "accessions_by_uid": {s["uid"]: s["accession"] for s in summaries}}


def quality_report(records: list[dict]) -> dict:
    """Describe missingness and source disagreements without guessing labels."""
    fields = ("title", "summary", "overall_design", "organism", "assay_type", "tissue",
              "disease", "submission_date", "publication_ids", "sample_count")
    errors, warnings, seen = [], [], set()
    for record in records:
        accession = record["accession"]
        if not re.fullmatch(r"GSE\d+", accession) or accession in seen:
            errors.append(f"Invalid/duplicate real GEO accession: {accession}")
        seen.add(accession)
        if not record["title"] or not record["search_text"]:
            errors.append(f"Missing title/search_text: {accession}")
        raw = record["raw_metadata"]
        summary_count = raw.get("esummary", {}).get("n_samples")
        if summary_count is not None and int(summary_count) != record["sample_count"]:
            warnings.append({"accession": accession, "field": "sample_count",
                             "esummary": summary_count, "processed": record["sample_count"]})
    lengths = sorted(len(r["search_text"]) for r in records)
    return {"record_count": len(records), "unique_accessions": len(seen),
            "missing_fields": {field: sum(not r[field] for r in records) for field in fields},
            "organisms": dict(sorted(Counter(v for r in records for v in r["organism"]).items())),
            "assay_types": dict(sorted(Counter(v for r in records for v in r["assay_type"]).items())),
            "multi_organism_records": sum(len(r["organism"]) > 1 for r in records),
            "search_text_characters": {"min": min(lengths, default=0), "max": max(lengths, default=0)},
            "errors": errors, "warnings": warnings}


def process_corpus(raw: list[dict]) -> tuple[list[dict], dict]:
    records = [normalize(record) for record in raw]
    report = quality_report(records)
    if not records or report["errors"]:
        raise ValueError(f"Corpus failed validation: {report['errors'] or ['empty corpus']}")
    return records, report


def write_json(value: dict, path: str | Path) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)


def file_digest(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="config/geo_subset.json")
    parser.add_argument("--email", default="")
    parser.add_argument("--cache-dir", default=".cache/geo")
    parser.add_argument("--selection", help="Reuse UIDs from an existing collection manifest")
    parser.add_argument("--raw-output", default="data/raw/geo_subset.jsonl")
    parser.add_argument("--output", default="data/processed/geo_subset.jsonl")
    parser.add_argument("--manifest", default="data/manifests/geo_subset.json")
    parser.add_argument("--report", default="data/processed/geo_subset.quality.json")
    parser.add_argument("--rebuild", help="Raw JSONL to preprocess offline; does not change the manifest")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        # Prevent an accidental raw-input overwrite when choosing output paths.
        paths = [args.output, args.report]
        if not args.rebuild:
            paths.extend([args.raw_output, args.manifest])
        if len({Path(p).resolve() for p in paths}) != len(paths):
            raise ValueError("Output paths must be distinct")
        if args.rebuild and Path(args.rebuild).resolve() in {Path(p).resolve() for p in paths}:
            raise ValueError("Rebuild input must differ from outputs")
        if args.rebuild:
            raw = read_jsonl(args.rebuild)
        else:
            selection = json.loads(Path(args.selection).read_text(encoding="utf-8")) if args.selection else None
            config = selection["collection_config"] if selection else load_config(args.config)
            raw, manifest = collect_geo(config, args.email, args.cache_dir, selection)
        records, report = process_corpus(raw)
        write_jsonl(records, args.output)
        write_json(report, args.report)
        if not args.rebuild:
            write_jsonl(raw, args.raw_output)
            manifest.update({"completed_at": datetime.now(timezone.utc).isoformat(), "quality": report,
                             "files": {"raw": {"path": args.raw_output, "sha256": file_digest(args.raw_output)},
                                       "processed": {"path": args.output, "sha256": file_digest(args.output)}}})
            write_json(manifest, args.manifest)
        print(json.dumps({"records": len(records), "processed": args.output, "quality_report": args.report}))
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
