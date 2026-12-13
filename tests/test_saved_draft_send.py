"""Essential saved-draft send, status reconciliation and no-duplicate checks."""

import asyncio
import json
from pathlib import Path

import httpx2 as httpx
import pytest
from test_gmail import GmailServer, invoke, prepared
from test_mcp_adapters import ENDPOINT, TOKEN

from groww_pulse.config import MCPConnection
from groww_pulse.integrations.gmail import (
    SavedDraftSend,
    load_saved_send,
    normalized_email,
    prepare_saved_send,
    server_payload_hash,
)
from groww_pulse.storage import Store, restore


class SendServer(GmailServer):
    def __init__(self):
        super().__init__()
        self.tools = json.loads(
            (Path(__file__).parent / "fixtures/workspace-tools-v0.3.json").read_text()
        )["tools"]
        self.auth.update(gmail_send_enabled=True)
        self.auth["capabilities"]["gmail_send_draft"] = True
        self.status = None
        self.sent = False
        self.lost_send = False
        self.bad_reply = False

    def __call__(self, request):
        payload = json.loads(request.content)
        if payload["method"] != "tools/call" or payload["params"]["name"] not in {
            "gmail_send_draft",
            "gmail_get_operation_status",
        }:
            return super().__call__(request)
        self.requests.append(request)
        name, args = payload["params"]["name"], payload["params"]["arguments"]
        self.calls.append((name, args))
        if name == "gmail_get_operation_status":
            value = self.status or {"status": "ok", "operation_state": "not_found"}
        elif args["dry_run"]:
            assert args["confirm_send"] is False
            value = {
                "status": "dry_run",
                "target_access_checked": False,
                "recorded_draft_checked": False,
            }
        else:
            assert args["confirm_send"] is True and args["draft_id"] == "draft-123"
            self.sent = True
            value = {
                "status": "sent",
                "draft_id": "wrong" if self.bad_reply else "draft-123",
                "message_id": "message-123",
                "sent_saved_draft": True,
            }
            self.status = {
                "status": "ok",
                "operation_state": "succeeded",
                "draft_id": "draft-123",
                "message_id": "message-123",
                "sent_saved_draft": True,
                "payload_hash": server_payload_hash(
                    {"draft_id": "draft-123", "email": normalized_email(args)}
                ),
            }
            if self.lost_send:
                raise httpx.ReadTimeout("Lost send reply")
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": payload["id"],
                "result": {
                    "content": [{"type": "text", "text": json.dumps(value)}],
                    "structuredContent": value,
                },
            },
        )


def ready(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = SendServer()
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create-draft")["status"]
        == "GMAIL_DRAFT_CONFIRMED"
    )
    result = prepare_saved_send(data[0], data[1], data[3])
    package = Path(result["package_dir"])
    return data, server, package


def run(tmp_path, monkeypatch, data, server, mode="preview", package=None):
    monkeypatch.setenv("MCP_BEARER_TOKEN", TOKEN)
    request = load_saved_send(data[0], data[4], data[5], package) if package else None
    return asyncio.run(
        SavedDraftSend(
            MCPConnection(endpoint=ENDPOINT, timeout_seconds=1),
            data[0],
            data[4],
            data[5],
            mode,
            request,
            httpx.MockTransport(server),
        ).run(tmp_path / ".env")
    )


def test_preview_does_not_require_a_live_draft(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = SendServer()
    result = run(tmp_path, monkeypatch, data, server)
    assert result["status"] == "GMAIL_SAVED_SEND_PREVIEW_READY", result
    assert result["email_sent"] is False and not server.sent
    assert data[0].email_send(data[4]["report_key"]) is None
    with pytest.raises(ValueError, match="GMAIL_DRAFT_CONFIRMATION_REQUIRED"):
        prepare_saved_send(data[0], data[1], data[3])


def test_send_saved_draft_then_zero_request_replay(tmp_path, monkeypatch):
    data, server, package = ready(tmp_path, monkeypatch)
    result = run(tmp_path, monkeypatch, data, server, "send", package)
    assert (
        result["status"] == "GMAIL_SENT_CONFIRMED"
        and result["sent_saved_draft"] is True
    )
    before = len(server.calls)
    replay = run(tmp_path, monkeypatch, data, server, "send", package)
    assert replay["idempotency_replayed"] and replay["http_requests"] == 0
    assert len(server.calls) == before
    assert all(name != "gmail_send_email" for name, _ in server.calls)


def test_lost_reply_reconciles_by_status_without_resending(tmp_path, monkeypatch):
    data, server, package = ready(tmp_path, monkeypatch)
    server.lost_send = True
    result = run(tmp_path, monkeypatch, data, server, "send", package)
    assert result["status"] == "GMAIL_OUTCOME_UNKNOWN"
    before = len(server.calls)
    assert (
        run(tmp_path, monkeypatch, data, server, "send", package)["http_requests"] == 0
    )
    assert len(server.calls) == before
    status = run(tmp_path, monkeypatch, data, server, "status-send", package)
    assert status["status"] == "GMAIL_SENT_CONFIRMED" and status["reconciled"] is True
    assert data[0].email_send(data[4]["report_key"])["state"] == "CONFIRMED"
    assert sum(name == "gmail_send_draft" for name, _ in server.calls) == 1


@pytest.mark.parametrize("state", ["not_found", "uncertain", "dispatching"])
def test_missing_or_uncertain_status_does_not_release_unknown_send(
    tmp_path, monkeypatch, state
):
    data, server, package = ready(tmp_path, monkeypatch)
    server.lost_send = True
    run(tmp_path, monkeypatch, data, server, "send", package)
    server.status = {"status": "ok", "operation_state": state}
    result = run(tmp_path, monkeypatch, data, server, "status-send", package)
    assert (
        result["status"] == "GMAIL_RECONCILE_REQUIRED"
        and result["email_sent"] == "unconfirmed"
    )
    assert data[0].email_send(data[4]["report_key"])["state"] == "UNKNOWN"
    assert (
        run(tmp_path, monkeypatch, data, server, "send", package)["http_requests"] == 0
    )


def test_status_payload_mismatch_cannot_confirm_send(tmp_path, monkeypatch):
    data, server, package = ready(tmp_path, monkeypatch)
    server.lost_send = True
    run(tmp_path, monkeypatch, data, server, "send", package)
    server.status["payload_hash"] = "wrong"
    result = run(tmp_path, monkeypatch, data, server, "status-send", package)
    assert result["error"] == "GMAIL_STATUS_PAYLOAD_MISMATCH"
    assert data[0].email_send(data[4]["report_key"])["state"] == "UNKNOWN"


def test_draft_status_recovers_exact_approved_payload(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = SendServer()
    row = data[0].email_draft(data[4]["report_key"])
    data[0].claim_email_draft(data[4]["report_key"], row["payload_hash"])
    data[0].finish_email_draft(data[4]["report_key"], None, "OUTCOME_UNKNOWN")
    server.status = {
        "status": "ok",
        "operation_state": "succeeded",
        "draft_id": "draft-123",
        "payload_hash": server_payload_hash(normalized_email(data[5])),
    }
    result = run(tmp_path, monkeypatch, data, server, "status-draft")
    assert result["status"] == "GMAIL_DRAFT_CONFIRMED" and result["email_sent"] is False
    assert data[0].email_draft(data[4]["report_key"])["state"] == "CONFIRMED"
    assert all(name != "gmail_send_draft" for name, _ in server.calls)


def test_restored_inflight_send_is_not_dispatched(tmp_path, monkeypatch):
    data, server, package = ready(tmp_path, monkeypatch)
    row = data[0].email_send(data[4]["report_key"])
    data[0].claim_email_send(data[4]["report_key"], row["payload_hash"])
    data[0].backup(tmp_path / "backup.sqlite")
    restore(tmp_path / "backup.sqlite", tmp_path / "restored.sqlite")
    store = Store(tmp_path / "restored.sqlite")
    result = run(tmp_path, monkeypatch, (store, *data[1:]), server, "send", package)
    assert result["http_requests"] == 0 and result["status"] == "GMAIL_OUTCOME_UNKNOWN"
    store.close()


def test_edited_send_package_and_disabled_send_gate_stop(tmp_path, monkeypatch):
    data, server, package = ready(tmp_path, monkeypatch)
    server.auth["gmail_send_enabled"] = False
    result = run(tmp_path, monkeypatch, data, server, "send", package)
    assert result["error"] == "SEND_DISABLED" and not server.sent
    request = json.loads((package / "send-request.json").read_text())
    request["draft_id"] = "wrong"
    (package / "send-request.json").write_text(json.dumps(request))
    with pytest.raises(ValueError, match="GMAIL_SEND_PACKAGE_CHANGED"):
        load_saved_send(data[0], data[4], data[5], package)


def test_bad_send_reply_remains_unknown(tmp_path, monkeypatch):
    data, server, package = ready(tmp_path, monkeypatch)
    server.bad_reply = True
    assert (
        run(tmp_path, monkeypatch, data, server, "send", package)["status"]
        == "GMAIL_OUTCOME_UNKNOWN"
    )
    assert data[0].email_send(data[4]["report_key"])["state"] == "UNKNOWN"


def test_status_hash_matches_node_server_contract():
    email = {
        "to": ["test@example.com"],
        "cc": [],
        "bcc": [],
        "subject": "Groww — test",
        "body": "Line 1\n✓",
    }
    assert (
        server_payload_hash(email)
        == "c1c9f16be24b9dee700dd4f104a4ba178426bf965965fb3c9e81d086feb2d24e"
    )
    assert (
        server_payload_hash({"draft_id": "draft-1", "email": email})
        == "08f0610da95ab1c47a0f3efafa056f10531f181dc2d0c811213db89bea014960"
    )


def test_missing_remote_status_does_not_erase_confirmed_send(tmp_path, monkeypatch):
    data, server, package = ready(tmp_path, monkeypatch)
    run(tmp_path, monkeypatch, data, server, "send", package)
    server.status = {"status": "ok", "operation_state": "not_found"}
    result = run(tmp_path, monkeypatch, data, server, "status-send", package)
    assert result["status"] == "GMAIL_SENT_CONFIRMED" and result["email_sent"] is True
    assert result["warning"] == "GMAIL_REMOTE_STATUS_UNRESOLVED"
    assert data[0].email_send(data[4]["report_key"])["state"] == "CONFIRMED"


def test_cli_live_send_requires_explicit_confirmation(tmp_path, monkeypatch, capsys):
    import yaml

    from groww_pulse.cli import main

    data, _, package = ready(tmp_path, monkeypatch)
    settings = data[1]
    settings.workspace_mcp = MCPConnection(endpoint=ENDPOINT)
    config = tmp_path / "send-config.yaml"
    config.write_text(yaml.safe_dump(settings.model_dump(mode="json")))
    monkeypatch.setattr(
        "sys.argv",
        ["groww-pulse", "--config", str(config), "send-saved-draft", str(package)],
    )
    assert main() == 2
    assert json.loads(capsys.readouterr().err)["error"] == "GMAIL_CONFIRMATION_REQUIRED"
    assert data[0].email_send(data[4]["report_key"])["state"] == "PREPARED"
