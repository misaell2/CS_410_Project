# Frozen real GEO metadata

`geo_subset.raw.jsonl` contains the 78 public GEO Series metadata records collected on November 2, 2026. It preserves ESummary, selected Series SOFT fields, and source provenance. It contains no expression matrices or source contact details. Unlike the separate synthetic smoke fixture, these are real GSE accessions.

The matching selection, checksums, and quality audit are in `data/manifests/geo_subset.json`. The snapshot is deliberately versioned as the small exception described in `docs/CONTRIBUTING.md`; generated working corpora and model caches remain ignored.

From the repository root, rebuild the searchable dataset without network access:

```bash
python -m genomic_dataset_finder.data.collect --rebuild data/snapshots/geo_subset.raw.jsonl
```

The resulting `data/processed/geo_subset.jsonl` is the input to `config/demo.yaml`. The offline tests verify that its bytes match the manifest's processed SHA-256 digest.

See `docs/geo-data.md` for field definitions, sampling bias, missing labels, and source terms, and `docs/demo.md` for the three-method video walkthrough.
