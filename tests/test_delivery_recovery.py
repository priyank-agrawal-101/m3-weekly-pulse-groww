"""Delivery sequencing using the real adapters and captured runtime schemas."""

import asyncio
import json
from functools import partial
from pathlib import Path

import httpx2 as httpx
import pytest
import yaml
from test_mcp_adapters import ENDPOINT, TOKEN
from test_pulse_validation import preview
from test_saved_draft_send import SendServer
from test_weekly_docs import WeeklyServer

from groww_pulse import delivery
from groww_pulse.cli import main
from groww_pulse.config import MCPConnection
from groww_pulse.storage import Store, restore


class WorkspaceServer(SendServer):
    def __init__(self):
        super().__init__()
        self.docs = WeeklyServer()
        self.docs.tools = self.tools
        self.auth.update(self.docs.auth)
        self.auth.update(gmail_draft_enabled=True, gmail_send_enabled=True)
        self.auth["capabilities"].update(
            gmail_create_draft=True, gmail_send_email=True, gmail_send_draft=True
        )
        self.docs.auth = self.auth

    def __call__(self, request):
        payload = json.loads(request.content)
        if payload["method"] == "tools/call" and payload["params"]["name"].startswith(
            "google_docs_"
        ):
            return self.docs(request)
        return super().__call__(request)


def setup(tmp_path, monkeypatch):
    store, settings, _, _, result, *_ = preview(tmp_path)
    settings.database = Path(
        store.connection.execute("PRAGMA database_list").fetchone()[2]
    )
    settings.workspace_mcp = MCPConnection(endpoint=ENDPOINT, timeout_seconds=1)
    source = Path(result["output_dir"])
    server = WorkspaceServer()
    monkeypatch.setenv("MCP_BEARER_TOKEN", TOKEN)
    transport = httpx.MockTransport(server)
    for name in ("WeeklyDocs", "GmailDraft", "SavedDraftSend"):
        monkeypatch.setattr(
            delivery, name, partial(getattr(delivery, name), transport=transport)
        )
    initial = delivery.start_weekly(store, settings, source, ["reader@example.com"])
    return store, settings, source, server, initial["report_key"]


def resume(data, tmp_path, action=None, package=None):
    store, settings, _, _, week = data
    return asyncio.run(
        delivery.resume_weekly(
            store, settings, week, tmp_path / ".env", action, package
        )
    )


def advance(data, tmp_path, action):
    prepared = resume(data, tmp_path)
    assert prepared["next_action"] == action, prepared
    assert prepared["status"] == "WORKFLOW_REVIEW_REQUIRED"
    return resume(data, tmp_path, action, Path(prepared["package_dir"]))


def complete_docs(data, tmp_path):
    assert advance(data, tmp_path, "create-doc")["next_action"] == "replace-doc"
    assert advance(data, tmp_path, "replace-doc")["next_action"] == "create-draft"


def test_full_sequence_and_confirmed_replay_without_requests(tmp_path, monkeypatch):
    data = setup(tmp_path, monkeypatch)
    complete_docs(data, tmp_path)
    assert advance(data, tmp_path, "create-draft")["next_action"] == "send-draft"
    result = advance(data, tmp_path, "send-draft")
    assert result["status"] == "WORKFLOW_SEND_CONFIRMED"
    assert result["model_calls"] == 0 and result["automatic_delivery"] is False
    calls = len(data[3].calls) + len(data[3].docs.calls)
    assert resume(data, tmp_path)["http_requests"] == 0
    assert len(data[3].calls) + len(data[3].docs.calls) == calls
    assert (
        sum(name == "google_docs_create_document" for name, _ in data[3].docs.calls)
        == 1
    )
    assert (
        sum(name == "google_docs_replace_text" for name, _ in data[3].docs.calls) == 1
    )
    assert sum(name == "gmail_create_draft" for name, _ in data[3].calls) == 1
    assert sum(name == "gmail_send_draft" for name, _ in data[3].calls) == 1
    assert all(name != "gmail_send_email" for name, _ in data[3].calls)
    data[0].close()


def test_no_approval_never_writes_and_mismatched_review_stops(tmp_path, monkeypatch):
    data = setup(tmp_path, monkeypatch)
    prepared = resume(data, tmp_path)
    assert not data[3].calls and not data[3].docs.calls
    assert resume(data, tmp_path)["package_dir"] == prepared["package_dir"]
    for action, path in [
        ("create-doc", tmp_path / "wrong"),
        ("send-draft", Path(prepared["package_dir"])),
        ("create-doc", None),
    ]:
        with pytest.raises(ValueError, match="WORKFLOW_EXACT_REVIEW_REQUIRED"):
            resume(data, tmp_path, action, path)
    assert not data[3].calls and not data[3].docs.calls
    data[0].close()


def test_changed_package_and_source_are_rejected_before_network(tmp_path, monkeypatch):
    data = setup(tmp_path, monkeypatch)
    prepared = resume(data, tmp_path)
    package = Path(prepared["package_dir"])
    (package / "document.txt").write_text("changed")
    with pytest.raises(ValueError, match="DOC_PACKAGE_CHANGED"):
        resume(data, tmp_path, "create-doc", package)
    assert not data[3].calls
    validation = data[2] / "validation.json"
    document = json.loads(validation.read_text())
    document["content_hash"] = "changed"
    validation.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="EXPORT_CONTENT_CHANGED"):
        delivery.inspect_weekly(data[0], data[1], data[4])
    data[0].close()


def test_lost_send_stops_after_restore_without_resend(tmp_path, monkeypatch):
    data = setup(tmp_path, monkeypatch)
    complete_docs(data, tmp_path)
    advance(data, tmp_path, "create-draft")
    data[3].lost_send = True
    result = advance(data, tmp_path, "send-draft")
    assert (
        result["status"] == "WORKFLOW_BLOCKED"
        and result["blocked_stage"] == "send-draft"
    )
    before = len(data[3].calls)
    backup, restored = tmp_path / "backup.sqlite", tmp_path / "restored.sqlite"
    data[0].backup(backup)
    restore(backup, restored)
    recovered = Store(restored)
    assert (
        asyncio.run(
            delivery.resume_weekly(recovered, data[1], data[4], tmp_path / ".env")
        )["status"]
        == "WORKFLOW_BLOCKED"
    )
    assert len(data[3].calls) == before
    assert recovered.weekly_workflow(data[4]) == data[0].weekly_workflow(data[4])
    recovered.close()
    data[0].close()


def test_concurrent_writer_and_configuration_recipient_conflicts(tmp_path, monkeypatch):
    data = setup(tmp_path, monkeypatch)
    with delivery.weekly_lock(data[1], data[4]):
        with pytest.raises(ValueError, match="WORKFLOW_BUSY"):
            resume(data, tmp_path)
    with pytest.raises(ValueError, match="WORKFLOW_WEEK_CONFLICT"):
        delivery.start_weekly(data[0], data[1], data[2], ["different@example.com"])
    data[1].max_calls += 1
    with pytest.raises(ValueError, match="WORKFLOW_CONFIGURATION_CHANGED"):
        resume(data, tmp_path)
    data[0].close()


def test_lost_package_pointer_reuses_saved_revision(tmp_path, monkeypatch):
    data = setup(tmp_path, monkeypatch)
    advance(data, tmp_path, "create-doc")
    first = resume(data, tmp_path)
    request = (Path(first["package_dir"]) / "update-request.json").read_text()
    before = len(data[3].docs.calls)
    workflow = data[0].weekly_workflow(data[4])
    workflow["packages"].pop("replace-doc")
    with data[0].connection:
        data[0].connection.execute(
            "UPDATE weekly_workflows SET packages=? WHERE report_key=?",
            (json.dumps(workflow["packages"]), data[4]),
        )
    again = resume(data, tmp_path)
    assert json.loads(
        (Path(again["package_dir"]) / "update-request.json").read_text()
    ) == json.loads(request)
    assert len(data[3].docs.calls) == before
    data[0].close()


def test_failed_readback_resumes_only_read(tmp_path, monkeypatch):
    data = setup(tmp_path, monkeypatch)
    advance(data, tmp_path, "create-doc")
    data[3].docs.corrupt_readback = True
    result = advance(data, tmp_path, "replace-doc")
    assert result["next_action"] == "verify-doc"
    data[3].docs.corrupt_readback = False
    checked = resume(data, tmp_path)
    assert checked["next_action"] == "create-draft"
    assert (
        sum(name == "google_docs_replace_text" for name, _ in data[3].docs.calls) == 1
    )
    data[0].close()


def test_cli_start_and_inspect_no_network(tmp_path, monkeypatch, capsys):
    data = setup(tmp_path, monkeypatch)
    config = tmp_path / "app.yaml"
    config.write_text(yaml.safe_dump(data[1].model_dump(mode="json")))
    # Fixture settings point at the same durable state used by the CLI.
    database = data[0].connection.execute("PRAGMA database_list").fetchone()[2]
    payload = yaml.safe_load(config.read_text())
    payload["database"] = database
    config.write_text(yaml.safe_dump(payload))
    # Use a fresh workflow identity matching the resolved CLI configuration.
    with data[0].connection:
        data[0].connection.execute("DELETE FROM weekly_workflows")
    monkeypatch.setattr(
        "sys.argv",
        [
            "groww-pulse",
            "--config",
            str(config),
            "run-weekly",
            str(data[2]),
            "--to",
            "reader@example.com",
        ],
    )
    assert main() == 0
    started = json.loads(capsys.readouterr().out)
    assert started["status"] == "WORKFLOW_REVIEW_REQUIRED"
    monkeypatch.setattr(
        "sys.argv",
        [
            "groww-pulse",
            "--config",
            str(config),
            "inspect-weekly",
            started["report_key"],
        ],
    )
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["http_requests"] == 0
    assert not data[3].calls
    data[0].close()
