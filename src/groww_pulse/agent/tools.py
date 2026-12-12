"""Typed evidence tools scoped to one immutable analysis, with bounded retrieval."""

import json
import re
import threading
from datetime import date, timedelta
from typing import Annotated, Any, Literal

from pydantic import Field, TypeAdapter

from groww_pulse.analysis.contracts import Assignment, Span, digest
from groww_pulse.analysis.evidence import validate_assignment
from groww_pulse.analysis.metrics import calculate
from groww_pulse.analysis.themes import load_themes
from groww_pulse.config import Settings
from groww_pulse.models import Contract, Review
from groww_pulse.reporting.contracts import EvidenceExcerpt
from groww_pulse.storage import Store


class MetricsRequest(Contract):
    name: Literal["weekly_metrics"]


class ThemeRequest(Contract):
    name: Literal["theme_evidence"]
    theme_id: str
    polarity: Literal["positive", "negative", "neutral"] | None = None
    limit: int = Field(default=3, ge=1, le=5)


class PositiveRequest(Contract):
    name: Literal["positive_evidence"]
    limit: int = Field(default=3, ge=1, le=5)


class ExcerptRequest(Contract):
    name: Literal["review_excerpt"]
    store: Literal["google_play", "app_store"]
    review_ref: str = Field(pattern=r"^[0-9a-f]{32}$")
    field: Literal["text", "title"]
    start: int = Field(ge=0)
    end: int = Field(gt=0)


ToolRequest = Annotated[
    MetricsRequest | ThemeRequest | PositiveRequest | ExcerptRequest,
    Field(discriminator="name"),
]
TOOL_ADAPTER: TypeAdapter[ToolRequest] = TypeAdapter(ToolRequest)


def excerpt_key(q: EvidenceExcerpt) -> tuple[Any, ...]:
    return (
        q.store,
        q.review_ref,
        q.field,
        q.start,
        q.end,
        q.polarity,
        q.theme_id,
        q.quote,
        q.content_hash,
    )


class EvidenceTools:
    def __init__(self, store: Store, settings: Settings, analysis_id: str):
        self.settings = settings
        self.analysis_id = analysis_id
        row = store.connection.execute(
            "SELECT execution_id,summary FROM analyses WHERE analysis_id=?",
            (analysis_id,),
        ).fetchone()
        if row is None:
            raise ValueError("ANALYSIS_REQUIRED")
        summary = json.loads(row[1])
        if summary["status"] not in {"ANALYZED", "INCOMPLETE"}:
            raise ValueError("FINISHED_ANALYSIS_REQUIRED")
        self.execution_id = row[0]
        self.themes = load_themes(settings.analysis_dir / analysis_id / "themes.json")
        if self.themes.fingerprint() != summary["theme_hash"]:
            raise ValueError("THEME_VERSION_MISMATCH")
        self.reviews: dict[tuple[str, str], Review] = {
            (r.store, r.review_ref): r
            for r in store.iter_run_reviews(self.execution_id, True)
        }
        self.assignments: dict[tuple[str, str], Assignment] = {
            (a.store, a.review_ref): a
            for a in (
                Assignment.model_validate_json(r[0])
                for r in store.connection.execute(
                    "SELECT payload FROM assignments WHERE analysis_id=?",
                    (analysis_id,),
                )
            )
        }
        for identity, assignment in self.assignments.items():
            if identity not in self.reviews:
                raise ValueError("UNKNOWN_REFERENCE")
            validate_assignment(assignment, self.reviews[identity], self.themes)
        for stored in store.connection.execute(
            "SELECT store,review_ref,content_hash FROM assignments WHERE analysis_id=?",
            (analysis_id,),
        ):
            if stored[2] != digest(
                self.reviews[stored[0], stored[1]].model_dump(mode="json")
            ):
                raise ValueError("ANALYSIS_SOURCE_HASH_MISMATCH")
        self.metrics = calculate(
            list(self.assignments.values()),
            self.themes,
            len(self.reviews),
            len(self.reviews) - len(self.assignments),
        )
        run = store.inspect(self.execution_id)
        self.week_start = date.fromisoformat(run["week_start"])
        self.week_end = self.week_start + timedelta(days=6)
        self.coverage_note = "Public store samples have incomplete coverage."
        if summary.get("coverage_complete") is True:
            self.coverage_note = "Coverage complete for the recorded source scope."
        self.candidates: list[EvidenceExcerpt] = []
        # Prefer previously curated, source-validated excerpts when available.
        curated = settings.analysis_dir / analysis_id / "pulse-evidence.json"
        if curated.exists():
            if curated.stat().st_size > 4 * 1024 * 1024:
                raise ValueError("EVIDENCE_TOO_LARGE")
            document = json.loads(curated.read_text())
            if document["theme_hash"] != self.themes.fingerprint():
                raise ValueError("EVIDENCE_TAXONOMY_MISMATCH")
            for raw in document["evidence"]:
                q = EvidenceExcerpt.model_validate_json(json.dumps(raw))
                self.validate_excerpt(q)
                if len(q.quote.split()) <= 24:
                    self.candidates.append(q)
        for identity, a in sorted(self.assignments.items()):
            r = self.reviews[identity]
            for span in a.evidence:
                text = getattr(r, span.field)
                matches = list(re.finditer(r"\S+", text[span.start : span.end]))
                if not matches or a.theme_id is None:
                    continue
                end = span.start + matches[min(23, len(matches) - 1)].end()
                q = EvidenceExcerpt(
                    store=a.store,
                    review_ref=a.review_ref,
                    theme_id=a.theme_id,
                    field=span.field,
                    start=span.start,
                    end=end,
                    polarity=span.polarity,
                    quote=text[span.start : end],
                    content_hash=digest(r.model_dump(mode="json")),
                )
                try:
                    self.validate_excerpt(q)
                except ValueError:
                    continue
                self.candidates.append(q)
        unique = {excerpt_key(q): q for q in self.candidates}
        self.candidates = list(unique.values())
        self.served: dict[tuple[Any, ...], EvidenceExcerpt] = {}
        self.trace: list[dict[str, Any]] = []
        self.calls = self.records = self.response_bytes = 0
        self.lock = threading.Lock()

    def validate_excerpt(self, q: EvidenceExcerpt) -> None:
        identity = q.store, q.review_ref
        r, a = self.reviews.get(identity), self.assignments.get(identity)
        if r is None or a is None or q.theme_id != a.theme_id:
            raise ValueError("UNKNOWN_EVIDENCE_REFERENCE")
        if (
            q.content_hash != digest(r.model_dump(mode="json"))
            or q.quote != getattr(r, q.field)[q.start : q.end]
        ):
            raise ValueError("EVIDENCE_SOURCE_MISMATCH")
        validate_assignment(
            a.model_copy(
                update={
                    "evidence": [
                        Span(
                            field=q.field,
                            start=q.start,
                            end=q.end,
                            polarity=q.polarity,
                        )
                    ]
                }
            ),
            r,
            self.themes,
        )

    def dispatch(self, request: ToolRequest) -> dict[str, Any]:
        with self.lock:
            if self.calls >= self.settings.agent_max_tool_calls:
                raise ValueError("AGENT_TOOL_CALL_LIMIT")
            self.calls += 1
            selected: list[EvidenceExcerpt] = []
            if isinstance(request, MetricsRequest):
                result = {
                    "metrics": self.metrics,
                    "execution_id": self.execution_id,
                    "analysis_id": self.analysis_id,
                    "theme_hash": self.themes.fingerprint(),
                    "week_start": str(self.week_start),
                    "week_end": str(self.week_end),
                    "coverage_note": self.coverage_note,
                }
            else:
                if isinstance(request, ThemeRequest):
                    if request.theme_id not in {t.theme_id for t in self.themes.themes}:
                        raise ValueError("UNKNOWN_THEME")
                    selected = [
                        q
                        for q in self.candidates
                        if q.theme_id == request.theme_id
                        and (request.polarity is None or q.polarity == request.polarity)
                    ][: request.limit]
                elif isinstance(request, PositiveRequest):
                    selected = [q for q in self.candidates if q.polarity == "positive"][
                        : request.limit
                    ]
                else:
                    selected = [
                        q
                        for q in self.candidates
                        if (q.store, q.review_ref, q.field, q.start, q.end)
                        == (
                            request.store,
                            request.review_ref,
                            request.field,
                            request.start,
                            request.end,
                        )
                    ][:1]
                    if not selected:
                        raise ValueError("UNKNOWN_OR_UNAPPROVED_EXCERPT")
                result = {"evidence": [q.model_dump(mode="json") for q in selected]}
            size = len(json.dumps(result, ensure_ascii=False).encode())
            if size > self.settings.agent_max_response_bytes:
                raise ValueError("AGENT_TOOL_RESPONSE_LIMIT")
            if self.records + len(selected) > self.settings.agent_max_records:
                raise ValueError("AGENT_RECORD_LIMIT")
            self.records += len(selected)
            self.response_bytes += size
            self.served.update({excerpt_key(q): q for q in selected})
            self.trace.append(
                {
                    "name": request.name,
                    "records": len(selected),
                    "bytes": size,
                    "scope": {"analysis_id": self.analysis_id},
                    "references": sorted(
                        {q.store + ":" + q.review_ref for q in selected}
                    ),
                }
            )
            return result
