"""Read-only API authorization, bounded filters, safe projection and readiness."""

import json

import pytest
from starlette.testclient import TestClient
from test_frontend_export import prepared

from groww_pulse.api.app import APISettings, create_app

TOKEN = "test-only-api-token-never-a-live-secret-12345"
HEADERS = {"Authorization": "Bearer " + TOKEN}


@pytest.fixture
def api(tmp_path):
    module, _, _, _, destination = prepared(tmp_path)
    module.export(tmp_path / "unused.yaml", destination)
    payload = json.loads(destination.read_text())
    with TestClient(create_app(APISettings(destination, TOKEN))) as client:
        yield client, destination, payload


@pytest.mark.parametrize("token", ["", "short", "a" * 257, "a" * 31 + " ", "é" * 32])
def test_invalid_api_secret_prevents_startup(tmp_path, token):
    with pytest.raises(ValueError, match="M3_API_TOKEN"):
        create_app(APISettings(tmp_path / "dashboard.json", token))


def test_api_secret_is_not_the_mcp_token(monkeypatch, tmp_path):
    monkeypatch.delenv("M3_API_TOKEN", raising=False)
    monkeypatch.setenv("MCP_BEARER_TOKEN", TOKEN)
    with pytest.raises(ValueError, match="M3_API_TOKEN"):
        APISettings.from_environment()
    assert TOKEN not in repr(APISettings(tmp_path / "dashboard.json", TOKEN))


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
def test_all_data_endpoints_require_server_auth(api, headers):
    client, _, _ = api
    for path in [
        "/v1/dashboard",
        "/v1/weeks",
        "/v1/reports/2026-W48",
        "/v1/analytics/2026-W48",
        "/v1/evidence/2026-W48",
        "/v1/runs/2026-W48",
    ]:
        result = client.get(path, headers=headers)
        assert result.status_code == 401 and result.json() == {"error": "UNAUTHORIZED"}
        assert result.headers["Cache-Control"] == "private, no-store"
        assert "Access-Control-Allow-Origin" not in result.headers
        assert TOKEN not in result.text
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ready"}


def test_report_and_evidence_keep_selected_scope_and_exact_content(api):
    client, _, payload = api
    week = payload["weeks"][0]
    result = client.get("/v1/reports/2026-W48", headers=HEADERS)
    assert result.status_code == 200
    assert result.json()["pulse"] == week["pulse"]
    assert result.json()["markdown"] == week["markdown"]
    assert client.get("/v1/weeks", headers=HEADERS).json()["latest_week"] == "2026-W48"
    evidence = client.get(
        "/v1/evidence/2026-W48?theme=payments&sentiment=negative&limit=1",
        headers=HEADERS,
    ).json()
    expected = [
        e
        for e in week["evidence"]
        if e["theme"] == "payments" and e["sentiment"] == "negative"
    ]
    assert evidence["total"] == len(expected)
    assert evidence["items"] == expected[:1]
    second = client.get(
        "/v1/evidence/2026-W48?theme=payments&sentiment=negative&limit=1&offset=1",
        headers=HEADERS,
    ).json()
    assert second["items"] == expected[1:2]
    assert (
        client.get("/v1/evidence/2026-W48?q=nomatch29383", headers=HEADERS).json()[
            "total"
        ]
        == 0
    )
    metrics = client.get("/v1/analytics/2026-W48", headers=HEADERS).json()["metrics"]
    assert metrics["theme_metrics"]["eligible"] == 3
    assert sum(metrics["sentiment"]["counts"].values()) == 3
    assert (
        client.get("/v1/runs/2026-W48", headers=HEADERS).json()["id"]
        == week["run"]["id"]
    )


@pytest.mark.parametrize(
    "query",
    [
        "limit=101",
        "limit=0",
        "offset=-1",
        "offset=no",
        "sentiment=happy",
        "theme=secret",
        "store=app_store",
        "q=" + "a" * 201,
    ],
)
def test_invalid_or_unbounded_filters_are_rejected(api, query):
    client, _, _ = api
    assert (
        client.get("/v1/evidence/2026-W48?" + query, headers=HEADERS).status_code == 400
    )


def test_week_validation_and_writes_are_rejected(api):
    client, _, _ = api
    assert client.get("/v1/reports/2026-W00", headers=HEADERS).status_code == 400
    assert client.get("/v1/reports/2026-W47", headers=HEADERS).status_code == 404
    assert client.post("/v1/dashboard", headers=HEADERS, json={}).status_code == 405
    assert client.post("/v1/jobs", headers=HEADERS, json={}).status_code == 404


def test_private_unknown_fields_are_projected_out(api):
    client, path, payload = api
    payload["private_token"] = TOKEN
    payload["weeks"][0]["run"]["request"] = {
        "recipients": ["private@example.com"],
        "token": TOKEN,
    }
    payload["weeks"][0]["analytics"]["google_play"]["provider_error"] = (
        "/private/credentials"
    )
    path.write_text(json.dumps(payload))
    result = client.get("/v1/dashboard", headers=HEADERS)
    assert result.status_code == 200
    for value in [
        TOKEN,
        "private@example.com",
        "/private/credentials",
        "provider_error",
    ]:
        assert value not in result.text


def test_changed_corrupt_or_missing_snapshot_never_returns_cached_success(api):
    client, path, _ = api
    assert client.get("/v1/dashboard", headers=HEADERS).status_code == 200
    path.write_text("{broken")
    result = client.get("/v1/dashboard", headers=HEADERS)
    assert result.status_code == 503 and result.json() == {"error": "DATA_UNAVAILABLE"}
    assert str(path) not in result.text
    assert client.get("/readyz").status_code == 503
    path.unlink()
    assert client.get("/v1/weeks", headers=HEADERS).status_code == 503
    assert client.get("/healthz").status_code == 200


def test_snapshot_accounting_or_privacy_failure_is_unavailable(api):
    client, path, payload = api
    payload["weeks"][0]["analytics"]["google_play"]["metrics"]["sentiment"]["counts"][
        "positive"
    ] += 1
    path.write_text(json.dumps(payload))
    assert client.get("/v1/dashboard", headers=HEADERS).status_code == 503


def test_private_evidence_is_not_served(api):
    client, path, payload = api
    payload["weeks"][0]["evidence"][0]["text"] = "Contact me at private@example.com"
    path.write_text(json.dumps(payload))
    result = client.get("/v1/dashboard", headers=HEADERS)
    assert result.status_code == 503 and "private@example.com" not in result.text


def test_oversized_snapshot_is_not_read(tmp_path):
    path = tmp_path / "snapshot.json"
    with path.open("wb") as stream:
        stream.truncate(8 * 1024 * 1024 + 1)
    with TestClient(create_app(APISettings(path, TOKEN))) as client:
        assert client.get("/readyz").status_code == 503
        assert client.get("/v1/dashboard", headers=HEADERS).status_code == 503
