"""Canonical pulse contracts; quote wording always comes from source text."""

from datetime import date
from typing import Literal

from pydantic import Field

from groww_pulse.analysis.contracts import Span
from groww_pulse.models import Contract


class EvidenceExcerpt(Span):
    store: Literal["google_play", "app_store"]
    review_ref: str = Field(pattern=r"^[0-9a-f]{32}$")
    theme_id: str
    quote: str = Field(min_length=1)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class ThemeSummary(Contract):
    theme_id: str
    name: str
    count: int = Field(ge=0)
    share: float = Field(ge=0, le=1)


class ActionIdea(Contract):
    text: str = Field(min_length=1, max_length=240)
    theme_id: str
    evidence_refs: list[str] = Field(min_length=1, max_length=5)


class Pulse(Contract):
    version: Literal["pulse-1"] = "pulse-1"
    execution_id: str
    analysis_id: str
    theme_hash: str
    week_start: date
    week_end: date
    eligible_reviews: int = Field(ge=0)
    processed_reviews: int = Field(ge=0)
    coverage_note: str
    themes: list[ThemeSummary] = Field(max_length=3)
    quotes: list[EvidenceExcerpt] = Field(max_length=3)
    actions: list[ActionIdea] = Field(max_length=3)
    working_well: str
    trend_note: str | None = Field(default=None, min_length=1, max_length=500)
    shortages: list[str]
    provisional: bool = True
