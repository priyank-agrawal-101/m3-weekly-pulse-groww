"""Compose a local baseline from stored facts and explicitly curated evidence."""

import json
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from groww_pulse.analysis.contracts import Assignment, Span, digest
from groww_pulse.analysis.evidence import validate_assignment
from groww_pulse.analysis.metrics import calculate
from groww_pulse.analysis.themes import load_themes
from groww_pulse.config import Settings
from groww_pulse.models import Review, StageStatus
from groww_pulse.reporting.contracts import (
    ActionIdea,
    EvidenceExcerpt,
    Pulse,
    ThemeSummary,
)
from groww_pulse.reporting.rendering import render_html, render_text
from groww_pulse.reporting.validation import validate_pulse
from groww_pulse.storage import Store

ACTIONS = {
    "app_performance_issues": "Investigate reported reliability failures.",
    "usability_and_user_onboarding": "Audit support and navigation issues.",
    "pricing_and_extra_charges": "Clarify reported charges before order confirmation.",
    "payment_upi_and_verification_issues": "Investigate transfer delays.",
    "feature_requests": "Prototype requested controls.",
}


def make_pulse(
    store: Store,
    settings: Settings,
    analysis_id: str,
    evidence_path: Path,
    allow_provisional: bool = False,
) -> dict[str, Any]:
    started = time.monotonic()
    row = store.connection.execute(
        "SELECT execution_id,summary FROM analyses WHERE analysis_id=?", (analysis_id,)
    ).fetchone()
    if row is None:
        raise ValueError("ANALYSIS_REQUIRED")
    summary = json.loads(row[1])
    if not allow_provisional:
        raise ValueError("QUALITY_ACCEPTANCE_REQUIRED_USE_EXPLICIT_LOCAL_PREVIEW")
    if summary["status"] not in {"ANALYZED", "INCOMPLETE"}:
        raise ValueError("FINISHED_ANALYSIS_REQUIRED")
    themes = load_themes(settings.analysis_dir / analysis_id / "themes.json")
    if themes.fingerprint() != summary["theme_hash"]:
        raise ValueError("THEME_VERSION_MISMATCH")
    run = store.inspect(row[0])
    reviews: dict[tuple[str, str], Review] = {
        (r.store, r.review_ref): r for r in store.iter_run_reviews(row[0], True)
    }
    assignments: dict[tuple[str, str], Assignment] = {
        (a.store, a.review_ref): a
        for a in (
            Assignment.model_validate_json(r[0])
            for r in store.connection.execute(
                "SELECT payload FROM assignments WHERE analysis_id=?", (analysis_id,)
            )
        )
    }
    metrics = calculate(
        list(assignments.values()),
        themes,
        len(reviews),
        len(reviews) - len(assignments),
    )
    if evidence_path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("EVIDENCE_TOO_LARGE")
    document = json.loads(evidence_path.read_text())
    if document["theme_hash"] != themes.fingerprint():
        raise ValueError("EVIDENCE_TAXONOMY_MISMATCH")
    evidence = [
        EvidenceExcerpt.model_validate_json(json.dumps(q)) for q in document["evidence"]
    ]
    for q in evidence:
        identity = q.store, q.review_ref
        if identity not in assignments or identity not in reviews:
            raise ValueError("UNKNOWN_EVIDENCE_REFERENCE")
        review, assignment = reviews[identity], assignments[identity]
        if (
            q.quote != getattr(review, q.field)[q.start : q.end]
            or q.content_hash != digest(review.model_dump(mode="json"))
            or q.theme_id != assignment.theme_id
        ):
            raise ValueError("EVIDENCE_SOURCE_MISMATCH")
        validate_assignment(
            assignment.model_copy(
                update={
                    "evidence": [
                        Span(
                            field=q.field, start=q.start, end=q.end, polarity=q.polarity
                        )
                    ]
                }
            ),
            review,
            themes,
        )
    proposed = [ActionIdea.model_validate(a) for a in document.get("actions", [])]
    # Positive evidence and negative action support stay separate from prevalence.
    usable = [q for q in evidence if len(q.quote.split()) <= 24]
    positive = next((q for q in usable if q.polarity == "positive"), None)
    chosen = [positive] if positive else []
    for t in metrics["top_themes"]:
        candidate = next(
            (
                q
                for q in usable
                if q.theme_id == t["theme_id"]
                and q.polarity == "negative"
                and q.quote not in {c.quote for c in chosen}
            ),
            None,
        )
        if candidate and len(chosen) < 3:
            chosen.append(candidate)
    for q in usable:
        if len(chosen) < 3 and q.quote not in {c.quote for c in chosen}:
            chosen.append(q)
    actions = []
    for t in metrics["top_themes"]:
        support = [
            q
            for q in evidence
            if q.theme_id == t["theme_id"] and q.polarity == "negative"
        ]
        if support:
            actions.append(
                ActionIdea(
                    text=ACTIONS.get(t["theme_id"], "Investigate the reported issue."),
                    theme_id=t["theme_id"],
                    evidence_refs=[support[0].store + ":" + support[0].review_ref],
                )
            )
            replacement = next(
                (a for a in proposed if a.theme_id == t["theme_id"]), None
            )
            if replacement is not None:
                supported = {q.store + ":" + q.review_ref for q in support}
                if not set(replacement.evidence_refs) <= supported:
                    raise ValueError("UNSUPPORTED_ACTION_EVIDENCE")
                actions[-1] = replacement
    shortages = []
    if len(chosen) < 3:
        shortages.append("fewer than three usable quotes")
    if len(actions) < 3:
        shortages.append("fewer than three supported actions")
    if positive is None:
        shortages.append("no specific positive evidence available")
    start = date.fromisoformat(run["week_start"])
    pulse = Pulse(
        execution_id=row[0],
        analysis_id=analysis_id,
        theme_hash=themes.fingerprint(),
        week_start=start,
        week_end=start + timedelta(days=6),
        eligible_reviews=metrics["eligible"],
        processed_reviews=metrics["processed"],
        coverage_note=document.get(
            "coverage_note", "Public store samples have incomplete coverage."
        ),
        themes=[
            ThemeSummary(
                theme_id=t["theme_id"],
                name=t["name"],
                count=t["count"],
                share=t["share_of_eligible"],
            )
            for t in metrics["top_themes"]
        ],
        quotes=chosen,
        actions=actions,
        working_well=document.get(
            "working_well", "Positive feedback is shown in quote [1]."
        )
        if positive
        else "No specific positive experience was supported by the available evidence.",
        shortages=shortages,
        provisional=True,
    )
    validation = validate_pulse(
        pulse, themes, reviews, assignments, metrics, positive is not None
    )
    if not validation["passed"]:
        raise ValueError("PULSE_VALIDATION_FAILED: " + ",".join(validation["errors"]))
    identifier = uuid4().hex
    output = settings.output_dir / row[0] / "pulses" / identifier
    output.mkdir(parents=True, exist_ok=False)
    (output / "pulse.json").write_text(pulse.model_dump_json(indent=2) + "\n")
    (output / "pulse.txt").write_text(render_text(pulse))
    (output / "pulse.html").write_text(render_html(pulse))
    (output / "validation.json").write_text(json.dumps(validation, indent=2) + "\n")
    result = {
        "pulse_id": identifier,
        "status": "READY_WITH_CAVEATS",
        "analysis_id": analysis_id,
        "output_dir": str(output),
        "theme_hash": themes.fingerprint(),
        "evidence_hash": digest(document),
        "validation": validation,
        "review_source": document.get("review_source"),
        "external_operations": 0,
        "model_calls": 0,
        "duration_seconds": time.monotonic() - started,
    }
    (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    store.record_stage(
        row[0],
        "pulse/" + identifier,
        StageStatus.READY_WITH_CAVEATS,
        result["duration_seconds"],
    )
    return result
