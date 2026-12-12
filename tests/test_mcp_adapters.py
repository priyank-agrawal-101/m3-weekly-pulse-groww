"""Exercise the real Python SDK against offline HTTP/SSE fixtures; no Google writes."""

import asyncio
import copy
import json

import httpx2 as httpx
import pytest
from mcp import types
from pydantic import ValidationError

from groww_pulse.config import MCPConnection
from groww_pulse.integrations.mcp_client import (
    EXPECTED_TOOLS,
    PREVIEWS,
    MCPError,
    PreviewTransport,
    WorkspacePreflight,
    load_backend_token,
    normalize_result,
)

ENDPOINT = "https://mcp.example/mcp"
TOKEN = "synthetic-backend-token"


def schemas():
    result = []
    for name in sorted(EXPECTED_TOOLS):
        properties = {}
        for key, value in PREVIEWS.get(name, {}).items():
            kind = "boolean" if isinstance(value, bool) else "string"
            if isinstance(value, list):
                properties[key] = {"type": "array", "items": {"type": "string"}}
            else:
                properties[key] = {"type": kind}
        result.append(
            {
                "name": name,
                "inputSchema": {
                    "type": "object",
                    "properties": properties,
                    "additionalProperties": False,
                },
            }
        )
    return result


class Server:
    def __init__(self, sse=False):
        self.sse = sse
        self.requests = []
        self.calls = []
        self.tools = schemas()
        self.auth = {
            "status": "ok",
            "connected": True,
            "validation": "validated",
            "account_email": "private-account@example.com",
            "granted_scopes": ["https://www.googleapis.com/auth/documents"],
            "missing_scopes": [],
            "dry_run": True,
            "capabilities": {"google_docs": True, "gmail_send_email": False},
        }
        self.tool_error = None
        self.live_result = False
        self.cursor = None

    def __call__(self, request):
        self.requests.append(request)
        assert request.headers["Authorization"] == f"Bearer {TOKEN}"
        if request.method != "POST":
            return httpx.Response(405)
        payload = json.loads(request.content)
        method = payload["method"]
        if method.startswith("notifications/"):
            return httpx.Response(202)
        if method == "initialize":
            result = {
                "protocolVersion": payload["params"]["protocolVersion"],
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "google-workspace-mcp", "version": "0.1.0"},
            }
        elif method == "tools/list":
            result = {"tools": self.tools}
            if self.cursor:
                result["nextCursor"] = self.cursor
        elif method == "tools/call":
            name = payload["params"]["name"]
            args = payload["params"].get("arguments", {})
            self.calls.append((name, args))
            value = (
                self.auth
                if name == "google_auth_status"
                else {
                    "status": "sent" if self.live_result else "dry_run",
                    "target_access_checked": False,
                    "preview": "private-preview-content",
                }
            )
            if self.tool_error:
                value = {
                    "status": "error",
                    "code": self.tool_error,
                    "message": f"secret response: {TOKEN}",
                }
            result = {
                "content": [{"type": "text", "text": json.dumps(value)}],
                "structuredContent": value,
                "isError": bool(self.tool_error),
            }
        else:
            raise AssertionError(method)
        message = {"jsonrpc": "2.0", "id": payload["id"], "result": result}
        if self.sse:
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=f"event: message\ndata: {json.dumps(message)}\n\n".encode(),
            )
        return httpx.Response(200, json=message)


def run(tmp_path, monkeypatch, server, **settings):
    monkeypatch.setenv("MCP_BEARER_TOKEN", TOKEN)
    return asyncio.run(
        WorkspacePreflight(
            MCPConnection(endpoint=ENDPOINT, timeout_seconds=1, **settings),
            httpx.MockTransport(server),
        ).run(tmp_path / ".env")
    )


@pytest.mark.parametrize("sse", [False, True])
def test_sdk_discovery_and_previews_are_bounded_and_private(tmp_path, monkeypatch, sse):
    server = Server(sse)
    report = run(tmp_path, monkeypatch, server)
    assert report["status"] == "MCP_PREFLIGHT_READY", report
    assert len(report["previews"]) == 3
    assert report["external_writes"] is False
    assert server.calls == [("google_auth_status", {}), *PREVIEWS.items()]
    assert report["http_requests"] == len(server.requests)
    text = json.dumps(report)
    for sensitive in (TOKEN, "private-account@example.com", "private-preview-content"):
        assert sensitive not in text
    assert all(request.method != "DELETE" for request in server.requests)


def test_missing_google_authorization_still_checks_previews(tmp_path, monkeypatch):
    server = Server()
    server.auth.update(
        connected=False, validation="not_connected", code="AUTH_REQUIRED"
    )
    report = run(tmp_path, monkeypatch, server)
    assert report["status"] == "MCP_PREVIEW_ONLY"
    assert report["google_auth"]["code"] == "AUTH_REQUIRED"
    assert len(report["previews"]) == 3


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, "MCP_UNAUTHORIZED"),
        (403, "MCP_FORBIDDEN"),
        (429, "MCP_RATE_LIMITED"),
        (503, "MCP_HTTP_ERROR"),
        (307, "MCP_REDIRECT_BLOCKED"),
    ],
)
def test_http_failures_never_retry_or_leak(
    tmp_path, monkeypatch, status, error, caplog
):
    requests = []

    def refused(request):
        requests.append(request)
        return httpx.Response(
            status,
            headers={"location": "https://another.example/mcp"},
            json={"message": TOKEN},
        )

    report = run(tmp_path, monkeypatch, refused)
    assert report["status"] == "MCP_PREFLIGHT_BLOCKED"
    assert report["error"] == error, report
    assert len(requests) == 1
    assert TOKEN not in json.dumps(report) + caplog.text


@pytest.mark.parametrize("sse", [False, True])
def test_oversized_stream_is_stopped(tmp_path, monkeypatch, sse):
    def oversized(request):
        return httpx.Response(
            200,
            content=b"x" * 2048,
            headers={
                "content-type": "text/event-stream" if sse else "application/json"
            },
        )

    report = run(tmp_path, monkeypatch, oversized, max_response_bytes=1024)
    assert report["error"] == "MCP_RESPONSE_TOO_LARGE", report


def test_call_limit_and_cursor_loop_stop_discovery(tmp_path, monkeypatch):
    server = Server()
    server.tools = []
    server.cursor = "same-cursor"
    report = run(tmp_path, monkeypatch, server)
    assert report["error"] == "MCP_CURSOR_LOOP", report
    assert not server.calls


def test_chunked_response_limit_without_content_length(tmp_path, monkeypatch):
    class Chunks(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"x" * 700
            yield b"y" * 700

    report = run(
        tmp_path,
        monkeypatch,
        lambda request: httpx.Response(
            200, stream=Chunks(), headers={"content-type": "application/json"}
        ),
        max_response_bytes=1024,
    )
    assert report["error"] == "MCP_RESPONSE_TOO_LARGE", report


@pytest.mark.parametrize(
    ("exception", "error"),
    [(httpx.ConnectError, "MCP_CONNECTION_FAILED"), (httpx.ReadTimeout, "MCP_TIMEOUT")],
)
def test_network_errors_are_safe_and_not_retried(
    tmp_path, monkeypatch, exception, error
):
    requests = []

    def failed(request):
        requests.append(request)
        raise exception(TOKEN, request=request)

    report = run(tmp_path, monkeypatch, failed)
    assert report["error"] == error, report
    assert len(requests) == 1
    assert TOKEN not in json.dumps(report)


def test_schema_samples_are_not_persisted_and_token_echo_is_redacted(
    tmp_path, monkeypatch
):
    server = Server()
    for tool in server.tools:
        tool["inputSchema"]["description"] = "private-account@example.com"
        tool["inputSchema"]["examples"] = [TOKEN]
        tool["inputSchema"]["default"] = TOKEN
    server.auth["next_step"] = TOKEN
    report = run(tmp_path, monkeypatch, server)
    assert report["status"] == "MCP_PREFLIGHT_READY"
    assert TOKEN not in json.dumps(report)
    assert "private-account@example.com" not in json.dumps(report)


@pytest.mark.parametrize("change", ["missing", "required", "remote_ref", "duplicate"])
def test_incompatible_discovery_stops_before_calls(tmp_path, monkeypatch, change):
    server = Server()
    if change == "missing":
        server.tools.pop()
        expected = "MCP_MISSING_TOOLS"
    elif change == "required":
        server.tools[0]["inputSchema"]["required"] = ["new_required_field"]
        expected = "MCP_SCHEMA_MISMATCH"
    elif change == "remote_ref":
        server.tools[0]["inputSchema"]["$ref"] = "https://another.example/schema"
        expected = "MCP_REMOTE_SCHEMA_BLOCKED"
    else:
        server.tools.append(copy.deepcopy(server.tools[0]))
        expected = "MCP_DUPLICATE_TOOL"
    report = run(tmp_path, monkeypatch, server)
    assert report["error"] == expected, report
    assert not server.calls


def test_tool_errors_and_unexpected_live_results_stop(tmp_path, monkeypatch):
    server = Server()
    server.tool_error = "OUTCOME_UNKNOWN"
    report = run(tmp_path, monkeypatch, server)
    assert report["error"] == "OUTCOME_UNKNOWN"
    assert len(server.calls) == 1
    server = Server()
    server.live_result = True
    report = run(tmp_path, monkeypatch, server)
    assert report["error"] == "MCP_UNEXPECTED_LIVE_RESULT"
    assert report["external_writes"] == "unconfirmed"
    assert len(server.calls) == 2


def test_result_representations_cannot_conflict_or_hide_mcp_error():
    result = types.CallToolResult(
        content=[types.TextContent(type="text", text='{"status":"sent"}')],
        structured_content={"status": "dry_run"},
    )
    with pytest.raises(MCPError, match="MCP_RESULT_CONFLICT"):
        normalize_result(result, 1024)
    result.content = []
    result.is_error = True
    with pytest.raises(MCPError, match="MCP_TOOL_FAILED"):
        normalize_result(result, 1024)


@pytest.mark.parametrize(
    "name", ["gmail_send_email", "google_docs_append_text", "other"]
)
def test_transport_rejects_live_or_unapproved_calls_before_dispatch(name):
    calls = []
    delegate = httpx.MockTransport(lambda request: calls.append(request))
    boundary = PreviewTransport(MCPConnection(endpoint=ENDPOINT), delegate)
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": {"dry_run": False}},
    }
    with pytest.raises(MCPError, match="MCP_PREVIEW_ONLY"):
        asyncio.run(
            boundary.handle_async_request(httpx.Request("POST", ENDPOINT, json=payload))
        )
    assert not calls


def test_token_is_literal_bounded_and_exported_value_wins(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("export MCP_BEARER_TOKEN='local-token'\nMCP_ADMIN_TOKEN=ignored\n")
    monkeypatch.delenv("MCP_BEARER_TOKEN", raising=False)
    assert load_backend_token(path, "MCP_BEARER_TOKEN") == "local-token"
    monkeypatch.setenv("MCP_BEARER_TOKEN", "exported-token")
    assert load_backend_token(path, "MCP_BEARER_TOKEN") == "exported-token"
    monkeypatch.delenv("MCP_BEARER_TOKEN")
    path.write_text("MCP_BEARER_TOKEN=$(echo unsafe)\n")
    with pytest.raises(MCPError, match="MCP_TOKEN_INVALID"):
        load_backend_token(path, "MCP_BEARER_TOKEN")
    path.write_bytes(b"x" * 65537)
    with pytest.raises(MCPError, match="MCP_ENV_TOO_LARGE"):
        load_backend_token(path, "MCP_BEARER_TOKEN")


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://mcp.example/mcp",
        "https://user:secret@mcp.example/mcp",
        "https://mcp.example/",
        "https://mcp.example/mcp?token=secret",
        "https://mcp.example:3000/mcp",
        "https://mcp.example/mcp#secret",
    ],
)
def test_credentials_cannot_be_configured_in_endpoint(endpoint):
    with pytest.raises(ValidationError):
        MCPConnection(endpoint=endpoint)


def test_cli_missing_token_is_safe_and_preserves_existing_evidence(
    tmp_path, monkeypatch, capsys
):
    from groww_pulse.cli import main

    config = tmp_path / "config.yaml"
    config.write_text(f"workspace_mcp:\n  endpoint: {ENDPOINT}\n")
    destination = tmp_path / "preflight.json"
    monkeypatch.delenv("MCP_BEARER_TOKEN", raising=False)
    argv = [
        "groww-pulse",
        "--config",
        str(config),
        "--env-file",
        str(tmp_path / ".env"),
        "mcp-preflight",
        "--output",
        str(destination),
    ]
    monkeypatch.setattr("sys.argv", argv)
    assert main() == 3
    assert json.loads(destination.read_text())["error"] == "MCP_TOKEN_MISSING"
    assert destination.stat().st_mode & 0o777 == 0o600
    before = destination.read_bytes()
    assert main() == 2
    assert destination.read_bytes() == before
    assert TOKEN not in capsys.readouterr().out
