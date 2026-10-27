# Contributing

Keep main runnable. Use feature branches, focused pull requests, and a teammate review before merging.

| Owner | Primary boundary | Can develop independently using |
|---|---|---|
| Misael â€” Retrieval / Integration | Architecture, BM25, semantic, hybrid, integration and final coordination | Processed JSONL generated from fixtures |
| Chetan â€” Data / Metadata | GEO collection, schema, preprocessing, data quality and processed corpora | Raw ESummary mocks and normalization tests |
| Ikram â€” Evaluation / Interface | Queries, relevance rubric and judgments, metrics, result presentation and eventual UI | Synthetic rankings, qrels and JSON CLI output |

The processed metadata schema is the data/retrieval contract. Retrieval accepts records with unique accession and search_text and returns copied metadata plus rank and score. Evaluation consumes ordered accession lists and judgment mappings; it does not depend on ranker implementation. UI work should consume JSON results.

Discuss schema changes before merging. Keep new fields additive when possible; add migration instructions if a field changes meaning. Coordinate edits to cli.py and config/default.yaml with Misael to reduce conflicts. No teammate needs live NCBI access or a downloaded model to run unit tests.

## Setup and branches

Follow README installation, then:

```bash
git switch main
git pull --ff-only
git switch -c feature/geo-ingestion
python -m pytest -q
git add <changed-files>
git commit -m "Describe the behavior change"
git push -u origin feature/geo-ingestion
```

Suggested branches: feature/geo-ingestion, feature/bm25-retrieval, feature/semantic-retrieval, feature/evaluation, feature/interface.

Open a pull request describing the problem, resulting behavior, test evidence, and any schema changes. Keep main stable and merge only after checks pass. The included GitHub Actions workflow runs offline unit tests on Python 3.11â€“3.13; branch protection must be configured separately after publishing.

Never commit API keys, .env, generated corpora, model weights, or local environments. Do not claim retrieval improvements without measured evidence. Mark synthetic records and judgments visibly.

## Publishing a local checkout

If the initial remote has not yet been created, authenticate GitHub CLI and run from this repository:

```bash
gh auth login
gh repo create genomic-dataset-finder --private --source . --remote origin --push
```

Choose the intended owner and visibility before publication. These commands are a fallback for a workstation without an authenticated publishing connection; a local Git commit is not proof of a GitHub remote.
