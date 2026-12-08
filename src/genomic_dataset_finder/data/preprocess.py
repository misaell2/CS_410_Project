"""Normalize internal records or NCBI GDS ESummary records without guessing labels."""
import argparse
import json
import logging
import html
import re
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

LIST_FIELDS = ("organism", "tissue", "disease", "assay_type", "publication_ids")
TEXT_FIELDS = ("title", "summary", "submission_date", "overall_design")


def text(value: Any) -> str:
    """Decode markup, normalize Unicode and whitespace, and preserve case."""
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(filter(None, (text(v) for v in value)))
    value = html.unescape(str(value))
    # Match formatting tags only: biological comparisons such as p < 0.05
    # and dose > 5 must survive cleaning.
    value = re.sub(r"</?(?:p|div|br|b|strong|i|em|span|sup|sub|a|ul|ol|li)\b[^>]*>",
                   " ", value, flags=re.IGNORECASE)
    value = unicodedata.normalize("NFC", value)
    value = "".join(c for c in value if not unicodedata.category(c).startswith("C") or c.isspace())
    return " ".join(value.split())


def strings(value: Any) -> list[str]:
    """Accept a scalar or list; preserve labels without ontology inference."""
    values = value if isinstance(value, list) else [value]
    result, seen = [], set()
    for value in values:
        label = text(value)
        if label and label.casefold() not in seen:
            result.append(label)
            seen.add(label.casefold())
    return result


def normalize(record: dict) -> dict:
    """Return the schema contract, retaining original fields in raw_metadata."""
    original = record
    if "soft_series" in record:
        soft = record["soft_series"]
        record = {**record.get("esummary", {}), "accession": record.get("accession")}
        mapping = {"title": "title", "summary": "summary", "overall_design": "overall_design",
                   "organism": "sample_organism", "assay_type": "type",
                   "publication_ids": "pubmed_id", "submission_date": "submission_date"}
        for target, source in mapping.items():
            if strings(soft.get(source)):
                record[target] = soft[source]
        if strings(soft.get("sample_id")):
            record["sample_count"] = len(strings(soft["sample_id"]))
        if record.get("submission_date"):
            from datetime import datetime
            value = text(record["submission_date"])
            try:
                record["submission_date"] = datetime.strptime(value, "%b %d %Y").date().isoformat()
            except ValueError:
                raise ValueError(f"Invalid SOFT submission date: {value}") from None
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
    output["raw_metadata"] = original.get("raw_metadata", original)
    return output


def read_jsonl(path: str | Path) -> list[dict]:
    """Read UTF-8 JSONL, rejecting missing or duplicate identifiers."""
    records, seen = [], set()
    with Path(path).open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(f"Invalid JSON at {path}:{line_number}") from None
            if not isinstance(record, dict):
                raise ValueError(f"Expected JSON object at {path}:{line_number}")
            accession = text(record.get("accession")).upper()
            if not accession or accession in seen:
                raise ValueError(f"Missing/duplicate accession at {path}:{line_number}")
            seen.add(accession)
            records.append(record)
    return records


def write_jsonl(records: list[dict], path: str | Path) -> None:
    """Write a complete JSONL file."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=destination.parent, delete=False) as stream:
            temporary = Path(stream.name)
            for record in records:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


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
