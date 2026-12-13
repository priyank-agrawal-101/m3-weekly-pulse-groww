"""Transactional local checkpoints and sanitized review persistence."""

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from groww_pulse.models import Review, Run, StageStatus

MIGRATIONS = (
    (
        "CREATE TABLE runs (execution_id TEXT PRIMARY KEY, report_key TEXT NOT NULL, "
        "payload TEXT NOT NULL, status TEXT NOT NULL)",
        "CREATE INDEX runs_report ON runs(report_key)",
        "CREATE TABLE stages (execution_id TEXT NOT NULL "
        "REFERENCES runs(execution_id), "
        "stage TEXT NOT NULL, status TEXT NOT NULL, duration_seconds REAL NOT NULL, "
        "error_code TEXT, PRIMARY KEY(execution_id, stage))",
        "CREATE TABLE reviews (store TEXT NOT NULL, review_ref TEXT NOT NULL, "
        "payload TEXT NOT NULL, PRIMARY KEY(store, review_ref))",
    ),
    (
        "CREATE TABLE imports (execution_id TEXT PRIMARY KEY REFERENCES "
        "runs(execution_id), "
        "fingerprint TEXT NOT NULL, summary TEXT NOT NULL)",
        "CREATE INDEX imports_fingerprint ON imports(fingerprint)",
        "CREATE TABLE run_reviews (execution_id TEXT NOT NULL REFERENCES "
        "runs(execution_id), "
        "store TEXT NOT NULL, review_ref TEXT NOT NULL, content_hash TEXT NOT NULL, "
        "payload TEXT NOT NULL, flags TEXT NOT NULL, current_week INTEGER NOT NULL, "
        "PRIMARY KEY(execution_id,store,review_ref))",
        "CREATE TABLE import_decisions (execution_id TEXT NOT NULL "
        "REFERENCES runs(execution_id), input_index INTEGER NOT NULL, "
        "row_number INTEGER NOT NULL, category TEXT NOT NULL, reason TEXT NOT NULL)",
        "CREATE INDEX run_reviews_week ON run_reviews(execution_id,current_week,store)",
    ),
    (
        "CREATE TABLE analysis_cache (cache_key TEXT PRIMARY KEY, "
        "payload TEXT NOT NULL)",
        "CREATE TABLE analyses (analysis_id TEXT PRIMARY KEY, "
        "execution_id TEXT NOT NULL "
        "REFERENCES runs(execution_id), summary TEXT NOT NULL)",
        "CREATE TABLE assignments (analysis_id TEXT NOT NULL REFERENCES "
        "analyses(analysis_id), store TEXT NOT NULL, review_ref TEXT NOT NULL, "
        "content_hash TEXT NOT NULL, payload TEXT NOT NULL, "
        "PRIMARY KEY(analysis_id,store,review_ref))",
        "CREATE INDEX analyses_run ON analyses(execution_id)",
    ),
    (
        "CREATE TABLE doc_publications (report_key TEXT PRIMARY KEY, "
        "payload_hash TEXT NOT NULL, operation_key TEXT NOT NULL, "
        "state TEXT NOT NULL CHECK(state IN "
        "('PREPARED','IN_FLIGHT','CONFIRMED','UNKNOWN','FAILED')), "
        "outcome TEXT, error_code TEXT)",
    ),
    (
        "CREATE TABLE doc_effects (report_key TEXT NOT NULL, operation TEXT NOT NULL "
        "CHECK(operation IN ('create','replace')), payload_hash TEXT NOT NULL, "
        "operation_key TEXT NOT NULL, request TEXT NOT NULL, state TEXT NOT NULL "
        "CHECK(state IN ('PREPARED','IN_FLIGHT','CONFIRMED','UNKNOWN','FAILED')), "
        "outcome TEXT, error_code TEXT, body_verified INTEGER NOT NULL DEFAULT 0, "
        "PRIMARY KEY(report_key,operation))",
    ),
    (
        "CREATE TABLE gmail_drafts (report_key TEXT PRIMARY KEY, "
        "payload_hash TEXT NOT NULL, "
        "operation_key TEXT NOT NULL, request TEXT NOT NULL, state TEXT NOT NULL "
        "CHECK(state IN ('PREPARED','IN_FLIGHT','CONFIRMED','UNKNOWN','FAILED')), "
        "outcome TEXT, error_code TEXT)",
    ),
    (
        "CREATE TABLE gmail_sends (report_key TEXT PRIMARY KEY, "
        "draft_id TEXT NOT NULL, "
        "payload_hash TEXT NOT NULL, operation_key TEXT NOT NULL, "
        "request TEXT NOT NULL, "
        "state TEXT NOT NULL CHECK(state IN "
        "('PREPARED','IN_FLIGHT','CONFIRMED','UNKNOWN','FAILED')), "
        "outcome TEXT, error_code TEXT)",
    ),
    (
        "CREATE TABLE weekly_workflows (report_key TEXT PRIMARY KEY, "
        "identity TEXT NOT NULL, packages TEXT NOT NULL)",
    ),
    (
        "CREATE TABLE IF NOT EXISTS recovery_guard "
        "(id INTEGER PRIMARY KEY CHECK(id=1), reason TEXT NOT NULL)",
    ),
)


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path, timeout=10)
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.row_factory = sqlite3.Row
        try:
            self._migrate()
        except Exception:
            self.close()
            raise

    def close(self) -> None:
        self.connection.close()

    def recovery_required(self) -> bool:
        return (
            self.connection.execute("SELECT 1 FROM recovery_guard").fetchone()
            is not None
        )

    def require_write_ready(self) -> None:
        if self.recovery_required():
            raise ValueError("RESTORED_STATE_RECONCILIATION_REQUIRED")

    def acknowledge_recovery(self) -> None:
        # Operator acknowledgement after reconciling external history, never automatic.
        with self.connection:
            self.connection.execute("DELETE FROM recovery_guard")

    def weekly_workflow(self, report_key: str) -> dict[str, Any]:
        row = self.connection.execute(
            "SELECT * FROM weekly_workflows WHERE report_key=?", (report_key,)
        ).fetchone()
        if row is None:
            raise ValueError("WORKFLOW_NOT_FOUND")
        return {
            "identity": json.loads(row["identity"]),
            "packages": json.loads(row["packages"]),
        }

    def prepare_workflow(self, report_key: str, identity: dict[str, Any]) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT INTO weekly_workflows VALUES (?, ?, '{}') "
                "ON CONFLICT(report_key) DO NOTHING",
                (report_key, json.dumps(identity, sort_keys=True)),
            )
            if self.weekly_workflow(report_key)["identity"] != identity:
                raise ValueError("WORKFLOW_WEEK_CONFLICT")

    def workflow_package(self, report_key: str, stage: str, path: Path) -> None:
        with self.connection:
            packages = self.weekly_workflow(report_key)["packages"]
            packages[stage] = str(path.resolve())
            self.connection.execute(
                "UPDATE weekly_workflows SET packages=? WHERE report_key=?",
                (json.dumps(packages, sort_keys=True), report_key),
            )

    def _migrate(self) -> None:
        # Serialize schema inspection and updates across processes.
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            version = self.connection.execute("PRAGMA user_version").fetchone()[0]
            if version > len(MIGRATIONS):
                raise ValueError("database schema is newer than this application")
            for index in range(version, len(MIGRATIONS)):
                for sql in MIGRATIONS[index]:
                    self.connection.execute(sql)
                self.connection.execute(f"PRAGMA user_version={index + 1}")
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise

    def create_run(self, run: Run) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT INTO runs VALUES (?, ?, ?, ?)",
                (
                    run.execution_id,
                    run.report_key,
                    run.model_dump_json(),
                    run.status.value,
                ),
            )

    def record_stage(
        self,
        execution_id: str,
        stage: str,
        status: StageStatus,
        duration_seconds: float,
        error_code: str | None = None,
    ) -> None:
        if duration_seconds < 0:
            raise ValueError("negative duration")
        with self.connection:
            self.connection.execute(
                "INSERT INTO stages VALUES (?, ?, ?, ?, ?)",
                (execution_id, stage, status.value, duration_seconds, error_code),
            )
            self.connection.execute(
                "UPDATE runs SET status=? WHERE execution_id=?",
                (status.value, execution_id),
            )

    def inspect(self, execution_id: str) -> dict[str, Any]:
        row = self.connection.execute(
            "SELECT * FROM runs WHERE execution_id=?", (execution_id,)
        ).fetchone()
        if row is None:
            raise ValueError("execution not found")
        run = Run.model_validate_json(row["payload"])
        result = run.model_dump(mode="json")
        result["status"] = row["status"]
        result["stages"] = [
            dict(r)
            for r in self.connection.execute(
                "SELECT stage,status,duration_seconds,error_code FROM stages "
                "WHERE execution_id=? ORDER BY rowid",
                (execution_id,),
            )
        ]
        summary = self.connection.execute(
            "SELECT summary FROM imports WHERE execution_id=?", (execution_id,)
        ).fetchone()
        if summary:
            result["import_summary"] = json.loads(summary[0])
        result["analyses"] = [
            {"analysis_id": r[0], "summary": json.loads(r[1])}
            for r in self.connection.execute(
                "SELECT analysis_id,summary FROM analyses WHERE execution_id=? "
                "ORDER BY rowid DESC LIMIT 10",
                (execution_id,),
            )
        ]
        return result

    def list_runs(self) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self.connection.execute(
                "SELECT execution_id,report_key,status FROM runs "
                "ORDER BY rowid DESC LIMIT 50"
            )
        ]

    def prepare_document(
        self, report_key: str, payload_hash: str, operation_key: str
    ) -> dict[str, Any]:
        self.require_write_ready()
        with self.connection:
            self.connection.execute(
                "INSERT INTO doc_publications "
                "(report_key,payload_hash,operation_key,state) "
                "SELECT ?,?,?,'PREPARED' WHERE NOT EXISTS "
                "(SELECT 1 FROM doc_effects WHERE report_key=?) "
                "ON CONFLICT(report_key) DO NOTHING",
                (report_key, payload_hash, operation_key, report_key),
            )
            row = self.document_publication(report_key)
            if (
                row["payload_hash"] != payload_hash
                or row["operation_key"] != operation_key
            ):
                raise ValueError("DOC_WEEK_CONFLICT")
            return row

    def document_publication(self, report_key: str) -> dict[str, Any]:
        row = self.connection.execute(
            "SELECT * FROM doc_publications WHERE report_key=?", (report_key,)
        ).fetchone()
        if row is None:
            raise ValueError("DOC_INTENT_REQUIRED")
        result = dict(row)
        result["outcome"] = json.loads(row["outcome"]) if row["outcome"] else None
        return result

    def claim_document(self, report_key: str, payload_hash: str) -> None:
        self.require_write_ready()
        with self.connection:
            changed = self.connection.execute(
                "UPDATE doc_publications SET state='IN_FLIGHT' "
                "WHERE report_key=? AND payload_hash=? AND state='PREPARED'",
                (report_key, payload_hash),
            ).rowcount
            if changed != 1:
                raise ValueError("DOC_ALREADY_DISPATCHED_OR_CHANGED")

    def finish_document(
        self,
        report_key: str,
        outcome: dict[str, Any] | None,
        error: str | None = None,
        definitive: bool = False,
    ) -> None:
        with self.connection:
            changed = self.connection.execute(
                "UPDATE doc_publications SET state=?,outcome=?,error_code=? "
                "WHERE report_key=? AND state='IN_FLIGHT'",
                (
                    "CONFIRMED" if outcome else "FAILED" if definitive else "UNKNOWN",
                    json.dumps(outcome) if outcome else None,
                    error,
                    report_key,
                ),
            ).rowcount
            if changed != 1:
                raise ValueError("DOC_DISPATCH_REQUIRED")

    def document_effect(self, report_key: str, operation: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM doc_effects WHERE report_key=? AND operation=?",
            (report_key, operation),
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["request"] = json.loads(row["request"])
        result["outcome"] = json.loads(row["outcome"]) if row["outcome"] else None
        result["body_verified"] = bool(row["body_verified"])
        return result

    def prepare_document_effect(
        self,
        report_key: str,
        operation: str,
        payload_hash: str,
        operation_key: str,
        request: dict[str, Any],
    ) -> dict[str, Any]:
        self.require_write_ready()
        with self.connection:
            self.connection.execute(
                "INSERT INTO doc_effects "
                "(report_key,operation,payload_hash,operation_key,request,state) "
                "SELECT ?,?,?,?,?, 'PREPARED' WHERE NOT EXISTS "
                "(SELECT 1 FROM doc_publications WHERE report_key=?) "
                "ON CONFLICT(report_key,operation) DO NOTHING",
                (
                    report_key,
                    operation,
                    payload_hash,
                    operation_key,
                    json.dumps(request, sort_keys=True),
                    report_key,
                ),
            )
            row = self.document_effect(report_key, operation)
            if row is None:
                raise ValueError("DOC_EXISTING_PUBLICATION")
            if (
                row["payload_hash"] != payload_hash
                or row["operation_key"] != operation_key
                or row["request"] != request
            ):
                raise ValueError("DOC_WEEK_CONFLICT")
            return row

    def claim_document_effect(
        self, report_key: str, operation: str, payload_hash: str
    ) -> None:
        self.require_write_ready()
        with self.connection:
            changed = self.connection.execute(
                "UPDATE doc_effects SET state='IN_FLIGHT' "
                "WHERE report_key=? AND operation=? AND payload_hash=? "
                "AND state='PREPARED'",
                (report_key, operation, payload_hash),
            ).rowcount
            if changed != 1:
                raise ValueError("DOC_ALREADY_DISPATCHED_OR_CHANGED")

    def finish_document_effect(
        self,
        report_key: str,
        operation: str,
        outcome: dict[str, Any] | None,
        error: str | None = None,
        definitive: bool = False,
    ) -> None:
        with self.connection:
            changed = self.connection.execute(
                "UPDATE doc_effects SET state=?,outcome=?,error_code=? "
                "WHERE report_key=? AND operation=? AND state='IN_FLIGHT'",
                (
                    "CONFIRMED" if outcome else "FAILED" if definitive else "UNKNOWN",
                    json.dumps(outcome) if outcome else None,
                    error,
                    report_key,
                    operation,
                ),
            ).rowcount
            if changed != 1:
                raise ValueError("DOC_DISPATCH_REQUIRED")

    def verify_document_effect(self, report_key: str) -> None:
        with self.connection:
            changed = self.connection.execute(
                "UPDATE doc_effects SET body_verified=1 "
                "WHERE report_key=? AND operation='replace' AND state='CONFIRMED'",
                (report_key,),
            ).rowcount
            if changed != 1:
                raise ValueError("DOC_CONFIRMATION_REQUIRED")

    def email_draft(self, report_key: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM gmail_drafts WHERE report_key=?", (report_key,)
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["request"] = json.loads(row["request"])
        result["outcome"] = json.loads(row["outcome"]) if row["outcome"] else None
        return result

    def prepare_email_draft(
        self,
        report_key: str,
        payload_hash: str,
        operation_key: str,
        request: dict[str, Any],
        revise_prepared: bool = False,
    ) -> None:
        self.require_write_ready()
        with self.connection:
            if revise_prepared:
                self.connection.execute(
                    "UPDATE gmail_drafts SET payload_hash=?,operation_key=?,request=? "
                    "WHERE report_key=? AND state='PREPARED'",
                    (
                        payload_hash,
                        operation_key,
                        json.dumps(request, sort_keys=True),
                        report_key,
                    ),
                )
            self.connection.execute(
                "INSERT INTO gmail_drafts "
                "(report_key,payload_hash,operation_key,request,state) "
                "VALUES (?,?,?,?,'PREPARED') ON CONFLICT(report_key) DO NOTHING",
                (
                    report_key,
                    payload_hash,
                    operation_key,
                    json.dumps(request, sort_keys=True),
                ),
            )
            row = self.email_draft(report_key)
            if (
                not row
                or row["payload_hash"] != payload_hash
                or row["operation_key"] != operation_key
                or row["request"] != request
            ):
                raise ValueError("GMAIL_WEEK_CONFLICT")

    def claim_email_draft(self, report_key: str, payload_hash: str) -> None:
        self.require_write_ready()
        with self.connection:
            changed = self.connection.execute(
                "UPDATE gmail_drafts SET state='IN_FLIGHT' "
                "WHERE report_key=? AND payload_hash=? AND state='PREPARED'",
                (report_key, payload_hash),
            ).rowcount
            if changed != 1:
                raise ValueError("GMAIL_ALREADY_DISPATCHED_OR_CHANGED")

    def finish_email_draft(
        self,
        report_key: str,
        outcome: dict[str, Any] | None,
        error: str | None = None,
        definitive: bool = False,
    ) -> None:
        with self.connection:
            changed = self.connection.execute(
                "UPDATE gmail_drafts SET state=?,outcome=?,error_code=? "
                "WHERE report_key=? AND state='IN_FLIGHT'",
                (
                    "CONFIRMED" if outcome else "FAILED" if definitive else "UNKNOWN",
                    json.dumps(outcome) if outcome else None,
                    error,
                    report_key,
                ),
            ).rowcount
            if changed != 1:
                raise ValueError("GMAIL_DISPATCH_REQUIRED")

    def email_send(self, report_key: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM gmail_sends WHERE report_key=?", (report_key,)
        ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["request"] = json.loads(row["request"])
        result["outcome"] = json.loads(row["outcome"]) if row["outcome"] else None
        return result

    def prepare_email_send(
        self,
        report_key: str,
        payload_hash: str,
        operation_key: str,
        request: dict[str, Any],
    ) -> None:
        self.require_write_ready()
        with self.connection:
            self.connection.execute(
                "INSERT INTO gmail_sends "
                "(report_key,draft_id,payload_hash,operation_key,request,state) "
                "VALUES (?,?,?,?,?,'PREPARED') ON CONFLICT(report_key) DO NOTHING",
                (
                    report_key,
                    request["draft_id"],
                    payload_hash,
                    operation_key,
                    json.dumps(request, sort_keys=True),
                ),
            )
            row = self.email_send(report_key)
            if (
                not row
                or row["payload_hash"] != payload_hash
                or row["operation_key"] != operation_key
                or row["request"] != request
            ):
                raise ValueError("GMAIL_SEND_WEEK_CONFLICT")

    def claim_email_send(self, report_key: str, payload_hash: str) -> None:
        self.require_write_ready()
        with self.connection:
            changed = self.connection.execute(
                "UPDATE gmail_sends SET state='IN_FLIGHT' "
                "WHERE report_key=? AND payload_hash=? AND state='PREPARED'",
                (report_key, payload_hash),
            ).rowcount
            if changed != 1:
                raise ValueError("GMAIL_SEND_ALREADY_DISPATCHED_OR_CHANGED")

    def finish_email_send(
        self,
        report_key: str,
        outcome: dict[str, Any] | None,
        error: str | None = None,
        definitive: bool = False,
    ) -> None:
        with self.connection:
            changed = self.connection.execute(
                "UPDATE gmail_sends SET state=?,outcome=?,error_code=? "
                "WHERE report_key=? AND state='IN_FLIGHT'",
                (
                    "CONFIRMED" if outcome else "FAILED" if definitive else "UNKNOWN",
                    json.dumps(outcome) if outcome else None,
                    error,
                    report_key,
                ),
            ).rowcount
            if changed != 1:
                raise ValueError("GMAIL_DISPATCH_REQUIRED")

    def reconcile_email(
        self, report_key: str, operation: str, outcome: dict[str, Any]
    ) -> None:
        table = {"draft": "gmail_drafts", "send": "gmail_sends"}[operation]
        with self.connection:
            changed = self.connection.execute(
                f"UPDATE {table} SET state='CONFIRMED',outcome=?,error_code=NULL "
                "WHERE report_key=? AND state IN ('PREPARED','IN_FLIGHT','UNKNOWN')",
                (json.dumps(outcome), report_key),
            ).rowcount
            if changed != 1:
                row = (
                    self.email_draft(report_key)
                    if operation == "draft"
                    else self.email_send(report_key)
                )
                if not row or row["state"] != "CONFIRMED":
                    raise ValueError("GMAIL_RECONCILIATION_CONFLICT")

    def save_review(self, review: Review) -> None:
        # Phase 2 owns privacy validation and import provenance before this API.
        with self.connection:
            self.connection.execute(
                "INSERT INTO reviews VALUES (?, ?, ?) ON CONFLICT(store,review_ref) "
                "DO UPDATE SET payload=excluded.payload",
                (review.store, review.review_ref, review.model_dump_json()),
            )

    def get_review(self, store: str, reference: str) -> Review | None:
        row = self.connection.execute(
            "SELECT payload FROM reviews WHERE store=? AND review_ref=?",
            (store, reference),
        ).fetchone()
        return Review.model_validate_json(row[0]) if row else None

    def iter_run_reviews(
        self, execution_id: str, current_week: bool = False
    ) -> Iterator[Review]:
        """Read immutable sanitized evidence for a completed import."""
        self.inspect(execution_id)
        query = "SELECT payload FROM run_reviews WHERE execution_id=?"
        if current_week:
            query += " AND current_week=1"
        query += " ORDER BY store,review_ref"
        for row in self.connection.execute(query, (execution_id,)):
            yield Review.model_validate_json(row[0])

    def backup(self, destination: Path) -> None:
        # Never replace an existing recovery point.
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb"):
            pass
        try:
            with sqlite3.connect(destination) as target:
                self.connection.backup(target)
        except Exception:
            destination.unlink()
            raise


def restore(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise ValueError("backup not found")
    with sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True) as backup:
        if backup.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("backup integrity failed")
        if backup.execute("PRAGMA user_version").fetchone()[0] not in range(
            1, len(MIGRATIONS) + 1
        ):
            raise ValueError("unsupported backup schema")
        tables = ["runs", "reviews", "stages"]
        if backup.execute("PRAGMA user_version").fetchone()[0] >= 2:
            tables.extend(["imports", "run_reviews", "import_decisions"])
        if backup.execute("PRAGMA user_version").fetchone()[0] >= 3:
            tables.extend(["analysis_cache", "analyses", "assignments"])
        if backup.execute("PRAGMA user_version").fetchone()[0] >= 4:
            tables.append("doc_publications")
        if backup.execute("PRAGMA user_version").fetchone()[0] >= 5:
            tables.append("doc_effects")
        if backup.execute("PRAGMA user_version").fetchone()[0] >= 6:
            tables.append("gmail_drafts")
        if backup.execute("PRAGMA user_version").fetchone()[0] >= 7:
            tables.append("gmail_sends")
        if backup.execute("PRAGMA user_version").fetchone()[0] >= 8:
            tables.append("weekly_workflows")
        if backup.execute("PRAGMA user_version").fetchone()[0] >= 9:
            tables.append("recovery_guard")
        for table in tables:
            backup.execute(f"SELECT * FROM {table} LIMIT 0")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb"):
            pass
        try:
            with sqlite3.connect(destination) as target:
                backup.backup(target)
                target.execute(
                    "CREATE TABLE IF NOT EXISTS recovery_guard "
                    "(id INTEGER PRIMARY KEY CHECK(id=1), reason TEXT NOT NULL)"
                )
                target.execute(
                    "INSERT OR REPLACE INTO recovery_guard VALUES "
                    "(1, 'RESTORED_STATE_RECONCILIATION_REQUIRED')"
                )
        except Exception:
            destination.unlink()
            raise
