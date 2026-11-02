"""Fetch bounded GEO Series metadata; never download expression matrices."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import time
from urllib.parse import urlencode

import requests
from .preprocess import write_jsonl

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
SERIES_URL = "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi"


class NCBIClient:
    """Sequential, paced requests with bounded retries and optional response cache."""

    def __init__(self, email: str = "", cache_dir: str | Path | None = None):
        self.email = email or os.environ.get("NCBI_EMAIL", "")
        if not self.email:
            raise ValueError("Set NCBI_EMAIL or pass --email for NCBI contact identification")
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.session = None
        self.last_source = {}

    def __enter__(self):
        self.session = requests.Session().__enter__()
        return self

    def __exit__(self, *args):
        self.session.__exit__(*args)

    def request(self, url: str, params: dict, *, as_json: bool = True):
        # Public provenance and cache identities exclude contact details and keys.
        public_url = url + "?" + urlencode(sorted(params.items()))
        cache = None
        if self.cache_dir:
            cache = self.cache_dir / (hashlib.sha256(public_url.encode()).hexdigest() + ".json")
        if cache and cache.exists():
            saved = json.loads(cache.read_text(encoding="utf-8"))
            body, retrieved_at = saved["body"], saved["retrieved_at"]
        else:
            private_params = {**params, "tool": "genomic_dataset_finder", "email": self.email}
            if url.startswith(BASE) and os.environ.get("NCBI_API_KEY"):
                private_params["api_key"] = os.environ["NCBI_API_KEY"]
            for attempt in range(4):
                time.sleep(0.4)
                try:
                    response = self.session.get(url, params=private_params, timeout=30)
                except requests.RequestException:
                    if attempt == 3:
                        raise RuntimeError("NCBI connection failed after retries") from None
                    time.sleep(2 ** attempt)
                    continue
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < 3:
                        time.sleep(2 ** attempt)
                        continue
                if not response.ok:
                    raise RuntimeError(f"NCBI returned HTTP {response.status_code}")
                try:
                    body = response.json() if as_json else response.text
                except ValueError:
                    raise RuntimeError("NCBI returned invalid JSON") from None
                break
            retrieved_at = datetime.now(timezone.utc).isoformat()
            self._validate(body, as_json)
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                temporary = cache.with_suffix(".tmp")
                temporary.write_text(json.dumps({"body": body, "retrieved_at": retrieved_at}), encoding="utf-8")
                temporary.replace(cache)
        self._validate(body, as_json)
        self.last_source = {"url": public_url, "retrieved_at": retrieved_at}
        return body

    @staticmethod
    def _validate(body, as_json):
        if as_json:
            if not isinstance(body, dict) or "error" in body:
                raise RuntimeError("NCBI returned an API error or invalid response")
        elif not body.lstrip().startswith("^SERIES = GSE"):
            raise RuntimeError("NCBI did not return Series SOFT metadata")

    def json(self, endpoint: str, **params):
        return self.request(BASE + endpoint, {"db": "gds", "retmode": "json", **params})

    def series(self, accession: str) -> dict:
        if not re.fullmatch(r"GSE\d+", accession):
            raise ValueError("Expected a GSE accession")
        body = self.request(SERIES_URL, {"acc": accession, "targ": "self", "form": "text", "view": "brief"},
                            as_json=False)
        return parse_series_soft(body, accession)


def parse_series_soft(body: str, accession: str) -> dict:
    """Read repeated Series metadata fields, excluding contacts and data tables."""
    fields = {}
    keep = {"title", "geo_accession", "summary", "overall_design", "submission_date", "last_update_date",
            "status", "type", "sample_id", "sample_organism", "sample_taxid", "platform_id", "pubmed_id",
            "relation"}
    lines = body.splitlines()
    if not lines or lines[0].strip() != f"^SERIES = {accession}":
        raise ValueError(f"SOFT accession does not match {accession}")
    for line in lines[1:]:
        if line.startswith("^"):
            raise ValueError("Expected Series-only metadata")
        if not line.startswith("!Series_") or " = " not in line:
            continue
        key, value = line[len("!Series_"):].split(" = ", 1)
        if key in keep:
            fields.setdefault(key, []).append(value.strip())
    if fields.get("geo_accession") != [accession] or not fields.get("title"):
        raise ValueError(f"Incomplete SOFT metadata for {accession}")
    return fields


def search_ids(client: NCBIClient, query: str, limit: int) -> tuple[list[str], dict]:
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    term = f"({query}) AND GSE[ETYP]"
    result = client.json("esearch.fcgi", term=term, retmax=limit)["esearchresult"]
    if result.get("errorlist") or result.get("ERROR"):
        raise ValueError("NCBI rejected search terms")
    ids = list(dict.fromkeys(result["idlist"]))[:limit]
    return ids, {"query": query, "term": term, "requested": limit,
                 "total_matches": int(result.get("count", len(ids))),
                 "query_translation": result.get("querytranslation", ""), "uids": ids,
                 "source": client.last_source.copy()}


def fetch_summaries(client: NCBIClient, ids: list[str]) -> list[dict]:
    records = []
    for start in range(0, len(ids), 50):
        batch = ids[start:start + 50]
        result = client.json("esummary.fcgi", id=",".join(batch))["result"]
        if set(result.get("uids", [])) != set(batch):
            raise RuntimeError("NCBI returned an incomplete summary batch")
        for uid in batch:
            record = result[uid]
            if record.get("error"):
                raise RuntimeError("NCBI returned a record-level summary error")
            if re.fullmatch(r"GSE\d+", str(record.get("accession", ""))):
                records.append(record)
    return records


def fetch_geo(limit: int = 100, query: str = "spatial transcriptomics", email: str = "") -> list[dict]:
    """Backward-compatible ESummary-only collection entry point."""
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    with NCBIClient(email) as client:
        ids, _ = search_ids(client, query, limit)
        records = fetch_summaries(client, ids)
    logging.info("Retrieved %d GEO Series summaries", len(records))
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--query", default="spatial transcriptomics")
    parser.add_argument("--email", default="")
    parser.add_argument("--output", default="data/raw/geo.jsonl")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        write_jsonl(fetch_geo(args.limit, args.query, args.email), args.output)
    except (OSError, KeyError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
