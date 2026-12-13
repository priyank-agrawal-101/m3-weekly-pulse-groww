"""Expanded privacy, health, crash and stale-backup recovery checks."""

import json
import multiprocessing
import sqlite3
from datetime import UTC, datetime

import pytest
from test_analysis import FixtureClient, imported, taxonomy
from test_delivery_recovery import resume, setup

from groww_pulse.analysis.pipeline import analyze
from groww_pulse.delivery import weekly_lock
from groww_pulse.ingestion.privacy import sanitize
from groww_pulse.operations import health
from groww_pulse.storage import MIGRATIONS, Store, restore


def test_schema8_backup_missing_workflow_table_is_rejected(tmp_path):
    path = tmp_path / "broken.sqlite"
    with sqlite3.connect(path) as db:
        for migration in MIGRATIONS[:8]:
            for sql in migration:
                db.execute(sql)
        db.execute("DROP TABLE weekly_workflows")
        db.execute("PRAGMA user_version=8")
    target = tmp_path / "restored.sqlite"
    with pytest.raises(sqlite3.OperationalError):
        restore(path, target)
    assert not target.exists()


def test_stale_prepared_backup_requires_reconciliation_before_dispatch(
    tmp_path, monkeypatch
):
    data = setup(tmp_path, monkeypatch)
    package = resume(data, tmp_path)
    backup = tmp_path / "before-dispatch.sqlite"
    data[0].backup(backup)
    from pathlib import Path

    resume(data, tmp_path, "create-doc", Path(package["package_dir"]))
    before = len(data[3].docs.calls)
    recovered = tmp_path / "recovered.sqlite"
    restore(backup, recovered)
    store = Store(recovered)
    result = resume(
        (store, *data[1:]), tmp_path, "create-doc", Path(package["package_dir"])
    )
    assert result["error"] == "RESTORED_STATE_RECONCILIATION_REQUIRED"
    assert len(data[3].docs.calls) == before
    with pytest.raises(ValueError, match="RESTORED_STATE"):
        store.claim_document_effect(
            data[4], "create", store.document_effect(data[4], "create")["payload_hash"]
        )
    assert health(store, data[1])["status"] == "HEALTH_BLOCKED"
    store.acknowledge_recovery()
    assert not store.recovery_required()
    store.close()
    data[0].close()


def test_health_reports_freshness_missing_sources_and_usage_without_content(tmp_path):
    store, settings = imported(tmp_path)
    result = analyze(store, settings, "input", taxonomy(), FixtureClient())
    summary = dict(result)
    summary.update(
        status="INCOMPLETE",
        duration_seconds=settings.max_seconds + 1,
        metrics={"failed": 2},
        usage={"input_tokens": settings.max_tokens + 1, "provider_deferred": True},
    )
    with store.connection:
        store.connection.execute(
            "UPDATE analyses SET summary=?", (json.dumps(summary),)
        )
    report = health(store, settings, datetime(2026, 12, 13, tzinfo=UTC))
    codes = {s["code"] for s in report["signals"]}
    assert {
        "SOURCE_COVERAGE_INCOMPLETE",
        "ANALYSIS_INCOMPLETE",
        "ANALYSIS_RUNTIME_EXCEEDED",
        "ANALYSIS_BUDGET_EXCEEDED",
        "PROVIDER_DEFERRED",
    } <= codes
    assert report["http_requests"] == report["model_calls"] == 0
    assert "Withdrawal delayed" not in json.dumps(report)
    assert "review_ref" not in json.dumps(report)
    store.close()


def hold_lock(settings, key, connection):
    with weekly_lock(settings, key):
        connection.send(True)
        connection.recv()


def test_crashed_process_releases_lock_without_deleting_lockfile(tmp_path, monkeypatch):
    data = setup(tmp_path, monkeypatch)
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe()
    process = context.Process(target=hold_lock, args=(data[1], data[4], child))
    process.start()
    assert parent.poll(10) and parent.recv()
    with pytest.raises(ValueError, match="WORKFLOW_BUSY"):
        resume(data, tmp_path)
    process.terminate()
    process.join(10)
    assert not process.is_alive()
    assert resume(data, tmp_path)["status"] == "WORKFLOW_REVIEW_REQUIRED"
    parent.close()
    child.close()
    data[0].close()


@pytest.mark.parametrize(
    "text",
    [
        "UPI fast",
        "निकासी तेज है",
        "पैसे नहीं मिले",
        "withdrawal nahi hua",
        "Easy to use, but withdrawal failed",
        "Support resolved my issue quickly",
    ],
)
def test_specific_short_multilingual_and_mixed_feedback_survives_privacy(text):
    result = sanitize(text)
    assert result.text == text and not result.changed and not result.uncertain


@pytest.mark.parametrize(
    "text", ["मेरा नाम राहुल है", "account id: ab", "phone: secret", "client: personal"]
)
def test_uncertain_identifiers_are_not_treated_as_safe(text):
    assert sanitize(text).uncertain
