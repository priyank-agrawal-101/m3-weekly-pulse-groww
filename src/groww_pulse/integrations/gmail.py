"""Prepare a validated pulse email and create only an explicitly reviewed draft."""

import json
import re
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx2 as httpx
from jsonschema import Draft202012Validator
from mcp import ClientSession

from groww_pulse.analysis.contracts import digest
from groww_pulse.config import MCPConnection, Settings
from groww_pulse.integrations.google_docs import document_id, private_write
from groww_pulse.integrations.mcp_client import (
    KNOWN_CODES,
    MCPError,
    WorkspacePreflight,
    google_status,
    public_schema,
)
from groww_pulse.reporting.export import load_validated_pulse
from groww_pulse.reporting.rendering import render_text
from groww_pulse.storage import Store


def recipients(values: list[str]) -> list[str]:
    normalized = []
    for value in values:
        if len(value) > 254 or not re.fullmatch(
            r"[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}",
            value,
        ):
            raise ValueError("GMAIL_RECIPIENT_INVALID")
        local, domain = value.rsplit("@", 1)
        if (
            len(local) > 64
            or local.startswith(".")
            or local.endswith(".")
            or ".." in local
        ):
            raise ValueError("GMAIL_RECIPIENT_INVALID")
        normalized.append(local + "@" + domain.lower())
    if not 1 <= len(normalized) <= 5 or len(set(normalized)) != len(normalized):
        raise ValueError("GMAIL_RECIPIENT_LIMIT_OR_DUPLICATE")
    return normalized


def confirmed_document(
    store: Store, week: str, text: str, content_hash: str, title: str
) -> str:
    legacy = store.connection.execute(
        "SELECT * FROM doc_publications WHERE report_key=?", (week,)
    ).fetchone()
    if legacy:
        if legacy["state"] != "CONFIRMED":
            raise ValueError("GMAIL_DOC_CONFIRMATION_REQUIRED")
        outcome = json.loads(legacy["outcome"])
        target = document_id(outcome["document_id"])
        if legacy["payload_hash"] not in {
            digest({"document_id": target, "text": text, "separator": separator})
            for separator in ["none", "newline", "blank_line"]
        }:
            raise ValueError("GMAIL_DOC_CONTENT_CONFLICT")
    else:
        created, updated = (
            store.document_effect(week, "create"),
            store.document_effect(week, "replace"),
        )
        if (
            not created
            or not updated
            or created["state"] != "CONFIRMED"
            or updated["state"] != "CONFIRMED"
            or not updated["body_verified"]
            or created["payload_hash"] != digest([title, text, content_hash])
            or updated["request"]["text"] != text
        ):
            raise ValueError("GMAIL_DOC_CONFIRMATION_REQUIRED")
        outcome = updated["outcome"]
        target = document_id(outcome["document_id"])
        if target != created["outcome"]["document_id"]:
            raise ValueError("GMAIL_DOC_REFERENCE_INVALID")
    url = f"https://docs.google.com/document/d/{target}/edit"
    if outcome.get("document_url") != url:
        raise ValueError("GMAIL_DOC_REFERENCE_INVALID")
    return url


def email_values(
    store: Store, settings: Settings, source: Path, to: list[str]
) -> tuple[dict[str, Any], dict[str, Any]]:
    pulse, checked = load_validated_pulse(store, settings, source)
    if not pulse.eligible_reviews or not pulse.processed_reviews:
        raise ValueError("GMAIL_NO_DATA")
    text = render_text(pulse)
    week = store.inspect(pulse.execution_id)["report_key"]
    year, number, _ = pulse.week_start.isocalendar()
    label = f"{year}-W{number:02}"
    url = confirmed_document(
        store, week, text, checked["content_hash"], f"Groww Weekly Pulse — {label}"
    )
    payload: dict[str, Any] = {
        "to": recipients(to) if to else ["test@example.com"],
        "subject": f"Groww Weekly Review Pulse — {label}",
        "body": text + "\nGoogle Doc: " + url + "\n",
    }
    if len(payload["subject"].encode()) > 998 or len(payload["body"].encode()) > 100000:
        raise ValueError("GMAIL_PAYLOAD_LIMIT")
    payload_hash = digest(payload)
    key = "m3-draft-" + digest([week, payload_hash])
    manifest = {
        "version": "gmail-draft-1",
        "report_key": week,
        "canonical_content_hash": checked["content_hash"],
        "payload_hash": payload_hash,
        "operation_key": key,
        "recipient_configured": bool(to),
        "document_url": url,
        "word_count": checked["word_count"],
    }
    return manifest, {
        **payload,
        "idempotency_key": key,
        "dry_run": True,
        "confirm_create_draft": False,
    }


def prepare_email(
    store: Store,
    settings: Settings,
    source: Path,
    to: list[str],
    output: Path | None = None,
    revise_prepared: bool = False,
) -> dict[str, Any]:
    manifest, request = email_values(store, settings, source, to)
    if to:
        store.prepare_email_draft(
            manifest["report_key"],
            manifest["payload_hash"],
            manifest["operation_key"],
            request,
            revise_prepared,
        )
    output = output or settings.output_dir / "emails" / uuid4().hex
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    for name in ["pulse.json", "validation.json"]:
        private_write(output / name, (source / name).read_text())
    private_write(output / "manifest.json", json.dumps(manifest, indent=2) + "\n")
    private_write(output / "draft-request.json", json.dumps(request, indent=2) + "\n")
    private_write(
        output / "email.txt",
        "To: "
        + ", ".join(request["to"])
        + "\nSubject: "
        + request["subject"]
        + "\n\n"
        + request["body"],
    )
    return {
        **manifest,
        "status": "GMAIL_DRAFT_PREPARED" if to else "GMAIL_RECIPIENT_REQUIRED",
        "package_dir": str(output),
        "external_writes": False,
        "model_calls": 0,
    }


def load_email(
    store: Store, settings: Settings, package: Path
) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = json.loads((package / "manifest.json").read_text())
    request = json.loads((package / "draft-request.json").read_text())
    to = request.get("to") if manifest.get("recipient_configured") is True else []
    if not isinstance(to, list) or not all(isinstance(value, str) for value in to):
        raise ValueError("GMAIL_PACKAGE_INVALID")
    expected, payload = email_values(store, settings, package, to)
    if (
        manifest != expected
        or request != payload
        or (package / "email.txt").read_text()
        != (
            "To: "
            + ", ".join(payload["to"])
            + "\nSubject: "
            + payload["subject"]
            + "\n\n"
            + payload["body"]
        )
    ):
        raise ValueError("GMAIL_PACKAGE_CHANGED")
    if to:
        row = store.email_draft(manifest["report_key"])
        if (
            not row
            or row["request"] != request
            or row["payload_hash"] != manifest["payload_hash"]
        ):
            raise ValueError("GMAIL_WEEK_CONFLICT")
    return expected, payload


class GmailDraft(WorkspacePreflight):
    def __init__(
        self,
        connection: MCPConnection,
        store: Store,
        manifest: dict[str, Any],
        request: dict[str, Any],
        mode: str = "preview-draft",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(connection, transport)
        if mode not in {"preview-draft", "preview-send", "create-draft"}:
            raise ValueError("GMAIL_MODE_INVALID")
        self.store, self.manifest, self.mode = store, manifest, mode
        self.live = mode == "create-draft"
        self.claimed = False
        self.tool = (
            "gmail_send_email" if mode == "preview-send" else "gmail_create_draft"
        )
        flag = "confirm_send" if mode == "preview-send" else "confirm_create_draft"
        self.request = {
            key: value
            for key, value in request.items()
            if key != "confirm_create_draft"
        }
        self.request.update(dry_run=not self.live, **{flag: self.live})
        if mode == "preview-send":
            self.request["idempotency_key"] = (
                "m3-send-preview-" + manifest["payload_hash"]
            )
        self.allowed_calls = {"google_auth_status": {}, self.tool: self.request}

    async def run(self, env_file: Path) -> dict[str, Any]:
        week = self.manifest["report_key"]
        if self.live:
            row = self.store.email_draft(week)
            if not self.manifest["recipient_configured"] or not row:
                return {
                    "status": "GMAIL_BLOCKED",
                    "error": "GMAIL_RECIPIENT_REQUIRED",
                    "external_writes": False,
                    "http_requests": 0,
                }
            if row["payload_hash"] != self.manifest["payload_hash"]:
                raise ValueError("GMAIL_WEEK_CONFLICT")
            if row["state"] == "CONFIRMED":
                return {
                    **row["outcome"],
                    "idempotency_replayed": True,
                    "external_writes": False,
                    "http_requests": 0,
                }
            if row["state"] != "PREPARED":
                return {
                    "status": "GMAIL_BLOCKED",
                    "error": "GMAIL_RECONCILE_REQUIRED",
                    "external_writes": "unconfirmed"
                    if row["state"] in {"IN_FLIGHT", "UNKNOWN"}
                    else False,
                    "http_requests": 0,
                }
        result = await super().run(env_file)
        result["mode"] = self.mode
        if "error" in result:
            result["status"] = "GMAIL_BLOCKED"
            if self.claimed:
                definitive = result["error"] in KNOWN_CODES - {
                    "OUTCOME_UNKNOWN",
                    "CONFLICT",
                }
                self.store.finish_email_draft(week, None, result["error"], definitive)
                if not definitive:
                    result.update(
                        status="GMAIL_OUTCOME_UNKNOWN", external_writes="unconfirmed"
                    )
            else:
                row = self.store.email_draft(week)
                if self.live and row and row["state"] == "CONFIRMED":
                    result.update(row["outcome"])
                    result["warning"] = result.pop("error")
                    result["external_writes"] = True
        return result

    async def _inspect(self, session: ClientSession, report: dict[str, Any]) -> None:
        schemas = await self._discover(session, report)
        assert self.allowed_calls is not None
        for name, args in self.allowed_calls.items():
            self._check_references(schemas[name])
            Draft202012Validator.check_schema(schemas[name])
            if any(Draft202012Validator(schemas[name]).iter_errors(args)):
                raise MCPError("MCP_SCHEMA_MISMATCH")
        auth = google_status(await self._call(session, "google_auth_status", {}))
        report["google_auth"] = auth
        if not auth["connected"] or auth.get("validation") != "validated":
            raise MCPError("AUTH_REQUIRED")
        if auth.get("capabilities", {}).get(self.tool) is not True:
            raise MCPError("INSUFFICIENT_SCOPE")
        if self.live:
            if auth.get("dry_run") is not False:
                raise MCPError("GMAIL_SERVER_DRY_RUN")
            if auth.get("gmail_draft_enabled") is not True:
                raise MCPError("DRAFT_DISABLED")
            self.store.claim_email_draft(
                self.manifest["report_key"], self.manifest["payload_hash"]
            )
            self.claimed = True
        value = await self._call(session, self.tool, self.request)
        if not self.live:
            if (
                value.get("status") != "dry_run"
                or value.get("target_access_checked") is not False
            ):
                raise MCPError("MCP_INVALID_PREVIEW_RESULT")
            report.update(
                status="GMAIL_SEND_PREVIEW_READY"
                if self.mode == "preview-send"
                else "GMAIL_DRAFT_PREVIEW_READY",
                draft_created=False,
                email_sent=False,
            )
            report["previews"] = [
                {"tool": self.tool, "status": "dry_run", "target_access_checked": False}
            ]
            return
        if (
            value.get("status") != "draft_created"
            or not isinstance(value.get("draft_id"), str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", value["draft_id"])
        ):
            raise MCPError("GMAIL_DRAFT_UNCONFIRMED")
        outcome = {
            "status": "GMAIL_DRAFT_CONFIRMED",
            "draft_id": value["draft_id"],
            "document_url": self.manifest["document_url"],
            "draft_created": True,
            "email_sent": False,
        }
        self.store.finish_email_draft(self.manifest["report_key"], outcome)
        self.claimed = False
        report.update(outcome)
        report["external_writes"] = True


def server_payload_hash(payload: dict[str, Any]) -> str:
    """Match the server's documented compact, sorted JSON hash (not M3's digest)."""
    import hashlib

    return hashlib.sha256(
        json.dumps(
            payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def normalized_email(request: dict[str, Any]) -> dict[str, Any]:
    return {
        "to": request["to"],
        "cc": [],
        "bcc": [],
        "subject": request["subject"],
        "body": request["body"],
    }


def saved_send_request(
    store: Store,
    manifest: dict[str, Any],
    request: dict[str, Any],
    preview: bool = False,
) -> dict[str, Any]:
    draft = store.email_draft(manifest["report_key"])
    if not draft or draft["state"] != "CONFIRMED":
        if not preview:
            raise ValueError("GMAIL_DRAFT_CONFIRMATION_REQUIRED")
        target = "M3_PREVIEW_ONLY"
    else:
        target = draft["outcome"]["draft_id"]
    payload = {key: request[key] for key in ("to", "subject", "body")}
    payload["draft_id"] = target
    key = "m3-send-draft-" + digest(
        [manifest["report_key"], manifest["payload_hash"], target]
    )
    return {**payload, "idempotency_key": key, "dry_run": True, "confirm_send": False}


def prepare_saved_send(
    store: Store, settings: Settings, package: Path
) -> dict[str, Any]:
    manifest, request = load_email(store, settings, package)
    send = saved_send_request(store, manifest, request)
    payload_hash = digest(
        {
            key: value
            for key, value in send.items()
            if key not in {"dry_run", "confirm_send", "idempotency_key"}
        }
    )
    store.prepare_email_send(
        manifest["report_key"], payload_hash, send["idempotency_key"], send
    )
    output = settings.output_dir / "saved-draft-sends" / uuid4().hex
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    for name in (
        "pulse.json",
        "validation.json",
        "manifest.json",
        "draft-request.json",
        "email.txt",
    ):
        private_write(output / name, (package / name).read_text())
    private_write(output / "send-request.json", json.dumps(send, indent=2) + "\n")
    return {
        "status": "GMAIL_SAVED_SEND_PREPARED",
        "package_dir": str(output),
        "draft_id": send["draft_id"],
        "external_writes": False,
        "email_sent": False,
    }


def load_saved_send(
    store: Store, manifest: dict[str, Any], request: dict[str, Any], package: Path
) -> dict[str, Any]:
    send = json.loads((package / "send-request.json").read_text())
    row = store.email_send(manifest["report_key"])
    if (
        not row
        or send != saved_send_request(store, manifest, request)
        or send != row["request"]
    ):
        raise ValueError("GMAIL_SEND_PACKAGE_CHANGED")
    return dict(send)


class SavedDraftSend(WorkspacePreflight):
    """Only saved-draft sends, and read-only reconciliation of exact operation keys."""

    def __init__(
        self,
        connection: MCPConnection,
        store: Store,
        manifest: dict[str, Any],
        request: dict[str, Any],
        mode: str = "preview",
        send_request: dict[str, Any] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(connection, transport)
        if mode not in {"preview", "send", "status-draft", "status-send"}:
            raise ValueError("GMAIL_MODE_INVALID")
        self.store, self.manifest, self.request, self.mode = (
            store,
            manifest,
            request,
            mode,
        )
        self.claimed = False
        self.send_request = send_request or saved_send_request(
            store, manifest, request, preview=True
        )
        self.send_request = {
            **self.send_request,
            "dry_run": mode != "send",
            "confirm_send": mode == "send",
        }
        self.allowed_calls = {"google_auth_status": {}}
        self.operation = "draft" if mode == "status-draft" else "send"
        self.status_args: dict[str, Any] = {}
        if mode.startswith("status"):
            row = (
                store.email_draft(self.week)
                if self.operation == "draft"
                else store.email_send(self.week)
            )
            if row:
                self.status_args = {
                    "tool": "gmail_create_draft"
                    if self.operation == "draft"
                    else "gmail_send_draft",
                    "idempotency_key": row["operation_key"],
                }
                self.allowed_calls["gmail_get_operation_status"] = self.status_args
        else:
            self.allowed_calls["gmail_send_draft"] = self.send_request

    @property
    def week(self) -> str:
        return str(self.manifest["report_key"])

    async def run(self, env_file: Path) -> dict[str, Any]:
        row = self.store.email_send(self.week)
        if self.mode == "send":
            if (
                not row
                or {**self.send_request, "dry_run": True, "confirm_send": False}
                != row["request"]
            ):
                return {
                    "status": "GMAIL_BLOCKED",
                    "error": "GMAIL_SEND_INTENT_REQUIRED",
                    "external_writes": False,
                    "http_requests": 0,
                }
            if row["state"] == "CONFIRMED":
                return {
                    **row["outcome"],
                    "idempotency_replayed": True,
                    "external_writes": False,
                    "http_requests": 0,
                }
            if row["state"] != "PREPARED":
                return {
                    "status": "GMAIL_OUTCOME_UNKNOWN"
                    if row["state"] in {"IN_FLIGHT", "UNKNOWN"}
                    else "GMAIL_BLOCKED",
                    "error": "GMAIL_RECONCILE_REQUIRED",
                    "external_writes": "unconfirmed"
                    if row["state"] in {"IN_FLIGHT", "UNKNOWN"}
                    else False,
                    "http_requests": 0,
                }
        if self.mode.startswith("status") and not self.status_args:
            return {
                "status": "GMAIL_BLOCKED",
                "error": "GMAIL_INTENT_REQUIRED",
                "external_writes": False,
                "http_requests": 0,
            }
        result = await super().run(env_file)
        result["mode"] = self.mode
        if "error" in result:
            result["status"] = "GMAIL_BLOCKED"
            if self.claimed:
                definitive = result["error"] in KNOWN_CODES - {
                    "OUTCOME_UNKNOWN",
                    "CONFLICT",
                }
                self.store.finish_email_send(
                    self.week, None, result["error"], definitive
                )
                if not definitive:
                    result.update(
                        status="GMAIL_OUTCOME_UNKNOWN", external_writes="unconfirmed"
                    )
            elif self.mode == "send":
                saved = self.store.email_send(self.week)
                if saved and saved["state"] == "CONFIRMED":
                    result.update(saved["outcome"])
                    result["warning"] = result.pop("error")
        return result

    async def _inspect(self, session: ClientSession, report: dict[str, Any]) -> None:
        schemas = await self._discover(session, report)
        expected = {"gmail_send_draft", "gmail_get_operation_status"}
        if not expected <= schemas.keys():
            raise MCPError("MCP_MISSING_TOOLS")
        report["tool_schemas"].update(
            {name: public_schema(schemas[name]) for name in expected}
        )
        assert self.allowed_calls is not None
        for name, args in self.allowed_calls.items():
            self._check_references(schemas[name])
            Draft202012Validator.check_schema(schemas[name])
            if any(Draft202012Validator(schemas[name]).iter_errors(args)):
                raise MCPError("MCP_SCHEMA_MISMATCH")
        auth = google_status(await self._call(session, "google_auth_status", {}))
        report["google_auth"] = auth
        if not auth["connected"] or auth.get("validation") != "validated":
            raise MCPError("AUTH_REQUIRED")
        if self.mode.startswith("status"):
            value = await self._call(
                session, "gmail_get_operation_status", self.status_args
            )
            self.reconcile(value, report)
            return
        if auth.get("capabilities", {}).get("gmail_send_draft") is not True:
            raise MCPError("INSUFFICIENT_SCOPE")
        if self.mode == "send":
            if auth.get("dry_run") is not False:
                raise MCPError("GMAIL_SERVER_DRY_RUN")
            if auth.get("gmail_send_enabled") is not True:
                raise MCPError("SEND_DISABLED")
            row = self.store.email_send(self.week)
            assert row is not None
            self.store.claim_email_send(self.week, row["payload_hash"])
            self.claimed = True
        value = await self._call(session, "gmail_send_draft", self.send_request)
        if self.mode == "preview":
            if (
                value.get("status") != "dry_run"
                or value.get("target_access_checked") is not False
            ):
                raise MCPError("MCP_INVALID_PREVIEW_RESULT")
            report.update(
                status="GMAIL_SAVED_SEND_PREVIEW_READY",
                email_sent=False,
                recorded_draft_checked=False,
                previews=[{"tool": "gmail_send_draft", "status": "dry_run"}],
            )
            return
        outcome = self.sent_outcome(value)
        self.store.finish_email_send(self.week, outcome)
        self.claimed = False
        report.update(outcome)
        report["external_writes"] = True

    def sent_outcome(self, value: dict[str, Any]) -> dict[str, Any]:
        if (
            value.get("status") != "sent"
            or value.get("sent_saved_draft") is not True
            or value.get("draft_id") != self.send_request["draft_id"]
            or not isinstance(value.get("message_id"), str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", value["message_id"])
        ):
            raise MCPError("GMAIL_SEND_UNCONFIRMED")
        return {
            "status": "GMAIL_SENT_CONFIRMED",
            "draft_id": value["draft_id"],
            "message_id": value["message_id"],
            "sent_saved_draft": True,
            "email_sent": True,
            "document_url": self.manifest["document_url"],
        }

    def reconcile(self, value: dict[str, Any], report: dict[str, Any]) -> None:
        state = value.get("operation_state")
        if value.get("status") != "ok" or state not in {
            "not_found",
            "claimed",
            "dispatching",
            "uncertain",
            "failed",
            "succeeded",
        }:
            raise MCPError("GMAIL_STATUS_INVALID")
        report.update(
            operation_state=state,
            status="GMAIL_RECONCILE_REQUIRED",
            email_sent="unconfirmed"
            if self.operation == "send"
            and state in {"not_found", "dispatching", "uncertain"}
            else False,
        )
        if state != "succeeded":
            local = (
                self.store.email_draft(self.week)
                if self.operation == "draft"
                else self.store.email_send(self.week)
            )
            if local and local["state"] == "CONFIRMED":
                report.update(local["outcome"])
                report["warning"] = "GMAIL_REMOTE_STATUS_UNRESOLVED"
            return  # Missing/uncertain remote history never permits another send.
        expected = normalized_email(self.request)
        if self.operation == "send":
            row = self.store.email_send(self.week)
            assert row is not None
            expected = {"draft_id": row["draft_id"], "email": expected}
        if value.get("payload_hash") != server_payload_hash(expected):
            raise MCPError("GMAIL_STATUS_PAYLOAD_MISMATCH")
        if self.operation == "draft":
            if not isinstance(value.get("draft_id"), str) or not re.fullmatch(
                r"[A-Za-z0-9_-]{1,200}", value["draft_id"]
            ):
                raise MCPError("GMAIL_DRAFT_UNCONFIRMED")
            row = self.store.email_draft(self.week)
            if (
                row
                and row["state"] == "CONFIRMED"
                and row["outcome"]["draft_id"] != value["draft_id"]
            ):
                raise MCPError("GMAIL_STATUS_REFERENCE_MISMATCH")
            outcome = {
                "status": "GMAIL_DRAFT_CONFIRMED",
                "draft_id": value["draft_id"],
                "document_url": self.manifest["document_url"],
                "draft_created": True,
                "email_sent": False,
            }
        else:
            outcome = self.sent_outcome({**value, "status": "sent"})
        self.store.reconcile_email(self.week, self.operation, outcome)
        report.update(outcome)
        report["reconciled"] = True
