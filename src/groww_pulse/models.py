"""Domain contracts; review text must already be sanitized by ingestion."""

from datetime import date, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class StageStatus(StrEnum):
    CREATED = "CREATED"
    FOUNDATION_READY = "FOUNDATION_READY"
    INPUT_READY = "INPUT_READY"
    ANALYZED = "ANALYZED"
    VALIDATED = "VALIDATED"
    DOC_PUBLISHED = "DOC_PUBLISHED"
    DRAFT_CREATED = "DRAFT_CREATED"
    SEND_ACCEPTED = "SEND_ACCEPTED"
    NO_DATA = "NO_DATA"
    FAILED = "FAILED"
    READY_WITH_CAVEATS = "READY_WITH_CAVEATS"
    DOC_OUTCOME_UNKNOWN = "DOC_OUTCOME_UNKNOWN"
    DRAFT_OUTCOME_UNKNOWN = "DRAFT_OUTCOME_UNKNOWN"
    SEND_OUTCOME_UNKNOWN = "SEND_OUTCOME_UNKNOWN"


class Review(Contract):
    review_ref: str = Field(pattern=r"^[0-9a-f]{32}$")
    store: Literal["google_play", "app_store"]
    app_id: str = Field(min_length=1)
    storefront: str = Field(min_length=1)
    date: AwareDatetime
    rating: int | None = Field(default=None, ge=1, le=5)
    title: str = ""
    text: str = Field(min_length=1)
    app_version: str | None = None
    redacted: bool = False


class SourceManifest(Contract):
    snapshot_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")
    retrieved_at: AwareDatetime
    sources: dict[str, dict[str, Any]]
    # Typed envelope for provenance; Phase 2 maps the original download manifest.
    coverage_complete: bool = False


class Run(Contract):
    execution_id: str
    report_key: str
    week_start: date
    timezone: str
    source_scope: tuple[str, ...]
    snapshot_id: str | None
    config_hash: str
    code_version: str
    created_at: datetime
    status: StageStatus = StageStatus.CREATED
