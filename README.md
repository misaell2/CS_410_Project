# Genomic Dataset Finder

A university information-retrieval project for discovering NCBI GEO Series (GSE) metadata with natural-language queries.

Researchers can miss useful datasets when their queries and dataset descriptions use different biological terminology. This project supplies comparable lexical, semantic, and hybrid baselines. It searches metadata, not expression matrices, and makes no claim of measured retrieval quality yet.

## Current scope

Implemented: bounded GEO ESearch/ESummary collection, JSONL normalization, BM25, configurable SentenceTransformers cosine search with cached embeddings, Reciprocal Rank Fusion (RRF), graded evaluation, and a JSON command-line interface.

The included ten-record corpus is **entirely synthetic**, uses `SYNTHETIC_*` identifiers, and is only for software smoke tests. These identifiers are not GEO accessions. Synthetic judgments are not scientific relevance annotations.

## Architecture

```mermaid
flowchart LR
    GEO[GEO ESearch / ESummary] --> RAW[Raw JSONL]
    FIX[Synthetic fixture] --> N[Normalize metadata]
    RAW --> N
    N --> JSON[Processed JSONL contract]
    JSON --> BM[BM25 in memory]
    JSON --> EMB[SentenceTransformers]
    EMB --> CACHE[Cached normalized vectors]
    QUERY[Natural-language query] --> BM
    QUERY --> EMB
    BM --> RRF[Reciprocal Rank Fusion]
    CACHE --> COS[Cosine ranking]
    EMB --> COS
    COS --> RRF
    BM --> CLI[JSON CLI results]
    COS --> CLI
    RRF --> CLI
    CLI --> EVAL[Precision / Recall / nDCG]
    JUDG[Relevance judgments] --> EVAL
```

## Installation

Python 3.11+ is required; Python 3.12 is a practical starting point. Run commands from the repository root.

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

## Quick start: synthetic smoke corpus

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

ESummary is deliberately a starter ingestion path: it may omit overall design and sample-level organism details. Raw fields are preserved, and missing tissue/disease labels stay empty. Summary `pdat` is preserved in raw_metadata; submission_date stays empty unless explicitly provided by the source. Next ingestion work should enrich from Series SOFT/MINiML and track date provenance explicitly.

Sources: [NCBI GEO programmatic access](https://www.ncbi.nlm.nih.gov/geo/info/geo_paccess.html), [NCBI usage guidelines](https://eutilities.github.io/site/API_Key/usageandkey/).

## Retrieval methods and configuration

Edit `config/default.yaml`, or use `--config`, `--data`, and `--model` on CLI commands. Paths resolve relative to the current working directory.

- **BM25:** rank-bm25 BM25Okapi with lowercase Unicode word tokenization. No stemming, ontology expansion, or stopword removal yet. The small index is rebuilt in memory per invocation; it is not a serialized index. Zero-score documents may appear to fill top-k, with stable corpus-order ties.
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

## Directory structure

```text
genomic-dataset-finder/
â”œâ”€â”€ README.md
â”œâ”€â”€ LICENSE
â”œâ”€â”€ .gitignore
â”œâ”€â”€ .github/workflows/tests.yml
â”œâ”€â”€ pyproject.toml
â”œâ”€â”€ requirements.txt
â”œâ”€â”€ config/default.yaml
â”œâ”€â”€ data/
â”‚   â”œâ”€â”€ fixtures/synthetic.jsonl
â”‚   â”œâ”€â”€ raw/.gitkeep
â”‚   â”œâ”€â”€ processed/.gitkeep
â”‚   â””â”€â”€ relevance/
â”‚       â”œâ”€â”€ queries.json
â”‚       â”œâ”€â”€ qrels_template.csv
â”‚       â””â”€â”€ synthetic_qrels.csv
â”œâ”€â”€ src/genomic_dataset_finder/
â”‚   â”œâ”€â”€ __init__.py
â”‚   â”œâ”€â”€ cli.py
â”‚   â”œâ”€â”€ data/{__init__,geo_fetch,preprocess}.py
â”‚   â”œâ”€â”€ retrieval/{__init__,bm25,semantic,hybrid}.py
â”‚   â””â”€â”€ evaluation/{__init__,metrics}.py
â”œâ”€â”€ tests/
â”‚   â”œâ”€â”€ test_preprocess.py
â”‚   â”œâ”€â”€ test_geo_fetch.py
â”‚   â”œâ”€â”€ test_bm25.py
â”‚   â”œâ”€â”€ test_semantic.py
â”‚   â”œâ”€â”€ test_hybrid.py
â”‚   â”œâ”€â”€ test_metrics.py
â”‚   â””â”€â”€ test_cli.py
â”œâ”€â”€ notebooks/exploration.ipynb
â””â”€â”€ docs/
    â”œâ”€â”€ architecture.md
    â”œâ”€â”€ CONTRIBUTING.md
    â””â”€â”€ validation.md
```

Generated data, model downloads, embeddings, virtual environments, and caches are ignored. Tests use a deterministic test encoder so CI does not require model downloads; this tests ranking and cache behavior, not embedding quality.

## Team workflow and next work

See [CONTRIBUTING](docs/CONTRIBUTING.md) for ownership and branch workflow. Priorities:

1. **Chetan:** collect a reproducible 100â€“500 record real GEO subset; verify Series metadata against source records and enrich missing fields.
2. **Ikram:** define relevance criteria, pool candidates, and annotate a small query set with independent review.
3. **Misael:** compare all three baselines on the frozen corpus; record model revisions, configurations, latency, and metrics.
4. **Chetan + Misael:** improve text preparation, handling of long metadata, and a biomedical embedding model using development queries.
5. **Ikram:** build a small results UI on the existing JSON CLI contract.

Full SOFT/MINiML enrichment, standardized biological labels, large-scale indexing/FAISS, tuning, reranking, a web interface, and measured scientific comparisons remain planned work.

## License

MIT for project code. Source GEO records and model weights retain their respective terms.
