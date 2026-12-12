"""Weekly denominators and topic counts come from code, never model arithmetic."""

from collections import Counter
from typing import Any

from groww_pulse.analysis.contracts import Assignment, ThemeSet


def calculate(
    assignments: list[Assignment], themes: ThemeSet, eligible: int, failed: int
) -> dict[str, Any]:
    if eligible != len(assignments) + failed:
        raise ValueError("INCOMPLETE_ACCOUNTING")
    if len({(a.store, a.review_ref) for a in assignments}) != len(assignments):
        raise ValueError("DUPLICATE_ASSIGNMENT")
    valid = {t.theme_id for t in themes.themes}
    if any(a.theme_id is not None and a.theme_id not in valid for a in assignments):
        raise ValueError("UNKNOWN_THEME")
    counts = Counter(a.theme_id for a in assignments if a.outcome == "classified")
    outcomes = Counter(a.outcome for a in assignments)
    rows: list[dict[str, Any]] = [
        {
            "theme_id": t.theme_id,
            "name": t.name,
            "count": counts[t.theme_id],
            "share_of_eligible": counts[t.theme_id] / eligible if eligible else 0.0,
        }
        for t in themes.themes
    ]
    rows.sort(key=lambda r: (-int(r["count"]), str(r["theme_id"])))
    return {
        "eligible": eligible,
        "analysis_complete": failed == 0,
        "ranking_status": "partial" if failed else "complete",
        "share_semantics": "observed counts / all eligible; lower bounds if incomplete",
        "processed": len(assignments),
        "failed": failed,
        "outcomes": dict(sorted(outcomes.items())),
        "themes": rows,
        "top_themes": [r for r in rows if r["count"]][:3],
        "topic_coverage": outcomes["classified"] / eligible if eligible else 0.0,
        "denominator": "all eligible current-week reviews; includes non-topic/failures",
    }
