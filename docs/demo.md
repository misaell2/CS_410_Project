# GEO comparison and video walkthrough

Use this walkthrough to show the integrated project: Chetan's GEO collection/preprocessing, Misael's BM25/semantic/hybrid retrieval, and Ikram's annotation rubric and evaluation workflow. The included snapshot contains 78 real GSE studies. The default config still supports the separate ten-record synthetic smoke test; this walkthrough always uses `config/demo.yaml`.

## Prepare before recording

From a fresh clone, use Python 3.11+ and run from the repository root:

```bash
python -m venv .venv
```

Activate `.venv\Scripts\Activate.ps1` on Windows PowerShell, or `source .venv/bin/activate` on macOS/Linux. Then:

```bash
python -m pip install -e ".[dev,semantic]"
python -m genomic_dataset_finder.data.collect --rebuild data/snapshots/geo_subset.raw.jsonl
python -m pytest -q
```

Rebuilding is offline and creates the processed JSONL and quality report. Dependencies and the public embedding model need an initial download; CPU execution is sufficient.

Keep the model download inside the repository cache. In PowerShell:

```powershell
$env:HF_HOME = Join-Path (Get-Location) ".cache/huggingface"
```

In macOS/Linux shells:

```bash
export HF_HOME="$PWD/.cache/huggingface"
```

Build the 78 document embeddings once:

```bash
python -m genomic_dataset_finder.cli index --config config/demo.yaml --method semantic
```

The demo config pins the MiniLM model revision and BM25/RRF parameters. Keep the same HF_HOME setting when running later commands. After preparation, set `HF_HUB_OFFLINE=1` to verify cached searches without a network connection (PowerShell: `$env:HF_HUB_OFFLINE = "1"`; Bash: `export HF_HUB_OFFLINE=1`). Clear that variable before intentionally fetching a different model.

## Show the two workflows

1. Open [NCBI GEO DataSets search](https://www.ncbi.nlm.nih.gov/gds/) and search `mouse liver ATAC-seq`. Explain that GEO already supports free text, Boolean operators, and field restrictions. Show a structured example: `(liver AND ATAC-seq) AND Mus musculus[ORGN] AND GSE[ETYP]`. The [official GEO query tutorial](https://www.ncbi.nlm.nih.gov/geo/info/qqtutorial.html) describes its query syntax.
2. Run the same text through the three local methods:

```bash
python -m genomic_dataset_finder.cli search --config config/demo.yaml --method bm25 --query "mouse liver ATAC-seq" --top-k 3
python -m genomic_dataset_finder.cli search --config config/demo.yaml --method semantic --query "mouse liver ATAC-seq" --top-k 3
python -m genomic_dataset_finder.cli search --config config/demo.yaml --method hybrid --query "mouse liver ATAC-seq" --top-k 3
```

3. Repeat with a researcher-style question, using the same query for each method: `Find mouse studies measuring chromatin accessibility in liver using ATAC-seq`. Compare returned titles, organisms, assays, and study designs. Open a returned GSE record at `https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE...` and inspect its metadata.

Each result contains rank, accession, title, score, and normalized metadata. Scores use different scales across methods and should be interpreted within their ranking. Explore disagreements and source evidence before deciding which result is relevant.

## Explain the three methods

| Method | How it works | Strength | Limitation |
|---|---|---|---|
| BM25 | Misael's implementation scores exact query terms with positive IDF, term frequency, and document-length normalization | Fast, inspectable matches; preserves RNA-seq, ATAC-seq, and CD4+ tokens | Different synonyms or phrasing may not share tokens; human and Homo sapiens remain different terms |
| Semantic | MiniLM encodes metadata and the query; normalized vectors are ranked by cosine similarity | Can relate different wording in natural-language queries | General-purpose model, possible biological mismatches, and truncation of long descriptions |
| Hybrid | Reciprocal Rank Fusion combines BM25 and semantic ranks with rrf_k=60 | Uses evidence from both rankings without mixing incompatible raw scores | Adds compute and can retain errors from either ranker; improvement requires evaluation |

BM25 currently treats `!` as a separator; special-character preservation is selective. The three implementations operate over the same `search_text` and accession IDs. The normalized corpus preserves metadata case and punctuation; BM25 lowercases during tokenization.

## Optional notebook view

For compact side-by-side ranked lists:

```bash
python -m pip install -e ".[notebook,semantic]"
python -m jupyter lab notebooks/exploration.ipynb
```

Select the environment's Python kernel and run all cells. The notebook reads the frozen raw snapshot, shows metadata completeness, runs BM25, and compares all three rankings using the pinned demo model. It needs the same initial model download; afterward it reuses cached embeddings. No results are precomputed in the notebook.

## Evaluation and a fair comparison

Live GEO searches a much larger, changing database; the local demo searches a selected, static 78-study corpus. This demonstration illustrates workflows and ranking differences. Measured effectiveness requires comparable candidate coverage and human relevance judgments.

Ikram's [annotation rubric](annotation_rubric.md) defines grades 0, 1, and 2. Real judgments are still pending. Freeze the corpus, pool candidates from all three methods, label them using the rubric, resolve disagreements, and run Precision@k, Recall@k, and nDCG@k for all methods with the same judged queries. The `data/relevance/synthetic_qrels.csv` judgments belong only to the synthetic fixture. The CLI rejects accession IDs absent from the chosen corpus.

The synthetic evaluation command in the main README exercises metric plumbing only. Do not use its numbers as performance on the real snapshot or as evidence of an improvement over GEO. Tissue and disease lists are empty in this snapshot; missing PubMed IDs and recency/topic selection bias are documented in [geo-data.md](geo-data.md).

## Suggested six-minute video

- 0:00–0:45: State the dataset-discovery problem and each teammate's contribution.
- 0:45–1:30: Show free-text and structured GEO searches.
- 1:30–2:15: Show the 78-study metadata snapshot, preprocessing, and one record's source provenance.
- 2:15–4:15: Run the identical query with BM25, semantic, and hybrid; inspect differing results in GEO.
- 4:15–5:15: Explain the comparison table and the evaluation metrics/rubric.
- 5:15–6:00: State observed behavior, current limitations, and the remaining human annotation/evaluation work.

Rehearse commands and cache the model before recording. Keep the corpus, query text, top-k, model revision, and configuration fixed for the comparison.
