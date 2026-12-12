"""Synthetic state only: configuration, checkpoints, and recovery guarantees."""

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from groww_pulse.config import Settings, load_settings
from groww_pulse.models import Review, Run, StageStatus
from groww_pulse.storage import MIGRATIONS, Store, restore


def run() -> Run:
    return Run(
        execution_id="synthetic-attempt",
        report_key="weekly-key",
        week_start=date(2026, 11, 23),
        timezone="Asia/Kolkata",
        source_scope=("google_play",),
        snapshot_id=None,
        config_hash="hash",
        code_version="0.1.0",
        created_at=datetime.now(UTC),
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"timezone": "invalid/zone"},
        {"historical_weeks": 0},
        {"max_calls": 0},
        {"week_start": "2026-11-24"},
        {"week_start": "2099-01-05"},
        {"delivery_mode": "automatic"},
        {"source_scope": []},
        {"unexpected": True},
    ],
)
def test_bad_config(payload):
    with pytest.raises(ValidationError):
        Settings.model_validate(payload)


def test_paths_and_identity(tmp_path):
    config = tmp_path / "app.yaml"
    config.write_text("database: state/db.sqlite3\nweek_start: 2026-11-23\n")
    settings = load_settings(config)
    assert settings.database == tmp_path / "state/db.sqlite3"
    other = Settings(
        week_start=date(2026, 11, 23), source_scope=["app_store", "google_play"]
    )
    assert settings.report_key() == other.report_key()
    other.model = "different"
    assert settings.report_key() == other.report_key()
    assert settings.fingerprint() != other.fingerprint()


def test_default_week():
    settings = Settings()
    assert settings.week_start.weekday() == 0
    assert settings.week_start < datetime.now().date()


def test_checkpoint_backup_restore(tmp_path):
    db = Store(tmp_path / "db.sqlite3")
    db.create_run(run())
    db.record_stage(
        run().execution_id, "synthetic-delivery", StageStatus.SEND_ACCEPTED, 0.1
    )
    review = Review(
        review_ref="a" * 32,
        store="google_play",
        app_id="synthetic",
        storefront="in",
        date=datetime.now(UTC),
        text="Synthetic feedback",
    )
    db.save_review(review)
    db.save_review(review)
    assert db.get_review("google_play", "a" * 32) == review
    backup = tmp_path / "backup.sqlite3"
    db.backup(backup)
    with pytest.raises(FileExistsError):
        db.backup(backup)
    db.close()
    target = tmp_path / "recovered.sqlite3"
    restore(backup, target)
    with pytest.raises(FileExistsError):
        restore(backup, target)
    recovered = Store(target)
    assert recovered.inspect(run().execution_id)["status"] == "SEND_ACCEPTED"
    assert recovered.get_review("google_play", "a" * 32) == review
    assert recovered.connection.execute("PRAGMA user_version").fetchone()[0] == len(
        MIGRATIONS
    )
    recovered.close()


def test_orphan_checkpoint_rolls_back(tmp_path):
    import sqlite3

    store = Store(tmp_path / "db")
    with pytest.raises(sqlite3.IntegrityError):
        store.record_stage("missing", "foundation", StageStatus.FAILED, 0)
    assert store.connection.execute("SELECT COUNT(*) FROM stages").fetchone()[0] == 0
    store.close()


def test_review_rejects_raw_identity_and_naive_date():
    payload = dict(
        review_ref="a" * 32,
        store="google_play",
        app_id="synthetic",
        storefront="in",
        date=datetime.now(),
        text="Synthetic feedback",
    )
    with pytest.raises(ValidationError):
        Review.model_validate(payload)
    payload["date"] = datetime.now(UTC)
    payload["username"] = "Synthetic name"
    with pytest.raises(ValidationError):
        Review.model_validate(payload)


def test_cli_safe_error(tmp_path, monkeypatch, capsys):
    from groww_pulse.cli import main

    path = tmp_path / "bad.yaml"
    path.write_text("unexpected: super-private-value\n")
    monkeypatch.setattr(
        "sys.argv", ["groww-pulse", "--config", str(path), "check-config"]
    )
    assert main() == 2
    assert "super-private-value" not in capsys.readouterr().err
