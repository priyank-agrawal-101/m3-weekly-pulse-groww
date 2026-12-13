"""Typed allowlisted read model; unrecognized fields never enter API responses."""

from datetime import date, timedelta
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from groww_pulse.ingestion.privacy import sanitize
from groww_pulse.reporting.contracts import Pulse

Sentiment = Literal["positive", "neutral", "negative", "mixed", "uncertain"]
Source = Literal["google_play", "app_store"]
Scope = Literal["google_play", "app_store", "all_stores"]
WEEK_PATTERN = r"^\d{4}-W\d{2}$"
REF_PATTERN = r"^(google_play|app_store):[a-f0-9]{32}$"


class ReadModel(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)


class Distribution(ReadModel):
    denominator: int = Field(ge=0)
    counts: dict[Sentiment, int]
    shares: dict[Sentiment, float]

    @model_validator(mode="after")
    def accounting(self) -> "Distribution":
        expected = {"positive", "neutral", "negative", "mixed", "uncertain"}
        if set(self.counts) != expected or set(self.shares) != expected:
            raise ValueError("SENTIMENT_LABELS_REQUIRED")
        if any(n < 0 for n in self.counts.values()):
            raise ValueError("NEGATIVE_COUNT")
        if sum(self.counts.values()) != self.denominator:
            raise ValueError("SENTIMENT_ACCOUNTING")
        for name, count in self.counts.items():
            share = count / self.denominator if self.denominator else 0.0
            if abs(self.shares[name] - share) > 1e-9:
                raise ValueError("SENTIMENT_SHARE")
        return self


class Theme(ReadModel):
    theme_id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    name: str = Field(min_length=1, max_length=120)
    count: int = Field(ge=0)
    share_of_eligible: float = Field(ge=0, le=1)


class ThemeMetrics(ReadModel):
    eligible: int = Field(ge=0)
    processed: int = Field(ge=0)
    failed: int = Field(ge=0)
    topic_coverage: float = Field(ge=0, le=1)
    themes: list[Theme] = Field(max_length=5)
    outcomes: dict[str, int]

    @model_validator(mode="after")
    def accounting(self) -> "ThemeMetrics":
        if self.processed + self.failed != self.eligible:
            raise ValueError("REVIEW_ACCOUNTING")
        if sum(self.outcomes.values()) != self.processed:
            raise ValueError("OUTCOME_ACCOUNTING")
        if any(n < 0 for n in self.outcomes.values()):
            raise ValueError("NEGATIVE_OUTCOME")
        if len({t.theme_id for t in self.themes}) != len(self.themes):
            raise ValueError("DUPLICATE_THEME")
        classified = self.outcomes.get("classified", 0)
        if sum(t.count for t in self.themes) != classified:
            raise ValueError("THEME_ACCOUNTING")
        share = classified / self.eligible if self.eligible else 0.0
        if abs(self.topic_coverage - share) > 1e-9:
            raise ValueError("TOPIC_SHARE")
        for theme in self.themes:
            share = theme.count / self.eligible if self.eligible else 0.0
            if abs(theme.share_of_eligible - share) > 1e-9:
                raise ValueError("THEME_SHARE")
        return self


class Metrics(ReadModel):
    theme_metrics: ThemeMetrics
    sentiment: Distribution
    sentiment_by_theme: dict[str, Distribution]
    store_counts: dict[Source, int]

    @model_validator(mode="after")
    def accounting(self) -> "Metrics":
        eligible = self.theme_metrics.eligible
        if self.sentiment.denominator != eligible:
            raise ValueError("SENTIMENT_SCOPE")
        if sum(self.store_counts.values()) != eligible:
            raise ValueError("STORE_ACCOUNTING")
        if any(n < 0 for n in self.store_counts.values()):
            raise ValueError("NEGATIVE_STORE_COUNT")
        if sum(d.denominator for d in self.sentiment_by_theme.values()) != eligible:
            raise ValueError("THEME_SENTIMENT_ACCOUNTING")
        return self


class ThemeChange(ReadModel):
    theme_id: str
    name: str
    current_count: int = Field(ge=0)
    previous_count: int = Field(ge=0)
    current_denominator: int = Field(ge=0)
    previous_denominator: int = Field(ge=0)
    percentage_point_change: float = Field(ge=-100, le=100)


class SentimentChange(ReadModel):
    sentiment: Sentiment
    current_count: int = Field(ge=0)
    previous_count: int = Field(ge=0)
    percentage_point_change: float = Field(ge=-100, le=100)


class ThemeSentimentChange(ReadModel):
    status: Literal["UNAVAILABLE", "AVAILABLE_WITH_CAVEATS"]
    reason: str | None = None
    current_denominator: int = Field(ge=0)
    previous_denominator: int = Field(ge=0)
    changes: list[SentimentChange] | None = None


class Comparison(ReadModel):
    status: Literal["UNAVAILABLE", "AVAILABLE_WITH_CAVEATS"]
    reasons: list[str]
    warnings: list[str]
    previous: Metrics | None = None
    theme_changes: list[ThemeChange] | None = None
    sentiment_changes: list[SentimentChange] | None = None
    sentiment_changes_by_theme: dict[str, ThemeSentimentChange] | None = None


class Group(ReadModel):
    id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    count: int = Field(ge=0)
    previous_count: int | None = Field(default=None, ge=0)
    recurring: bool
    refs: list[str]
    hypothesis: str = Field(max_length=1000)


class Analytics(ReadModel):
    metrics: Metrics
    comparison: Comparison
    journeys: dict[str, int]
    feedback: dict[str, int]
    requests: list[Group]
    experiences: list[Group]
    ungrouped_requests: int = Field(ge=0)


class Evidence(ReadModel):
    id: str = Field(pattern=REF_PATTERN)
    store: Source
    date: date
    title: str = Field(max_length=500)
    text: str = Field(min_length=1, max_length=4000)
    truncated: bool
    rating: int | None = Field(ge=1, le=5)
    theme: str | None
    sentiment: Sentiment
    journey: str
    feedback: list[str]

    @model_validator(mode="after")
    def privacy(self) -> "Evidence":
        if not self.id.startswith(self.store + ":"):
            raise ValueError("EVIDENCE_STORE_MISMATCH")
        for text in (self.title, self.text):
            checked = sanitize(text)
            if checked.changed or checked.uncertain:
                raise ValueError("EVIDENCE_PRIVACY")
        return self


class Stage(ReadModel):
    name: str
    status: str
    seconds: float = Field(ge=0)


class Effect(ReadModel):
    name: str
    state: Literal["PREPARED", "IN_FLIGHT", "CONFIRMED", "UNKNOWN", "FAILED"]
    body_verified: bool


class Run(ReadModel):
    id: str
    created_at: AwareDatetime
    status: str
    stages: list[Stage]
    effects: list[Effect]
    document_url: str | None = Field(
        pattern=r"^https://docs\.google\.com/document/d/[\w-]+(?:/edit)?$"
    )


class Week(ReadModel):
    week: str = Field(pattern=WEEK_PATTERN)
    pulse: Pulse
    markdown: str = Field(max_length=16000)
    word_count: int = Field(ge=0, le=250)
    human_accepted: bool
    analytics: dict[Scope, Analytics]
    evidence: list[Evidence] = Field(max_length=100000)
    run: Run

    @model_validator(mode="after")
    def scope(self) -> "Week":
        year, number = self.week.split("-W")
        monday = date.fromisocalendar(int(year), int(number), 1)
        if self.pulse.week_start != monday or self.pulse.week_end != monday + timedelta(
            days=6
        ):
            raise ValueError("REPORT_WEEK_MISMATCH")
        if set(self.analytics) != {"google_play", "app_store", "all_stores"}:
            raise ValueError("ANALYTICS_SCOPES_REQUIRED")
        identities = {e.id for e in self.evidence}
        if len(identities) != len(self.evidence):
            raise ValueError("DUPLICATE_EVIDENCE")
        if self.analytics["all_stores"].metrics.theme_metrics.eligible != len(
            self.evidence
        ):
            raise ValueError("EVIDENCE_ACCOUNTING")
        for source in ("google_play", "app_store"):
            count = sum(e.store == source for e in self.evidence)
            if self.analytics[source].metrics.theme_metrics.eligible != count:
                raise ValueError("SOURCE_EVIDENCE_ACCOUNTING")
        return self


class DashboardSnapshot(ReadModel):
    version: Literal["frontend-1"]
    generated_at: AwareDatetime
    latest_week: str = Field(pattern=WEEK_PATTERN)
    weeks: list[Week] = Field(min_length=1, max_length=52)

    @model_validator(mode="after")
    def unique_weeks(self) -> "DashboardSnapshot":
        names = {w.week for w in self.weeks}
        if len(names) != len(self.weeks) or self.latest_week not in names:
            raise ValueError("DASHBOARD_WEEKS_INVALID")
        return self
