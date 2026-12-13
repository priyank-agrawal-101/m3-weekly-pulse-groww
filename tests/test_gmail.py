"""Gmail draft preparation and recovery using the deployed MCP schemas."""

import asyncio
import json
from pathlib import Path

import httpx2 as httpx
import pytest
import yaml
from test_google_docs import DOC_ID, DOC_URL
from test_mcp_adapters import ENDPOINT, TOKEN, Server
from test_pulse_validation import preview

from groww_pulse.cli import main
from groww_pulse.config import MCPConnection
from groww_pulse.integrations.gmail import GmailDraft, load_email, prepare_email
from groww_pulse.integrations.google_docs import prepare_document
from groww_pulse.integrations.mcp_client import MCPError, PreviewTransport
from groww_pulse.storage import Store, restore


class GmailServer(Server):
    def __init__(self):
        super().__init__()
        self.tools = json.loads(
            (Path(__file__).parent / "fixtures/workspace-tools-v0.2.json").read_text()
        )["tools"]
        self.auth.update(
            dry_run=False, gmail_draft_enabled=True, gmail_send_enabled=False
        )
        self.auth["capabilities"].update(gmail_create_draft=True, gmail_send_email=True)
        self.lost = False
        self.denied = False

    def __call__(self, request):
        payload = json.loads(request.content)
        if (
            payload["method"] != "tools/call"
            or payload["params"]["name"] == "google_auth_status"
        ):
            return super().__call__(request)
        assert request.headers["Authorization"] == f"Bearer {TOKEN}"
        self.requests.append(request)
        name, args = payload["params"]["name"], payload["params"]["arguments"]
        self.calls.append((name, args))
        if self.lost:
            raise httpx.ReadTimeout("PRIVATE lost response")
        if self.denied:
            value = {"status": "error", "code": "POLICY_DENIED"}
        elif args["dry_run"]:
            assert args.get("confirm_create_draft", args.get("confirm_send")) is False
            value = {"status": "dry_run", "target_access_checked": False}
        else:
            assert name == "gmail_create_draft" and args["confirm_create_draft"] is True
            value = {"status": "draft_created", "draft_id": "draft-123"}
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": payload["id"],
                "result": {
                    "content": [{"type": "text", "text": json.dumps(value)}],
                    "structuredContent": value,
                    "isError": value["status"] == "error",
                },
            },
        )


def prepared(tmp_path, to=None):
    store, settings, _, _, result, _, _, _ = preview(tmp_path)
    source = Path(result["output_dir"])
    doc = prepare_document(store, settings, source, DOC_URL)
    store.claim_document(doc["report_key"], doc["payload_hash"])
    store.finish_document(
        doc["report_key"], {"document_id": DOC_ID, "document_url": DOC_URL}
    )
    package = prepare_email(
        store, settings, source, to if to is not None else ["team@example.com"]
    )
    folder = Path(package["package_dir"])
    manifest, request = load_email(store, settings, folder)
    return store, settings, source, folder, manifest, request


def invoke(tmp_path, monkeypatch, data, server, mode="preview-draft"):
    monkeypatch.setenv("MCP_BEARER_TOKEN", TOKEN)
    return asyncio.run(
        GmailDraft(
            MCPConnection(endpoint=ENDPOINT, timeout_seconds=1),
            data[0],
            data[4],
            data[5],
            mode,
            httpx.MockTransport(server),
        ).run(tmp_path / ".env")
    )


@pytest.mark.parametrize(
    "mode,status",
    [
        ("preview-draft", "GMAIL_DRAFT_PREVIEW_READY"),
        ("preview-send", "GMAIL_SEND_PREVIEW_READY"),
    ],
)
def test_real_content_preview_never_creates_draft_or_sends(
    tmp_path, monkeypatch, mode, status
):
    data = prepared(tmp_path)
    server = GmailServer()
    result = invoke(tmp_path, monkeypatch, data, server, mode)
    assert result["status"] == status, result
    assert result["email_sent"] is False and result["draft_created"] is False
    assert result["external_writes"] is False
    assert len(result["previews"]) == 1
    request = server.calls[-1][1]
    assert request["body"] == data[5]["body"] and DOC_URL in request["body"]
    assert request["dry_run"] is True
    assert data[0].email_draft(data[4]["report_key"])["state"] == "PREPARED"
    assert TOKEN not in json.dumps(result) and "private-account" not in json.dumps(
        result
    )


def test_draft_confirmed_and_replay_skips_network(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = GmailServer()
    result = invoke(tmp_path, monkeypatch, data, server, "create-draft")
    assert (
        result["status"] == "GMAIL_DRAFT_CONFIRMED"
        and result["draft_id"] == "draft-123"
    )
    assert result["email_sent"] is False
    before = len(server.calls)
    replay = invoke(tmp_path, monkeypatch, data, server, "create-draft")
    assert replay["idempotency_replayed"] and replay["http_requests"] == 0
    assert len(server.calls) == before
    assert all(name != "gmail_send_email" for name, _ in server.calls)


def test_unknown_draft_never_retries(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = GmailServer()
    server.lost = True
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create-draft")["status"]
        == "GMAIL_OUTCOME_UNKNOWN"
    )
    assert data[0].email_draft(data[4]["report_key"])["state"] == "UNKNOWN"
    before = len(server.calls)
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create-draft")["http_requests"]
        == 0
    )
    assert len(server.calls) == before


def test_definitive_failure_and_disabled_gates(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = GmailServer()
    server.auth["dry_run"] = True
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create-draft")["error"]
        == "GMAIL_SERVER_DRY_RUN"
    )
    server.auth.update(dry_run=False, gmail_draft_enabled=False)
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create-draft")["error"]
        == "DRAFT_DISABLED"
    )
    server.auth["gmail_draft_enabled"] = True
    server.denied = True
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create-draft")["error"]
        == "POLICY_DENIED"
    )
    assert data[0].email_draft(data[4]["report_key"])["state"] == "FAILED"


def test_placeholder_recipient_only_allows_preview(tmp_path, monkeypatch):
    data = prepared(tmp_path, [])
    assert not data[4]["recipient_configured"]
    assert data[0].email_draft(data[4]["report_key"]) is None
    server = GmailServer()
    assert (
        invoke(tmp_path, monkeypatch, data, server)["status"]
        == "GMAIL_DRAFT_PREVIEW_READY"
    )
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create-draft")["http_requests"]
        == 0
    )


def test_payload_change_and_recipient_change_conflict(tmp_path):
    data = prepared(tmp_path)
    with pytest.raises(ValueError, match="GMAIL_WEEK_CONFLICT"):
        prepare_email(data[0], data[1], data[2], ["changed@example.com"])
    request = json.loads((data[3] / "draft-request.json").read_text())
    request["body"] += "\nchanged"
    (data[3] / "draft-request.json").write_text(json.dumps(request))
    with pytest.raises(ValueError, match="GMAIL_PACKAGE_CHANGED"):
        load_email(data[0], data[1], data[3])


def test_doc_confirmation_and_content_mismatch_stop_preparation(tmp_path):
    data = prepared(tmp_path)
    with data[0].connection:
        data[0].connection.execute("UPDATE doc_publications SET state='UNKNOWN'")
    with pytest.raises(ValueError, match="GMAIL_DOC_CONFIRMATION_REQUIRED"):
        prepare_email(data[0], data[1], data[2], ["team@example.com"])
    with data[0].connection:
        data[0].connection.execute(
            "UPDATE doc_publications SET state='CONFIRMED',payload_hash='wrong'"
        )
    with pytest.raises(ValueError, match="GMAIL_DOC_CONTENT_CONFLICT"):
        prepare_email(data[0], data[1], data[2], ["team@example.com"])


def test_restored_inflight_draft_blocks_redelivery_and_claim_is_atomic(
    tmp_path, monkeypatch
):
    data = prepared(tmp_path)
    store, _, _, _, manifest, _ = data
    store.claim_email_draft(manifest["report_key"], manifest["payload_hash"])
    with pytest.raises(ValueError, match="GMAIL_ALREADY_DISPATCHED"):
        store.claim_email_draft(manifest["report_key"], manifest["payload_hash"])
    store.backup(tmp_path / "backup.sqlite")
    restore(tmp_path / "backup.sqlite", tmp_path / "restored.sqlite")
    restored = Store(tmp_path / "restored.sqlite")
    other = (restored, *data[1:])
    server = GmailServer()
    assert (
        invoke(tmp_path, monkeypatch, other, server, "create-draft")["http_requests"]
        == 0
    )
    assert not server.calls
    restored.close()


def test_live_send_is_refused_by_transport(tmp_path):
    request = {
        "to": ["team@example.com"],
        "subject": "Title",
        "body": "Text",
        "dry_run": False,
        "confirm_send": True,
        "idempotency_key": "key",
    }
    with pytest.raises(MCPError, match="MCP_PREVIEW_ONLY"):
        PreviewTransport(
            MCPConnection(endpoint=ENDPOINT),
            httpx.MockTransport(lambda _: httpx.Response(200)),
            {"gmail_send_email": request},
        )


@pytest.mark.parametrize(
    "to",
    [
        ["Name <person@example.com>"],
        ["person@example.com\nBcc: bad@example.com"],
        ["a@example.com", "a@example.com"],
    ],
)
def test_invalid_recipient_lists_stop(tmp_path, to):
    data = prepared(tmp_path)
    with pytest.raises(ValueError):
        prepare_email(data[0], data[1], data[2], to)


def test_cli_draft_requires_exact_review_confirmation(tmp_path, monkeypatch, capsys):
    data = prepared(tmp_path)
    settings = data[1]
    settings.workspace_mcp = MCPConnection(endpoint=ENDPOINT)
    config = tmp_path / "config.yaml"
    config.write_text(yaml.safe_dump(settings.model_dump(mode="json")))
    monkeypatch.setattr(
        "sys.argv",
        ["groww-pulse", "--config", str(config), "create-email-draft", str(data[3])],
    )
    assert main() == 2
    assert json.loads(capsys.readouterr().err)["error"] == "GMAIL_CONFIRMATION_REQUIRED"


def test_explicit_primary_recipient_revision_before_dispatch(tmp_path):
    data = prepared(tmp_path)
    package = prepare_email(
        data[0], data[1], data[2], ["primary@example.com"], revise_prepared=True
    )
    manifest, request = load_email(data[0], data[1], Path(package["package_dir"]))
    assert request["to"] == ["primary@example.com"]
    assert data[0].email_draft(manifest["report_key"])["state"] == "PREPARED"
    with pytest.raises(ValueError, match="GMAIL_WEEK_CONFLICT"):
        load_email(data[0], data[1], data[3])


def test_explicit_revision_cannot_change_dispatched_draft(tmp_path):
    data = prepared(tmp_path)
    data[0].claim_email_draft(data[4]["report_key"], data[4]["payload_hash"])
    with pytest.raises(ValueError, match="GMAIL_WEEK_CONFLICT"):
        prepare_email(
            data[0], data[1], data[2], ["primary@example.com"], revise_prepared=True
        )
    assert data[0].email_draft(data[4]["report_key"])["state"] == "IN_FLIGHT"


def test_frontend_recipient_boundary_is_one_to_five():
    from groww_pulse.integrations.gmail import recipients

    assert recipients(["a@example.com"]) == ["a@example.com"]
    assert len(recipients([f"user{i}@example.com" for i in range(5)])) == 5
    for values in ([], [f"user{i}@example.com" for i in range(6)]):
        with pytest.raises(ValueError, match="GMAIL_RECIPIENT_LIMIT"):
            recipients(values)
