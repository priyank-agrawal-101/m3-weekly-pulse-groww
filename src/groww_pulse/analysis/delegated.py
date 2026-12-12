"""Import explicit IDE decisions without impersonating a provider or human review."""

import json
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from groww_pulse.analysis.contracts import Assignment, digest
from groww_pulse.analysis.evidence import evidence_items, validate_assignment
from groww_pulse.analysis.metrics import calculate
from groww_pulse.analysis.themes import load_themes
from groww_pulse.config import Settings
from groww_pulse.models import StageStatus
from groww_pulse.storage import Store


def import_delegated(
    store: Store,
    settings: Settings,
    parent_id: str,
    decisions_path: Path,
    reviewed_refinement: bool = False,
) -> dict[str, Any]:
    started = time.monotonic()
    row = store.connection.execute(
        "SELECT execution_id,summary FROM analyses WHERE analysis_id=?", (parent_id,)
    ).fetchone()
    if row is None:
        raise ValueError("PARENT_ANALYSIS_REQUIRED")
    parent = json.loads(row[1])
    themes = load_themes(settings.analysis_dir / parent_id / "themes.json")
    document = json.loads(decisions_path.read_text())
    if document["theme_hash"] != themes.fingerprint():
        raise ValueError("DELEGATED_TAXONOMY_MISMATCH")
    if document.get("human_reviewed") is not False or (
        document.get("evaluation_inputs_used") is not False
        and not (
            reviewed_refinement
            and document.get("review_mode") == "post_evaluation_refinement"
        )
    ):
        raise ValueError("DELEGATED_PROVENANCE_REQUIRED")
    reviews = {(r.store, r.review_ref): r for r in store.iter_run_reviews(row[0], True)}
    existing = {
        (a.store, a.review_ref): a
        for a in (
            Assignment.model_validate_json(r[0])
            for r in store.connection.execute(
                "SELECT payload FROM assignments WHERE analysis_id=?", (parent_id,)
            )
        )
    }
    missing = reviews.keys() - existing.keys()
    additions = {}
    for item in document["rows"]:
        assignment = Assignment.model_validate_json(json.dumps(item["assignment"]))
        identity = assignment.store, assignment.review_ref
        allowed = reviews.keys() if reviewed_refinement else missing
        if identity not in allowed or identity in additions:
            raise ValueError("DELEGATED_REFERENCE_MISMATCH")
        review = reviews[identity]
        if item["content_hash"] != digest(review.model_dump(mode="json")):
            raise ValueError("DELEGATED_SOURCE_CHANGED")
        validate_assignment(assignment, review, themes)
        additions[identity] = assignment
    if (
        not missing <= additions.keys()
        or (not reviewed_refinement and additions.keys() != missing)
        or document["count"] != len(additions)
    ):
        raise ValueError("DELEGATED_INCOMPLETE")
    combined = existing | additions
    for identity, assignment in combined.items():
        validate_assignment(assignment, reviews[identity], themes)
    identifier = uuid4().hex
    summary = {
        **parent,
        "analysis_id": identifier,
        "parent_analysis_id": parent_id,
        "status": "ANALYZED",
        "provider": "mixed",
        "model": "Groq parent results plus IDE assistant decisions",
        "metrics": calculate(list(combined.values()), themes, len(reviews), 0),
        "usage": {"api_calls_this_completion": 0, "parent_usage": parent["usage"]},
        "classification_sources": {
            "parent_analysis": len(existing.keys() - additions.keys()),
            "ide_assistant": len(additions),
        },
        "decisions_hash": digest(document),
        "evaluation_status": "pending; assistant-labeled evaluation is not independent",
        "human_acceptance_passed": False,
        "post_evaluation_refinement": reviewed_refinement,
        "publication_ready": False,
        "failures": [],
        "failure_reasons": {},
        "duration_seconds": time.monotonic() - started,
        "parent_summary": parent,
    }
    for field in (
        "cache_hits",
        "cache_hit_rate",
        "deterministic_generic",
        "identical_content_reuse",
        "unique_model_reviews",
        "limits",
        "configuration_hash",
        "prompt_hash",
        "reasoning_effort",
        "generic_routing",
        "batch_size_limit",
        "concurrency",
    ):
        summary.pop(field, None)
    output = settings.analysis_dir / identifier
    output.mkdir(parents=True, exist_ok=False)
    items = sorted(combined.values(), key=lambda a: (a.store, a.review_ref))
    evidence = [
        e
        for a in items
        for e in evidence_items(a, reviews[a.store, a.review_ref], themes)
    ]
    (output / "themes.json").write_text(themes.model_dump_json(indent=2) + "\n")
    (output / "assignments.jsonl").write_text(
        "".join(a.model_dump_json() + "\n" for a in items)
    )
    for filename, value in (
        ("summary.json", summary),
        ("evidence.json", evidence),
        ("delegated-decisions.json", document),
        (
            "provenance.json",
            [
                {
                    "store": a.store,
                    "review_ref": a.review_ref,
                    "source": "ide_assistant"
                    if (a.store, a.review_ref) in additions
                    else "parent_analysis",
                    "parent_analysis_id": parent_id,
                }
                for a in items
            ],
        ),
    ):
        (output / filename).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        )
    # IDE assignments deliberately never enter the Groq response cache.
    with store.connection:
        store.connection.execute(
            "INSERT INTO analyses VALUES (?,?,?)",
            (identifier, row[0], json.dumps(summary)),
        )
        store.connection.executemany(
            "INSERT INTO assignments VALUES (?,?,?,?,?)",
            [
                (
                    identifier,
                    a.store,
                    a.review_ref,
                    digest(reviews[a.store, a.review_ref].model_dump(mode="json")),
                    a.model_dump_json(),
                )
                for a in items
            ],
        )
    store.record_stage(
        row[0],
        "analysis/" + identifier,
        StageStatus.ANALYZED,
        time.monotonic() - started,
    )
    return summary
