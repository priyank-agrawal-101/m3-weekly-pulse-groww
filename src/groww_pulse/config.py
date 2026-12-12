"""Validated YAML settings; paths resolve relative to the configuration file."""

import hashlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class MCPConnection(BaseModel):
    """Backend connection only; credentials never belong in YAML."""

    model_config = ConfigDict(extra="forbid")
    endpoint: str
    transport: Literal["streamable-http"] = "streamable-http"
    token_env: str = Field(default="MCP_BEARER_TOKEN", pattern=r"^[A-Z][A-Z0-9_]*$")
    timeout_seconds: int = Field(default=20, ge=1, le=60)
    run_timeout_seconds: int = Field(default=90, ge=1, le=180)
    max_request_bytes: int = Field(default=16384, ge=1024, le=65536)
    max_response_bytes: int = Field(default=262144, ge=1024, le=1048576)
    max_http_requests: int = Field(default=24, ge=8, le=64)
    max_tools: int = Field(default=32, ge=5, le=100)
    max_list_pages: int = Field(default=4, ge=1, le=10)

    @field_validator("endpoint")
    @classmethod
    def valid_endpoint(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path != "/mcp"
            or parsed.port not in {None, 443}
        ):
            raise ValueError("MCP requires a credential-free HTTPS /mcp endpoint")
        return value


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product: Literal["Groww"] = "Groww"
    timezone: str = "Asia/Kolkata"
    week_start: date | None = None
    historical_weeks: int = Field(default=12, ge=1, le=52)
    source_scope: list[Literal["google_play", "app_store"]] = Field(
        default=["google_play", "app_store"], min_length=1
    )
    input_paths: list[Path] = Field(default_factory=list)
    snapshot_id: str | None = None
    source_mapping: Path | None = None
    max_input_bytes: int = Field(default=100 * 1024 * 1024, gt=0)
    max_record_bytes: int = Field(default=65536, gt=0)
    max_records: int = Field(default=100000, gt=0)
    database: Path = Path("../data/state/pulse.sqlite3")
    output_dir: Path = Path("../data/archive/runs")
    pulse_dir: Path = Path("../data/pulse")
    reference_key: Path = Path("../data/private/review-ref.key")
    provider: str = "openai"
    model: str | None = None
    mcp_connections: dict[str, str] = Field(default_factory=dict)
    workspace_mcp: MCPConnection | None = None
    delivery_mode: Literal["preview", "automatic"] = "preview"
    max_tokens: int = Field(default=100000, gt=0)
    max_calls: int = Field(default=100, gt=0)
    max_seconds: int = Field(default=600, gt=0)
    concurrency: int = Field(default=2, ge=1, le=16)
    analysis_dir: Path = Path("../data/archive/analyzed")
    discovery_sample_size: int = Field(default=100, ge=5, le=500)
    evidence_candidates_per_group: int = Field(default=3, ge=1, le=5)
    batch_size: int = Field(default=20, ge=1, le=100)
    batch_input_tokens: int = Field(default=12000, ge=1000, le=100000)
    response_tokens: int = Field(default=6000, ge=256, le=32000)
    expected_output_tokens_per_review: int = Field(default=250, ge=100, le=1000)
    reasoning_effort: Literal["low", "medium", "high"] | None = None
    request_timeout: int = Field(default=60, ge=1, le=120)
    max_retries: int = Field(default=1, ge=0, le=2)
    max_retry_wait_seconds: float = Field(default=60, ge=0, le=60)
    request_interval_seconds: float = Field(default=0, ge=0, le=120)
    input_usd_per_million: float | None = Field(default=None, ge=0)
    output_usd_per_million: float | None = Field(default=None, ge=0)
    max_cost_usd: float | None = Field(default=None, gt=0)
    agent_max_steps: int = Field(default=8, ge=1, le=20)
    agent_max_tool_calls: int = Field(default=12, ge=1, le=40)
    agent_max_records: int = Field(default=60, ge=1, le=200)
    agent_max_response_bytes: int = Field(default=16000, ge=512, le=64000)
    agent_max_context_bytes: int = Field(default=64000, ge=1024, le=256000)
    agent_max_repairs: int = Field(default=1, ge=0, le=2)

    @model_validator(mode="after")
    def valid_cost_budget(self) -> "Settings":
        if self.max_cost_usd is not None and (
            self.input_usd_per_million is None or self.output_usd_per_million is None
        ):
            raise ValueError("a cost cap requires verified input and output prices")
        return self

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("unknown timezone") from exc
        return value

    @model_validator(mode="after")
    def valid_week(self) -> "Settings":
        today = datetime.now(ZoneInfo(self.timezone)).date()
        current_monday = today - timedelta(days=today.weekday())
        if self.week_start is None:
            self.week_start = current_monday - timedelta(days=7)
        if self.week_start.weekday() != 0 or self.week_start >= current_monday:
            raise ValueError("week_start must be a completed week's Monday")
        self.source_scope = sorted(set(self.source_scope))
        if self.delivery_mode != "preview":
            raise ValueError("automatic delivery requires Phase 6–7 integration checks")
        return self

    def fingerprint(self) -> str:
        return hashlib.sha256(
            json.dumps(self.model_dump(mode="json"), sort_keys=True).encode()
        ).hexdigest()

    def report_key(self) -> str:
        identity = [
            self.product,
            str(self.week_start),
            self.timezone,
            self.source_scope,
        ]
        return hashlib.sha256(json.dumps(identity).encode()).hexdigest()


def load_settings(path: Path) -> Settings:
    if path.stat().st_size > 65536:
        raise ValueError("configuration exceeds 64 KiB")
    payload = yaml.safe_load(path.read_text())
    if payload is not None and not isinstance(payload, dict):
        raise ValueError("configuration must be a mapping")
    settings = Settings.model_validate(payload or {})
    root = path.resolve().parent
    for name in (
        "database",
        "output_dir",
        "pulse_dir",
        "reference_key",
        "analysis_dir",
    ):
        value = getattr(settings, name)
        setattr(settings, name, (root / value).resolve())
    if settings.source_mapping is not None:
        settings.source_mapping = (root / settings.source_mapping).resolve()
    settings.input_paths = [(root / p).resolve() for p in settings.input_paths]
    return settings
