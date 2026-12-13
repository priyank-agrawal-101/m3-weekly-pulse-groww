"""Deliberate public projection, independent of owner workflow records."""

from hashlib import sha256
from typing import Any

from groww_pulse.api.contracts import DashboardSnapshot, Week


def report_version(week: Week) -> str:
    return sha256((week.week + "\n" + week.markdown).encode()).hexdigest()


def public_dashboard(snapshot: DashboardSnapshot) -> dict[str, Any]:
    weeks = []
    for week in snapshot.weeks:
        value = week.model_dump(mode="json", exclude={"run"})
        value["pulse"].pop("analysis_id", None)
        value["pulse"].pop("execution_id", None)
        value["report_version"] = report_version(week)
        weeks.append(value)
    return {
        "version": snapshot.version,
        "generated_at": snapshot.generated_at.isoformat(),
        "latest_week": snapshot.latest_week,
        "weeks": weeks,
    }
