# Validation record

The original baseline was validated locally on Windows with Python 3.12.14. Exact observed top-level dependency versions for that baseline are recorded in tested-versions.txt; that file is an environment record, not a universal lockfile. The GEO ingestion validation below uses a separate Python 3.11.1 environment.

## Completed checks

- Editable installation with dev and semantic extras succeeded.
- pip check: no broken requirements.
- pytest: **25 passed**. Covers normalization, missing metadata, JSONL, GEO request limits and retry/filter behavior using mocked HTTP, BM25 ranking, metric arithmetic and edge cases, RRF, embedding cache reuse/invalidation, and CLI search/evaluation.
- Normalized the ten-record synthetic fixture into processed JSONL.
- BM25 index command and complete CLI search succeeded.
- BM25 evaluation command succeeded with synthetic Q001 judgments and reported the six unjudged queries as skipped.
- Actual SentenceTransformers semantic search succeeded using all-MiniLM-L6-v2 on CPU. Ten document vectors were generated and cached.
- Hybrid search succeeded with HF_HUB_OFFLINE=1 and loaded existing document embeddings. No model or document embedding download was needed.

## Example search

Query: human breast cancer spatial transcriptomics; top-k 3.

BM25 ordered SYNTHETIC_001, SYNTHETIC_004, SYNTHETIC_008.
Semantic retrieval ordered SYNTHETIC_001, SYNTHETIC_008, SYNTHETIC_003.
Hybrid retrieval ordered SYNTHETIC_001, SYNTHETIC_008, SYNTHETIC_004.

These are software smoke results on an authored synthetic corpus, not scientific evaluation results. No claim about real GEO retrieval quality is made.

The downloaded model resolved to revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41. The default configuration remains substitutable and unpinned; set model_revision for a frozen experiment.

## Environment-specific notes

The desktop sandbox's default temporary folder denied file creation, so installation and pytest used a writable temporary folder under the workspace. A shorter temporary path also avoided Windows path-length errors during editable wheel construction. These are environment workarounds, not package requirements. The delivered local .venv can run commands directly. The shell's default python alias did not point to a working interpreter, so validation used the bundled Python to create the environment.

Hugging Face model files were placed under .cache/huggingface by setting HF_HOME during validation. For reuse of that existing local model cache in PowerShell:

```powershell
$env:HF_HOME = Join-Path (Get-Location) ".cache\huggingface"
$env:HF_HUB_OFFLINE = "1"
.venv\Scripts\python.exe -m genomic_dataset_finder.cli search --query "human breast cancer spatial transcriptomics" --method semantic --top-k 3
```

Unset HF_HUB_OFFLINE before downloading a different model. Runtime model and embedding caches are ignored by Git and omitted from the source archive.

## Not yet verified or completed

The original baseline did not run live GEO downloads. The ingestion work below completes that data collection and source-quality audit.

The initial baseline report recorded GitHub publication as pending. The repository is now published; current integration validation follows below.

Hosted CI was not part of the original local validation. Real relevance judgments, baseline comparisons on real data, biomedical model experiments, sample-characteristic enrichment, and a web UI remain separate work.

## GEO ingestion validation — November 2, 2026

Windows, CPython 3.11.1; editable installation with dev dependencies succeeded and `pip check` reported no broken requirements. The full suite passes: **42 tests**. New offline tests cover SOFT parsing, accession mismatches, multiple organisms, explicit date mapping, metadata cleaning, missing fields, case-insensitive duplicate IDs, safe file replacement, credential-free cache/provenance, failed connections, incomplete summaries, overlapping topic selection, frozen selections, and deterministic offline rebuilding.

Live collection used eight queries, ten Series per query, and a fixed 2020–2025 publication-date filter. The 80 topic memberships deduplicated to **78 unique GSE records**. Collection required 8 ESearch requests, 2 batched ESummary requests, and 78 Series-only SOFT requests, paced sequentially. It downloaded metadata only.

All 78 records have titles, summaries, study design, organisms, experiment types, explicit submission dates, and positive Series sample counts. Four studies report multiple organisms. Twenty-nine have no PubMed identifier. Tissue/disease labels are intentionally empty in every record. No validation errors or ESummary/SOFT sample-count disagreements were found. See the manifest for distributions and SHA-256 digests.

Both saved-file digests were verified. Rebuilding from saved raw JSONL produced byte-identical processed JSONL and an identical quality report without network access. The existing BM25 CLI loaded all 78 documents and returned ranked results for `mouse liver ATAC-seq`. This checks compatibility only; it does not establish retrieval effectiveness. No semantic model download, retrieval implementation change, relevance judgments, or interface work was needed for this data task.

## Integrated real-data demo validation — December 7, 2026

Integrated the GEO branch with main's BM25 implementation from scratch, configurable BM25 parameters, and annotation rubric. The external rank-bm25 dependency remains removed. A small versioned raw snapshot makes the 78-study corpus reproducible from a fresh clone; generated processed data and downloaded models remain ignored. JSONL uses LF line endings so the recorded digests remain stable across operating systems.

Validated on Windows with CPython 3.11.1. Installation with `.[dev,semantic,notebook]` succeeded, and `pip check` found no broken requirements. Observed versions are in `demo-tested-versions.txt`. **51 offline tests pass**, including the frozen raw/processed SHA-256 digests, metadata quality audit, a hand-calculated BM25 score, preservation of biological punctuation, rejection of non-finite k1 values, semantic/hybrid CLI integration, model override revision handling, and mismatched-corpus judgment rejection.

Downloaded the demo's pinned MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` and generated 78 document embeddings on CPU. With `HF_HUB_OFFLINE=1`, actual BM25, semantic, and hybrid CLI searches all succeeded for both `mouse liver ATAC-seq` and `Find mouse studies measuring chromatin accessibility in liver using ATAC-seq`. All six returned three real GSE records. For the short query, BM25 returned GSE296068/GSE266938/GSE266937, semantic returned GSE306575/GSE296068/GSE281681, and hybrid returned GSE296068/GSE306575/GSE281681. These are observed rankings, not human relevance grades or effectiveness measurements.

Validated the notebook format and executed every cell of `notebooks/exploration.ipynb` using the environment's Python kernel and the cached model with network access disabled. The notebook displays the real-data quality audit, source provenance, and all three rankings. Executed outputs and model caches are kept outside version control. The committed notebook remains clear of outputs.

The video workflow and comparison limitations are documented in `demo.md`. Real human judgments and measured comparisons against GEO remain pending; the software and demo preparation do not establish a retrieval improvement.
