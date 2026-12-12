"""Prepare and explicitly append a validated report to one existing Google Doc."""

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import httpx2 as httpx
from jsonschema import Draft202012Validator
from mcp import ClientSession

from groww_pulse.analysis.contracts import digest
from groww_pulse.config import MCPConnection, Settings
from groww_pulse.integrations.mcp_client import (
    KNOWN_CODES,
    MCPError,
    WorkspacePreflight,
    google_status,
)
from groww_pulse.reporting.export import load_validated_pulse
from groww_pulse.reporting.rendering import render_text
from groww_pulse.storage import Store


def document_id(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc:
        if parsed.scheme != "https" or parsed.netloc != "docs.google.com":
            raise ValueError("DOC_URL_INVALID")
        match = re.fullmatch(r"/document/d/([A-Za-z0-9_-]+)/?(?:[^/]*)?", parsed.path)
        if match is None:
            raise ValueError("DOC_URL_INVALID")
        value = match[1]
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,200}", value):
        raise ValueError("DOC_ID_INVALID")
    return value


def private_write(path: Path, value: str) -> None:
    with path.open("x", encoding="utf-8") as stream:
        path.chmod(0o600)
        stream.write(value)


def prepare_document(
    store: Store,
    settings: Settings,
    source: Path,
    target: str | None = None,
    tab_id: str | None = None,
    separator: str = "none",
    destination: Path | None = None,
) -> dict[str, Any]:
    pulse, checked = load_validated_pulse(store, settings, source)
    if not pulse.eligible_reviews or not pulse.processed_reviews:
        raise ValueError("DOC_NO_DATA")
    if separator not in {"none", "newline", "blank_line"}:
        raise ValueError("DOC_SEPARATOR_INVALID")
    if tab_id is not None and not re.fullmatch(r"[A-Za-z0-9_.-]{1,200}", tab_id):
        raise ValueError("DOC_TAB_INVALID")
    text = render_text(pulse)
    prefix = {"none": "", "newline": "\n", "blank_line": "\n\n"}[separator]
    if len(prefix + text) > 20000:
        raise ValueError("DOC_TEXT_LIMIT")
    report_key = store.inspect(pulse.execution_id)["report_key"]
    target_id = document_id(target) if target else None
    payload: dict[str, Any] = {"text": text, "separator": separator}
    if target_id:
        payload["document_id"] = target_id
    if tab_id:
        payload["tab_id"] = tab_id
    payload_hash = digest(payload)
    operation_key = "m3-doc-" + digest([report_key, payload_hash])
    request = {
        **payload,
        "idempotency_key": operation_key,
        "dry_run": True,
        "confirm_append": False,
    }
    manifest = {
        "version": "doc-append-1",
        "report_key": report_key,
        "canonical_content_hash": checked["content_hash"],
        "payload_hash": payload_hash,
        "operation_key": operation_key,
        "word_count": checked["word_count"],
        "characters_added": len(prefix + text),
        "status": "DOC_PREPARED" if target_id else "DOC_TARGET_REQUIRED",
        "external_writes": False,
    }
    destination = destination or settings.output_dir / "documents" / uuid4().hex
    # A new review package is immutable; no external effect or publication claim here.
    destination.mkdir(parents=True, exist_ok=False, mode=0o700)
    private_write(destination / "pulse.json", pulse.model_dump_json(indent=2) + "\n")
    private_write(destination / "validation.json", json.dumps(checked, indent=2) + "\n")
    private_write(destination / "document.txt", text)
    private_write(
        destination / "append-request.json", json.dumps(request, indent=2) + "\n"
    )
    private_write(destination / "manifest.json", json.dumps(manifest, indent=2) + "\n")
    if target_id:
        store.prepare_document(report_key, payload_hash, operation_key)
    return {**manifest, "package_dir": str(destination), "model_calls": 0}


def load_package(
    store: Store, settings: Settings, package: Path
) -> tuple[dict[str, Any], dict[str, Any]]:
    try:
        return _load_package(store, settings, package)
    except (KeyError, TypeError) as exc:
        raise ValueError("DOC_PACKAGE_INVALID") from exc


def _load_package(
    store: Store, settings: Settings, package: Path
) -> tuple[dict[str, Any], dict[str, Any]]:
    pulse, checked = load_validated_pulse(store, settings, package)
    manifest = json.loads((package / "manifest.json").read_text())
    request = json.loads((package / "append-request.json").read_text())
    if not request.get("document_id"):
        raise ValueError("DOC_TARGET_REQUIRED")
    target = document_id(request["document_id"])
    if manifest["version"] != "doc-append-1" or target != request["document_id"]:
        raise ValueError("DOC_PACKAGE_INVALID")
    payload = {
        key: value
        for key, value in request.items()
        if key not in {"idempotency_key", "dry_run", "confirm_append"}
    }
    prefixes = {"none": "", "newline": "\n", "blank_line": "\n\n"}
    if payload.get("separator") not in prefixes:
        raise ValueError("DOC_SEPARATOR_INVALID")
    if (
        set(payload) - {"document_id", "tab_id", "text", "separator"}
        or request.get("dry_run") is not True
        or request.get("confirm_append") is not False
        or payload["text"] != render_text(pulse)
        or (package / "document.txt").read_text() != render_text(pulse)
        or manifest["canonical_content_hash"] != checked["content_hash"]
        or manifest["word_count"] != checked["word_count"]
        or manifest["characters_added"]
        != len(prefixes[payload["separator"]] + render_text(pulse))
        or manifest["report_key"] != store.inspect(pulse.execution_id)["report_key"]
        or manifest["payload_hash"] != digest(payload)
        or request["idempotency_key"] != manifest["operation_key"]
        or manifest["operation_key"]
        != "m3-doc-" + digest([manifest["report_key"], manifest["payload_hash"]])
    ):
        raise ValueError("DOC_PACKAGE_CHANGED")
    row = store.document_publication(manifest["report_key"])
    if row["payload_hash"] != manifest["payload_hash"]:
        raise ValueError("DOC_WEEK_CONFLICT")
    return manifest, request


class GoogleDocs(WorkspacePreflight):
    """One metadata read and one exact preview/authorized append; no Gmail calls."""

    def __init__(
        self,
        connection: MCPConnection,
        store: Store,
        manifest: dict[str, Any],
        request: dict[str, Any],
        live: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(connection, transport)
        self.store = store
        self.manifest = manifest
        self.request = {**request, "dry_run": not live, "confirm_append": live}
        self.live = live
        self.claimed = False
        self.info_args = {
            key: value
            for key, value in request.items()
            if key in {"document_id", "tab_id"}
        }
        self.allowed_calls = {
            "google_auth_status": {},
            "google_docs_get_document_info": self.info_args,
            "google_docs_append_text": self.request,
        }

    async def run(self, env_file: Path) -> dict[str, Any]:
        row = self.store.document_publication(self.manifest["report_key"])
        if self.live and row["state"] == "CONFIRMED":
            return {
                **row["outcome"],
                "idempotency_replayed": True,
                "external_writes": False,
                "http_requests": 0,
            }
        if self.live and row["state"] in {"IN_FLIGHT", "UNKNOWN"}:
            return {
                "status": "DOC_OUTCOME_UNKNOWN",
                "error": "DOC_RECONCILE_REQUIRED",
                "external_writes": "unconfirmed",
                "http_requests": 0,
            }
        if self.live and row["state"] == "FAILED":
            return {
                "status": "DOC_BLOCKED",
                "error": row["error_code"],
                "external_writes": False,
                "http_requests": 0,
            }
        result = await super().run(env_file)
        result.pop("previews", None)
        result["mode"] = "approved_append" if self.live else "preview_only"
        if "error" in result:
            result["status"] = "DOC_BLOCKED"
            if self.claimed:
                definitive = result["error"] in (
                    KNOWN_CODES - {"OUTCOME_UNKNOWN", "CONFLICT"}
                )
                self.store.finish_document(
                    self.manifest["report_key"], None, result["error"], definitive
                )
                if not definitive:
                    result["status"] = "DOC_OUTCOME_UNKNOWN"
                    result["external_writes"] = "unconfirmed"
            elif (
                self.store.document_publication(self.manifest["report_key"])["state"]
                == "CONFIRMED"
            ):
                saved = self.store.document_publication(self.manifest["report_key"])[
                    "outcome"
                ]
                result.update(saved)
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
        if auth.get("capabilities", {}).get("google_docs") is not True:
            raise MCPError("INSUFFICIENT_SCOPE")
        if self.live and auth.get("dry_run") is not False:
            raise MCPError("DOC_SERVER_DRY_RUN")
        if self.live and auth.get("docs_append_enabled") is not True:
            raise MCPError("APPEND_DISABLED")
        info = await self._call(
            session, "google_docs_get_document_info", self.info_args
        )
        target = self.request["document_id"]
        expected_url = f"https://docs.google.com/document/d/{target}/edit"
        if info.get("status") != "ok" or info.get("document_id") != target:
            raise MCPError("DOC_METADATA_MISMATCH")
        if info.get("document_url") != expected_url:
            raise MCPError("DOC_METADATA_MISMATCH")
        report["document"] = {
            "document_id": target,
            "document_url": expected_url,
            "body_readback": False,
        }
        if self.request.get("tab_id") and not any(
            isinstance(tab, dict) and tab.get("tab_id") == self.request["tab_id"]
            for tab in info.get("tabs", [])
        ):
            raise MCPError("DOC_TAB_MISMATCH")
        if self.live:
            self.store.claim_document(
                self.manifest["report_key"], self.manifest["payload_hash"]
            )
            self.claimed = True
        value = await self._call(session, "google_docs_append_text", self.request)
        if not self.live:
            if value.get("status") != "dry_run":
                report["external_writes"] = "unconfirmed"
                raise MCPError("MCP_UNEXPECTED_LIVE_RESULT")
            if value.get("target_access_checked") is not False:
                raise MCPError("MCP_INVALID_PREVIEW_RESULT")
            report["status"] = "DOC_PREVIEW_READY"
            return
        if (
            value.get("status") != "appended"
            or value.get("document_id") != target
            or value.get("document_url") != expected_url
            or value.get("characters_added") != self.manifest["characters_added"]
        ):
            raise MCPError("DOC_APPEND_UNCONFIRMED")
        outcome = {
            "status": "DOC_APPEND_CONFIRMED",
            "document_url": expected_url,
            "document_id": target,
            "payload_hash": self.manifest["payload_hash"],
            "manual_verification_required": [
                "content",
                "one-page layout",
                "recipient access",
            ],
        }
        self.store.finish_document(self.manifest["report_key"], outcome)
        self.claimed = False
        report.update(outcome)
        report["external_writes"] = True
