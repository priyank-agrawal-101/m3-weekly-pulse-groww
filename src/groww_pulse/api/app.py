"""Owner-server authenticated read-only API. No external-write endpoints exist."""

import os
import re
import secrets
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from groww_pulse.api.repository import SnapshotRepository, SnapshotUnavailable


@dataclass(frozen=True)
class APISettings:
    snapshot: Path
    token: str = field(repr=False)

    def __post_init__(self) -> None:
        if len(self.token) < 32 or len(self.token) > 256 or not self.token.isascii():
            raise ValueError("M3_API_TOKEN_MUST_BE_32_TO_256_ASCII_CHARACTERS")
        if any(c.isspace() for c in self.token):
            raise ValueError("M3_API_TOKEN_MUST_NOT_CONTAIN_WHITESPACE")

    @classmethod
    def from_environment(cls) -> "APISettings":
        return cls(
            Path(os.environ.get("M3_API_SNAPSHOT", "data/service/dashboard.json")),
            os.environ.get("M3_API_TOKEN", ""),
        )


def response(data: Any, status: int = 200) -> JSONResponse:
    return JSONResponse(data, status_code=status)


class AccessMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: Any, token: str):
        super().__init__(app)
        self.token = token

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        result: Response
        if request.url.path not in {"/healthz", "/readyz"}:
            authorization = request.headers.get("authorization", "")
            expected = "Bearer " + self.token
            if not secrets.compare_digest(authorization.encode(), expected.encode()):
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

    async def health(request: Request) -> Response:
        return response({"status": "ok"})

    async def ready(request: Request) -> Response:
        try:
            repository.load()
        except SnapshotUnavailable:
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
            Route("/v1/dashboard", dashboard),
            Route("/v1/weeks", dashboard),
            *[
                Route("/v1/" + kind + "/{week}", dashboard)
                for kind in ("reports", "analytics", "evidence", "runs")
            ],
        ],
        middleware=[Middleware(AccessMiddleware, token=settings.token)],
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
