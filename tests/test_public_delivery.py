"""Visitor access, atomic capacity, midnight boundaries and uncertain recovery."""

import asyncio
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from groww_pulse.api.delivery import DeliveryError, DeliveryStore, initialize
from groww_pulse.api.sender import confirmed_state, delivery_worker

NOW = datetime(2026, 12, 13, 12, tzinfo=UTC)


@pytest.fixture
def store(tmp_path):
    path = tmp_path / "delivery.sqlite3"
    initialize(path)
    return DeliveryStore(path, "test-only-hmac-key-with-at-least-32-characters")


def reserve(store, recipient="visitor@example.com", now=NOW, **changes):
    return store.reserve(
        **{
            "recipient": recipient,
            "week": "2026-W49",
            "version": "a" * 64,
            "request_id": str(uuid4()),
            "subject": "Weekly report",
            "body": "Exact report",
            "client": "b" * 64,
            "now": now,
            **changes,
        }
    )


def test_four_concurrent_visitors_get_only_three_slots(store):
    def submit(index):
        try:
            return reserve(store, recipient=f"person{index}@example.com")
        except DeliveryError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(submit, range(4)))
    assert sum(isinstance(result, dict) for result in results) == 3
    assert results.count("DAILY_LIMIT_REACHED") == 1
    assert store.quota(NOW)["remaining"] == 0


def test_duplicate_requests_reuse_receipt_even_when_full(store):
    first = reserve(store)
    reserve(store, "second@example.com")
    reserve(store, "third@example.com")
    assert reserve(store, "VISITOR@EXAMPLE.COM") == first
    assert store.quota(NOW)["remaining"] == 0
    assert "example.com" not in str(store.status(first["receipt"]))


def test_india_midnight_expires_unstarted_requests_and_allows_next_day(store):
    before = datetime(2026, 12, 13, 18, 29, 59, tzinfo=UTC)
    after = before + timedelta(seconds=1)
    first = reserve(store, now=before)
    assert store.quota(before)["resets_at"] == "2026-12-14T00:00:00+05:30"
    assert store.quota(after)["remaining"] == 3
    assert store.claim(after) is None
    assert store.status(first["receipt"])["state"] == "EXPIRED"
    assert reserve(store, now=after)["receipt"] != first["receipt"]


def test_confirmed_report_can_be_sent_again_on_next_day(store):
    first = reserve(store)
    store.claim(NOW)
    store.finish(first["receipt"], "SENT", NOW)
    assert reserve(store, now=NOW + timedelta(days=1))["receipt"] != first["receipt"]


def test_restart_preserves_unknown_slot_and_blocks_duplicate_across_days(store):
    first = reserve(store)
    store.claim(NOW)
    restarted = DeliveryStore(store.path, store.hash_secret.decode())
    restarted.recover(NOW)
    assert restarted.status(first["receipt"])["state"] == "UNKNOWN"
    assert restarted.quota(NOW)["remaining"] == 2
    assert (
        reserve(restarted, now=NOW + timedelta(days=1))["receipt"] == first["receipt"]
    )
    assert restarted.claim(NOW) is None


def test_missing_persistent_file_never_recreates_capacity(store):
    store.path.unlink()
    with pytest.raises(sqlite3.OperationalError):
        store.quota(NOW)
    assert not store.path.exists()


def test_failure_releases_slot_only_after_explicit_no_send_confirmation(store):
    first = reserve(store)
    row = store.claim(NOW)
    assert (
        confirmed_state({"operation_state": "failed", "report_version": "a" * 64}, row)
        == "UNKNOWN"
    )
    assert (
        confirmed_state(
            {"operation_state": "failed", "report_version": "a" * 64, "no_send": True},
            row,
        )
        == "FAILED"
    )
    store.finish(first["receipt"], "FAILED", NOW)
    assert store.quota(NOW)["remaining"] == 3


def test_worker_timeout_is_reconciled_without_another_send(store):
    class Sender:
        calls = 0

        async def send(self, row):
            self.calls += 1
            raise TimeoutError

        async def status(self, row):
            return {
                "operation_state": "succeeded",
                "report_version": row["version"],
                "message_id": "confirmed",
            }

    async def exercise():
        from datetime import datetime

        first = reserve(store, now=datetime.now(UTC))
        sender = Sender()
        task = asyncio.create_task(delivery_worker(store, sender))
        for _ in range(50):
            if store.status(first["receipt"])["state"] == "UNKNOWN":
                break
            await asyncio.sleep(0.02)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert sender.calls == 1
        restarted = asyncio.create_task(delivery_worker(store, sender))
        for _ in range(50):
            if store.status(first["receipt"])["state"] == "SENT":
                break
            await asyncio.sleep(0.02)
        restarted.cancel()
        with pytest.raises(asyncio.CancelledError):
            await restarted
        assert sender.calls == 1
        assert store.status(first["receipt"])["state"] == "SENT"

    asyncio.run(exercise())
