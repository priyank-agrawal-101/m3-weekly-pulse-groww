"""Synthetic exports exercise privacy, reporting boundaries and revision recovery."""

import csv
import json
from datetime import UTC, date, datetime

import pytest

from groww_pulse.config import Settings
from groww_pulse.ingestion.exports import FIELDS, load_mapping
from groww_pulse.ingestion.normalization import RecordIssue, normalize, parse_date
from groww_pulse.ingestion.pipeline import import_reviews
from groww_pulse.models import Run
from groww_pulse.storage import MIGRATIONS, Store


def row(**changes):
    payload = {
        "store": "google_play",
        "review_ref": "a" * 32,
        "date": "2026-11-23T00:00:00+05:30",
        "rating": 5,
        "text": "Best",
    }
    payload.update(changes)
    return payload


def setup(tmp_path, records):
    path = tmp_path / "reviews.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    settings = Settings(
        week_start=date(2026, 11, 23),
        input_paths=[path],
        reference_key=tmp_path / "absent",
        max_seconds=10,
    )
    store = Store(tmp_path / "db")
    return store, settings


def attempt(store, settings, identity):
    store.create_run(
        Run(
            execution_id=identity,
            report_key=settings.report_key(),
            week_start=settings.week_start,
            timezone=settings.timezone,
            source_scope=tuple(settings.source_scope),
            snapshot_id=None,
            config_hash=settings.fingerprint(),
            code_version="test",
            created_at=datetime.now(UTC),
        )
    )
    return import_reviews(store, settings, identity)


def test_partition_boundaries_and_multilingual(tmp_path):
    store, settings = setup(
        tmp_path,
        [
            row(),
            row(),
            row(review_ref="b" * 32, date="2026-11-30T00:00:00+05:30"),
            row(review_ref="c" * 32, text="पैसे निकालने में दिक्कत है", rating=None),
            row(review_ref="d" * 32, date="2026-11-22T23:59:59+05:30", text="Bad"),
            row(review_ref="e" * 32, text="   "),
            row(review_ref="f" * 32, rating=9),
            row(review_ref="1" * 32, text="account id: ab"),
        ],
    )
    summary = attempt(store, settings, "one")
    assert summary["loaded"] == sum(
        summary[k] for k in ("invalid", "excluded", "uncertain", "duplicate", "usable")
    )
    assert summary["current_week"] == 2
    assert summary["usable"] == 3
    assert summary["uncertain"] == 1
    assert summary["duplicate"] == 1
    assert summary["generic_feedback"] == 2
    assert summary["coverage_complete"] is False
    assert "ab" not in " ".join(
        r[0] for r in store.connection.execute("SELECT payload FROM run_reviews")
    )
    cached = attempt(store, settings, "two")
    assert cached["cached_from"] == "one"
    assert cached["unchanged"] == 3
    store.close()


def test_changes_keep_old_run_evidence_and_rollback_conflicts(tmp_path):
    store, settings = setup(tmp_path, [row(text="Withdrawal delayed")])
    attempt(store, settings, "first")
    settings.input_paths[0].write_text(json.dumps(row(text="Withdrawal fixed")) + "\n")
    changed = attempt(store, settings, "second")
    assert changed["changed"] == 1
    assert (
        "delayed"
        in store.connection.execute(
            "SELECT payload FROM run_reviews WHERE execution_id='first'"
        ).fetchone()[0]
    )
    settings.input_paths[0].write_text(
        json.dumps(row(text="One")) + "\n" + json.dumps(row(text="Two")) + "\n"
    )
    with pytest.raises(ValueError, match="conflicting"):
        attempt(store, settings, "conflict")
    assert (
        store.connection.execute(
            "SELECT COUNT(*) FROM run_reviews WHERE execution_id='conflict'"
        ).fetchone()[0]
        == 0
    )
    assert store.get_review("google_play", "a" * 32).text == "Withdrawal fixed"
    store.close()


def test_csv_mapping_and_date_assumption(tmp_path):
    mapping = {
        "store": "platform",
        "date": "posted",
        "text": "feedback",
        "source_id": "id",
        "author": "name",
    }
    mapped = {
        "platform": "google_play",
        "posted": "2026-11-23",
        "feedback": "Alex email alex@example.test withdrawal delayed",
        "id": "source-private-id",
        "name": "Alex",
        "unexpected": "do not save",
    }
    review, flags = normalize(mapped, mapping, "Asia/Kolkata", b"x" * 32)
    assert review.rating is None
    assert review.date == datetime(2026, 11, 22, 18, 30, tzinfo=UTC)
    assert flags["assumed_timezone"]
    assert "Alex" not in review.text and "example.test" not in review.text
    assert "source-private-id" not in review.model_dump_json()
    source = tmp_path / "mapped.csv"
    with source.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(mapped))
        writer.writeheader()
        writer.writerow(mapped)
    mapping_path = tmp_path / "mapping.yaml"
    import yaml

    mapping_path.write_text(yaml.safe_dump(mapping))
    (tmp_path / "key").write_bytes(b"x" * 32)
    settings = Settings(
        week_start=date(2026, 11, 23),
        input_paths=[source],
        reference_key=tmp_path / "key",
        source_mapping=mapping_path,
    )
    store = Store(tmp_path / "db")
    assert attempt(store, settings, "csv")["current_week"] == 1
    store.close()


def test_no_data_and_limits(tmp_path):
    store, settings = setup(tmp_path, [row(date="2026-11-22T00:00:00Z")])
    assert attempt(store, settings, "empty")["status"] == "NO_DATA"
    settings.max_record_bytes = 10
    with pytest.raises(ValueError, match="record exceeds"):
        attempt(store, settings, "limited")
    assert (
        store.connection.execute(
            "SELECT COUNT(*) FROM imports WHERE execution_id='limited'"
        ).fetchone()[0]
        == 0
    )
    store.close()


def test_store_identity_and_fallback():
    mapping = {field: field for field in FIELDS}
    google, flags = normalize(row(review_ref=None), mapping, "Asia/Kolkata", b"x" * 32)
    apple, _ = normalize(
        row(review_ref=None, store="app_store"), mapping, "Asia/Kolkata", b"x" * 32
    )
    assert google.review_ref != apple.review_ref
    assert flags["fallback_reference"]
    again, _ = normalize(row(review_ref=None), mapping, "Asia/Kolkata", b"x" * 32)
    assert again.review_ref == google.review_ref
    with pytest.raises(RecordIssue):
        normalize(row(date=None), mapping, "Asia/Kolkata", b"x" * 32)
    with pytest.raises(RecordIssue):
        parse_date("2026-11-01T01:30:00", "America/New_York")


def test_version_one_migration_preserves_history(tmp_path):
    import sqlite3

    db = tmp_path / "old.db"
    connection = sqlite3.connect(db)
    for sql in MIGRATIONS[0]:
        connection.execute(sql)
    connection.execute("PRAGMA user_version=1")
    connection.commit()
    connection.close()
    store = Store(db)
    assert store.connection.execute("PRAGMA user_version").fetchone()[0] == len(
        MIGRATIONS
    )
    assert load_mapping(None)["text"] == "text"
    store.close()


def test_cached_older_revision_reports_changed(tmp_path):
    store, settings = setup(tmp_path, [row(text="Original")])
    original = settings.input_paths[0].read_text()
    attempt(store, settings, "original")
    settings.input_paths[0].write_text(json.dumps(row(text="Edited")) + "\n")
    attempt(store, settings, "edited")
    settings.input_paths[0].write_text(original)
    summary = attempt(store, settings, "revisited")
    assert summary["cached_from"] == "original"
    assert summary["changed"] == 1
    assert summary["unchanged"] == 0
    assert store.get_review("google_play", "a" * 32).text == "Original"
    store.close()


def test_emoji_feedback_retained():
    review, flags = normalize(
        row(text="👍👍"), {name: name for name in FIELDS}, "Asia/Kolkata", None
    )
    assert review.text == "👍👍"
    assert flags["generic_feedback"]
