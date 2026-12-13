"""Private durable visitor queue. All quota changes use SQLite write transactions."""

import argparse
import hashlib
import hmac
import os
import secrets
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

INDIA = ZoneInfo("Asia/Kolkata")
CAP = 3
ACTIVE = ("QUEUED", "IN_FLIGHT", "UNKNOWN", "SENT")


class DeliveryError(Exception):
    def __init__(self, code: str, status: int = 503):
        self.code, self.status = code, status


def initialize(path: Path) -> None:
    """Explicit provisioning only; the running service never recreates lost state."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE metadata (version INTEGER NOT NULL);
            INSERT INTO metadata VALUES (1);
            CREATE TABLE deliveries (
                id TEXT PRIMARY KEY, day TEXT NOT NULL, recipient_hash TEXT NOT NULL,
                week TEXT NOT NULL, version TEXT NOT NULL, request_id TEXT NOT NULL,
                recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
                state TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL,
                UNIQUE(day, recipient_hash, version), UNIQUE(day, request_id)
            );
            CREATE INDEX delivery_queue ON deliveries(state, created);
            CREATE TABLE throttle (
                identity TEXT PRIMARY KEY, minute INTEGER, count INTEGER
            );
        """)


class DeliveryStore:
    def __init__(self, path: Path, hash_secret: str):
        self.path, self.hash_secret = path, hash_secret.encode()
        if len(self.hash_secret) < 32:
            raise ValueError("M3_EMAIL_HASH_SECRET_REQUIRED")
        with self.connection() as db:
            if db.execute("SELECT version FROM metadata").fetchall() != [(1,)]:
                raise ValueError("DELIVERY_SCHEMA_INVALID")
        os.chmod(path, 0o600)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        # mode=rw prevents a missing volume/file from silently resetting the cap.
        db = sqlite3.connect(
            self.path.resolve().as_uri() + "?mode=rw",
            uri=True,
            timeout=5,
            isolation_level=None,
        )
        try:
            db.execute("PRAGMA busy_timeout=5000")
            yield db
        finally:
            db.close()

    def identity(self, value: str) -> str:
        return hmac.new(
            self.hash_secret, value.casefold().encode(), hashlib.sha256
        ).hexdigest()

    def quota(self, now: datetime) -> dict[str, Any]:
        local = now.astimezone(INDIA)
        reset = datetime.combine(
            local.date() + timedelta(days=1), datetime.min.time(), INDIA
        )
        with self.connection() as db:
            used = db.execute(
                "SELECT count(*) FROM deliveries WHERE day=? AND state IN (?,?,?,?)",
                (str(local.date()), *ACTIVE),
            ).fetchone()[0]
        return {
            "limit": CAP,
            "remaining": max(0, CAP - used),
            "resets_at": reset.isoformat(),
            "timezone": "Asia/Kolkata",
        }

    def reserve(
        self,
        *,
        recipient: str,
        week: str,
        version: str,
        request_id: str,
        subject: str,
        body: str,
        client: str,
        now: datetime,
    ) -> dict[str, str]:
        day, stamp = str(now.astimezone(INDIA).date()), now.timestamp()
        recipient_hash = self.identity(recipient)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            # Unresolved writes fence duplicates across midnight.
            row = db.execute(
                "SELECT id,state FROM deliveries WHERE recipient_hash=? AND version=? "
                "AND (day=? OR state IN ('IN_FLIGHT','UNKNOWN')) "
                "ORDER BY created DESC LIMIT 1",
                (recipient_hash, version, day),
            ).fetchone()
            if row:
                db.commit()
                return {"receipt": row[0], "state": row[1]}
            if db.execute(
                "SELECT 1 FROM deliveries WHERE day=? AND request_id=?",
                (day, request_id),
            ).fetchone():
                raise DeliveryError("REQUEST_CONFLICT", 409)
            # The proxy supplies a trusted edge-IP HMAC.
            minute = int(stamp // 60)
            db.execute("DELETE FROM throttle WHERE minute<?", (minute - 2,))
            db.execute(
                "INSERT INTO throttle VALUES (?,?,1) ON CONFLICT(identity) DO UPDATE "
                "SET count=CASE WHEN minute=excluded.minute THEN count+1 ELSE 1 END, "
                "minute=excluded.minute",
                (self.identity(client), minute),
            )
            if (
                db.execute(
                    "SELECT count FROM throttle WHERE identity=?",
                    (self.identity(client),),
                ).fetchone()[0]
                > 10
            ):
                db.commit()
                raise DeliveryError("TOO_MANY_REQUESTS", 429)
            used = db.execute(
                "SELECT count(*) FROM deliveries WHERE day=? AND state IN (?,?,?,?)",
                (day, *ACTIVE),
            ).fetchone()[0]
            if used >= CAP:
                db.commit()
                raise DeliveryError("DAILY_LIMIT_REACHED", 429)
            receipt = secrets.token_urlsafe(32)
            db.execute(
                "INSERT INTO deliveries VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    receipt,
                    day,
                    recipient_hash,
                    week,
                    version,
                    request_id,
                    recipient,
                    subject,
                    body,
                    "QUEUED",
                    stamp,
                    stamp,
                ),
            )
            db.commit()
            return {"receipt": receipt, "state": "QUEUED"}

    def status(self, receipt: str) -> dict[str, str]:
        with self.connection() as db:
            row = db.execute(
                "SELECT state FROM deliveries WHERE id=?", (receipt,)
            ).fetchone()
        if not row:
            raise DeliveryError("RECEIPT_NOT_FOUND", 404)
        return {"receipt": receipt, "state": row[0]}

    def recover(self, now: datetime) -> None:
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "UPDATE deliveries SET state='UNKNOWN',updated=? "
                "WHERE state='IN_FLIGHT'",
                (now.timestamp(),),
            )
            db.execute(
                "DELETE FROM deliveries WHERE updated<? "
                "AND state IN ('SENT','FAILED','EXPIRED')",
                (now.timestamp() - 30 * 86400,),
            )
            db.commit()

    def claim(self, now: datetime) -> dict[str, Any] | None:
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            day = str(now.astimezone(INDIA).date())
            db.execute(
                "UPDATE deliveries SET state='EXPIRED',updated=? "
                "WHERE state='QUEUED' AND day!=?",
                (now.timestamp(), day),
            )
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM deliveries WHERE state='QUEUED' ORDER BY created LIMIT 1"
            ).fetchone()
            if row:
                db.execute(
                    "UPDATE deliveries SET state='IN_FLIGHT',updated=? WHERE id=?",
                    (now.timestamp(), row["id"]),
                )
            db.commit()
            return dict(row) if row else None

    def finish(self, receipt: str, state: str, now: datetime) -> None:
        if state not in {"SENT", "FAILED", "UNKNOWN", "EXPIRED"}:
            raise ValueError("INVALID_DELIVERY_STATE")
        with self.connection() as db:
            db.execute(
                "UPDATE deliveries SET state=?,updated=? WHERE id=? "
                "AND state IN ('IN_FLIGHT','UNKNOWN')",
                (state, now.timestamp(), receipt),
            )

    def unknown(self) -> list[dict[str, Any]]:
        with self.connection() as db:
            db.row_factory = sqlite3.Row
            return [
                dict(row)
                for row in db.execute(
                    "SELECT * FROM deliveries WHERE state='UNKNOWN' "
                    "ORDER BY created LIMIT 3"
                )
            ]

    def history(self) -> list[dict[str, Any]]:
        with self.connection() as db:
            db.row_factory = sqlite3.Row
            return [
                dict(row)
                for row in db.execute(
                    "SELECT id,day,week,state,created,updated FROM deliveries "
                    "ORDER BY created DESC LIMIT 90"
                )
            ]

    def purge(self, now: datetime) -> None:
        with self.connection() as db:
            db.execute(
                "DELETE FROM deliveries WHERE updated<? "
                "AND state IN ('SENT','FAILED','EXPIRED')",
                (now.timestamp() - 30 * 86400,),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Initialize new private visitor delivery state once"
    )
    parser.add_argument("path", type=Path)
    initialize(parser.parse_args().path)
