"""Offline tests for the real-data ingestion boundary; no NCBI access required."""
import json
import subprocess
import sys
from unittest.mock import MagicMock

import pytest
import requests

from genomic_dataset_finder.data.collect import collect_geo, load_config, process_corpus
from genomic_dataset_finder.data.geo_fetch import BASE, NCBIClient, fetch_summaries, parse_series_soft
from genomic_dataset_finder.data.preprocess import normalize, read_jsonl, text, write_jsonl


def soft_body(accession="GSE1"):
    return f"""^SERIES = {accession}
!Series_geo_accession = {accession}
!Series_title = A &amp; B <b>study</b>
!Series_summary = Gene expression in mixed species
!Series_overall_design = First part
!Series_overall_design = Second part = with equals
!Series_sample_organism = Homo sapiens
!Series_sample_organism = Mus musculus
!Series_sample_organism = Homo sapiens
!Series_sample_id = GSM1
!Series_sample_id = GSM2
!Series_type = Expression profiling by high throughput sequencing
!Series_submission_date = Jan 02 2024
!Series_pubmed_id = 12345
!Series_contact_email = omitted@example.org
"""


def test_soft_enrichment_preserves_source_and_all_organisms():
    raw = {"accession": "GSE1", "esummary": {"title": "older title", "taxon": "Homo sapiens",
            "n_samples": 3, "pdat": "2025/02/02"}, "soft_series": parse_series_soft(soft_body(), "GSE1")}
    records, report = process_corpus([raw])
    record = records[0]
    assert record["title"] == "A & B study"
    assert record["organism"] == ["Homo sapiens", "Mus musculus"]
    assert record["submission_date"] == "2024-01-02"
    assert record["sample_count"] == 2
    assert record["publication_ids"] == ["12345"]
    assert record["overall_design"] == "First part Second part = with equals"
    assert record["disease"] == record["tissue"] == []
    assert record["raw_metadata"] == raw
    assert "contact_email" not in raw["soft_series"]
    assert report["multi_organism_records"] == 1
    assert report["missing_fields"]["disease"] == 1
    assert report["warnings"] == [{"accession": "GSE1", "field": "sample_count", "esummary": 3, "processed": 2}]
    assert normalize(record) == record


@pytest.mark.parametrize("body", ["<html>error</html>", soft_body("GSE2"),
                                   soft_body() + "^SAMPLE = GSM1\n", "^SERIES = GSE1\n"])
def test_rejects_wrong_or_incomplete_soft(body):
    with pytest.raises(ValueError):
        parse_series_soft(body, "GSE1")


def test_cleaning_preserves_biology_and_case():
    assert text("<p>BRCA1 &amp; p &lt; 0.05; dose &gt; 5</p>\u200b") == "BRCA1 & p < 0.05; dose > 5"
    record = normalize({"accession": "GSE1", "title": " Cafe\u0301\n RNA-seq ",
                        "organism": [None, " Homo sapiens ", "homo sapiens"]})
    assert record["title"] == "Café RNA-seq"
    assert record["organism"] == ["Homo sapiens"]


@pytest.mark.parametrize("contents", ['{"accession":"gse1"}\n{"accession":" GSE1 "}\n',
                                       '[]\n', '{invalid}\n'])
def test_jsonl_rejects_invalid_rows_with_line_number(tmp_path, contents):
    path = tmp_path / "raw.jsonl"
    path.write_text(contents, encoding="utf-8")
    with pytest.raises(ValueError, match=r"raw.jsonl:\d"):
        read_jsonl(path)


def test_jsonl_write_failure_keeps_previous_file(tmp_path):
    path = tmp_path / "raw.jsonl"
    path.write_text("original", encoding="utf-8")
    with pytest.raises(TypeError):
        write_jsonl([{"unserializable": object()}], path)
    assert path.read_text(encoding="utf-8") == "original"
    assert list(tmp_path.iterdir()) == [path]


def response(payload=None, status=200, body=""):
    result = MagicMock(status_code=status, ok=status == 200, text=body)
    result.json.return_value = payload
    return result


def mock_http(monkeypatch):
    session = MagicMock()
    session.__enter__.return_value = session
    monkeypatch.setattr("genomic_dataset_finder.data.geo_fetch.requests.Session", lambda: session)
    monkeypatch.setattr("genomic_dataset_finder.data.geo_fetch.time.sleep", lambda _: None)
    return session


def test_cache_is_reusable_and_omits_credentials(monkeypatch, tmp_path):
    session = mock_http(monkeypatch)
    session.get.return_value = response({"esearchresult": {"idlist": []}})
    monkeypatch.setenv("NCBI_API_KEY", "test-secret")
    with NCBIClient("contact@example.org", tmp_path) as client:
        first = client.json("esearch.fcgi", term="cancer", retmax=1)
        source = client.last_source.copy()
    with NCBIClient("different@example.org", tmp_path) as client:
        assert client.json("esearch.fcgi", term="cancer", retmax=1) == first
        assert client.last_source == source
    assert session.get.call_count == 1
    saved = next(tmp_path.iterdir()).read_text(encoding="utf-8") + json.dumps(source)
    assert "test-secret" not in saved and "contact@example.org" not in saved
    assert session.get.call_args.kwargs["params"]["api_key"] == "test-secret"


def test_connection_error_redacts_request_url(monkeypatch):
    session = mock_http(monkeypatch)
    session.get.side_effect = requests.ConnectionError("https://example.org?api_key=test-secret")
    with NCBIClient("test@example.org") as client:
        with pytest.raises(RuntimeError, match="after retries") as error:
            client.json("esearch.fcgi")
    assert "test-secret" not in str(error.value)
    assert session.get.call_count == 4


def test_individual_summary_failure_does_not_silently_drop_study(monkeypatch):
    session = mock_http(monkeypatch)
    session.get.return_value = response({"result": {"uids": ["1"], "1": {"error": "missing"}}})
    with NCBIClient("test@example.org") as client:
        with pytest.raises(RuntimeError, match="record-level"):
            fetch_summaries(client, ["1"])


def test_incomplete_summary_batch_fails(monkeypatch):
    session = mock_http(monkeypatch)
    session.get.return_value = response({"result": {"uids": ["1"], "1": {"accession": "GSE1"}}})
    with NCBIClient("test@example.org") as client:
        with pytest.raises(RuntimeError, match="incomplete"):
            fetch_summaries(client, ["1", "2"])


def test_topic_overlap_deduplicates_and_frozen_selection_skips_search(monkeypatch, tmp_path):
    session = mock_http(monkeypatch)
    session.get.side_effect = [
        response({"esearchresult": {"idlist": ["1"], "count": "2"}}),
        response({"esearchresult": {"idlist": ["1"], "count": "1"}}),
        response({"result": {"uids": ["1"], "1": {"uid": "1", "accession": "GSE1"}}}),
        response(body=soft_body()),
    ]
    config = {"per_topic": 1, "max_records": 2,
              "topics": [{"name": "a", "query": "cancer"}, {"name": "b", "query": "RNA"}]}
    raw, selection = collect_geo(config, "test@example.org", tmp_path)
    assert len(raw) == 1
    assert raw[0]["provenance"]["sampling_topics"] == ["a", "b"]
    assert selection["selected_uids"] == ["1"]
    assert session.get.call_count == 4
    assert session.get.call_args_list[2].args[0] == BASE + "esummary.fcgi"
    # Every response comes from the cache; no live query or refresh is needed.
    session.get.side_effect = AssertionError("Network should not be used")
    again, frozen = collect_geo(config, "test@example.org", tmp_path, selection)
    assert again == raw
    assert frozen == selection


def test_offline_rebuild_is_deterministic_and_does_not_require_email(tmp_path, monkeypatch):
    monkeypatch.delenv("NCBI_EMAIL", raising=False)
    raw = tmp_path / "raw.jsonl"
    processed = tmp_path / "processed.jsonl"
    report = tmp_path / "quality.json"
    write_jsonl([{"accession": "GSE1", "esummary": {},
                  "soft_series": parse_series_soft(soft_body(), "GSE1")}], raw)
    command = [sys.executable, "-m", "genomic_dataset_finder.data.collect", "--rebuild", str(raw),
               "--output", str(processed), "--report", str(report)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    original = processed.read_bytes()
    subprocess.run(command, check=True, capture_output=True, text=True)
    assert processed.read_bytes() == original
    assert json.loads(report.read_text())["record_count"] == 1
    assert read_jsonl(processed)[0]["accession"] == "GSE1"


def test_config_rejects_duplicate_topics(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"per_topic": 1, "max_records": 2,
                               "topics": [{"name": "a", "query": "x"}, {"name": "a", "query": "y"}]}))
    with pytest.raises(ValueError, match="unique"):
        load_config(path)
