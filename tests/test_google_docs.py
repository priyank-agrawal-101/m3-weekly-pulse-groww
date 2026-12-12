"""Existing-Doc publication recovery against captured deployed MCP schemas."""

import asyncio
import json
from pathlib import Path

import httpx2 as httpx
import pytest
from test_mcp_adapters import ENDPOINT, TOKEN, Server
from test_pulse_validation import preview

from groww_pulse.config import MCPConnection
from groww_pulse.integrations.google_docs import (
    GoogleDocs,
    document_id,
    load_package,
    prepare_document,
)
from groww_pulse.storage import Store, restore

DOC_ID = "synthetic-document-123"
DOC_URL = f"https://docs.google.com/document/d/{DOC_ID}/edit"


class DocsServer(Server):
    def __init__(self):
        super().__init__()
        self.tools = json.loads(
            (Path(__file__).parent / "fixtures/workspace-tools.json").read_text()
        )["tools"]
        self.auth.update(docs_append_enabled=True, dry_run=False)
        self.auth["capabilities"]["google_docs"] = True
        self.wrong_metadata = False
        self.fail_append = False
        self.definitive = False

    def __call__(self, request):
        payload = json.loads(request.content)
        if payload["method"] != "tools/call":
            return super().__call__(request)
        name = payload["params"]["name"]
        if name not in {"google_docs_get_document_info", "google_docs_append_text"}:
            return super().__call__(request)
        assert request.headers["Authorization"] == f"Bearer {TOKEN}"
        self.requests.append(request)
        args = payload["params"]["arguments"]
        self.calls.append((name, args))
        target = args["document_id"]
        if name == "google_docs_get_document_info":
            value = {
                "status": "ok",
                "document_id": "wrong-target" if self.wrong_metadata else target,
                "document_url": f"https://docs.google.com/document/d/{target}/edit",
                "document_title": "private-title",
                "tabs": [],
            }
        elif self.fail_append:
            raise httpx.ReadTimeout("Reply lost after Google may have accepted append")
        elif self.definitive:
            value = {"status": "error", "code": "POLICY_DENIED", "message": "Denied"}
        elif args["dry_run"]:
            value = {"status": "dry_run", "target_access_checked": False}
        else:
            assert args["confirm_append"] is True
            assert args["idempotency_key"]
            prefix = {"none": "", "newline": "\n", "blank_line": "\n\n"}[
                args["separator"]
            ]
            value = {
                "status": "appended",
                "document_id": target,
                "document_url": f"https://docs.google.com/document/d/{target}/edit",
                "characters_added": len(prefix + args["text"]),
            }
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


def prepared(tmp_path):
    store, settings, _, _, result, _, _, _ = preview(tmp_path)
    package = prepare_document(store, settings, Path(result["output_dir"]), DOC_URL)
    manifest, request = load_package(store, settings, Path(package["package_dir"]))
    return store, settings, package, manifest, request


def invoke(tmp_path, monkeypatch, store, manifest, request, server, live=False):
    monkeypatch.setenv("MCP_BEARER_TOKEN", TOKEN)
    return asyncio.run(
        GoogleDocs(
            MCPConnection(endpoint=ENDPOINT, timeout_seconds=1),
            store,
            manifest,
            request,
            live=live,
            transport=httpx.MockTransport(server),
        ).run(tmp_path / ".env")
    )


def test_preparation_preserves_source_and_can_defer_target(tmp_path):
    store, settings, _, _, result, _, _, _ = preview(tmp_path)
    source = Path(result["output_dir"])
    before = (source / "pulse.json").read_bytes()
    package = prepare_document(store, settings, source)
    folder = Path(package["package_dir"])
    assert package["status"] == "DOC_TARGET_REQUIRED"
    assert package["word_count"] <= 250
    assert package["external_writes"] is False
    assert (folder / "pulse.json").read_bytes() == before
    assert (source / "pulse.json").read_bytes() == before
    assert (folder / "document.txt").read_text() == (source / "pulse.txt").read_text()
    with pytest.raises(ValueError, match="DOC_TARGET_REQUIRED"):
        load_package(store, settings, folder)
    store.close()


def test_preview_verifies_metadata_without_claiming_publication(tmp_path, monkeypatch):
    store, _, _, manifest, request = prepared(tmp_path)
    server = DocsServer()
    result = invoke(tmp_path, monkeypatch, store, manifest, request, server)
    assert result["status"] == "DOC_PREVIEW_READY", result
    assert result["external_writes"] is False
    assert server.calls[-1][1]["dry_run"] is True
    assert server.calls[-1][1]["confirm_append"] is False
    assert "private-title" not in json.dumps(result)
    assert store.document_publication(manifest["report_key"])["state"] == "PREPARED"
    store.close()


def test_confirmed_append_and_rerun_do_not_duplicate(tmp_path, monkeypatch):
    store, _, _, manifest, request = prepared(tmp_path)
    server = DocsServer()
    result = invoke(tmp_path, monkeypatch, store, manifest, request, server, True)
    assert result["status"] == "DOC_APPEND_CONFIRMED", result
    assert result["external_writes"] is True
    assert store.document_publication(manifest["report_key"])["state"] == "CONFIRMED"
    second = DocsServer()
    replay = invoke(tmp_path, monkeypatch, store, manifest, request, second, True)
    assert replay["idempotency_replayed"] is True
    assert not second.requests
    assert all("gmail" not in name for name, _ in server.calls)
    store.close()


def test_unknown_append_and_crash_cannot_retry(tmp_path, monkeypatch):
    store, _, _, manifest, request = prepared(tmp_path)
    server = DocsServer()
    server.fail_append = True
    result = invoke(tmp_path, monkeypatch, store, manifest, request, server, True)
    assert result["status"] == "DOC_OUTCOME_UNKNOWN", result
    assert store.document_publication(manifest["report_key"])["state"] == "UNKNOWN"
    retry = DocsServer()
    result = invoke(tmp_path, monkeypatch, store, manifest, request, retry, True)
    assert result["status"] == "DOC_OUTCOME_UNKNOWN"
    assert not retry.requests
    store.close()


@pytest.mark.parametrize(
    "condition", ["disconnected", "dry_run", "disabled", "wrong_target"]
)
def test_preconditions_stop_before_append(tmp_path, monkeypatch, condition):
    store, _, _, manifest, request = prepared(tmp_path)
    server = DocsServer()
    if condition == "disconnected":
        server.auth.update(connected=False, validation="not_connected")
    elif condition == "dry_run":
        server.auth["dry_run"] = True
    elif condition == "disabled":
        server.auth["docs_append_enabled"] = False
    else:
        server.wrong_metadata = True
    result = invoke(tmp_path, monkeypatch, store, manifest, request, server, True)
    assert result["status"] == "DOC_BLOCKED", result
    assert not any(name == "google_docs_append_text" for name, _ in server.calls)
    assert store.document_publication(manifest["report_key"])["state"] == "PREPARED"
    store.close()


def test_definitive_server_refusal_is_not_mislabeled_unknown(tmp_path, monkeypatch):
    store, _, _, manifest, request = prepared(tmp_path)
    server = DocsServer()
    server.definitive = True
    result = invoke(tmp_path, monkeypatch, store, manifest, request, server, True)
    assert result["status"] == "DOC_BLOCKED", result
    assert result["error"] == "POLICY_DENIED"
    assert store.document_publication(manifest["report_key"])["state"] == "FAILED"
    retry = DocsServer()
    invoke(tmp_path, monkeypatch, store, manifest, request, retry, True)
    assert not retry.requests
    store.close()


def test_changed_package_and_second_doc_for_week_are_rejected(tmp_path):
    store, settings, package, manifest, _ = prepared(tmp_path)
    folder = Path(package["package_dir"])
    request = json.loads((folder / "append-request.json").read_text())
    request["text"] += "unvalidated change"
    (folder / "append-request.json").write_text(json.dumps(request))
    with pytest.raises(ValueError, match="DOC_PACKAGE_CHANGED"):
        load_package(store, settings, folder)
    with pytest.raises(ValueError, match="DOC_WEEK_CONFLICT"):
        store.prepare_document(manifest["report_key"], "changed-hash", "changed-key")
    store.close()


def test_atomic_claim_and_restore_preserve_unknown_dispatch(tmp_path, monkeypatch):
    store, settings, _, manifest, request = prepared(tmp_path)
    database = Path(store.connection.execute("PRAGMA database_list").fetchone()[2])
    other = Store(database)
    store.claim_document(manifest["report_key"], manifest["payload_hash"])
    with pytest.raises(ValueError, match="DOC_ALREADY_DISPATCHED_OR_CHANGED"):
        other.claim_document(manifest["report_key"], manifest["payload_hash"])
    other.close()
    backup = tmp_path / "backup.sqlite3"
    store.backup(backup)
    store.close()
    recovered = tmp_path / "recovered.sqlite3"
    restore(backup, recovered)
    store = Store(recovered)
    server = DocsServer()
    result = invoke(tmp_path, monkeypatch, store, manifest, request, server, True)
    assert result["status"] == "DOC_OUTCOME_UNKNOWN"
    assert not server.requests
    store.close()


def test_malformed_manifest_is_safe_and_cannot_change_insertion_metrics(tmp_path):
    store, settings, package, manifest, _ = prepared(tmp_path)
    folder = Path(package["package_dir"])
    manifest["characters_added"] += 1
    (folder / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="DOC_PACKAGE_CHANGED"):
        load_package(store, settings, folder)
    (folder / "manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="DOC_PACKAGE_INVALID"):
        load_package(store, settings, folder)
    store.close()


@pytest.mark.parametrize(
    "value",
    [
        "https://evil.example/document/d/abcdef1234/edit",
        "short",
        "https://docs.google.com/spreadsheets/d/abcdef1234/edit",
    ],
)
def test_wrong_document_targets_are_rejected(value):
    with pytest.raises(ValueError):
        document_id(value)
