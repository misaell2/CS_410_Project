# GEO data collection and preprocessing handoff

Chetan's deliverable is a real, bounded corpus for searching GEO study metadata. The frozen selection has **78 unique Series (GSE) records** from eight collection topics. The code preserves the existing retrieval schema and requires no changes to the retrieval, evaluation, or interface modules.

## Use the collected dataset

The repository includes `data/snapshots/geo_subset.raw.jsonl` as a deliberate small frozen-snapshot exception to the generated-data policy. A fresh clone can rebuild the working processed corpus without NCBI access or a separate ZIP. New downloads, processed working data, and model caches remain ignored.

```bash
python -m pip install -e ".[dev]"
python -m genomic_dataset_finder.data.collect --rebuild data/snapshots/geo_subset.raw.jsonl
python -m genomic_dataset_finder.cli index --data data/processed/geo_subset.jsonl --method bm25
python -m genomic_dataset_finder.cli search --data data/processed/geo_subset.jsonl --query "mouse liver ATAC-seq" --method bm25 --top-k 3
```

Retrieval teammates can load this JSONL using the existing `read_jsonl` helper and index `search_text`. The same `--data` path works with existing semantic and hybrid commands when their dependencies/model are installed. Query judgments for the synthetic fixture do not apply to this corpus. No retrieval-quality claims accompany this data handoff.

## Reproduce the preprocessing offline

```bash
python -m genomic_dataset_finder.data.collect --rebuild data/snapshots/geo_subset.raw.jsonl
```

This needs no email, API key, model, or NCBI connection. It rewrites only processed JSONL and the quality report; it leaves the collection manifest intact. On the delivered raw file it reproduces the processed file byte for byte. Digests in `data/manifests/geo_subset.json` identify the delivered raw and processed files.

To verify the processed file from PowerShell:

```powershell
Get-FileHash data/processed/geo_subset.jsonl -Algorithm SHA256
```

## Collect or refresh metadata

Use your own real contact address (or set `NCBI_EMAIL`):

```bash
python -m genomic_dataset_finder.data.collect --email "your-email@example.edu" --selection data/manifests/geo_subset.json
```

`--selection` reuses the recorded UIDs and validates their accession mappings. Upstream metadata can change, so a fresh download is a refresh of those studies, not a guarantee of the original bytes. Cached responses under `.cache/geo` retain original retrieval timestamps. Choose a new `--cache-dir .cache/geo-refresh` for a fresh network fetch; keep the supplied raw file for exact reproducibility.

To select a new corpus instead, omit `--selection`:

```bash
python -m genomic_dataset_finder.data.collect --email "your-email@example.edu" --config config/geo_subset.json
```

The default configuration requests ten results for each topic: breast cancer, Alzheimer's single-cell/single-nucleus studies, melanoma immunotherapy, human cancer CRISPR studies, mouse liver chromatin accessibility, glioblastoma single-cell studies, COVID blood/PBMC studies, and spatial transcriptomics. Each query is restricted to `GSE[ETYP]` and publication dates from 2020-01-01 through 2025-12-31. The NCBI default result ordering is retained. After deduplication, the configured cap is 80 records; the implementation permits up to 500. Output paths and the cache directory can be overridden; run `--help` for options.

The original collection made 88 sequential requests: eight searches, two summary batches, and 78 Series-only SOFT downloads. Requests wait at least 0.4 seconds per attempt, have 30-second timeouts, and retry connection failures, HTTP 429, and HTTP 5xx up to four attempts with exponential backoff. Contact identification is sent to NCBI; optional `NCBI_API_KEY` is sent only to E-utilities. Neither appears in logs, provenance, or cache identities. Coordinate clients sharing an IP; larger jobs must follow [NCBI request and scheduling guidance](https://www.ncbi.nlm.nih.gov/home/about/policies/).

Partial collections do not become completed corpus files. Successful HTTP responses are cached for resuming an interrupted run; malformed or missing records fail validation. Individual JSONL writes replace files atomically. Avoid simultaneous collection runs using the same cache/output paths.

## Metadata and cleaning contract

Each processed row describes one GSE study. The existing fields and their types are retained:

| Field | Type | Source and meaning |
|---|---|---|
| accession | string | Unique uppercase GSE identifier; validated against Series SOFT |
| title | string | Nonempty Series title; ESummary fallback |
| summary | string | All Series summary paragraphs joined; ESummary fallback |
| overall_design | string | All Series overall-design paragraphs joined |
| organism | list of strings | All distinct `Series_sample_organism` values; ESummary taxon fallback |
| assay_type | list of strings | GEO `Series_type` labels; ESummary gdstype fallback |
| sample_count | integer | Number of distinct `Series_sample_id` entries; ESummary n_samples fallback; 0 means unknown |
| publication_ids | list of strings | Series PubMed identifiers; ESummary pubmedids fallback |
| submission_date | string | Explicit Series submission date in YYYY-MM-DD format; empty if missing |
| tissue, disease | lists of strings | Explicit structured labels only; empty in this collection |
| search_text | string | Title, summary, design, organism, tissue, disease, and assay labels in that order |
| raw_metadata | object | Original ESummary, selected SOFT fields, and provenance with source URLs, retrieval times, and collection-topic membership |

Whitespace is collapsed, HTML entities and common formatting tags are cleaned, invisible control characters are removed, and Unicode is normalized to NFC. Case, gene symbols, punctuation, and numeric comparisons are preserved. List values are trimmed and deduplicated without case distinctions. No stemming, stopword removal, lowercasing of scientific text, ontology inference, or query expansion occurs during preprocessing. Retrieval can tokenize its input as needed.

The raw wrapper contains `accession`, `esummary`, `soft_series`, and `provenance`. Source contact details and expression tables are excluded from selected SOFT metadata. Sample IDs, platform IDs, status, last-update dates, and related-accession links remain inspectable under raw_metadata. The ESummary publication date (`pdat`) is retained there and is never treated as a submission date. Sampling-topic labels are provenance only: they never enter search_text and are not relevance judgments.

## Quality audit and limitations

All 78 studies have title, summary, overall design, organism, assay type, submission date, and a positive sample count. Four are multi-organism studies. Organism memberships: human 44, mouse 34, zebrafish 2, rat 1, and synthetic construct 1. `synthetic construct` is an NCBI organism label in a real GSE record; it does not refer to the project's synthetic smoke fixture. A study can contribute to multiple organism/assay totals.

Twenty-nine studies lack a PubMed identifier. All tissue/disease lists are empty: Series-level text still contains useful biological descriptions, but structured sample-characteristic extraction is future work. The quality report records field missingness, organism/assay distributions, search-text lengths, multiple organisms, and sample-count disagreements between ESummary and SOFT. This snapshot has no validation errors or sample-count disagreements.

This is a topic-selected development corpus. NCBI's default ordering introduces recency bias: although the query window starts in 2020, the selected publication dates fall between October 8 and December 31, 2025. Topic membership means a query matched somewhere in a record; it does not guarantee a particular assay or disease. Related/subseries records can describe overlapping experiments and share samples; only exact GSE identifiers are deduplicated. The 1,243 Series sample memberships are not 1,243 independent people or necessarily unique biological samples. Review related studies together when designing later evaluation splits.

Long descriptions may be truncated by the existing embedding model. Chunking and retrieval tuning belong to the retrieval workstream. Clinical labels and scientific relevance should be reviewed by the evaluation team; this pipeline makes no relevance judgments.

Sources: [GEO programmatic access](https://www.ncbi.nlm.nih.gov/geo/info/geo_paccess.html), [GEO record definitions](https://www.ncbi.nlm.nih.gov/geo/info/overview.html), [GEO download formats](https://www.ncbi.nlm.nih.gov/geo/info/download.html), and [NCBI policies and disclaimer](https://www.ncbi.nlm.nih.gov/home/about/policies/). Source records retain their applicable terms; the repository's MIT license applies to project code.
