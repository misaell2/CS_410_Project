# Validation record

Validated locally on Windows with Python 3.12.14. Exact observed top-level dependency versions are recorded in tested-versions.txt; that file is an environment record, not a universal lockfile.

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

Live GEO download was not run because no NCBI contact email was supplied. The HTTP workflow is unit-tested with mocks, and the fixture ingestion path is verified end to end. A real collection and source-quality audit remain the first data task.

GitHub publication is pending authentication. The connected GitHub tool could identify the account but offers no repository-creation operation; local credential access was denied and the browser required sign-in. A local Git repository and source archive do not imply remote publication.

Hosted CI has not run. Real relevance judgments, baseline comparisons on real data, biomedical model experiments, full Series metadata enrichment, and a web UI remain future work.
