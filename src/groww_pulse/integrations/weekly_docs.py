"""Reviewed weekly Doc creation, revision-guarded filling and readback through MCP."""

import json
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
    EXPECTED_TOOLS,
    KNOWN_CODES,
    MCPError,
    WorkspacePreflight,
    google_status,
    public_schema,
    validate_allowed_call,
)
from groww_pulse.reporting.export import load_validated_pulse
from groww_pulse.reporting.rendering import render_text
from groww_pulse.storage import Store

WEEKLY_TOOLS = EXPECTED_TOOLS | {
    "google_docs_create_document",
    "google_docs_read_document",
    "google_docs_replace_text",
}
PACKAGE_FILES = (
    "pulse.json",
    "validation.json",
    "document.txt",
    "create-request.json",
    "manifest.json",
)


def package_values(
    store: Store, settings: Settings, source: Path
) -> tuple[dict[str, Any], dict[str, Any], str]:
    pulse, checked = load_validated_pulse(store, settings, source)
    if not pulse.eligible_reviews or not pulse.processed_reviews:
        raise ValueError("DOC_NO_DATA")
    text = render_text(pulse)
    if len(text) > 20000:
        raise ValueError("DOC_TEXT_LIMIT")
    year, week, _ = pulse.week_start.isocalendar()
    title = f"Groww Weekly Pulse — {year}-W{week:02}"
    report_key = store.inspect(pulse.execution_id)["report_key"]
    package_hash = digest([title, text, checked["content_hash"]])
    key = "m3-create-" + digest([report_key, package_hash])
    manifest = {
        "version": "weekly-doc-1",
        "report_key": report_key,
        "canonical_content_hash": checked["content_hash"],
        "payload_hash": package_hash,
        "operation_key": key,
        "title": title,
        "word_count": checked["word_count"],
    }
    request = {
        "title": title,
        "idempotency_key": key,
        "dry_run": True,
        "confirm_create": False,
    }
    return manifest, request, text


def prepare_weekly_document(
    store: Store, settings: Settings, source: Path, destination: Path | None = None
) -> dict[str, Any]:
    manifest, request, text = package_values(store, settings, source)
    legacy = store.connection.execute(
        "SELECT 1 FROM doc_publications WHERE report_key=?", (manifest["report_key"],)
    ).fetchone()
    if not legacy:
        store.prepare_document_effect(
            manifest["report_key"],
            "create",
            manifest["payload_hash"],
            manifest["operation_key"],
            request,
        )
    destination = destination or settings.output_dir / "weekly-documents" / uuid4().hex
    destination.mkdir(parents=True, exist_ok=False, mode=0o700)
    for name in ("pulse.json", "validation.json"):
        private_write(destination / name, (source / name).read_text())
    private_write(destination / "manifest.json", json.dumps(manifest, indent=2) + "\n")
    private_write(
        destination / "create-request.json", json.dumps(request, indent=2) + "\n"
    )
    private_write(destination / "document.txt", text)
    return {
        **manifest,
        "status": "DOC_EXISTING_PUBLICATION" if legacy else "DOC_CREATE_PREPARED",
        "package_dir": str(destination),
        "external_writes": False,
        "model_calls": 0,
    }


def load_weekly_package(
    store: Store, settings: Settings, package: Path
) -> tuple[dict[str, Any], dict[str, Any], str]:
    expected, request, text = package_values(store, settings, package)
    if (
        json.loads((package / "manifest.json").read_text()) != expected
        or json.loads((package / "create-request.json").read_text()) != request
        or (package / "document.txt").read_text() != text
    ):
        raise ValueError("DOC_PACKAGE_CHANGED")
    row = store.document_effect(expected["report_key"], "create")
    if row and (
        row["payload_hash"] != expected["payload_hash"] or row["request"] != request
    ):
        raise ValueError("DOC_WEEK_CONFLICT")
    return expected, request, text


def load_update_package(
    store: Store, package: Path, manifest: dict[str, Any], text: str
) -> dict[str, Any]:
    request = json.loads((package / "update-request.json").read_text())
    row = store.document_effect(manifest["report_key"], "replace")
    created = store.document_effect(manifest["report_key"], "create")
    if (
        not row
        or not created
        or created["state"] != "CONFIRMED"
        or request != row["request"]
        or request.get("text") != text
        or request.get("document_id") != created["outcome"]["document_id"]
        or request.get("dry_run") is not True
        or request.get("confirm_replace") is not False
    ):
        raise ValueError("DOC_PACKAGE_CHANGED")
    return dict(request)


class WeeklyDocs(WorkspacePreflight):
    """Separate durable effects; never Gmail or automatic publication."""

    def __init__(
        self,
        connection: MCPConnection,
        store: Store,
        manifest: dict[str, Any],
        request: dict[str, Any],
        text: str,
        mode: str = "preview",
        package: Path | None = None,
        output_dir: Path | None = None,
        update_request: dict[str, Any] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(connection, transport)
        if mode not in {
            "preview",
            "create",
            "prepare-update",
            "preview-update",
            "update",
            "verify",
        }:
            raise ValueError("DOC_MODE_INVALID")
        self.store, self.manifest, self.text, self.mode = store, manifest, text, mode
        self.package, self.output_dir = package, output_dir
        self.create_request = {
            **request,
            "dry_run": mode != "create",
            "confirm_create": mode == "create",
        }
        self.update_request = update_request
        self.allowed_calls = {"google_auth_status": {}}
        if mode in {"preview", "create"}:
            self.allowed_calls["google_docs_create_document"] = self.create_request
        self.claimed: str | None = None
        self.schemas: dict[str, dict[str, Any]] = {}

    @property
    def week(self) -> str:
        return str(self.manifest["report_key"])

    def effect(self, operation: str) -> dict[str, Any] | None:
        return self.store.document_effect(self.week, operation)

    async def run(self, env_file: Path) -> dict[str, Any]:
        created = self.effect("create")
        operation = "replace" if self.mode == "update" else "create"
        row = self.effect(operation)
        if created and (
            created["payload_hash"] != self.manifest["payload_hash"]
            or created["request"]
            != {**self.create_request, "dry_run": True, "confirm_create": False}
        ):
            raise ValueError("DOC_WEEK_CONFLICT")
        if self.mode == "update" and row and self.update_request != row["request"]:
            raise ValueError("DOC_PACKAGE_CHANGED")
        if self.mode != "preview":
            if not created:
                return {
                    "status": "DOC_BLOCKED",
                    "error": "DOC_EXISTING_PUBLICATION_OR_INTENT_REQUIRED",
                    "external_writes": False,
                    "http_requests": 0,
                }
            if self.mode in {"create", "update"}:
                if row and row["state"] == "CONFIRMED":
                    return {
                        **row["outcome"],
                        "body_verified": row["body_verified"],
                        "idempotency_replayed": True,
                        "external_writes": False,
                        "http_requests": 0,
                    }
                if not row or row["state"] in {"IN_FLIGHT", "UNKNOWN", "FAILED"}:
                    return {
                        "status": "DOC_BLOCKED",
                        "error": "DOC_RECONCILE_REQUIRED"
                        if row
                        else "DOC_INTENT_REQUIRED",
                        "external_writes": "unconfirmed"
                        if row and row["state"] in {"IN_FLIGHT", "UNKNOWN"}
                        else False,
                        "http_requests": 0,
                    }
            if self.mode != "create" and created["state"] != "CONFIRMED":
                return {
                    "status": "DOC_BLOCKED",
                    "error": "DOC_CREATE_CONFIRMATION_REQUIRED",
                    "external_writes": False,
                    "http_requests": 0,
                }
        result = await super().run(env_file)
        result["mode"] = self.mode
        if "error" in result:
            result["status"] = "DOC_BLOCKED"
            if self.claimed:
                definitive = result["error"] in KNOWN_CODES - {
                    "OUTCOME_UNKNOWN",
                    "CONFLICT",
                }
                self.store.finish_document_effect(
                    self.week, self.claimed, None, result["error"], definitive
                )
                if not definitive:
                    result["status"], result["external_writes"] = (
                        "DOC_OUTCOME_UNKNOWN",
                        "unconfirmed",
                    )
            else:
                saved = self.effect("replace")
                if (
                    saved
                    and saved["state"] == "CONFIRMED"
                    and self.mode in {"update", "verify"}
                ):
                    result.update(saved["outcome"])
                    result["body_verified"] = saved["body_verified"]
                    result["warning"] = result.pop("error")
        return result

    async def call(
        self, session: ClientSession, name: str, args: dict[str, Any]
    ) -> dict[str, Any]:
        self.validate_request(name, args)
        assert self.allowed_calls is not None
        self.allowed_calls[name] = args
        return await self._call(session, name, args)

    def validate_request(self, name: str, args: dict[str, Any]) -> None:
        validate_allowed_call(name, args)
        if any(Draft202012Validator(self.schemas[name]).iter_errors(args)):
            raise MCPError("MCP_SCHEMA_MISMATCH")

    async def _inspect(self, session: ClientSession, report: dict[str, Any]) -> None:
        self.schemas = await self._discover(session, report)
        if not WEEKLY_TOOLS <= self.schemas.keys():
            raise MCPError("MCP_MISSING_TOOLS")
        for name in WEEKLY_TOOLS:
            self._check_references(self.schemas[name])
            Draft202012Validator.check_schema(self.schemas[name])
        report["tool_schemas"] = {
            name: public_schema(self.schemas[name]) for name in WEEKLY_TOOLS
        }
        auth = google_status(await self.call(session, "google_auth_status", {}))
        report["google_auth"] = auth
        if not auth["connected"] or auth.get("validation") != "validated":
            raise MCPError("AUTH_REQUIRED")
        if auth.get("capabilities", {}).get("google_docs") is not True:
            raise MCPError("INSUFFICIENT_SCOPE")
        if self.mode in {"create", "update"}:
            if auth.get("dry_run") is not False:
                raise MCPError("DOC_SERVER_DRY_RUN")
            gate = (
                "docs_create_enabled"
                if self.mode == "create"
                else "docs_replace_enabled"
            )
            if auth.get(gate) is not True:
                raise MCPError(
                    "CREATE_DISABLED" if self.mode == "create" else "REPLACE_DISABLED"
                )
        if self.mode == "preview":
            value = await self.call(
                session, "google_docs_create_document", self.create_request
            )
            self.check_preview(value)
            synthetic = {
                "document_id": "M3_WEEKLY_PREVIEW_ONLY",
                "text": self.text,
                "required_revision_id": "PREVIEW_ONLY",
                "idempotency_key": "m3-preview-" + self.manifest["payload_hash"],
                "dry_run": True,
                "confirm_replace": False,
            }
            self.check_preview(
                await self.call(session, "google_docs_replace_text", synthetic)
            )
            report["previews"] = [
                {"tool": name, "status": "dry_run", "target_access_checked": False}
                for name in ("google_docs_create_document", "google_docs_replace_text")
            ]
            report["status"] = "DOC_WEEKLY_PREVIEW_READY"
            report["existing_publication_protected"] = self.effect("create") is None
            return
        if self.mode == "create":
            row = self.effect("create")
            assert row is not None
            self.validate_request("google_docs_create_document", self.create_request)
            self.store.claim_document_effect(self.week, "create", row["payload_hash"])
            self.claimed = "create"
            value = await self.call(
                session, "google_docs_create_document", self.create_request
            )
            try:
                target = document_id(value.get("document_id", ""))
            except (ValueError, TypeError) as exc:
                raise MCPError("DOC_CREATE_UNCONFIRMED") from exc
            url = f"https://docs.google.com/document/d/{target}/edit"
            if (
                value.get("status") != "created"
                or value.get("document_url") != url
                or value.get("content_written") is not False
            ):
                raise MCPError("DOC_CREATE_UNCONFIRMED")
            outcome = {
                "status": "DOC_CREATE_CONFIRMED",
                "document_id": target,
                "document_url": url,
                "content_written": False,
            }
            self.store.finish_document_effect(self.week, "create", outcome)
            self.claimed = None
            report.update(outcome)
            report["external_writes"] = True
            return
        created = self.effect("create")
        assert created is not None
        target = created["outcome"]["document_id"]
        read_args = {"document_id": target}
        if self.update_request and self.update_request.get("tab_id"):
            read_args["tab_id"] = self.update_request["tab_id"]
        body = await self.call(session, "google_docs_read_document", read_args)
        self.check_body(body, target)
        if read_args.get("tab_id") and body.get("tab_id") != read_args["tab_id"]:
            raise MCPError("DOC_TAB_MISMATCH")
        if self.mode == "prepare-update":
            if body.get("replaceable") is not True:
                raise MCPError("DOC_UNSUPPORTED_BODY")
            revision = body.get("revision_id")
            if not isinstance(revision, str) or not revision or len(revision) > 200:
                raise MCPError("DOC_REVISION_REQUIRED")
            payload = {
                "document_id": target,
                "text": self.text,
                "required_revision_id": revision,
            }
            if body.get("tab_id"):
                payload["tab_id"] = body["tab_id"]
            payload_hash = digest(payload)
            request = {
                **payload,
                "idempotency_key": "m3-replace-" + digest([self.week, payload_hash]),
                "dry_run": True,
                "confirm_replace": False,
            }
            self.store.prepare_document_effect(
                self.week, "replace", payload_hash, request["idempotency_key"], request
            )
            assert self.output_dir is not None and self.package is not None
            destination = self.output_dir / "weekly-doc-updates" / uuid4().hex
            destination.mkdir(parents=True, exist_ok=False, mode=0o700)
            for name in PACKAGE_FILES:
                private_write(destination / name, (self.package / name).read_text())
            private_write(
                destination / "update-request.json",
                json.dumps(request, indent=2) + "\n",
            )
            report.update(
                status="DOC_UPDATE_PREPARED",
                package_dir=str(destination),
                document_id=target,
            )
            return
        if self.mode == "verify":
            row = self.effect("replace")
            if not row or row["state"] != "CONFIRMED":
                raise MCPError("DOC_UPDATE_CONFIRMATION_REQUIRED")
            self.readback(body)
            report.update(row["outcome"])
            report["body_verified"] = True
            return
        assert self.update_request is not None
        request = {
            **self.update_request,
            "dry_run": self.mode != "update",
            "confirm_replace": self.mode == "update",
        }
        if (
            body.get("revision_id") != request["required_revision_id"]
            or body.get("replaceable") is not True
        ):
            raise MCPError("DOC_REVISION_OR_BODY_CHANGED")
        if self.mode == "preview-update":
            self.check_preview(
                await self.call(session, "google_docs_replace_text", request)
            )
            report["status"] = "DOC_UPDATE_PREVIEW_READY"
            return
        row = self.effect("replace")
        assert row is not None
        self.validate_request("google_docs_replace_text", request)
        self.store.claim_document_effect(self.week, "replace", row["payload_hash"])
        self.claimed = "replace"
        value = await self.call(session, "google_docs_replace_text", request)
        if (
            value.get("status") != "replaced"
            or value.get("document_id") != target
            or value.get("document_url") != created["outcome"]["document_url"]
            or value.get("characters_written") != len(self.text)
            or value.get("tab_id") != request.get("tab_id")
        ):
            raise MCPError("DOC_UPDATE_UNCONFIRMED")
        outcome = {
            "status": "DOC_UPDATE_CONFIRMED",
            "document_id": target,
            "document_url": created["outcome"]["document_url"],
            "body_verified": False,
            "manual_verification_required": ["one-page layout", "recipient access"],
        }
        self.store.finish_document_effect(self.week, "replace", outcome)
        self.claimed = None
        report.update(outcome)
        report["external_writes"] = True
        body = await self.call(session, "google_docs_read_document", read_args)
        self.check_body(body, target)
        if read_args.get("tab_id") and body.get("tab_id") != read_args["tab_id"]:
            raise MCPError("DOC_TAB_MISMATCH")
        self.readback(body)
        report["body_verified"] = True

    @staticmethod
    def check_preview(value: dict[str, Any]) -> None:
        if (
            value.get("status") != "dry_run"
            or value.get("target_access_checked") is not False
        ):
            raise MCPError("MCP_INVALID_PREVIEW_RESULT")

    @staticmethod
    def check_body(body: dict[str, Any], target: str) -> None:
        if (
            body.get("status") != "ok"
            or body.get("document_id") != target
            or body.get("document_url")
            != f"https://docs.google.com/document/d/{target}/edit"
            or not isinstance(body.get("text"), str)
            or len(body["text"]) > 40000
        ):
            raise MCPError("DOC_BODY_MISMATCH")

    def readback(self, body: dict[str, Any]) -> None:
        # Google retains its final newline in addition to the exact inserted text.
        if body["text"] != self.text + "\n" or body.get("replaceable") is not True:
            raise MCPError("DOC_READBACK_MISMATCH")
        self.store.verify_document_effect(self.week)
