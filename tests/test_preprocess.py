import pytest
from genomic_dataset_finder.data.preprocess import normalize, read_jsonl, write_jsonl


def test_missing_fields_and_raw_preservation():
    raw = {"accession": "GSE1", "title": "  A\n study ", "summary": None}
    result = normalize(raw)
    assert result["title"] == "A study"
    assert result["summary"] == ""
    assert result["organism"] == []
    assert result["sample_count"] == 0
    assert result["raw_metadata"] == raw
    assert result["search_text"] == "A study"


def test_esummary_mapping_and_text():
    result = normalize({"accession": "gse2", "taxon": "Homo sapiens", "gdstype": "RNA-seq",
                        "pubmedids": [123], "n_samples": "4", "pdat": "2025/01/01"})
    assert result["organism"] == ["Homo sapiens"]
    assert result["assay_type"] == ["RNA-seq"]
    assert result["publication_ids"] == ["123"]
    assert result["sample_count"] == 4
    assert result["submission_date"] == ""
    assert result["raw_metadata"]["pdat"] == "2025/01/01"
    assert "Homo sapiens RNA-seq" in result["search_text"]
    assert result["tissue"] == result["disease"] == []


@pytest.mark.parametrize("count", [None, "unknown", -3])
def test_invalid_counts(count):
    assert normalize({"accession": "GSE1", "sample_count": count})["sample_count"] == 0


def test_missing_accession():
    with pytest.raises(ValueError):
        normalize({})


def test_jsonl_roundtrip_and_duplicates(tmp_path):
    path = tmp_path / "records.jsonl"
    record = normalize({"accession": "GSE1", "title": "cafÃ©"})
    write_jsonl([record], path)
    assert read_jsonl(path) == [record]
    write_jsonl([record, record], path)
    with pytest.raises(ValueError, match="duplicate"):
        read_jsonl(path)
