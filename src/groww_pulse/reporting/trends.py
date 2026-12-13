"""Prepare an explicit local trend draft; published report and effects stay intact."""

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from groww_pulse.agent.tools import EvidenceTools
from groww_pulse.analysis.secondary import classify, compare, load_snapshot
from groww_pulse.config import Settings
from groww_pulse.integrations.google_docs import private_write
from groww_pulse.reporting.export import load_validated_pulse
from groww_pulse.reporting.rendering import render_html, render_text
from groww_pulse.reporting.validation import validate_pulse
from groww_pulse.storage import Store


def make_trend_pulse(
    store: Store,
    settings: Settings,
    source: Path,
    previous_id: str,
    source_store: str = "google_play",
    minimum_reviews: int = 20,
) -> dict[str, Any]:
    pulse, _ = load_validated_pulse(store, settings, source)
    current = load_snapshot(store, settings, pulse.analysis_id)
    previous = load_snapshot(store, settings, previous_id)
    comparison = compare(
        current,
        previous,
        [classify(r) for r in current.reviews.values()],
        [classify(r) for r in previous.reviews.values()],
        (source_store,),
        minimum_reviews,
    )
    if comparison["status"] != "AVAILABLE_WITH_CAVEATS":
        return {
            "status": "TREND_UNAVAILABLE",
            "reasons": comparison["reasons"],
            "model_calls": 0,
            "external_writes": False,
        }
    supported = {theme.theme_id for theme in pulse.themes}
    changes = [
        row for row in comparison["theme_changes"] if row["theme_id"] in supported
    ]
    if not changes:
        return {
            "status": "TREND_UNAVAILABLE",
            "reasons": ["NO_SUPPORTED_THEME"],
            "model_calls": 0,
            "external_writes": False,
        }
    row = max(changes, key=lambda item: abs(item["percentage_point_change"]))
    name = "Google Play" if source_store == "google_play" else "Apple"
    note = (
        f"{name} sample: {row['name']} "
        f"{row['previous_count']}/{row['previous_denominator']} → "
        f"{row['current_count']}/{row['current_denominator']} "
        f"({row['percentage_point_change']:+.2f} percentage points). "
        "Coverage and analysis provenance limit interpretation."
    )
    if any("predates week end" in warning for warning in comparison["warnings"]):
        note += " The earlier snapshot predates week end."
    candidate = pulse.model_copy(update={"trend_note": note})
    tools = EvidenceTools(store, settings, pulse.analysis_id)
    validation = validate_pulse(
        candidate,
        tools.themes,
        tools.reviews,
        tools.assignments,
        tools.metrics,
        any(q.polarity == "positive" for q in tools.candidates),
    )
    if not validation["passed"]:
        return {
            "status": "TREND_NOT_INCLUDED",
            "reasons": validation["errors"],
            "model_calls": 0,
            "external_writes": False,
        }
    destination = settings.output_dir / pulse.execution_id / "pulses" / uuid4().hex
    destination.mkdir(parents=True, mode=0o700)
    for filename, content in {
        "pulse.json": candidate.model_dump_json(indent=2) + "\n",
        "validation.json": json.dumps(validation, indent=2) + "\n",
        "pulse.txt": render_text(candidate),
        "pulse.html": render_html(candidate),
    }.items():
        private_write(destination / filename, content)
    result = {
        "status": "LOCAL_TREND_DRAFT",
        "output_dir": str(destination),
        "validation": validation,
        "scope": source_store,
        "model_calls": 0,
        "external_writes": False,
        "promotion": "explicit export only; existing publication cannot be "
        "overwritten through this draft",
    }
    private_write(destination / "summary.json", json.dumps(result, indent=2) + "\n")
    return result
