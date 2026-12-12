"""Checkpoint every batch; failures never count as complete topic analysis."""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

from pydantic import ValidationError

from groww_pulse import __version__
from groww_pulse.analysis.contracts import (
    QUALITY_VERSION,
    SCHEMA_VERSION,
    Assignment,
    BatchResponse,
    ThemeSet,
    digest,
)
from groww_pulse.analysis.evidence import (
    evidence_items,
    reject_bad_spans,
    validate_assignment,
)
from groww_pulse.analysis.metrics import calculate
from groww_pulse.analysis.model_client import (
    Client,
    ModelError,
    request_estimate,
    strict_schema,
)
from groww_pulse.analysis.themes import compact, prompt
from groww_pulse.config import Settings
from groww_pulse.ingestion.normalization import generic_feedback, normalize
from groww_pulse.ingestion.privacy import POLICY_VERSION
from groww_pulse.models import Review, StageStatus
from groww_pulse.storage import Store

GENERIC_WORDS = frozenset(
    "good nice best bad worst awesome excellent amazing great super superb osm "
    "fantastic wonderful perfect love loved lovely ok okay very really so too much "
    "app application groww is it this that a an the and but not no for me my i you "
    "thank thanks thankyou to use using of as with all overall experience better "
    "most ever satisfied satisfying happy helpful one".split()
)


def generic_phrase(text: str) -> bool:
    """Conservative sentiment-only English phrases; feature words are excluded."""
    words = re.findall(r"[^\W\d_]+", text.casefold(), re.UNICODE)
    return (
        bool(words)
        and not any(c.isdigit() for c in text)
        and (set(words) <= GENERIC_WORDS or words == ["slow"])
    )


def cache_key(
    review: Review, themes: ThemeSet, settings: Settings, instruction: str
) -> str:
    return digest(
        {
            "review": review.model_dump(mode="json"),
            "themes": themes.fingerprint(),
            "provider": settings.provider,
            "model": settings.model,
            "reasoning_effort": settings.reasoning_effort,
            "prompt": digest(instruction),
            "schema": SCHEMA_VERSION,
            "quality": QUALITY_VERSION,
            "privacy": POLICY_VERSION,
        }
    )


def payload(themes: ThemeSet, reviews: list[Review]) -> dict[str, Any]:
    return {
        "themes": [
            {"theme_id": t.theme_id, "name": t.name, "definition": t.definition}
            for t in themes.themes
        ],
        "reviews": [compact(r) for r in reviews],
    }


def classify_batch(
    client: Client,
    themes: ThemeSet,
    reviews: list[Review],
    instruction: str,
    evidence_rejections: list[dict[str, str]] | None = None,
) -> list[Assignment]:
    schema = BatchResponse.model_json_schema()
    fields = schema["$defs"]["Assignment"]["properties"]
    fields["theme_id"] = {
        "anyOf": [
            {"type": "string", "enum": [t.theme_id for t in themes.themes]},
            {"type": "null"},
        ]
    }
    fields["review_ref"]["enum"] = sorted({r.review_ref for r in reviews})
    fields["store"]["enum"] = sorted({r.store for r in reviews})
    schema["properties"]["assignments"]["minItems"] = len(reviews)
    schema["properties"]["assignments"]["maxItems"] = len(reviews)
    result = BatchResponse.model_validate(
        client.complete(
            instruction,
            payload(themes, reviews),
            schema,
        )
    )
    known = {(r.store, r.review_ref): r for r in reviews}
    found = [(a.store, a.review_ref) for a in result.assignments]
    if len(found) != len(set(found)) or set(found) != set(known):
        raise ValueError("BATCH_REFERENCE_MISMATCH")
    validated = []
    for assignment in result.assignments:
        review = known[assignment.store, assignment.review_ref]
        if evidence_rejections is None:
            validate_assignment(assignment, review, themes)
        else:
            assignment, reasons = reject_bad_spans(assignment, review, themes)
            evidence_rejections.extend(
                {
                    "store": assignment.store,
                    "review_ref": assignment.review_ref,
                    "reason": reason,
                }
                for reason in reasons
            )
        validated.append(assignment)
    return validated


def analyze(
    store: Store,
    settings: Settings,
    execution_id: str,
    themes: ThemeSet,
    client: Client,
) -> dict[str, Any]:
    started = time.monotonic()
    imported = store.inspect(execution_id).get("import_summary")
    if not imported:
        raise ValueError("COMPLETED_IMPORT_REQUIRED")
    reviews = list(store.iter_run_reviews(execution_id, current_week=True))
    instruction = prompt("review_classification")
    analysis_id = uuid4().hex
    assignments: dict[tuple[str, str], Assignment] = {}
    failures: dict[tuple[str, str], str] = {}
    evidence_rejections: list[dict[str, str]] = []
    known = {(r.store, r.review_ref): r for r in reviews}
    pending = []
    cache_hits = 0
    deterministic_generic = 0
    keys = {}
    for review in reviews:
        identity = (review.store, review.review_ref)
        key = cache_key(review, themes, settings, instruction)
        keys[identity] = key
        cached = store.connection.execute(
            "SELECT payload FROM analysis_cache WHERE cache_key=?", (key,)
        ).fetchone()
        if cached:
            try:
                assignment = Assignment.model_validate_json(cached[0])
                assignment, reasons = reject_bad_spans(assignment, review, themes)
                evidence_rejections.extend(
                    {
                        "store": assignment.store,
                        "review_ref": assignment.review_ref,
                        "reason": reason,
                    }
                    for reason in reasons
                )
                assignments[identity] = assignment
                cache_hits += 1
                continue
            except (ValueError, ValidationError):
                pass
        _, flags = normalize(
            review.model_dump(mode="json"),
            {k: k for k in Review.model_fields},
            "Asia/Kolkata",
            None,
        )
        if (flags["generic_feedback"] or generic_phrase(review.text)) and (
            generic_feedback(review.title) or generic_phrase(review.title)
        ):
            # The existing narrow eligibility heuristic recognizes no specific topic.
            # This is explicit policy routing, not model language/sentiment inference.
            assignments[identity] = Assignment(
                store=review.store,
                review_ref=review.review_ref,
                theme_id=None,
                outcome="generic"
                if any(c.isalnum() for c in review.text)
                else "irrelevant",
                language="English"
                if any(c.isalnum() for c in review.text)
                else "unknown",
                confidence=1.0,
                evidence=[],
            )
            deterministic_generic += 1
        else:
            pending.append(review)

    # Equal model inputs can share a classification, but retain separate source
    # records/counts and revalidate copied spans against every target review.
    groups: dict[tuple[str, str], list[Review]] = {}
    by_content: dict[str, Review] = {}
    representatives = []
    for review in pending:
        content = digest(
            {k: v for k, v in compact(review).items() if k != "review_ref"}
        )
        if content not in by_content:
            by_content[content] = review
            representatives.append(review)
        representative = by_content[content]
        groups.setdefault((representative.store, representative.review_ref), []).append(
            review
        )
    pending = representatives
    duplicate_reuse = 0

    # Enforce both input and worst-case per-review output room before dispatch.
    schema = strict_schema(BatchResponse.model_json_schema())
    batches: list[list[Review]] = []
    batch: list[Review] = []
    for review in pending:
        try:
            candidate = batch + [review]
            over = (
                len(candidate) > settings.batch_size
                or len(candidate) * settings.expected_output_tokens_per_review
                > settings.response_tokens
                or request_estimate(instruction, payload(themes, candidate), schema)
                > settings.batch_input_tokens
            )
            if over and batch:
                batches.append(batch)
                batch = []
            if (
                request_estimate(instruction, payload(themes, [review]), schema)
                > settings.batch_input_tokens
                or settings.response_tokens < settings.expected_output_tokens_per_review
            ):
                failures[review.store, review.review_ref] = "RECORD_RESOURCE_LIMIT"
            else:
                batch.append(review)
        except ValueError:
            failures[review.store, review.review_ref] = "SOURCE_PRIVACY_CHECK_FAILED"
    if batch:
        batches.append(batch)

    with store.connection:
        store.connection.execute(
            "INSERT INTO analyses VALUES (?,?,?)",
            (analysis_id, execution_id, json.dumps({"status": "IN_PROGRESS"})),
        )

    def checkpoint(items: list[Assignment]) -> None:
        nonlocal duplicate_reuse
        expanded = []
        for assignment in items:
            identity = (assignment.store, assignment.review_ref)
            for review in groups.get(identity, [known[identity]]):
                copied = assignment.model_copy(
                    update={"store": review.store, "review_ref": review.review_ref}
                )
                validate_assignment(copied, review, themes)
                expanded.append(copied)
                duplicate_reuse += (review.store, review.review_ref) != identity
        with store.connection:
            for assignment in expanded:
                identity = (assignment.store, assignment.review_ref)
                review = known[identity]
                assignments[identity] = assignment
                store.connection.execute(
                    "INSERT INTO analysis_cache VALUES (?,?) ON CONFLICT(cache_key) "
                    "DO UPDATE SET payload=excluded.payload",
                    (keys[identity], assignment.model_dump_json()),
                )
                store.connection.execute(
                    "INSERT INTO assignments VALUES (?,?,?,?,?)",
                    (
                        analysis_id,
                        *identity,
                        digest(review.model_dump(mode="json")),
                        assignment.model_dump_json(),
                    ),
                )
            store.connection.execute(
                "UPDATE analyses SET summary=? WHERE analysis_id=?",
                (
                    json.dumps(
                        {
                            "status": "IN_PROGRESS",
                            "analysis_id": analysis_id,
                            "processed": len(assignments),
                            "eligible": len(reviews),
                            "failed_so_far": len(failures),
                            "usage": client.usage(),
                        }
                    ),
                    analysis_id,
                ),
            )

    checkpoint(list(assignments.values()))
    with ThreadPoolExecutor(max_workers=settings.concurrency) as pool:
        # Submit only one bounded wave at a time; no unbounded queue/reservations.
        for offset in range(0, len(batches), settings.concurrency):
            wave = batches[offset : offset + settings.concurrency]
            futures = [
                pool.submit(
                    classify_batch, client, themes, b, instruction, evidence_rejections
                )
                for b in wave
            ]
            for records, future in zip(wave, futures, strict=True):
                try:
                    checkpoint(future.result())
                except (ValueError, OSError) as exc:
                    code = str(exc) if not isinstance(exc, ValidationError) else ""
                    reason = (
                        str(exc)
                        if isinstance(exc, ModelError)
                        else "MODEL_CONTRACT_INVALID"
                        if isinstance(exc, ValidationError)
                        else code
                        if code
                        in {
                            "BATCH_REFERENCE_MISMATCH",
                            "UNKNOWN_THEME",
                            "UNKNOWN_REFERENCE",
                            "SOURCE_PRIVACY_CHECK_FAILED",
                        }
                        else "BATCH_FAILED"
                    )
                    for review in records:
                        for target in groups.get(
                            (review.store, review.review_ref), [review]
                        ):
                            failures[target.store, target.review_ref] = reason
    for identity in known.keys() - assignments.keys() - failures.keys():
        failures[identity] = "NOT_PROCESSED"
    items = list(assignments.values())
    metrics = calculate(items, themes, len(reviews), len(failures))
    evidence = [
        entry
        for a in items
        for entry in evidence_items(a, known[a.store, a.review_ref], themes)
    ]
    evidence.sort(
        key=lambda e: (
            not bool(e["preferred_length"]),
            -float(str(e["confidence"])),
            str(e["store"]),
            str(e["review_ref"]),
            int(str(e["start"])),
        )
    )
    status = "NO_DATA" if not reviews else "INCOMPLETE" if failures else "ANALYZED"
    summary = {
        "analysis_id": analysis_id,
        "execution_id": execution_id,
        "status": status,
        "theme_hash": themes.fingerprint(),
        "themes_human_reviewed": themes.human_reviewed,
        "provider": settings.provider,
        "model": settings.model,
        "reasoning_effort": settings.reasoning_effort,
        "prompt_hash": digest(instruction),
        "schema_version": SCHEMA_VERSION,
        "code_version": __version__,
        "configuration_hash": settings.fingerprint(),
        "limits": {
            k: getattr(settings, k)
            for k in (
                "max_tokens",
                "max_calls",
                "max_seconds",
                "max_cost_usd",
                "batch_size",
                "batch_input_tokens",
                "response_tokens",
                "expected_output_tokens_per_review",
                "concurrency",
                "max_retries",
                "request_interval_seconds",
                "input_usd_per_million",
                "output_usd_per_million",
            )
        },
        "quality_policy": QUALITY_VERSION,
        "cache_hits": cache_hits,
        "deterministic_generic": deterministic_generic,
        "identical_content_reuse": duplicate_reuse,
        "unique_model_reviews": len(pending),
        "generic_routing": "classification-2: finite English generic lexicon; "
        "titles still reach the model; emoji/punctuation-only feedback is irrelevant; "
        "confidence 1 denotes policy decision, not model probability",
        "cache_hit_rate": cache_hits / len(reviews) if reviews else 0.0,
        "metrics": metrics,
        "coverage_complete": imported["coverage_complete"],
        "source_coverage": imported["stores"],
        "usage": client.usage(),
        "duration_seconds": time.monotonic() - started,
        "batch_size_limit": settings.batch_size,
        "concurrency": settings.concurrency,
        "evaluation_status": "not evaluated; run evaluate with reviewed labels",
        "evidence_rejections": evidence_rejections,
        "publication_ready": False,
        "failures": [
            {"store": k[0], "review_ref": k[1], "reason": v}
            for k, v in sorted(failures.items())
        ],
    }
    output = settings.analysis_dir / analysis_id
    output.mkdir(parents=True, exist_ok=False)
    (output / "themes.json").write_text(themes.model_dump_json(indent=2) + "\n")
    (output / "assignments.jsonl").write_text(
        "".join(
            a.model_dump_json() + "\n"
            for a in sorted(items, key=lambda a: (a.store, a.review_ref))
        )
    )
    (output / "evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n"
    )
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    with store.connection:
        store.connection.execute(
            "UPDATE analyses SET summary=? WHERE analysis_id=?",
            (json.dumps(summary), analysis_id),
        )
    store.record_stage(
        execution_id,
        "analysis/" + analysis_id,
        StageStatus.NO_DATA
        if not reviews
        else StageStatus.FAILED
        if failures
        else StageStatus.ANALYZED,
        summary["duration_seconds"],
        "ANALYSIS_INCOMPLETE" if failures else None,
    )
    return summary
