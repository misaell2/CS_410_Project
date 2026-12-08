# Architecture and extension points

The initial implementation keeps a single-process pipeline and exact retrieval over a small corpus. There is no service, database, GPU requirement, or queue.

## Data

geo_fetch.fetch_geo uses NCBI gds ESearch restricted to GSE records, followed by batched ESummary requests. It returns raw dictionaries and never downloads expression data. The limit is 1â€“500, request timeout is 30 seconds, and every attempt waits 0.4 seconds. Transient errors have bounded exponential backoff. Set a real NCBI_EMAIL; optionally set NCBI_API_KEY. Concurrent clients on one IP must share an overall rate budget.

preprocess.normalize maps ESummary taxon, gdstype, n_samples and pubmedids into the internal fields. pdat remains verbatim in raw_metadata and is not assumed to be submission_date. ESummary cannot supply reliable tissue, disease or overall design for every record. Empty values stay empty. The enriched path below obtains sample organisms and explicit submission dates from Series SOFT.

The schema is deliberately dictionary/JSONL-based for easy inspection. accession identifies a dataset; real ingestion yields GSE accessions, while fixtures use a distinct SYNTHETIC_ namespace. search_text is required at retrieval time. Unknown sample count is currently represented by zero. A later schema version should distinguish unknown from a measured zero if needed.

The `data.collect` entry point extends this path with configurable topic queries, deduplication, response caching, and Series-only SOFT enrichment. A frozen manifest can supply exact UIDs instead of running new searches. The same sequential NCBI client paces ESummary and SOFT requests. It validates response types, accession identity, summary completeness, and the resulting real-data corpus before writing deliverables. Saved raw JSONL rebuilds the corpus offline.

`normalize` also accepts enriched raw records containing `esummary`, `soft_series`, and `provenance`. Nonempty SOFT fields take precedence: title, summary, overall design, sample organisms, experiment types, PubMed IDs, and explicit submission date. The number of unique Series sample IDs supplies sample_count. Original selected metadata, source URLs, retrieval timestamps, and sampling-topic membership remain under raw_metadata. Search text does not include sampling queries or topic membership. The processed schema remains unchanged; see [field definitions and source precedence](geo-data.md).

Future sample-characteristic ingestion could supply tissue/disease labels with explicit provenance. Do not infer clinical labels from titles without marking their provenance and uncertainty.

## Retrieval

Misael's `build_index` stores document lengths, per-document term frequencies, document frequencies, and average document length in memory. `bm25search` applies positive IDF `ln(1 + (N - df + 0.5)/(df + 0.5))` and BM25 term-frequency/length normalization; `attach_metadata` converts document positions to metadata with rank and score. Rebuilding is intentional for the initial corpus size. Tokenization lowercases text and splits selected punctuation while retaining hyphenated terms, plus signs, and comparison symbols. BM25 parameters come from `bm25_k1` and `bm25_b` in the config.

SemanticSearch encodes full search_text, normalizes vectors, and uses their dot product for cosine similarity. Document embeddings are stored as NumPy files with no pickle loading. An SHA-256 key captures model, revision, ordered accessions and text. Writes use a temporary file and atomic replacement. Reusing cached document vectors still loads the same model to encode new queries. For reproducible evaluation pin revision; if a local model directory changes in place, clear the cache or change the revision identifier. Model truncation means long metadata may be lost; chunking is future work.

Hybrid fusion uses candidates from both engines and sums reciprocal ranks with smoothing constant 60. Candidate depth and smoothing are explicit in config. Deterministic ties use accession order. BM25 and semantic ties use corpus order.

## Evaluation and interface

Metrics accept rankings and judgments only. The CLI instantiates one ranker per run, reuses it across evaluation queries, computes per-query scores and macro averages, and writes JSON to stdout. Diagnostics go to stderr. An interface can reuse the rankers directly or consume that JSON.

The CLI rejects judgments whose accessions are absent from the selected corpus, avoiding misleading scores when synthetic judgments are accidentally paired with real GEO metadata. The comparison notebook and `config/demo.yaml` use the real frozen snapshot. The demo pins the model revision, while the general default remains configurable and unpinned.

The test encoder is dependency injection for unit tests only; production semantic retrieval always uses SentenceTransformers. Fixtures and synthetic qrels validate software behavior without claiming semantic quality or real relevance.
