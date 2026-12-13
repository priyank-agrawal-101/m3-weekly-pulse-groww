"""Scoped public reads, owner reads, and a bounded persistent visitor email queue."""

import asyncio
import fcntl
import json
import os
import re
import secrets
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from groww_pulse.api.delivery import DeliveryError, DeliveryStore
from groww_pulse.api.public import public_dashboard, report_version
from groww_pulse.api.repository import SnapshotRepository, SnapshotUnavailable
from groww_pulse.api.sender import ReportEmailSender, delivery_worker
from groww_pulse.integrations.gmail import recipients


@dataclass(frozen=True)
class APISettings:
    snapshot: Path
    token: str = field(repr=False)

    public_read_token: str = field(default="", repr=False)
    public_email_token: str = field(default="", repr=False)
    email_enabled: bool = False
    delivery_path: Path = Path("data/service/public-delivery.sqlite3")
    hash_secret: str = field(default="", repr=False)
    mcp_endpoint: str = ""
    mcp_token: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        if len(self.token) < 32 or len(self.token) > 256 or not self.token.isascii():
            raise ValueError("M3_API_TOKEN_MUST_BE_32_TO_256_ASCII_CHARACTERS")
        if any(c.isspace() for c in self.token):
            raise ValueError("M3_API_TOKEN_MUST_NOT_CONTAIN_WHITESPACE")

        credentials = [self.token]
        for token in (self.public_read_token, self.public_email_token):
            if token:
                if (
                    not re.fullmatch(r"[\x21-\x7e]{32,256}", token)
                    or token in credentials
                ):
                    raise ValueError("M3_SCOPED_TOKENS_MUST_BE_STRONG_AND_DISTINCT")
                credentials.append(token)
        if self.email_enabled:
            endpoint = urlparse(self.mcp_endpoint)
            if (
                not self.public_email_token
                or len(self.hash_secret) < 32
                or not re.fullmatch(r"[\x21-\x7e]{32,256}", self.mcp_token)
                or endpoint.scheme != "https"
                or not endpoint.hostname
                or endpoint.path != "/m3/mcp"
                or endpoint.username
                or endpoint.password
                or endpoint.query
                or endpoint.fragment
            ):
                raise ValueError("M3_PUBLIC_EMAIL_CONFIGURATION_INVALID")

    @classmethod
    def from_environment(cls) -> "APISettings":
        return cls(
            Path(os.environ.get("M3_API_SNAPSHOT", "data/service/dashboard.json")),
            os.environ.get("M3_API_TOKEN", ""),
            public_read_token=os.environ.get("M3_PUBLIC_READ_TOKEN", ""),
            public_email_token=os.environ.get("M3_PUBLIC_EMAIL_TOKEN", ""),
            email_enabled=os.environ.get("M3_PUBLIC_EMAIL_ENABLED", "false") == "true",
            delivery_path=Path(
                os.environ.get("M3_DELIVERY_DB", "data/service/public-delivery.sqlite3")
            ),
            hash_secret=os.environ.get("M3_EMAIL_HASH_SECRET", ""),
            mcp_endpoint=os.environ.get("M3_REPORT_MCP_URL", ""),
            mcp_token=os.environ.get("M3_REPORT_MCP_TOKEN", ""),
        )


def response(data: Any, status: int = 200) -> JSONResponse:
    return JSONResponse(data, status_code=status)


class AccessMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: Any, settings: APISettings):
        super().__init__(app)
        self.settings = settings

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        result: Response
        if request.url.path not in {"/healthz", "/readyz"}:
            authorization = request.headers.get("authorization", "")
            token = self.settings.token
            if request.url.path.startswith("/v1/public/"):
                token = (
                    self.settings.public_read_token
                    if request.url.path == "/v1/public/dashboard"
                    else self.settings.public_email_token
                )
            expected = "Bearer " + token
            if not token or not secrets.compare_digest(
                authorization.encode(), expected.encode()
            ):
                result = response({"error": "UNAUTHORIZED"}, 401)
                result.headers["WWW-Authenticate"] = "Bearer"
            else:
                result = await call_next(request)
        else:
            result = await call_next(request)
        result.headers["Cache-Control"] = "private, no-store"
        result.headers["X-Content-Type-Options"] = "nosniff"
        result.headers["X-Frame-Options"] = "DENY"
        result.headers["Referrer-Policy"] = "no-referrer"
        return result


def create_app(settings: APISettings | None = None) -> Starlette:
    settings = settings or APISettings.from_environment()
    repository = SnapshotRepository(settings.snapshot)

    store: DeliveryStore | None = None
    worker: asyncio.Task[None] | None = None

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        nonlocal store, worker
        lock = None
        try:
            if settings.email_enabled:
                store = DeliveryStore(settings.delivery_path, settings.hash_secret)
                lock = settings.delivery_path.with_suffix(".lock").open("a")
                os.chmod(lock.name, 0o600)
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                sender = ReportEmailSender(settings.mcp_endpoint, settings.mcp_token)
                await sender.ready()
                worker = asyncio.create_task(delivery_worker(store, sender))
            yield
        finally:
            if worker:
                worker.cancel()
                with suppress(asyncio.CancelledError):
                    await worker
            if lock:
                lock.close()

    async def public_read(request: Request) -> Response:
        try:
            return response(public_dashboard(repository.load()))
        except SnapshotUnavailable:
            return response({"error": "DATA_UNAVAILABLE"}, 503)

    async def email(request: Request) -> Response:
        if store is None or worker is None or worker.done():
            return response({"error": "EMAIL_UNAVAILABLE", "enabled": False}, 503)
        try:
            if request.method == "GET":
                if "receipt" in request.path_params:
                    receipt = request.path_params["receipt"]
                    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", receipt):
                        raise DeliveryError("INVALID_RECEIPT", 400)
                    return response(store.status(receipt))
                return response({"enabled": True, **store.quota(datetime.now(UTC))})
            if not request.headers.get("content-type", "").startswith(
                "application/json"
            ):
                raise DeliveryError("INVALID_REQUEST", 415)
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 2048:
                    raise DeliveryError("REQUEST_TOO_LARGE", 413)
            value = json.loads(body)
            if not isinstance(value, dict) or set(value) != {
                "recipient",
                "week",
                "report_version",
                "request_id",
            }:
                raise DeliveryError("INVALID_REQUEST", 400)
            if not all(isinstance(v, str) for v in value.values()):
                raise DeliveryError("INVALID_REQUEST", 400)
            addresses = recipients([value["recipient"]])
            if len(addresses) != 1 or not re.fullmatch(
                r"[a-f0-9-]{36}", value["request_id"]
            ):
                raise DeliveryError("INVALID_REQUEST", 400)
            week = next(
                (w for w in repository.load().weeks if w.week == value["week"]), None
            )
            if week is None:
                raise DeliveryError("WEEK_NOT_FOUND", 404)
            version = report_version(week)
            if value["report_version"] != version:
                raise DeliveryError("REPORT_CHANGED", 409)
            client = request.headers.get("x-m3-client", "")
            if not re.fullmatch(r"[a-f0-9]{64}", client):
                raise DeliveryError("INVALID_CLIENT", 400)
            result = store.reserve(
                recipient=addresses[0],
                week=week.week,
                version=version,
                request_id=value["request_id"],
                subject=f"Groww Weekly Review Pulse | {week.week}",
                body=week.markdown,
                client=client,
                now=datetime.now(UTC),
            )
            return response(result, 202 if result["state"] == "QUEUED" else 200)
        except DeliveryError as error:
            return response({"error": error.code}, error.status)
        except (ValueError, TypeError, KeyError):
            return response({"error": "INVALID_REQUEST"}, 400)
        except (sqlite3.Error, OSError, SnapshotUnavailable):
            return response({"error": "EMAIL_UNAVAILABLE"}, 503)

    async def delivery_history(request: Request) -> Response:
        if store is None:
            return response({"enabled": False, "items": []})
        try:
            return response({"enabled": True, "items": store.history()})
        except (sqlite3.Error, OSError):
            return response({"error": "EMAIL_UNAVAILABLE"}, 503)

    async def health(request: Request) -> Response:
        return response({"status": "ok"})

    async def ready(request: Request) -> Response:
        try:
            repository.load()
            if store is not None:
                store.quota(datetime.now(UTC))
            if settings.email_enabled and (
                store is None or worker is None or worker.done()
            ):
                return response({"status": "unavailable"}, 503)
        except (SnapshotUnavailable, sqlite3.Error, OSError):
            return response({"status": "unavailable"}, 503)
        return response({"status": "ready"})

    async def dashboard(request: Request) -> Response:
        try:
            snapshot = repository.load()
        except SnapshotUnavailable:
            return response({"error": "DATA_UNAVAILABLE"}, 503)
        if request.url.path == "/v1/dashboard":
            return response(snapshot.model_dump(mode="json"))
        if request.url.path == "/v1/weeks":
            return response(
                {
                    "latest_week": snapshot.latest_week,
                    "weeks": [
                        {
                            "week": w.week,
                            "week_start": str(w.pulse.week_start),
                            "week_end": str(w.pulse.week_end),
                            "status": w.run.status,
                        }
                        for w in reversed(snapshot.weeks)
                    ],
                }
            )
        identifier = request.path_params["week"]
        try:
            if not re.fullmatch(r"\d{4}-W\d{2}", identifier):
                raise ValueError
            year, number = identifier.split("-W")
            date.fromisocalendar(int(year), int(number), 1)
        except ValueError:
            return response({"error": "INVALID_WEEK"}, 400)
        week = next((w for w in snapshot.weeks if w.week == identifier), None)
        if week is None:
            return response({"error": "WEEK_NOT_FOUND"}, 404)
        kind = request.url.path.split("/")[2]
        if kind == "reports":
            return response(
                {
                    "week": week.week,
                    "pulse": week.pulse.model_dump(mode="json"),
                    "markdown": week.markdown,
                    "word_count": week.word_count,
                    "human_accepted": week.human_accepted,
                }
            )
        if kind == "analytics":
            return response(week.analytics["google_play"].model_dump(mode="json"))
        if kind == "runs":
            return response(week.run.model_dump(mode="json"))
        params = request.query_params
        if set(params) - {"theme", "sentiment", "q", "offset", "limit"}:
            return response({"error": "INVALID_FILTER"}, 400)
        sentiment = params.get("sentiment")
        if sentiment and sentiment not in {
            "positive",
            "neutral",
            "negative",
            "mixed",
            "uncertain",
        }:
            return response({"error": "INVALID_SENTIMENT"}, 400)
        theme = params.get("theme")
        themes = {
            t.theme_id
            for t in week.analytics["google_play"].metrics.theme_metrics.themes
        }
        if theme and theme not in themes | {"unassigned"}:
            return response({"error": "INVALID_THEME"}, 400)
        query = params.get("q", "")
        try:
            offset = int(params.get("offset", "0"))
            limit = int(params.get("limit", "30"))
            if not 0 <= offset <= 100000 or not 1 <= limit <= 100 or len(query) > 200:
                raise ValueError
        except ValueError:
            return response({"error": "INVALID_PAGINATION_OR_SEARCH"}, 400)
        records = [
            e
            for e in week.evidence
            if e.store == "google_play"
            and (not sentiment or e.sentiment == sentiment)
            and (not theme or (e.theme or "unassigned") == theme)
            and query.casefold() in (e.title + " " + e.text + " " + e.id).casefold()
        ]
        return response(
            {
                "week": week.week,
                "total": len(records),
                "offset": offset,
                "limit": limit,
                "items": [
                    e.model_dump(mode="json") for e in records[offset : offset + limit]
                ],
            }
        )

    return Starlette(
        routes=[
            Route("/healthz", health),
            Route("/readyz", ready),
            Route("/v1/public/dashboard", public_read),
            Route("/v1/public/email", email, methods=["GET", "POST"]),
            Route("/v1/public/email/{receipt}", email),
            Route("/v1/email-deliveries", delivery_history),
            Route("/v1/dashboard", dashboard),
            Route("/v1/weeks", dashboard),
            *[
                Route("/v1/" + kind + "/{week}", dashboard)
                for kind in ("reports", "analytics", "evidence", "runs")
            ],
        ],
        middleware=[Middleware(AccessMiddleware, settings=settings)],
        lifespan=lifespan,
    )


def main() -> None:
    import uvicorn

    # Validate the secret before listening. Access logs could include searches.
    app = create_app()
    uvicorn.run(
        app,
        host=os.environ.get("M3_API_HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8003")),
        access_log=False,
    )


if __name__ == "__main__":
    main()
