"""Public feed shape, privacy and partial failures use synthetic network responses."""

import io
import json
from datetime import UTC, datetime
from unittest.mock import patch

from groww_pulse.ingestion.apple_rss import download_apple


def test_partial_feed_saves_sanitized_rows_and_error(tmp_path):
    entry = {
        "id": {"label": "private-id"},
        "updated": {"label": "2026-11-24T00:00:00Z"},
        "im:rating": {"label": "5"},
        "title": {"label": "Good"},
        "content": {"label": "Alex email alex@example.test withdrawal fixed"},
        "author": {"name": {"label": "Alex"}},
    }
    feed = json.dumps(
        {"feed": {"entry": [{"id": {"label": "app-metadata"}}, entry]}}
    ).encode()
    with patch(
        "urllib.request.OpenerDirector.open",
        side_effect=[io.BytesIO(feed), OSError("synthetic")],
    ):
        result = download_apple(
            tmp_path / "snapshot", b"x" * 32, datetime(2026, 11, 1, tzinfo=UTC)
        )
    assert result["saved_reviews"] == 1
    assert result["stop_reason"] == "source_error"
    assert result["pages_fetched"] == [1]
    saved = (tmp_path / "snapshot" / "app_store.jsonl").read_text()
    assert (
        "example.test" not in saved
        and "Alex" not in saved
        and "private-id" not in saved
    )
    assert result["coverage_complete"] is False


def test_oversized_page_records_failure(tmp_path):
    with patch(
        "urllib.request.OpenerDirector.open",
        return_value=io.BytesIO(b"x" * (2 * 1024 * 1024 + 1)),
    ):
        result = download_apple(
            tmp_path / "snapshot", b"x" * 32, datetime(2026, 11, 1, tzinfo=UTC)
        )
    assert result["saved_reviews"] == 0
    assert result["stop_reason"] == "source_error"
