"""Fixed secondary quality sets; unlabeled candidates never pass acceptance."""

import json
from pathlib import Path
from typing import Any

from pydantic import Field

from groww_pulse.analysis.contracts import digest
from groww_pulse.analysis.evidence import safe_review
from groww_pulse.analysis.secondary import Snapshot, validate_label
from groww_pulse.analysis.sentiment import (
    SECONDARY_VERSION,
    Feedback,
    Journey,
    SecondaryLabel,
    Sentiment,
)
from groww_pulse.analysis.themes import sample_history
from groww_pulse.integrations.google_docs import private_write
from groww_pulse.models import Contract, Review


class SecondaryCase(Contract):
    review: Review
    human_reviewed: bool = False
    reviewer: str | None = None
    expected_sentiment: Sentiment | None = None
    expected_journey: Journey | None = None
    expected_feedback_types: list[Feedback] | None = None
    expected_request_groups: list[str] | None = None
    expected_positive_experiences: list[str] | None = None
    evidence_acceptable: bool | None = None
    notes: str = "Real sanitized candidate; labels and context review required."


class SecondaryEvaluation(Contract):
    version: str
    policy_version: str = SECONDARY_VERSION
    theme_hash: str
    minimum_cases: int = Field(default=20, ge=1)
    minimum_accuracy: float = Field(default=0.85, ge=0, le=1)
    minimum_evidence_acceptance: float = Field(default=0.9, ge=0, le=1)
    cases: list[SecondaryCase] = Field(max_length=500)


def write_secondary_candidates(
    snapshot: Snapshot,
    destination: Path,
    size: int = 60,
    excluded_path: Path | None = None,
) -> dict[str, Any]:
    if not 20 <= size <= 100:
        raise ValueError("SECONDARY_EVALUATION_SIZE_INVALID")
    excluded: set[tuple[str, str]] = set()
    if excluded_path:
        if excluded_path.stat().st_size > 10 * 1024 * 1024:
            raise ValueError("SECONDARY_EVALUATION_EXCLUSION_LIMIT")
        previous = SecondaryEvaluation.model_validate_json(excluded_path.read_text())
        if previous.theme_hash != snapshot.themes.fingerprint():
            raise ValueError("SECONDARY_EVALUATION_EXCLUSION_TAXONOMY")
        excluded = {
            (case.review.store, case.review.review_ref) for case in previous.cases
        }
    reviews = sample_history(
        [
            review
            for identity, review in snapshot.reviews.items()
            if identity not in excluded
        ],
        size,
    )
    dataset = SecondaryEvaluation(
        version="secondary-candidates-1",
        theme_hash=snapshot.themes.fingerprint(),
        cases=[SecondaryCase(review=review) for review in reviews],
    )
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    private_write(destination, dataset.model_dump_json(indent=2) + "\n")
    return {
        "status": "NEEDS_HUMAN_LABELS",
        "cases": len(reviews),
        "dataset_path": str(destination),
        "model_calls": 0,
        "excluded_references": len(excluded),
    }


def evaluate_secondary(
    dataset: SecondaryEvaluation,
    labels: list[SecondaryLabel],
    review_kind: str = "human",
) -> dict[str, Any]:
    if (
        review_kind not in {"human", "assistant"}
        or dataset.policy_version != SECONDARY_VERSION
    ):
        raise ValueError("SECONDARY_EVALUATION_POLICY_INVALID")
    if len(
        {(case.review.store, case.review.review_ref) for case in dataset.cases}
    ) != len(dataset.cases):
        raise ValueError("SECONDARY_EVALUATION_DUPLICATE_SOURCE")
    if len({(label.store, label.review_ref) for label in labels}) != len(labels):
        raise ValueError("SECONDARY_EVALUATION_DUPLICATE_PREDICTION")
    truth = dataset.model_dump(mode="json")
    for case in truth["cases"]:
        for key in ("human_reviewed", "reviewer", "evidence_acceptable", "notes"):
            case.pop(key)
    result: dict[str, Any] = {
        "status": "NEEDS_HUMAN_LABELS",
        "passed": False,
        "human_acceptance_passed": False,
        "review_kind": review_kind,
        "version": dataset.version,
        "dataset_hash": digest(truth),
        "theme_hash": dataset.theme_hash,
        "prediction_hash": digest([label.model_dump(mode="json") for label in labels]),
        "cases": len(dataset.cases),
    }
    for case in dataset.cases:
        safe_review(case.review)
    if len(dataset.cases) < dataset.minimum_cases or any(
        (review_kind == "human" and not case.human_reviewed)
        or not case.reviewer
        or case.expected_sentiment is None
        or case.expected_journey is None
        or case.expected_feedback_types is None
        or case.expected_request_groups is None
        or case.expected_positive_experiences is None
        or case.evidence_acceptable is None
        for case in dataset.cases
    ):
        return result
    by_identity = {(label.store, label.review_ref): label for label in labels}
    fields = {
        "sentiment": "expected_sentiment",
        "journey": "expected_journey",
        "feedback_types": "expected_feedback_types",
        "request_groups": "expected_request_groups",
        "positive_experiences": "expected_positive_experiences",
    }
    hits = {field: 0 for field in fields}
    validity = acceptable = 0
    errors = []
    for case in dataset.cases:
        label = by_identity.get((case.review.store, case.review.review_ref))
        if label is None:
            errors.append(
                {
                    "store": case.review.store,
                    "review_ref": case.review.review_ref,
                    "reason": "MISSING",
                }
            )
            continue
        try:
            validate_label(label, case.review)
        except ValueError:
            errors.append(
                {
                    "store": case.review.store,
                    "review_ref": case.review.review_ref,
                    "reason": "INVALID_SOURCE_OR_CUE",
                }
            )
            continue
        validity += 1
        acceptable += bool(case.evidence_acceptable)
        for field, expected in fields.items():
            actual, wanted = getattr(label, field), getattr(case, expected)
            hits[field] += (
                set(actual) == set(wanted)
                if isinstance(actual, list)
                else actual == wanted
            )
    count = len(dataset.cases)
    scores = {field + "_exact_accuracy": hits[field] / count for field in hits}
    scores.update(
        source_and_cue_validity=validity / count, evidence_acceptance=acceptable / count
    )
    passed = (
        not errors
        and validity == count
        and all(hits[field] / count >= dataset.minimum_accuracy for field in fields)
        and acceptable / count >= dataset.minimum_evidence_acceptance
    )
    result.update(
        status="PASSED" if passed else "FAILED",
        passed=passed,
        human_acceptance_passed=passed and review_kind == "human",
        scores=scores,
        errors=errors,
        thresholds={
            "minimum_accuracy": dataset.minimum_accuracy,
            "minimum_evidence_acceptance": dataset.minimum_evidence_acceptance,
        },
        limitations="Small reviewed set; no population accuracy or causal claim.",
    )
    return result


def evaluate_secondary_files(
    dataset_path: Path,
    labels_path: Path,
    output: Path,
    review_kind: str = "human",
    baseline: Path | None = None,
) -> dict[str, Any]:
    if (
        dataset_path.stat().st_size > 10 * 1024 * 1024
        or labels_path.stat().st_size > 20 * 1024 * 1024
    ):
        raise ValueError("SECONDARY_EVALUATION_FILE_LIMIT")
    dataset = SecondaryEvaluation.model_validate_json(dataset_path.read_text())
    metadata = labels_path.parent / "result.json"
    if (
        not metadata.exists()
        or metadata.stat().st_size > 10 * 1024 * 1024
        or json.loads(metadata.read_text()).get("theme_hash") != dataset.theme_hash
    ):
        raise ValueError("SECONDARY_EVALUATION_TAXONOMY_MISMATCH")
    labels = [
        SecondaryLabel.model_validate_json(line)
        for line in labels_path.read_text().splitlines()
        if line.strip()
    ]
    result = evaluate_secondary(dataset, labels, review_kind)
    if baseline is not None:
        if baseline.stat().st_size > 1024 * 1024:
            raise ValueError("SECONDARY_BASELINE_LIMIT")
        previous = json.loads(baseline.read_text())
        if not previous.get("passed") or any(
            previous.get(k) != result.get(k)
            for k in ("dataset_hash", "version", "theme_hash", "review_kind")
        ):
            raise ValueError("SECONDARY_BASELINE_MISMATCH_OR_NOT_PASSED")
        regressions = [
            key
            for key, value in previous["scores"].items()
            if result.get("scores", {}).get(key, -1) < value
        ]
        result["baseline_comparison"] = {
            "passed": not regressions,
            "regressions": regressions,
        }
        if regressions:
            result.update(
                status="FAILED_REGRESSION", passed=False, human_acceptance_passed=False
            )
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    private_write(output, json.dumps(result, indent=2) + "\n")
    return result
