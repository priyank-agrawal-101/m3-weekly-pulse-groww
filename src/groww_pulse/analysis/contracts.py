"""Model responses are untrusted until validated against source reviews."""

import hashlib
import json
from typing import Literal

from pydantic import Field, model_validator

from groww_pulse.models import Contract

SCHEMA_VERSION = "analysis-2"
QUALITY_VERSION = "classification-3"


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


class Example(Contract):
    store: Literal["google_play", "app_store"]
    review_ref: str = Field(pattern=r"^[0-9a-f]{32}$")
    polarity: Literal["positive", "negative"]


class SampleReference(Contract):
    store: Literal["google_play", "app_store"]
    review_ref: str = Field(pattern=r"^[0-9a-f]{32}$")
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class Theme(Contract):
    theme_id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    name: str = Field(min_length=1, max_length=80)
    definition: str = Field(min_length=10, max_length=800)
    examples: list[Example] = Field(min_length=1, max_length=6)


class ThemeProposal(Contract):
    themes: list[Theme] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def unique_ids(self) -> "ThemeProposal":
        if len({t.theme_id for t in self.themes}) != len(self.themes):
            raise ValueError("duplicate theme IDs")
        return self


class ThemeSet(ThemeProposal):
    schema_version: Literal["analysis-1"] = "analysis-1"
    discovery_execution_id: str
    provider: str
    model: str
    prompt_hash: str
    sample: list[SampleReference]
    sampling_method: str
    historical_population: int = Field(ge=1)
    # Analyst approval is recorded explicitly, never inferred from a model response.
    human_reviewed: bool = False

    def fingerprint(self) -> str:
        identity = self.model_dump(mode="json")
        # Approval is audit metadata, not a changed classification input. Normalize
        # it to retain identity of earlier unreviewed proposals after human approval.
        identity["human_reviewed"] = False
        return digest(identity)


class Span(Contract):
    field: Literal["text", "title"]
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    polarity: Literal["positive", "negative", "neutral"]


class Assignment(Contract):
    store: Literal["google_play", "app_store"]
    review_ref: str = Field(pattern=r"^[0-9a-f]{32}$")
    theme_id: str | None
    outcome: Literal[
        "classified", "generic", "irrelevant", "unsupported_language", "unclassified"
    ]
    language: str = Field(min_length=1, max_length=40)
    confidence: float = Field(ge=0, le=1)
    evidence: list[Span] = Field(max_length=3)

    @model_validator(mode="after")
    def consistent_outcome(self) -> "Assignment":
        if (self.theme_id is not None) != (self.outcome == "classified"):
            raise ValueError("theme requires classified outcome")
        if self.outcome != "classified" and self.evidence:
            raise ValueError("unclassified review cannot supply topic evidence")
        return self


class BatchResponse(Contract):
    assignments: list[Assignment] = Field(min_length=1, max_length=100)


class EvidenceResponse(Contract):
    store: Literal["google_play", "app_store"]
    review_ref: str = Field(pattern=r"^[0-9a-f]{32}$")
    evidence: list[Span] = Field(max_length=3)
