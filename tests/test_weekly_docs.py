"""Weekly Doc recovery against the authenticated Railway v0.2 schemas."""

import asyncio
import json
from pathlib import Path

import httpx2 as httpx
import pytest
from test_mcp_adapters import ENDPOINT, TOKEN, Server
from test_pulse_validation import preview

from groww_pulse.config import MCPConnection
from groww_pulse.integrations.google_docs import prepare_document
from groww_pulse.integrations.weekly_docs import (
    WeeklyDocs,
    load_update_package,
    load_weekly_package,
    prepare_weekly_document,
)
from groww_pulse.storage import Store, restore

DOC_ID = "synthetic-document-123"
DOC_URL = f"https://docs.google.com/document/d/{DOC_ID}/edit"


class WeeklyServer(Server):
    def __init__(self, sse=False):
        super().__init__(sse)
        self.tools = json.loads(
            (Path(__file__).parent / "fixtures/workspace-tools-v0.2.json").read_text()
        )["tools"]
        self.auth.update(
            dry_run=False,
            docs_create_enabled=True,
            docs_replace_enabled=True,
            docs_append_enabled=False,
            gmail_draft_enabled=False,
            gmail_send_enabled=False,
        )
        self.body = "\n"
        self.revision = "rev-1"
        self.fail = None
        self.deny = None
        self.corrupt_readback = False
        self.replaced = False
        self.wrong_target = False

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
        assert name in {
            "google_docs_create_document",
            "google_docs_read_document",
            "google_docs_replace_text",
        }
        if self.fail == name:
            raise httpx.ReadTimeout("PRIVATE lost reply")
        if self.deny == name:
            value = {"status": "error", "code": "POLICY_DENIED"}
        elif args.get("dry_run"):
            assert args.get("confirm_create", args.get("confirm_replace")) is False
            value = {"status": "dry_run", "target_access_checked": False}
        elif name == "google_docs_create_document":
            assert args["confirm_create"] is True
            value = {
                "status": "created",
                "document_id": DOC_ID,
                "document_url": DOC_URL,
                "content_written": False,
            }
        elif name == "google_docs_read_document":
            value = {
                "status": "ok",
                "document_id": "wrong" if self.wrong_target else DOC_ID,
                "document_url": DOC_URL,
                "text": "wrong body"
                if self.corrupt_readback and self.replaced
                else self.body,
                "revision_id": self.revision,
                "replaceable": True,
                "tab_id": "tab-1",
                "end_index": len(self.body),
            }
        else:
            assert args["confirm_replace"] is True
            assert args["required_revision_id"] == self.revision
            self.body = args["text"] + "\n"
            self.replaced = True
            self.revision = "rev-2"
            value = {
                "status": "replaced",
                "document_id": DOC_ID,
                "document_url": DOC_URL,
                "characters_written": len(args["text"]),
                "tab_id": args.get("tab_id"),
            }
        result = {
            "content": [{"type": "text", "text": json.dumps(value)}],
            "structuredContent": value,
            "isError": value["status"] == "error",
        }
        message = {"jsonrpc": "2.0", "id": payload["id"], "result": result}
        if self.sse:
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=f"event: message\ndata: {json.dumps(message)}\n\n".encode(),
            )
        return httpx.Response(200, json=message)


def prepared(tmp_path):
    store, settings, _, _, result, _, _, _ = preview(tmp_path)
    source = Path(result["output_dir"])
    package = prepare_weekly_document(store, settings, source)
    folder = Path(package["package_dir"])
    manifest, request, text = load_weekly_package(store, settings, folder)
    return store, settings, source, folder, manifest, request, text


def invoke(tmp_path, monkeypatch, prepared, server, mode="preview", package=None):
    monkeypatch.setenv("MCP_BEARER_TOKEN", TOKEN)
    store, settings, _, folder, manifest, request, text = prepared
    update = None
    if mode in {"update", "verify", "preview-update"}:
        update = load_update_package(store, package, manifest, text)
    return asyncio.run(
        WeeklyDocs(
            MCPConnection(endpoint=ENDPOINT, timeout_seconds=1),
            store,
            manifest,
            request,
            text,
            mode,
            folder,
            settings.output_dir,
            update,
            httpx.MockTransport(server),
        ).run(tmp_path / ".env")
    )


def with_update(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = WeeklyServer()
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create")["status"]
        == "DOC_CREATE_CONFIRMED"
    )
    result = invoke(tmp_path, monkeypatch, data, server, "prepare-update")
    assert result["status"] == "DOC_UPDATE_PREPARED", result
    return data, server, Path(result["package_dir"])


@pytest.mark.parametrize("sse", [False, True])
def test_preview_uses_real_schemas_and_preserves_state(tmp_path, monkeypatch, sse):
    data = prepared(tmp_path)
    server = WeeklyServer(sse)
    result = invoke(tmp_path, monkeypatch, data, server)
    assert result["status"] == "DOC_WEEKLY_PREVIEW_READY", result
    assert result["external_writes"] is False
    assert len(result["previews"]) == 2
    assert [name for name, _ in server.calls] == [
        "google_auth_status",
        "google_docs_create_document",
        "google_docs_replace_text",
    ]
    assert (
        data[0].document_effect(data[4]["report_key"], "create")["state"] == "PREPARED"
    )
    assert data[0].document_effect(data[4]["report_key"], "replace") is None
    assert TOKEN not in json.dumps(result)
    assert "private-account" not in json.dumps(result)


def test_create_then_reviewed_update_and_exact_readback(tmp_path, monkeypatch):
    data, server, package = with_update(tmp_path, monkeypatch)
    assert (
        invoke(tmp_path, monkeypatch, data, server, "preview-update", package)["status"]
        == "DOC_UPDATE_PREVIEW_READY"
    )
    result = invoke(tmp_path, monkeypatch, data, server, "update", package)
    assert result["status"] == "DOC_UPDATE_CONFIRMED" and result["body_verified"], (
        result
    )
    assert result["external_writes"] is True
    calls = len(server.calls)
    replay = invoke(tmp_path, monkeypatch, data, server, "update", package)
    assert replay["http_requests"] == 0 and replay["idempotency_replayed"]
    assert replay["body_verified"] is True and len(server.calls) == calls
    assert (
        len([name for name, _ in server.calls if name == "google_docs_create_document"])
        == 1
    )


def test_create_replay_after_restore_never_creates_again(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = WeeklyServer()
    invoke(tmp_path, monkeypatch, data, server, "create")
    backup = tmp_path / "backup.sqlite"
    data[0].backup(backup)
    restore(backup, tmp_path / "restored.sqlite")
    restored = Store(tmp_path / "restored.sqlite")
    other = (restored, *data[1:])
    before = len(server.requests)
    result = invoke(tmp_path, monkeypatch, other, server, "create")
    assert result["idempotency_replayed"] and result["http_requests"] == 0
    assert len(server.requests) == before
    restored.close()


@pytest.mark.parametrize(
    "operation,mode", [("create", "create"), ("replace", "update")]
)
def test_unknown_effects_stop_without_retry(tmp_path, monkeypatch, operation, mode):
    if operation == "create":
        data, server, package = prepared(tmp_path), WeeklyServer(), None
    else:
        data, server, package = with_update(tmp_path, monkeypatch)
    server.fail = (
        "google_docs_create_document"
        if operation == "create"
        else "google_docs_replace_text"
    )
    first = invoke(tmp_path, monkeypatch, data, server, mode, package)
    assert first["status"] == "DOC_OUTCOME_UNKNOWN", first
    row = data[0].document_effect(data[4]["report_key"], operation)
    assert row["state"] == "UNKNOWN"
    before = len(server.calls)
    result = invoke(tmp_path, monkeypatch, data, server, mode, package)
    assert result["error"] == "DOC_RECONCILE_REQUIRED" and result["http_requests"] == 0
    assert len(server.calls) == before
    if operation == "create":
        assert (
            invoke(tmp_path, monkeypatch, data, server, "prepare-update")[
                "http_requests"
            ]
            == 0
        )


def test_inflight_restore_preserves_unknown_guard_and_atomic_claim(tmp_path):
    data = prepared(tmp_path)
    store, _, _, _, manifest, _, _ = data
    store.claim_document_effect(
        manifest["report_key"], "create", manifest["payload_hash"]
    )
    with pytest.raises(ValueError, match="DOC_ALREADY_DISPATCHED"):
        Store(
            Path(store.connection.execute("PRAGMA database_list").fetchone()[2])
        ).claim_document_effect(
            manifest["report_key"], "create", manifest["payload_hash"]
        )
    backup = tmp_path / "backup.sqlite"
    store.backup(backup)
    restore(backup, tmp_path / "restored.sqlite")
    restored = Store(tmp_path / "restored.sqlite")
    assert (
        restored.document_effect(manifest["report_key"], "create")["state"]
        == "IN_FLIGHT"
    )
    restored.close()


def test_stale_revision_stops_before_update_dispatch(tmp_path, monkeypatch):
    data, server, package = with_update(tmp_path, monkeypatch)
    server.revision = "changed-revision"
    result = invoke(tmp_path, monkeypatch, data, server, "update", package)
    assert result["error"] == "DOC_REVISION_OR_BODY_CHANGED"
    assert (
        data[0].document_effect(data[4]["report_key"], "replace")["state"] == "PREPARED"
    )
    assert not server.replaced


def test_readback_failure_keeps_confirmed_write_and_readonly_recovery(
    tmp_path, monkeypatch
):
    data, server, package = with_update(tmp_path, monkeypatch)
    server.corrupt_readback = True
    result = invoke(tmp_path, monkeypatch, data, server, "update", package)
    assert result["status"] == "DOC_UPDATE_CONFIRMED"
    assert result["warning"] == "DOC_READBACK_MISMATCH" and not result["body_verified"]
    assert (
        data[0].document_effect(data[4]["report_key"], "replace")["state"]
        == "CONFIRMED"
    )
    before = len(
        [name for name, _ in server.calls if name == "google_docs_replace_text"]
    )
    server.corrupt_readback = False
    verified = invoke(tmp_path, monkeypatch, data, server, "verify", package)
    assert verified["body_verified"] is True and verified["external_writes"] is False
    assert (
        len([name for name, _ in server.calls if name == "google_docs_replace_text"])
        == before
    )


def test_disabled_and_missing_auth_do_not_dispatch(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = WeeklyServer()
    server.auth["dry_run"] = True
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create")["error"]
        == "DOC_SERVER_DRY_RUN"
    )
    server.auth.update(dry_run=False, docs_create_enabled=False)
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create")["error"]
        == "CREATE_DISABLED"
    )
    server.auth["connected"] = False
    assert (
        invoke(tmp_path, monkeypatch, data, server, "create")["error"]
        == "AUTH_REQUIRED"
    )
    assert (
        data[0].document_effect(data[4]["report_key"], "create")["state"] == "PREPARED"
    )
    assert all(name == "google_auth_status" for name, _ in server.calls)


def test_refusal_records_definitive_failure(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = WeeklyServer()
    server.deny = "google_docs_create_document"
    result = invoke(tmp_path, monkeypatch, data, server, "create")
    assert result["error"] == "POLICY_DENIED"
    assert data[0].document_effect(data[4]["report_key"], "create")["state"] == "FAILED"
    assert invoke(tmp_path, monkeypatch, data, server, "create")["http_requests"] == 0


def test_bad_package_and_missing_capability_stop(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    (data[3] / "document.txt").write_text("tampered")
    with pytest.raises(ValueError, match="DOC_PACKAGE_CHANGED"):
        load_weekly_package(data[0], data[1], data[3])
    server = WeeklyServer()
    server.tools = [
        tool for tool in server.tools if tool["name"] != "google_docs_replace_text"
    ]
    assert invoke(tmp_path, monkeypatch, data, server)["error"] == "MCP_MISSING_TOOLS"
    assert not server.calls


def test_existing_append_and_new_creation_cannot_overlap(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    with pytest.raises(ValueError):
        prepare_document(data[0], data[1], data[2], DOC_URL)
    # A separate historical report already appended must never create a new Doc.
    other = tmp_path / "legacy"
    other.mkdir()
    store, settings, _, _, result, _, _, _ = preview(other)
    source = Path(result["output_dir"])
    legacy = prepare_document(store, settings, source, DOC_URL)
    key = legacy["report_key"]
    store.claim_document(key, legacy["payload_hash"])
    store.finish_document(key, {"document_id": DOC_ID, "document_url": DOC_URL})
    package = prepare_weekly_document(store, settings, source)
    assert package["status"] == "DOC_EXISTING_PUBLICATION"
    manifest, request, text = load_weekly_package(
        store, settings, Path(package["package_dir"])
    )
    protected = (
        store,
        settings,
        source,
        Path(package["package_dir"]),
        manifest,
        request,
        text,
    )
    server = WeeklyServer()
    assert (
        invoke(other, monkeypatch, protected, server)["status"]
        == "DOC_WEEKLY_PREVIEW_READY"
    )
    calls = len(server.calls)
    assert invoke(other, monkeypatch, protected, server, "create")["http_requests"] == 0
    assert len(server.calls) == calls
    assert store.document_effect(key, "create") is None


def test_changed_update_package_is_rejected(tmp_path, monkeypatch):
    data, _, package = with_update(tmp_path, monkeypatch)
    request = json.loads((package / "update-request.json").read_text())
    request["required_revision_id"] = "edited"
    (package / "update-request.json").write_text(json.dumps(request))
    with pytest.raises(ValueError, match="DOC_PACKAGE_CHANGED"):
        load_update_package(data[0], package, data[4], data[6])


def test_schema_mismatch_does_not_claim_create(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = WeeklyServer()
    tool = next(
        tool for tool in server.tools if tool["name"] == "google_docs_create_document"
    )
    tool["inputSchema"]["properties"]["title"]["const"] = "unexpected title"
    result = invoke(tmp_path, monkeypatch, data, server, "create")
    assert result["error"] == "MCP_SCHEMA_MISMATCH"
    assert (
        data[0].document_effect(data[4]["report_key"], "create")["state"] == "PREPARED"
    )
    assert all(name == "google_auth_status" for name, _ in server.calls)


def test_wrong_doc_read_does_not_prepare_replacement(tmp_path, monkeypatch):
    data = prepared(tmp_path)
    server = WeeklyServer()
    invoke(tmp_path, monkeypatch, data, server, "create")
    server.wrong_target = True
    result = invoke(tmp_path, monkeypatch, data, server, "prepare-update")
    assert result["error"] == "DOC_BODY_MISMATCH"
    assert data[0].document_effect(data[4]["report_key"], "replace") is None


def test_transport_rejects_changed_payload_and_write_without_confirmation(tmp_path):
    from groww_pulse.integrations.mcp_client import MCPError, PreviewTransport

    request = {
        "title": "Title",
        "idempotency_key": "key",
        "dry_run": True,
        "confirm_create": False,
    }
    calls = []
    boundary = PreviewTransport(
        MCPConnection(endpoint=ENDPOINT),
        httpx.MockTransport(lambda value: calls.append(value) or httpx.Response(200)),
        {"google_docs_create_document": request},
    )
    changed = {**request, "dry_run": False, "confirm_create": False}
    message = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "google_docs_create_document", "arguments": changed},
    }
    with pytest.raises(MCPError, match="MCP_PREVIEW_ONLY"):
        asyncio.run(
            boundary.handle_async_request(httpx.Request("POST", ENDPOINT, json=message))
        )
    assert not calls


@pytest.mark.parametrize("command", ["create-weekly-doc", "publish-doc-update"])
def test_cli_requires_review_confirmation(tmp_path, monkeypatch, capsys, command):
    import yaml

    from groww_pulse.cli import main

    data = prepared(tmp_path)
    settings = data[1]
    settings.workspace_mcp = MCPConnection(endpoint=ENDPOINT)
    config = tmp_path / "settings.yaml"
    config.write_text(yaml.safe_dump(settings.model_dump(mode="json")))
    monkeypatch.setattr(
        "sys.argv", ["groww-pulse", "--config", str(config), command, str(data[3])]
    )
    assert main() == 2
    assert json.loads(capsys.readouterr().err)["error"] == "DOC_CONFIRMATION_REQUIRED"
    assert (
        data[0].document_effect(data[4]["report_key"], "create")["state"] == "PREPARED"
    )


def test_schema4_migration_preserves_confirmed_append(tmp_path):
    import sqlite3

    from groww_pulse.storage import MIGRATIONS

    path = tmp_path / "old.sqlite"
    with sqlite3.connect(path) as db:
        for migration in MIGRATIONS[:4]:
            for sql in migration:
                db.execute(sql)
        db.execute("PRAGMA user_version=4")
        db.execute(
            "INSERT INTO doc_publications VALUES "
            "('week','hash','key','CONFIRMED',?,NULL)",
            (json.dumps({"document_id": DOC_ID}),),
        )
    store = Store(path)
    assert store.connection.execute("PRAGMA user_version").fetchone()[0] == len(
        MIGRATIONS
    )
    assert store.document_publication("week")["state"] == "CONFIRMED"
    assert store.document_publication("week")["outcome"]["document_id"] == DOC_ID
    assert store.document_effect("week", "create") is None
    store.close()
