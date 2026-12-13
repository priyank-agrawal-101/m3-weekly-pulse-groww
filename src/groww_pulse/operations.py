"""Local health signals; no network, content, credentials or recipient disclosure."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from groww_pulse.config import Settings
from groww_pulse.storage import Store


def health(
    store: Store, settings: Settings, now: datetime | None = None
) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    if now.tzinfo is None:
        raise ValueError("HEALTH_AWARE_TIME_REQUIRED")
    signals: list[dict[str, Any]] = []
    if store.recovery_required():
        signals.append(
            {"code": "RESTORED_STATE_RECONCILIATION_REQUIRED", "severity": "blocked"}
        )
    for table in ("doc_publications", "doc_effects", "gmail_drafts", "gmail_sends"):
        for row in store.connection.execute(
            f"SELECT state,COUNT(*) FROM {table} "
            "WHERE state IN ('UNKNOWN','IN_FLIGHT','FAILED') GROUP BY state"
        ):
            signals.append(
                {
                    "code": "EXTERNAL_EFFECT_" + row[0],
                    "severity": "blocked",
                    "stage": table,
                    "count": row[1],
                }
            )
    imported = store.connection.execute(
        "SELECT summary FROM imports ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    if imported is None:
        signals.append({"code": "INPUT_NOT_IMPORTED", "severity": "warning"})
    else:
        summary = json.loads(imported[0])
        if not summary["current_week"]:
            signals.append({"code": "NO_DATA", "severity": "blocked"})
        if not summary["coverage_complete"]:
            signals.append(
                {"code": "SOURCE_COVERAGE_INCOMPLETE", "severity": "warning"}
            )
        for name in settings.source_scope:
            if not summary["stores"].get(name, {}).get("current_week"):
                signals.append(
                    {"code": "SOURCE_WEEK_EMPTY", "severity": "warning", "source": name}
                )
        retrieved = [
            i.get("manifest", {}).get("retrieved_at") for i in summary["inputs"]
        ]
        if not retrieved or any(v is None for v in retrieved):
            signals.append({"code": "INPUT_FRESHNESS_UNKNOWN", "severity": "warning"})
        elif any(
            now - datetime.fromisoformat(v) > timedelta(days=7) for v in retrieved
        ):
            signals.append({"code": "INPUT_SNAPSHOT_STALE", "severity": "warning"})
    for row in store.connection.execute(
        "SELECT summary FROM analyses ORDER BY rowid DESC LIMIT 1"
    ):
        summary = json.loads(row[0])
        usage = summary.get("usage", {})
        failed = summary.get("metrics", {}).get(
            "failed", len(summary.get("failures", []))
        )
        if failed or summary.get("status") == "INCOMPLETE":
            signals.append(
                {
                    "code": "ANALYSIS_INCOMPLETE",
                    "severity": "blocked",
                    "count": failed,
                }
            )
        if summary.get("duration_seconds", 0) > settings.max_seconds:
            signals.append({"code": "ANALYSIS_RUNTIME_EXCEEDED", "severity": "warning"})
        if (
            sum(
                usage.get(k, 0)
                for k in (
                    "input_tokens",
                    "output_tokens",
                    "unknown_usage_reserved_tokens",
                )
            )
            > settings.max_tokens
            or usage.get("calls", 0) > settings.max_calls
        ):
            signals.append({"code": "ANALYSIS_BUDGET_EXCEEDED", "severity": "blocked"})
        if usage.get("provider_deferred"):
            signals.append({"code": "PROVIDER_DEFERRED", "severity": "warning"})
        if (
            settings.max_cost_usd is not None
            and usage.get("estimated_cost_usd") is not None
            and usage["estimated_cost_usd"] > settings.max_cost_usd
        ):
            signals.append({"code": "ANALYSIS_COST_EXCEEDED", "severity": "blocked"})
    return {
        "status": "HEALTH_BLOCKED"
        if any(s["severity"] == "blocked" for s in signals)
        else "HEALTH_WITH_WARNINGS"
        if signals
        else "HEALTH_OK",
        "signals": signals,
        "http_requests": 0,
        "model_calls": 0,
        "external_writes": False,
        "google_authorization": "not_checked",
        "freshness_warning_days": 7,
        "owner": "local project operator",
    }
