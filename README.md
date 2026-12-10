# Genomic Dataset Finder

This project is for discovering NCBI GEO Series (GSE) metadata with natural-language queries.

Researchers can miss useful datasets when their queries and dataset descriptions use different biological terminology. This project supplies comparable lexical, semantic, and hybrid baselines. It searches metadata, not expression matrices, and makes no claim of measured retrieval quality yet.

## Current scope

Implemented: bounded GEO ESearch/ESummary collection, JSONL normalization, BM25, configurable SentenceTransformers cosine search with cached embeddings, Reciprocal Rank Fusion (RRF), graded evaluation, and a JSON command-line interface.

The included ten-record fixture is **entirely synthetic**, uses `SYNTHETIC_*` identifiers, and is only for software smoke tests. These identifiers are not GEO accessions. Synthetic judgments are not scientific relevance annotations.

Chetan's data pipeline also collects a real GEO subset: the repository includes a frozen raw metadata snapshot of **78 unique GSE studies across eight topics**, with Series SOFT enrichment and an audited manifest in `data/manifests/geo_subset.json`. Rebuild the searchable corpus offline using the commands below. See [the data handoff](docs/geo-data.md) for collection, field definitions, and limitations, and [the video walkthrough](docs/demo.md) for comparing GEO with BM25, semantic, and hybrid search.

## Tutorial
https://mediaspace.illinois.edu/media/t/1_j5mgrv17

## Installation

Python 3.11+ is required. Run commands from the repository root.

```bash
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- macOS/Linux: `source .venv/bin/activate`

If PowerShell activation is restricted, call `.venv\Scripts\python.exe` directly instead of changing system policy.

For the lightweight BM25 baseline and offline unit tests:

```bash
python -m pip install -e ".[dev]"
```

For all retrieval methods:

```bash
python -m pip install -r requirements.txt
```

Semantic retrieval downloads a free public model on first use and installs PyTorch. No paid APIs or proprietary services are required. After dependencies and model files are cached, fixture-based searches can run offline. See `docs/validation.md` for what was actually tested in the creation environment.

## Quick start: real GEO demo

After installation, rebuild the included snapshot and search it:

```bash
python -m genomic_dataset_finder.data.collect --rebuild data/snapshots/geo_subset.raw.jsonl
python -m genomic_dataset_finder.cli index --config config/demo.yaml --method bm25
python -m genomic_dataset_finder.cli search --config config/demo.yaml --query "mouse liver ATAC-seq" --method bm25 --top-k 3
python -m pytest -q
```

These steps need no NCBI account, email, API key, or network connection once Python dependencies are installed. Semantic/hybrid search also needs the public model downloaded once. See [docs/demo.md](docs/demo.md) for model preparation, all three commands, an optional comparison notebook, and a short video outline. Human relevance judgments for these real studies are still pending; use [Ikram's annotation rubric](docs/annotation_rubric.md).

## Synthetic smoke corpus

```bash
python -m genomic_dataset_finder.data.preprocess
python -m genomic_dataset_finder.cli index --method bm25
python -m genomic_dataset_finder.cli search --query "human breast cancer spatial transcriptomics" --method bm25 --top-k 3
python -m pytest -q
```

Then build document embeddings once and search:

```bash
python -m genomic_dataset_finder.cli index --method semantic
python -m genomic_dataset_finder.cli search --query "human breast cancer spatial transcriptomics" --method semantic --top-k 3
python -m genomic_dataset_finder.cli search --query "human breast cancer spatial transcriptomics" --method hybrid --top-k 3
```

The `gdf` entry point is equivalent to `python -m genomic_dataset_finder.cli`. Results include rank, accession, title, score, and normalized metadata. A score is a ranking value, not a probability or biological conclusion.

## Real GEO metadata

To rebuild the delivered real corpus offline:

```bash
python -m genomic_dataset_finder.data.collect --rebuild data/snapshots/geo_subset.raw.jsonl
```

To refresh the frozen study selection from NCBI, use the topic-bounded collector:

```bash
python -m genomic_dataset_finder.data.collect --email "your-email@example.edu" --selection data/manifests/geo_subset.json
python -m genomic_dataset_finder.cli search --data data/processed/geo_subset.jsonl --query "mouse liver ATAC-seq" --method bm25 --top-k 3
```

This reuses the frozen 78-study selection. To select a new subset using the eight queries, omit `--selection`. The collector writes raw JSONL, processed JSONL, a quality report, and a manifest containing selected accessions, source queries, download timestamps, and SHA-256 digests. Saved raw JSONL can be rebuilt without NCBI access:

```bash
python -m genomic_dataset_finder.data.collect --rebuild data/raw/geo_subset.jsonl
```

The original ESummary-only downloader remains available:

Set your contact email before requesting NCBI data:

```powershell
$env:NCBI_EMAIL = "your-email@example.edu"
```

On macOS/Linux use `export NCBI_EMAIL="your-email@example.edu"`.

```bash
python -m genomic_dataset_finder.data.geo_fetch --limit 100 --query "spatial transcriptomics"
python -m genomic_dataset_finder.data.preprocess --input data/raw/geo.jsonl --output data/processed/geo.jsonl
python -m genomic_dataset_finder.cli search --data data/processed/geo.jsonl --query "human breast cancer spatial transcriptomics" --method bm25 --top-k 10
```

The downloader caps requests at 500 Series records, uses GSE[ETYP], batches summaries, waits at least 0.4 seconds before every request, retries transient failures, and sets tool/email identification. `NCBI_API_KEY` is optional; it is never written to the repository. Coordinate clients sharing an IP rather than running many downloaders in parallel. Larger NCBI workloads should follow their scheduling guidance.

ESummary alone may omit overall design and complete organism details. The topic collector enriches summaries with Series-only SOFT metadata, including overall design, all reported sample organisms, and explicit submission dates. Tissue/disease labels remain empty because this workflow does not download sample characteristics or infer clinical labels. Summary `pdat` is retained verbatim in raw_metadata and never substituted for submission_date.

Sources: [NCBI GEO programmatic access](https://www.ncbi.nlm.nih.gov/geo/info/geo_paccess.html), [NCBI usage guidelines](https://eutilities.github.io/site/API_Key/usageandkey/).

## Retrieval methods and configuration

Edit `config/default.yaml`, or use `--config`, `--data`, and `--model` on CLI commands. Paths resolve relative to the current working directory.

- **BM25:** Misael's implementation from scratch, with positive IDF `ln(1 + (N - df + 0.5)/(df + 0.5))`, configurable `bm25_k1` (default 1.5) and `bm25_b` (default 0.75). Tokenization lowercases text, splits whitespace and selected punctuation, and preserves hyphenated terms such as RNA-seq/ATAC-seq, plus signs, and comparison symbols. Exclamation marks are currently separators. No stemming, ontology expansion, or stopword removal occurs. The small index is rebuilt in memory per invocation. Zero-score documents may fill top-k; score ties keep corpus order. The external rank-bm25 library is no longer required.
- **Semantic:** default `sentence-transformers/all-MiniLM-L6-v2`; normalized vectors and their dot product give cosine similarity. Exact NumPy search is appropriate for this small corpus. Cache keys include ordered accession/text pairs, model name, and optional model revision. Changing the corpus or these model settings rebuilds the cache. Pin a model commit in `model_revision` for reproducible experiments; an unpinned upstream model update is not detected automatically.
- **Hybrid:** RRF sums `1 / (rrf_k + rank)` for each document across both rankings, using one-based ranks and default `rrf_k=60`. Each ranker supplies up to `max(candidate_k, top_k)` candidates (default candidate depth 100). Absent documents contribute zero. Scores are never added directly. Fusion ties use accession order.

For a biomedical replacement, choose a SentenceTransformers-compatible model and verify its pooling and prompting requirements. This baseline uses the same plain `encode` interface for documents and queries. Long descriptions are truncated by the model; chunking and model-specific query/document prompts are planned work.

[SentenceTransformers API reference](https://www.sbert.net/docs/package_reference/sentence_transformer/model.html).

## Metadata contract

Each processed JSONL line contains:

```json
{
  "accession": "GSE...",
  "title": "",
  "summary": "",
  "organism": [],
  "tissue": [],
  "disease": [],
  "assay_type": [],
  "sample_count": 0,
  "publication_ids": [],
  "submission_date": "",
  "overall_design": "",
  "search_text": "",
  "raw_metadata": {}
}
```

Strings default to empty, collections to empty lists, and unknown sample counts to zero (zero means unknown in this starter schema). Accessions are required and duplicate input identifiers are rejected. search_text combines title, summary, overall design, organism, tissue, disease, and assay labels. No automatic ontology standardization is claimed. See `docs/architecture.md`.

## Evaluation methodology

Queries are a JSON mapping of IDs to text. Judgments are CSV:

```csv
query_id,accession,relevance
Q001,GSE12345,2
Q001,GSE67890,1
```

The above rows illustrate the format only. Use 0 = not relevant, 1 = partially relevant, 2 = highly relevant after defining a written annotation rubric. Blank template: `data/relevance/qrels_template.csv`.

To exercise the evaluation plumbing with **synthetic judgments only**:

```bash
python -m genomic_dataset_finder.cli evaluate --queries data/relevance/queries.json --qrels data/relevance/synthetic_qrels.csv --method bm25 --top-k 3
```

Precision@k counts grades > 0 divided by k, even for a shorter result list. Recall@k divides by all known positive judgments. nDCG@k uses gain `2^grade - 1` and discount `log2(rank + 1)`. With no relevant documents recall and nDCG are zero. Unjudged documents count as zero; queries without any judgments are skipped and reported, not averaged as zero. Duplicate ranked IDs and duplicate judgment rows are rejected. Macro averages weight judged queries equally.

For real comparisons: freeze the corpus, pool candidates from all three systems, annotate independently with a shared rubric, resolve disagreements, and reserve held-out queries for reporting. Incomplete judgments make measured recall relative to the judged pool, not all relevant GEO datasets. Do not interpret the fixture's scores as project results.

## Development queries

1. human breast cancer spatial transcriptomics
2. Alzheimer's disease single cell RNA sequencing
3. melanoma immune checkpoint therapy transcriptomics
4. CRISPR screen in human cancer cells
5. mouse liver ATAC-seq
6. glioblastoma single-cell gene expression
7. COVID-19 peripheral blood RNA sequencing

These are development queries, not official relevance judgments.

## AI Usage Disclosure
Generative AI, specifically OpenAI's ChatGPT, was used extensively throughout the development of this project. A substantial portion of the codebase and documentation was generated with the assistance of ChatGPT. However, not all components were AI-generated. For example, most of the BM25 implementation was written from scratch. All AI-generated code and documentation were reviewed by at least one of the three project contributors. The contributors remain responsible for the final implementation, its functionality, and the accuracy of the information presented in this repository.

## License

MIT for project code. Source GEO records and model weights retain their respective terms.
