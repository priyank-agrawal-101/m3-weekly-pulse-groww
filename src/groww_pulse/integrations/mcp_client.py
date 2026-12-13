"""Official SDK transport and a preview-only Google Workspace preflight."""

import json
import logging
import os
import re
import time
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import anyio
import httpx2 as httpx
from jsonschema import Draft202012Validator
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client

from groww_pulse.config import MCPConnection

PREVIEWS: dict[str, dict[str, Any]] = {
    "google_docs_append_text": {
        "document_id": "M3_PREFLIGHT_PREVIEW_ONLY",
        "text": "M3 connection preview. No document is changed.",
        "separator": "none",
        "dry_run": True,
        "confirm_append": False,
    },
    "gmail_create_draft": {
        "to": ["test@example.com"],
        "subject": "M3 MCP preflight",
        "body": "Connection preview only. No draft or email is created.",
        "dry_run": True,
        "confirm_create_draft": False,
    },
    "gmail_send_email": {
        "to": ["test@example.com"],
        "subject": "M3 MCP preflight",
        "body": "Connection preview only. No draft or email is created.",
        "dry_run": True,
        "confirm_send": False,
    },
}
EXPECTED_TOOLS = frozenset(
    ["google_auth_status", "google_docs_get_document_info", *PREVIEWS]
)
KNOWN_CODES = frozenset(
    {
        "AUTH_REQUIRED",
        "AUTH_EXPIRED",
        "INSUFFICIENT_SCOPE",
        "PERMISSION_DENIED",
        "SEND_DISABLED",
        "DRAFT_DISABLED",
        "APPEND_DISABLED",
        "CREATE_DISABLED",
        "REPLACE_DISABLED",
        "POLICY_DENIED",
        "CONFIRMATION_REQUIRED",
        "CONFLICT",
        "RATE_LIMITED",
        "OUTCOME_UNKNOWN",
        "INVALID_ARGUMENT",
        "UNAUTHORIZED",
        "CLIENT_DENIED",
    }
)
GOOGLE_SCOPES = frozenset(
    f"https://www.googleapis.com/auth/{scope}"
    for scope in ("documents", "gmail.send", "gmail.compose")
)


class MCPError(Exception):
    """Only constant, safe error codes leave the connector boundary."""


def load_backend_token(path: Path, name: str) -> str:
    value = os.environ.get(name)
    if value is None and path.exists():
        with path.open("rb") as stream:
            content = stream.read(65537)
        if len(content) > 65536:
            raise MCPError("MCP_ENV_TOO_LARGE")
        for line in content.decode().splitlines():
            key, separator, candidate = (
                line.strip().removeprefix("export ").partition("=")
            )
            if separator and key.strip() == name:
                value = candidate.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
    if not value:
        raise MCPError("MCP_TOKEN_MISSING")
    if not re.fullmatch(r"[A-Za-z0-9._~+/=-]{1,8192}", value):
        raise MCPError("MCP_TOKEN_INVALID")
    return value


@contextmanager
def quiet_sdk_logs() -> Iterator[None]:
    """Third-party exceptions may echo response bodies or request headers."""
    saved = []
    for name in ("mcp", "httpx2", "httpcore2"):
        logger = logging.getLogger(name)
        saved.append((logger, logger.handlers[:], logger.propagate))
        logger.handlers = [logging.NullHandler()]
        logger.propagate = False
    try:
        yield
    finally:
        for logger, handlers, propagate in saved:
            logger.handlers = handlers
            logger.propagate = propagate


class LimitedStream(httpx.AsyncByteStream):
    def __init__(
        self, stream: httpx.AsyncByteStream, limit: int, failed: Callable[[str], None]
    ) -> None:
        self.stream = stream
        self.limit = limit
        self.failed = failed

    async def __aiter__(self) -> AsyncIterator[bytes]:
        size = 0
        async for chunk in self.stream:
            size += len(chunk)
            if size > self.limit:
                self.failed("MCP_RESPONSE_TOO_LARGE")
                raise MCPError("MCP_RESPONSE_TOO_LARGE")
            yield chunk

    async def aclose(self) -> None:
        await self.stream.aclose()


def validate_allowed_call(name: Any, args: Any) -> None:
    """Guard each exact coordinator payload, including dynamic Doc calls."""
    if not isinstance(args, dict):
        raise MCPError("MCP_PREVIEW_ONLY")
    if name == "google_auth_status" and args == {}:
        return
    if name in {"google_docs_get_document_info", "google_docs_read_document"} and (
        set(args) <= {"document_id", "tab_id"}
        and isinstance(args.get("document_id"), str)
    ):
        return
    if name in PREVIEWS and args == PREVIEWS[name]:
        return
    if name == "gmail_get_operation_status":
        if (
            set(args) == {"tool", "idempotency_key"}
            and args.get("tool") in {"gmail_create_draft", "gmail_send_draft"}
            and isinstance(args.get("idempotency_key"), str)
            and args["idempotency_key"]
        ):
            return
        raise MCPError("MCP_PREVIEW_ONLY")
    if name == "gmail_send_draft":
        if set(args) <= {
            "draft_id",
            "to",
            "subject",
            "body",
            "idempotency_key",
            "dry_run",
            "confirm_send",
        }:
            if args.get("dry_run") is True and args.get("confirm_send") is False:
                return
            if (
                args.get("dry_run") is False
                and args.get("confirm_send") is True
                and isinstance(args.get("draft_id"), str)
                and args["draft_id"]
                and isinstance(args.get("idempotency_key"), str)
                and args["idempotency_key"]
            ):
                return
        raise MCPError("MCP_PREVIEW_ONLY")
    if name in {"gmail_create_draft", "gmail_send_email"}:
        email_confirmation = (
            "confirm_create_draft" if name == "gmail_create_draft" else "confirm_send"
        )
        if set(args) <= {
            "to",
            "subject",
            "body",
            "idempotency_key",
            "dry_run",
            email_confirmation,
        }:
            if args.get("dry_run") is True and args.get(email_confirmation) is False:
                return
            if (
                name == "gmail_create_draft"
                and args.get("dry_run") is False
                and args.get(email_confirmation) is True
                and isinstance(args.get("idempotency_key"), str)
                and args["idempotency_key"]
            ):
                return
        raise MCPError("MCP_PREVIEW_ONLY")
    confirmation = {
        "google_docs_append_text": "confirm_append",
        "google_docs_create_document": "confirm_create",
        "google_docs_replace_text": "confirm_replace",
    }.get(name)
    fields = {
        "google_docs_append_text": {"document_id", "tab_id", "text", "separator"},
        "google_docs_create_document": {"title"},
        "google_docs_replace_text": {
            "document_id",
            "tab_id",
            "text",
            "required_revision_id",
        },
    }.get(name, set())
    if confirmation and set(args) <= fields | {
        confirmation,
        "dry_run",
        "idempotency_key",
    }:
        if args.get("dry_run") is True and args.get(confirmation) is False:
            return
        if (
            args.get("dry_run") is False
            and args.get(confirmation) is True
            and isinstance(args.get("idempotency_key"), str)
            and args["idempotency_key"]
        ):
            return
    raise MCPError("MCP_PREVIEW_ONLY")


class PreviewTransport(httpx.AsyncBaseTransport):
    """Enforce byte/call limits and preview policy before any HTTP dispatch."""

    def __init__(
        self,
        settings: MCPConnection,
        delegate: httpx.AsyncBaseTransport,
        allowed_calls: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        self.settings = settings
        self.delegate = delegate
        self.requests = 0
        self.failure: str | None = None
        self.allowed_calls = allowed_calls or {"google_auth_status": {}, **PREVIEWS}
        for name, args in self.allowed_calls.items():
            validate_allowed_call(name, args)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        try:
            if str(request.url) != self.settings.endpoint:
                raise MCPError("MCP_REDIRECT_BLOCKED")
            self.requests += 1
            if self.requests > self.settings.max_http_requests:
                raise MCPError("MCP_REQUEST_LIMIT")
            if request.method == "POST":
                body = await request.aread()
                if len(body) > self.settings.max_request_bytes:
                    raise MCPError("MCP_REQUEST_TOO_LARGE")
                payload = json.loads(body)
                method = payload.get("method")
                if method == "tools/call":
                    params = payload.get("params", {})
                    name, args = params.get("name"), params.get("arguments", {})
                    validate_allowed_call(name, args)
                    if (
                        name not in self.allowed_calls
                        or args != self.allowed_calls[name]
                    ):
                        raise MCPError("MCP_PREVIEW_ONLY")
                elif method not in {
                    "initialize",
                    "notifications/initialized",
                    "tools/list",
                    "ping",
                    "notifications/cancelled",
                }:
                    raise MCPError("MCP_METHOD_BLOCKED")
            elif request.method != "GET":
                raise MCPError("MCP_METHOD_BLOCKED")
            response = await self.delegate.handle_async_request(request)
            if response.status_code >= 300:
                await response.aclose()
                code = {
                    401: "MCP_UNAUTHORIZED",
                    403: "MCP_FORBIDDEN",
                    429: "MCP_RATE_LIMITED",
                }.get(response.status_code, "MCP_HTTP_ERROR")
                if 300 <= response.status_code < 400:
                    code = "MCP_REDIRECT_BLOCKED"
                raise MCPError(code)
            if response.headers.get("content-encoding", "identity") != "identity":
                await response.aclose()
                raise MCPError("MCP_RESPONSE_ENCODING_BLOCKED")
            content_length = response.headers.get("content-length")
            if (
                content_length
                and int(content_length) > self.settings.max_response_bytes
            ):
                await response.aclose()
                raise MCPError("MCP_RESPONSE_TOO_LARGE")
            if not isinstance(response.stream, httpx.AsyncByteStream):
                raise MCPError("MCP_INVALID_STREAM")
            response.stream = LimitedStream(
                response.stream, self.settings.max_response_bytes, self._failed
            )
            return response
        except MCPError as exc:
            self.failure = str(exc)
            raise
        except httpx.TimeoutException:
            self.failure = "MCP_TIMEOUT"
            raise
        except httpx.TransportError:
            self.failure = "MCP_CONNECTION_FAILED"
            raise

    def _failed(self, code: str) -> None:
        self.failure = code

    async def aclose(self) -> None:
        await self.delegate.aclose()


def normalize_result(result: types.CallToolResult, limit: int) -> dict[str, Any]:
    if len(result.model_dump_json().encode()) > limit:
        raise MCPError("MCP_RESPONSE_TOO_LARGE")
    text_results = [
        json.loads(block.text) for block in result.content if block.type == "text"
    ]
    value = result.structured_content
    if value is None:
        if len(text_results) != 1 or not isinstance(text_results[0], dict):
            raise MCPError("MCP_INVALID_RESULT")
        value = text_results[0]
    if not isinstance(value, dict):
        raise MCPError("MCP_INVALID_RESULT")
    if text_results and any(item != value for item in text_results):
        raise MCPError("MCP_RESULT_CONFLICT")
    if result.is_error or value.get("status") == "error":
        code = value.get("code")
        raise MCPError(code if code in KNOWN_CODES else "MCP_TOOL_FAILED")
    return dict(value)


def public_schema(value: Any) -> Any:
    """Capture structure without server descriptions, examples or default values."""
    if isinstance(value, list):
        return [public_schema(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {}
    for key, item in value.items():
        if key in {"properties", "$defs", "definitions"} and isinstance(item, dict):
            result[key] = {name: public_schema(schema) for name, schema in item.items()}
        elif key in {
            "type",
            "required",
            "additionalProperties",
            "items",
            "anyOf",
            "allOf",
            "oneOf",
            "$ref",
            "minLength",
            "maxLength",
            "minItems",
            "maxItems",
            "minimum",
            "maximum",
            "enum",
            "const",
            "pattern",
        }:
            result[key] = public_schema(item)
    return result


def google_status(value: dict[str, Any]) -> dict[str, Any]:
    if value.get("status") != "ok" or type(value.get("connected")) is not bool:
        raise MCPError("MCP_INVALID_AUTH_RESULT")
    safe: dict[str, Any] = {"connected": value["connected"]}
    if value.get("validation") in {"validated", "not_connected", "unavailable"}:
        safe["validation"] = value["validation"]
    for key in (
        "gmail_draft_enabled",
        "gmail_send_enabled",
        "docs_append_enabled",
        "docs_create_enabled",
        "docs_replace_enabled",
        "dry_run",
    ):
        if type(value.get(key)) is bool:
            safe[key] = value[key]
    for key in ("granted_scopes", "missing_scopes"):
        scopes = value.get(key, [])
        if not isinstance(scopes, list):
            raise MCPError("MCP_INVALID_AUTH_RESULT")
        safe[key] = [scope for scope in scopes if scope in GOOGLE_SCOPES]
    capabilities = value.get("capabilities", {})
    if isinstance(capabilities, dict):
        safe["capabilities"] = {
            name: capabilities[name]
            for name in (
                "gmail_create_draft",
                "gmail_send_email",
                "gmail_send_draft",
                "google_docs",
            )
            if type(capabilities.get(name)) is bool
        }
    if value.get("code") in KNOWN_CODES:
        safe["code"] = value["code"]
    return safe


class WorkspacePreflight:
    def __init__(
        self, settings: MCPConnection, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.settings = settings
        self.transport = transport
        self.allowed_calls: dict[str, dict[str, Any]] | None = None

    async def run(self, env_file: Path) -> dict[str, Any]:
        report: dict[str, Any] = {
            "status": "MCP_PREFLIGHT_BLOCKED",
            "mode": "preview_only",
            "external_writes": False,
            "previews": [],
        }
        started = time.monotonic()
        boundary: PreviewTransport | None = None
        token = ""
        try:
            token = load_backend_token(env_file, self.settings.token_env)
            boundary = PreviewTransport(
                self.settings,
                self.transport or httpx.AsyncHTTPTransport(retries=0, trust_env=False),
                self.allowed_calls,
            )
            with quiet_sdk_logs(), anyio.fail_after(self.settings.run_timeout_seconds):
                async with httpx.AsyncClient(
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Accept-Encoding": "identity",
                    },
                    transport=boundary,
                    trust_env=False,
                    timeout=self.settings.timeout_seconds,
                ) as http_client:
                    async with streamable_http_client(
                        self.settings.endpoint,
                        http_client=http_client,
                        terminate_on_close=False,
                        max_sse_event_size=self.settings.max_response_bytes,
                    ) as (read, write):
                        async with ClientSession(
                            read,
                            write,
                            read_timeout_seconds=self.settings.timeout_seconds,
                            client_info=types.Implementation(
                                name="groww-pulse-preflight", version="0.6.0"
                            ),
                        ) as session:
                            await self._inspect(session, report)
        except Exception as exc:
            # No raw provider/SDK error, response body or bearer token is emitted.
            report["status"] = "MCP_PREFLIGHT_BLOCKED"
            report["error"] = self._safe_error(exc, boundary)
        report["duration_seconds"] = round(time.monotonic() - started, 3)
        report["http_requests"] = boundary.requests if boundary else 0
        # Defense against a server echoing credentials in schema/metadata fields.
        encoded = json.dumps(report)
        return json.loads(encoded.replace(token, "[REDACTED]")) if token else report

    @staticmethod
    def _safe_error(exc: Exception, boundary: PreviewTransport | None) -> str:
        if boundary is not None and boundary.failure:
            return boundary.failure
        if isinstance(exc, MCPError):
            return str(exc)
        if isinstance(exc, TimeoutError | httpx.TimeoutException):
            return "MCP_TIMEOUT"
        if isinstance(exc, httpx.TransportError):
            return "MCP_CONNECTION_FAILED"
        if isinstance(exc, BaseExceptionGroup):
            for child in exc.exceptions:
                if isinstance(child, Exception):
                    code = WorkspacePreflight._safe_error(child, boundary)
                    if code != "MCP_PROTOCOL_ERROR":
                        return code
        return "MCP_PROTOCOL_ERROR"

    async def _discover(
        self, session: ClientSession, report: dict[str, Any]
    ) -> dict[str, dict[str, Any]]:
        initialized = await session.initialize()
        report["server"] = {
            "name": initialized.server_info.name,
            "version": initialized.server_info.version,
            "protocol_version": initialized.protocol_version,
        }
        schemas: dict[str, dict[str, Any]] = {}
        cursor = None
        seen_cursors = set()
        for _ in range(self.settings.max_list_pages):
            page = await session.list_tools(
                params=types.PaginatedRequestParams(cursor=cursor) if cursor else None
            )
            for tool in page.tools:
                if tool.name in schemas:
                    raise MCPError("MCP_DUPLICATE_TOOL")
                schemas[tool.name] = tool.input_schema
            if len(schemas) > self.settings.max_tools:
                raise MCPError("MCP_TOOL_LIMIT")
            cursor = page.next_cursor
            if not cursor:
                break
            if cursor in seen_cursors:
                raise MCPError("MCP_CURSOR_LOOP")
            seen_cursors.add(cursor)
        else:
            raise MCPError("MCP_PAGE_LIMIT")
        report["tool_schemas"] = {
            name: public_schema(schema)
            for name, schema in schemas.items()
            if name in EXPECTED_TOOLS
        }
        report["tool_count"] = len(schemas)
        missing = sorted(EXPECTED_TOOLS - schemas.keys())
        if missing:
            report["missing_tools"] = missing
            raise MCPError("MCP_MISSING_TOOLS")
        return schemas

    async def _inspect(self, session: ClientSession, report: dict[str, Any]) -> None:
        schemas = await self._discover(session, report)
        # Validate every planned argument set before making the first tool call.
        for name, args in {"google_auth_status": {}, **PREVIEWS}.items():
            self._check_references(schemas[name])
            Draft202012Validator.check_schema(schemas[name])
            if any(Draft202012Validator(schemas[name]).iter_errors(args)):
                raise MCPError("MCP_SCHEMA_MISMATCH")
        report["google_auth"] = google_status(
            await self._call(session, "google_auth_status", {})
        )
        for name, args in PREVIEWS.items():
            value = await self._call(session, name, args)
            if value.get("status") != "dry_run":
                report["external_writes"] = "unconfirmed"
                raise MCPError("MCP_UNEXPECTED_LIVE_RESULT")
            if value.get("target_access_checked") is not False:
                raise MCPError("MCP_INVALID_PREVIEW_RESULT")
            report["previews"].append(
                {"tool": name, "status": "dry_run", "target_access_checked": False}
            )
        auth = report["google_auth"]
        report["status"] = (
            "MCP_PREFLIGHT_READY"
            if auth["connected"] and auth.get("validation") == "validated"
            else "MCP_PREVIEW_ONLY"
        )

    @staticmethod
    def _check_references(value: Any) -> None:
        if isinstance(value, dict):
            reference = value.get("$ref")
            if reference is not None and (
                not isinstance(reference, str) or not reference.startswith("#")
            ):
                raise MCPError("MCP_REMOTE_SCHEMA_BLOCKED")
            for child in value.values():
                WorkspacePreflight._check_references(child)
        elif isinstance(value, list):
            for child in value:
                WorkspacePreflight._check_references(child)

    async def _call(
        self, session: ClientSession, name: str, args: dict[str, Any]
    ) -> dict[str, Any]:
        result = await session.call_tool(name, args)
        if not isinstance(result, types.CallToolResult):
            raise MCPError("MCP_INVALID_RESULT")
        return normalize_result(result, self.settings.max_response_bytes)
