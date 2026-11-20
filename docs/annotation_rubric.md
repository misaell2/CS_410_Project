# Relevance Annotation Rubric

This rubric defines how we judge whether a GEO dataset is relevant to a search query. Every judgment in `data/relevance/` must follow it. If a case is not covered, record it in the decision log at the end and agree on a rule as a team.

## 1. What you are judging

One judgment is one **(query, dataset)** pair. The question is:

> Would a researcher who typed this query want to look at this dataset for their work?

Judge the dataset's metadata against the query only. Do not consider which retrieval method returned it, its rank, or its score.

## 2. Grade scale

| Grade | Label | Meaning |
|---|---|---|
| **2** | Highly relevant | Matches **every facet** the query states. The researcher would use this dataset. |
| **1** | Partially relevant | Matches the **core topic** but misses or differs on one facet. The researcher might still look at it. |
| **0** | Not relevant | Misses the core topic, or matches only through incidental words. |

How the grades affect the metrics:
- Precision@k and Recall@k count grades 1 and 2 as relevant. The 0 vs. 1 boundary decides those scores.
- nDCG@k gives a grade 2 three times the gain of a grade 1 (gain = 2^grade − 1). The 1 vs. 2 boundary decides how much ranking order matters.

## 3. Step-by-step procedure

### Step A: Break the query into facets

Before looking at any results, list the facets the query states:

| Facet | Examples |
|---|---|
| Organism | human, mouse |
| Disease / condition | breast cancer, Alzheimer's disease, COVID-19 |
| Tissue / cell type | liver, peripheral blood, brain |
| Assay / technology | spatial transcriptomics, scRNA-seq, ATAC-seq |
| Other requirement | CRISPR screen, immune checkpoint therapy |

Mark one facet as the **core facet**: the thing the query is mainly about. A dataset that misses the core facet is always 0. If you're unsure which facet is core, use the disease/condition if there is one, otherwise the assay.

**Facets the query doesn't mention are unconstrained.** For example, "mouse liver ATAC-seq" says nothing about disease, so healthy and diseased liver both qualify.

### Step B: Read the evidence

Read the fields in this order:
1. `title`
2. `summary`
3. `overall_design`
4. `organism`, `tissue`, `disease`, `assay_type`, which are often empty for GEO records
5. If still unsure, the GEO page at `https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=<accession>`

An empty structured field is **not** evidence that the facet is missing. Use the text.

### Step C: Assign the grade

```
Core facet missing?                        → 0
All stated facets present?                 → 2
Exactly one non-core facet missing/differs → 1
Two or more non-core facets missing        → 0
```

If the evidence for a facet is ambiguous after Step B, treat that facet as **differing**, and write a note.

## 4. Facet matching rules

- **Synonyms count as matches.** For example:
  - "spatial transcriptomics" = Visium, Slide-seq, MERFISH, CosMx, Xenium, GeoMx, "spatial gene expression"
  - "single-cell RNA-seq" = scRNA-seq, snRNA-seq (single-nucleus), 10x Chromium, Drop-seq, Smart-seq2
  - "ATAC-seq" = chromatin accessibility profiling, including scATAC-seq
  - "COVID-19" = SARS-CoV-2 infection
- **Specific beats general.** If the query says "breast cancer" and the dataset is triple-negative breast cancer, that's a match. If the query says "cancer" and the dataset studies glioblastoma, that's also a match.
- **General doesn't satisfy specific.** If the query says "glioblastoma" and the dataset studies "brain tumors" in general without naming glioblastoma samples, that facet differs.
- **Model organisms.** If the query names human and the dataset uses a mouse model of the disease, the organism facet differs, so grade 1 at most. Human cell lines and organoids count as human.
- **Single-cell vs. bulk.** If the query asks for single-cell and the dataset is bulk RNA-seq, the assay differs. This also applies the other way around.

## 5. Special cases

| Case | Rule |
|---|---|
| **SuperSeries** (a parent record grouping several sub-series) | Grade it like any other record, based on whether its contents match. |
| **Multiple assays** (e.g. scRNA-seq plus spatial) | Matches if any included assay matches the query's assay. |
| **Reanalysis or computational datasets** with no new samples | Grade normally. Note "reanalysis". |
| **Dataset studies the topic only as a minor control** (e.g. one breast cancer sample in a pan-cancer atlas) | Grade 1 at most. |
| **Only an incidental word matches** (e.g. "liver" appears only in a list of other studies) | 0. |
| **Record is withdrawn, empty, or unreadable** | 0, with note "unreadable". |

## 6. Worked examples

Query **Q001: "human breast cancer spatial transcriptomics"**
Facets: organism = human, disease = breast cancer (**core**), assay = spatial transcriptomics.

| Dataset description (paraphrased) | Facets matched | Grade |
|---|---|---|
| Visium spatial gene expression of human triple-negative breast tumors | all | **2** |
| scRNA-seq of human breast cancer biopsies | organism, disease; assay differs | **1** |
| Spatial transcriptomics of a mouse mammary tumor model | disease, assay; organism differs | **1** |
| Bulk RNA-seq of mouse mammary tumors | disease only; two facets differ | **0** |
| Visium spatial transcriptomics of human prostate cancer | assay, organism; core differs | **0** |

Query **Q005: "mouse liver ATAC-seq"**
Facets: organism = mouse, tissue = liver, assay = ATAC-seq (**core**). No disease is stated, so disease is unconstrained.

| Dataset description (paraphrased) | Facets matched | Grade |
|---|---|---|
| ATAC-seq of hepatocytes from mice on a high-fat diet | all; disease unconstrained | **2** |
| ATAC-seq of human liver samples | assay, tissue; organism differs | **1** |
| RNA-seq of mouse liver | core (assay) differs | **0** |

## 7. Recording judgments

Each annotator records their judgments in their own file, `data/relevance/annotations_<name>.csv`:

```csv
query_id,accession,relevance,notes
Q001,GSE123456,2,
Q001,GSE234567,1,mouse model
```

- Grades are 0, 1, or 2 only. Use `notes` for uncertainty instead of inventing grades like 1.5.
- After adjudication (Section 8), the agreed grades go into the final `data/relevance/qrels.csv`. That file has only the columns `query_id,accession,relevance`, which the evaluator reads.

## 8. Inter-annotator agreement

1. Two annotators independently label the same sample, at least 20% of all pairs and covering every query.
2. Compute agreement with Cohen's weighted kappa, using linear weights because the grades are ordered. Report it alongside the results. A kappa above 0.6 is generally considered substantial agreement.
3. Discuss every disagreement and agree on a final grade. If a disagreement exposes a missing rule, add the rule to the decision log below and recheck any earlier judgments it affects.

## 9. Decision log

Record new rules here as they come up during annotation.

| Date | Case | Decision |
|---|---|---|
| | | |
