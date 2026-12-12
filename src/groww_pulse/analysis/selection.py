"""Bounded evidence retrieval without changing authoritative topic assignments."""

import json
import re
from pathlib import Path
from typing import Any
from uuid import uuid4

from groww_pulse.analysis.contracts import Assignment, EvidenceResponse, digest
from groww_pulse.analysis.evaluation import load_evaluation
from groww_pulse.analysis.evidence import (
    evidence_items,
    reject_bad_spans,
    validate_assignment,
)
from groww_pulse.analysis.model_client import Client, ModelError
from groww_pulse.analysis.themes import compact, load_themes, prompt
from groww_pulse.config import Settings
from groww_pulse.models import StageStatus
from groww_pulse.storage import Store


def safe_sentences(text: str) -> list[dict[str, Any]]:
    """Exact complete sentences; redacted sentences remain unavailable."""
    candidates = []
    start = 0
    boundaries = [m for m in re.finditer(r"(?<=[.!?])\s+|\n+", text)]
    for end, following in [(m.start(), m.end()) for m in boundaries] + [
        (len(text), len(text))
    ]:
        raw = text[start:end]
        left = start + len(raw) - len(raw.lstrip())
        right = end - (len(raw) - len(raw.rstrip()))
        excerpt = text[left:right]
        if (
            excerpt
            and "[redacted]" not in excerpt
            and any(c.isalnum() for c in excerpt)
        ):
            candidates.append(
                {"field": "text", "start": left, "end": right, "text": excerpt}
            )
        start = following
    return candidates[:8]


def select_evidence(
    store: Store,
    settings: Settings,
    analysis_id: str,
    client: Client,
    dataset_path: Path | None = None,
) -> dict[str, Any]:
    row = store.connection.execute(
        "SELECT execution_id,summary FROM analyses WHERE analysis_id=?", (analysis_id,)
    ).fetchone()
    if row is None or json.loads(row[1])["status"] not in {"ANALYZED", "INCOMPLETE"}:
        raise ValueError("FINISHED_ANALYSIS_REQUIRED")
    original = settings.analysis_dir / analysis_id
    themes = load_themes(original / "themes.json")
    if themes.fingerprint() != json.loads(row[1])["theme_hash"]:
        raise ValueError("THEME_HASH_MISMATCH")
    assignments = [
        Assignment.model_validate_json(r[0])
        for r in store.connection.execute(
            "SELECT payload FROM assignments WHERE analysis_id=? "
            "ORDER BY store,review_ref",
            (analysis_id,),
        )
    ]
    reviews = {
        (r.store, r.review_ref): r
        for r in store.iter_run_reviews(row[0], current_week=True)
    }
    source_rejections: list[dict[str, str]] = []
    clean = []
    for assignment in assignments:
        assignment, reasons = reject_bad_spans(
            assignment, reviews[assignment.store, assignment.review_ref], themes
        )
        source_rejections.extend(
            {
                "store": assignment.store,
                "review_ref": assignment.review_ref,
                "reason": reason,
            }
            for reason in reasons
        )
        clean.append(assignment)
    assignments = clean
    instruction = prompt("evidence_selection")
    # Stratify by assigned topic and rating proxy; ratings guide retrieval only.
    selected: list[Assignment] = []
    for theme in themes.themes:
        candidates = [a for a in assignments if a.theme_id == theme.theme_id]
        for positive_proxy in (True, False):
            group = [
                a
                for a in candidates
                if ((reviews[a.store, a.review_ref].rating or 0) >= 4) == positive_proxy
            ]
            group.sort(key=lambda a: (-a.confidence, a.store, a.review_ref))
            selected.extend(group[: settings.evidence_candidates_per_group])
    dataset_version = None
    if dataset_path is not None:
        dataset = load_evaluation(dataset_path)
        if dataset.theme_hash != themes.fingerprint():
            raise ValueError("EVALUATION_TAXONOMY_MISMATCH")
        cases = [c for c in dataset.cases if c.split == "evaluation"]
        for case in cases:
            identity = (case.review.store, case.review.review_ref)
            if identity not in reviews or reviews[identity] != case.review:
                raise ValueError("EVALUATION_SOURCE_MISMATCH")
        wanted = {(c.review.store, c.review.review_ref) for c in cases}
        selected = [
            a
            for a in assignments
            if a.outcome == "classified" and (a.store, a.review_ref) in wanted
        ]
        dataset_version = dataset.version
    failures = []
    hits = 0
    updated = {(a.store, a.review_ref): a for a in assignments}
    for assignment in selected:
        review = reviews[assignment.store, assignment.review_ref]
        safe_candidates = (
            safe_sentences(review.text) if "[redacted]" in review.text else []
        )
        request_instruction = instruction
        if "[redacted]" in review.text:
            request_instruction += (
                "\nSafe-sentences-1: full text contains redaction and is not quotable. "
                "Choose only a supplied safe_span_candidate with its exact offsets. "
                "Return evidence=[] if no safe candidate supports this topic."
            )
        key = digest(
            {
                "mode": "evidence",
                "review": compact(review),
                "assignment": assignment.model_dump(mode="json"),
                "themes": themes.fingerprint(),
                "prompt": digest(request_instruction),
                "provider": settings.provider,
                "model": settings.model,
                "reasoning_effort": settings.reasoning_effort,
            }
        )
        cached = store.connection.execute(
            "SELECT payload FROM analysis_cache WHERE cache_key=?", (key,)
        ).fetchone()
        try:
            if cached:
                try:
                    result = Assignment.model_validate_json(cached[0])
                    validate_assignment(result, review, themes)
                    hits += 1
                except ValueError:
                    cached = None
            if not cached:
                # Full-span lengths remove model arithmetic from evidence retrieval.
                payload = {
                    "themes": [
                        {
                            "theme_id": assignment.theme_id,
                            "name": "Assigned topic",
                            "definition": "Preserve this already assigned topic",
                        }
                    ],
                    "reviews": [
                        {
                            **compact(review),
                            "assigned_theme_id": assignment.theme_id,
                            "full_text_span": {
                                "field": "text",
                                "start": 0,
                                "end": len(review.text),
                            },
                            "full_title_span": {
                                "field": "title",
                                "start": 0,
                                "end": len(review.title),
                            },
                            "safe_span_candidates": safe_candidates,
                        }
                    ],
                }
                schema = EvidenceResponse.model_json_schema()
                fields = schema["properties"]
                for name, value in (
                    ("store", review.store),
                    ("review_ref", review.review_ref),
                ):
                    fields[name]["enum"] = [value]
                spans = schema["$defs"]["Span"]["properties"]
                for span_name, span_value in (
                    ("field", "text"),
                    ("start", 0),
                    ("end", len(review.text)),
                ):
                    spans[span_name]["enum"] = [span_value]
                if "[redacted]" in review.text and safe_candidates:
                    variants = []
                    for candidate in safe_candidates:
                        variant = json.loads(json.dumps(schema["$defs"]["Span"]))
                        for name in ("field", "start", "end"):
                            variant["properties"][name]["enum"] = [candidate[name]]
                        variants.append(variant)
                    schema["$defs"]["Span"] = {"anyOf": variants}
                elif "[redacted]" in review.text:
                    schema["properties"]["evidence"]["maxItems"] = 0
                response = EvidenceResponse.model_validate(
                    client.complete(request_instruction, payload, schema)
                )
                if (response.store, response.review_ref) != (
                    review.store,
                    review.review_ref,
                ):
                    raise ValueError("EVIDENCE_REFERENCE_MISMATCH")
                result = assignment.model_copy(update={"evidence": response.evidence})
                validate_assignment(result, review, themes)
            if result.theme_id != assignment.theme_id or result.outcome != "classified":
                raise ValueError("EVIDENCE_CHANGED_TOPIC")
            # Only spans are enriched; classification/metrics remain authoritative.
            enriched = assignment.model_copy(update={"evidence": result.evidence})
            updated[assignment.store, assignment.review_ref] = enriched
            with store.connection:
                store.connection.execute(
                    "INSERT INTO analysis_cache VALUES (?,?) ON CONFLICT(cache_key) "
                    "DO UPDATE SET payload=excluded.payload",
                    (key, result.model_dump_json()),
                )
        except ValueError as exc:
            failures.append(
                {
                    "store": assignment.store,
                    "review_ref": assignment.review_ref,
                    "reason": str(exc)
                    if isinstance(exc, ModelError)
                    else "EVIDENCE_SELECTION_FAILED",
                }
            )
    items = [
        entry
        for a in updated.values()
        for entry in evidence_items(a, reviews[a.store, a.review_ref], themes)
    ]
    selection_id = uuid4().hex
    output = original / "evidence-selections" / selection_id
    output.mkdir(parents=True, exist_ok=False)
    (output / "assignments.jsonl").write_text(
        "".join(a.model_dump_json() + "\n" for a in updated.values())
    )
    (output / "evidence.json").write_text(
        json.dumps(items, ensure_ascii=False, indent=2) + "\n"
    )
    summary = {
        "analysis_id": analysis_id,
        "configuration_hash": settings.fingerprint(),
        "provider": settings.provider,
        "model": settings.model,
        "reasoning_effort": settings.reasoning_effort,
        "schema_version": "evidence-2",
        "redacted_candidate_policy": "safe-sentences-1; at most 8 exact safe sentences",
        "evaluation_dataset_version": dataset_version,
        "selection_id": selection_id,
        "status": "INCOMPLETE" if failures else "EVIDENCE_SELECTED",
        "theme_hash": themes.fingerprint(),
        "prompt_hash": digest(instruction),
        "selected_reviews": len(selected),
        "cache_hits": hits,
        "evidence_spans": len(items),
        "positive_spans": sum(e["polarity"] == "positive" for e in items),
        "failures": failures,
        "rejected_source_spans": source_rejections,
        "usage": client.usage(),
        "sampling": f"up to {settings.evidence_candidates_per_group} rating>=4 and "
        f"{settings.evidence_candidates_per_group} other classified reviews per topic; "
        "rating is retrieval proxy, not inferred polarity",
        "publication_ready": False,
    }
    if dataset_version is not None:
        summary["sampling"] = (
            "all classified held-out reviews; human labels never sent to the model"
        )
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    store.record_stage(
        row[0],
        "evidence/" + selection_id,
        StageStatus.FAILED if failures else StageStatus.ANALYZED,
        float(client.usage().get("duration_seconds", 0)),
        "EVIDENCE_INCOMPLETE" if failures else None,
    )
    return summary
