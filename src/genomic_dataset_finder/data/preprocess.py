"""Normalize internal records or NCBI GDS ESummary records without guessing labels."""
import argparse
import json
import logging
from pathlib import Path
from typing import Any

LIST_FIELDS = ("organism", "tissue", "disease", "assay_type", "publication_ids")
TEXT_FIELDS = ("title", "summary", "submission_date", "overall_design")


def text(value: Any) -> str:
    """Collapse whitespace and treat null as missing."""
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(filter(None, (text(v) for v in value)))
    return " ".join(str(value).split())


def strings(value: Any) -> list[str]:
    """Accept a scalar or list; preserve labels without ontology inference."""
    values = value if isinstance(value, list) else [value]
    return list(dict.fromkeys(text(v) for v in values if text(v)))


def normalize(record: dict) -> dict:
    """Return the schema contract, retaining original fields in raw_metadata."""
    accession = text(record.get("accession")).upper()
    if not accession:
        raise ValueError("Record is missing accession")
    output = {"accession": accession}
    for field in TEXT_FIELDS:
        output[field] = text(record.get(field))
    for field in LIST_FIELDS:
        output[field] = strings(record.get(field))
    output["organism"] = output["organism"] or strings(record.get("taxon"))
    output["assay_type"] = output["assay_type"] or strings(record.get("gdstype"))
    output["publication_ids"] = output["publication_ids"] or strings(record.get("pubmedids"))
    # ESummary pdat is not reliably an original submission date; keep it raw.
    try:
        output["sample_count"] = max(0, int(record.get("sample_count", record.get("n_samples", 0)) or 0))
    except (ValueError, TypeError):
        output["sample_count"] = 0
    parts = [output[k] for k in ("title", "summary", "overall_design")]
    parts.extend(" ".join(output[k]) for k in LIST_FIELDS if k != "publication_ids")
    output["search_text"] = " ".join(filter(None, parts))
    output["raw_metadata"] = record.get("raw_metadata", record)
    return output


def read_jsonl(path: str | Path) -> list[dict]:
    """Read UTF-8 JSONL, rejecting missing or duplicate identifiers."""
    records, seen = [], set()
    with Path(path).open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            accession = record.get("accession")
            if not accession or accession in seen:
                raise ValueError(f"Missing/duplicate accession at {path}:{line_number}")
            seen.add(accession)
            records.append(record)
    return records


def write_jsonl(records: list[dict], path: str | Path) -> None:
    """Write a complete JSONL file."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/fixtures/synthetic.jsonl")
    parser.add_argument("--output", default="data/processed/datasets.jsonl")
    args = parser.parse_args()
    records = [normalize(r) for r in read_jsonl(args.input)]
    write_jsonl(records, args.output)
    logging.basicConfig(level=logging.INFO)
    logging.info("Normalized %d records into %s", len(records), args.output)


if __name__ == "__main__":
    main()
