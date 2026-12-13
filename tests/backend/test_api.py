from __future__ import annotations

import json
import logging

import pytest
from sqlalchemy.exc import OperationalError

from backend.app.core import security
from backend.app.core.logging import JsonFormatter
from etl.config import settings

pytestmark = pytest.mark.db
V1 = "/api/v1"


def test_health(api):
    body = api.get("/api/health").json()
    assert body == {"status": "ok", "database": True, "assistant_mode": "demo"}


def test_executive_kpis_show_unsupported_metric_without_a_number(api):
    metrics = {m["id"]: m for m in api.get(f"{V1}/kpis/executive").json()}
    assert metrics["total_collected_funding"]["formatted"] == "€3,395,628"
    retention = metrics["donor_retention_rate"]
    assert retention["value"] is None
    assert retention["formatted"] == "N/A"
    assert "same donor" in retention["reason"]


def test_filters_change_the_result(api):
    params = {"category": "Education", "date_from": "2018-01-01", "date_to": "2018-12-31"}
    filtered = api.get(f"{V1}/kpis/executive", params=params).json()[0]["value"]
    assert 0 < filtered < 3_395_628


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("kpis/executive", {"category": "Nope"}),
        ("kpis/executive", {"date_from": "2019-01-01", "date_to": "2018-01-01"}),
        ("kpis/executive", {"date_from": "yesterday"}),
        ("kpis/unknown", {}),
        ("campaigns", {"page_size": 5000}),
        ("campaigns", {"sort": "campaign_name; DROP TABLE x"}),
        ("breakdown", {"metric": "donor_retention_rate", "dimension": "month"}),
        ("breakdown", {"metric": "total_collected_funding", "dimension": "donor"}),
    ],
)
def test_bad_requests_are_refused(api, path, params):
    response = api.get(f"{V1}/{path}", params=params)
    assert response.status_code == 422
    assert response.json()["detail"]


def test_trend_adds_up_to_the_headline(api):
    points = api.get(f"{V1}/funding/trend").json()
    assert sum(p["collected"] for p in points) == 3_395_628
    assert {p["month"] for p in points if p["is_stable_window"]} >= {"2017-05-01", "2019-02-01"}


def test_campaign_paging_is_stable_and_complete(api):
    seen: list[int] = []
    for page in range(1, 6):
        body = api.get(f"{V1}/campaigns", params={"page": page, "page_size": 100}).json()
        seen += [c["campaign_key"] for c in body["items"]]
    assert len(seen) == len(set(seen)) == body["total"] == 487


def test_search_treats_wildcards_as_text(api):
    assert api.get(f"{V1}/campaigns", params={"search": "%"}).json()["total"] < 487
    assert api.get(f"{V1}/campaigns", params={"search": "portodas"}).json()["total"] == 1


def test_campaign_detail_and_404(api):
    body = api.get(f"{V1}/campaigns/389").json()
    daily = sum(d["individual"] + d["matched"] for d in body["daily"])
    assert daily == body["campaign"]["pledged_amount"]
    assert api.get(f"{V1}/campaigns/999999").status_code == 404


def test_segments_and_cohorts(api):
    segments = api.get(f"{V1}/donors/segments").json()
    assert len(segments) == 5
    assert sum(s["share_of_amount"] for s in segments) == pytest.approx(1)
    cells = api.get(f"{V1}/donors/cohorts").json()
    assert all(0 <= c["cumulative_share"] <= 1 for c in cells)


def test_reference_and_monitoring_routes(api):
    assert len(api.get(f"{V1}/metrics").json()) == 31
    assert api.get(f"{V1}/etl/status").json()["last_success"]["rows_loaded"] == 65_551
    assert all(c["passed"] for c in api.get(f"{V1}/data-quality").json()["reconciliation"])
    assert api.get(f"{V1}/sources").json()["license"] == "CC0 1.0"


def test_token_protects_every_data_route(api, monkeypatch):
    monkeypatch.setattr(settings, "api_auth_token", "test-token")
    assert api.get(f"{V1}/kpis/executive").status_code == 401
    assert api.post(f"{V1}/assistant/ask", json={"question": "total funding"}).status_code == 401
    assert api.get(f"{V1}/kpis/executive", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert api.get(f"{V1}/kpis/executive", headers={"Authorization": "Bearer test-token"}).status_code == 200
    assert api.get("/api/health").status_code == 200


def test_cors_allows_only_configured_origins(api):
    headers = {"Origin": "http://localhost:5173"}
    assert api.get("/api/health", headers=headers).headers["access-control-allow-origin"] == headers["Origin"]
    other = api.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_assistant_rate_limit(api, monkeypatch):
    monkeypatch.setattr(security.assistant_limit, "limit", 2)
    codes = [
        api.post(f"{V1}/assistant/ask", json={"question": "total funding"}).status_code for _ in range(3)
    ]
    assert codes == [200, 200, 429]


def test_database_outage_is_a_clean_503(api, monkeypatch):
    def broken(*_args, **_kwargs):
        raise OperationalError("SELECT", {}, Exception("password=secret host=10.0.0.1"))

    monkeypatch.setattr("backend.app.services.quality.etl_status", broken)
    response = api.get(f"{V1}/etl/status")
    assert response.status_code == 503
    assert "secret" not in response.text


def test_log_lines_are_json_without_exception_text():
    try:
        raise ValueError("password=secret")
    except ValueError as error:
        record = logging.LogRecord("x", logging.ERROR, "", 0, "failed", None, (type(error), error, None))
    line = JsonFormatter().format(record)
    assert json.loads(line)["exception"] == "ValueError"
    assert "secret" not in line
