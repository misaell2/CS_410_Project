from unittest.mock import MagicMock
import pytest
from genomic_dataset_finder.data.geo_fetch import fetch_geo


def test_bounded_series_fetch_and_retry(monkeypatch):
    session = MagicMock()
    session.__enter__.return_value = session
    def response(payload, status=200):
        r = MagicMock(status_code=status, ok=status == 200)
        r.json.return_value = payload
        return r
    session.get.side_effect = [
        response({}, 429),
        response({"esearchresult": {"idlist": ["1", "2"]}}),
        response({"result": {"uids": ["1", "2"], "1": {"accession": "GSE1"},
                             "2": {"accession": "GDS2"}}}),
    ]
    monkeypatch.setattr("genomic_dataset_finder.data.geo_fetch.requests.Session", lambda: session)
    sleeps = []
    monkeypatch.setattr("genomic_dataset_finder.data.geo_fetch.time.sleep", sleeps.append)
    assert fetch_geo(2, "cancer", "test@example.org") == [{"accession": "GSE1"}]
    params = session.get.call_args_list[0].kwargs["params"]
    assert params["retmax"] == 2 and "GSE[ETYP]" in params["term"]
    assert sleeps.count(0.4) == 3


@pytest.mark.parametrize("limit", [0, 501])
def test_invalid_limits(limit):
    with pytest.raises(ValueError):
        fetch_geo(limit)
