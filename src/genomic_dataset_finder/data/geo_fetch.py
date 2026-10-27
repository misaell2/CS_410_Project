"""Fetch bounded GEO Series ESummary metadata; never download expression matrices."""
import argparse
import logging
import os
import time
import requests
from .preprocess import write_jsonl

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"


def fetch_geo(limit: int = 100, query: str = "spatial transcriptomics", email: str = "") -> list[dict]:
    """Collect at most 500 Series summaries, pacing every request and retry."""
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    email = email or os.environ.get("NCBI_EMAIL", "")
    if not email:
        raise ValueError("Set NCBI_EMAIL or pass --email for NCBI contact identification")
    common = {"db": "gds", "retmode": "json", "tool": "genomic_dataset_finder", "email": email}
    if os.environ.get("NCBI_API_KEY"):
        common["api_key"] = os.environ["NCBI_API_KEY"]
    with requests.Session() as session:
        def request(endpoint: str, **params) -> dict:
            for attempt in range(4):
                time.sleep(0.4)
                try:
                    response = session.get(BASE + endpoint, params={**common, **params}, timeout=30)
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
                    # Never log request URLs: they may contain an API key.
                    raise RuntimeError(f"NCBI returned HTTP {response.status_code}")
                payload = response.json()
                if "error" in payload:
                    raise RuntimeError("NCBI returned an API error")
                return payload
            raise RuntimeError("NCBI retry limit reached")

        search = request("esearch.fcgi", term=f"({query}) AND GSE[ETYP]", retmax=limit)["esearchresult"]
        if search.get("errorlist"):
            raise ValueError(f"NCBI rejected search terms: {search['errorlist']}")
        ids = search["idlist"]
        records = []
        for start in range(0, len(ids), 50):
            result = request("esummary.fcgi", id=",".join(ids[start:start + 50]))["result"]
            for uid in result.get("uids", []):
                record = result[uid]
                if str(record.get("accession", "")).startswith("GSE"):
                    records.append(record)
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
    except (ValueError, RuntimeError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
