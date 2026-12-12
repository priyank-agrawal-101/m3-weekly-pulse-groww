"""Human-label quality gates; unreviewed candidates cannot pass evaluation."""

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import Field

from groww_pulse.analysis.contracts import Assignment, ThemeSet, digest
from groww_pulse.analysis.evidence import validate_assignment
from groww_pulse.models import Contract, Review


class EvaluationCase(Contract):
    review: Review
    split: Literal["evaluation", "tuning"]
    human_reviewed: bool
    reviewer: str | None
    expected_theme_id: str | None
    expected_outcome: (
        Literal[
            "classified",
            "generic",
            "irrelevant",
            "unsupported_language",
            "unclassified",
        ]
        | None
    )
    expected_language: str | None
    positive_evidence_expected: bool | None
    # Human scores the model-selected spans for topic specificity and context.
    evidence_acceptable: bool | None
    notes: str


class EvaluationSet(Contract):
    version: str
    theme_hash: str
    minimum_cases: int = Field(default=20, ge=1)
    minimum_accuracy: float = Field(default=0.85, ge=0, le=1)
    minimum_positive_recall: float = Field(default=0.8, ge=0, le=1)
    minimum_language_accuracy: float = Field(default=0.8, ge=0, le=1)
    minimum_evidence_acceptance: float = Field(default=0.9, ge=0, le=1)
    cases: list[EvaluationCase]


def evaluate(
    dataset: EvaluationSet,
    themes: ThemeSet,
    assignments: list[Assignment],
    review_kind: Literal["human", "assistant"] = "human",
) -> dict[str, Any]:
    truth = dataset.model_dump(mode="json")
    for case in truth["cases"]:
        # Candidate-specific evidence scores and reviewer audit notes may change
        # while the held-out reviews, expected labels and thresholds stay fixed.
        for key in ("evidence_acceptable", "human_reviewed", "reviewer", "notes"):
            case.pop(key)
    dataset_hash = digest(truth)
    prediction_hash = digest(
        [
            a.model_dump(mode="json")
            for a in sorted(assignments, key=lambda a: (a.store, a.review_ref))
        ]
    )
    if dataset.theme_hash != themes.fingerprint():
        raise ValueError("EVALUATION_TAXONOMY_MISMATCH")
    identities = [(a.store, a.review_ref) for a in assignments]
    if len(identities) != len(set(identities)):
        raise ValueError("DUPLICATE_ASSIGNMENT")
    found = {(a.store, a.review_ref): a for a in assignments}
    reviewed = [c for c in dataset.cases if c.split == "evaluation"]
    if len({(c.review.store, c.review.review_ref) for c in dataset.cases}) != len(
        dataset.cases
    ):
        raise ValueError("EVALUATION_SPLIT_OVERLAP")
    if len(reviewed) < dataset.minimum_cases or any(
        (review_kind == "human" and not c.human_reviewed)
        or not c.reviewer
        or c.expected_outcome is None
        or c.expected_language is None
        or c.positive_evidence_expected is None
        or c.evidence_acceptable is None
        for c in reviewed
    ):
        return {
            "status": "NEEDS_HUMAN_LABELS",
            "review_kind": review_kind,
            "human_acceptance_passed": False,
            "passed": False,
            "evaluation_cases": len(reviewed),
            "dataset_version": dataset.version,
            "dataset_hash": dataset_hash,
            "prediction_hash": prediction_hash,
            "theme_hash": dataset.theme_hash,
        }
    correct = language = positive_hits = positive_total = fidelity = accepted = 0
    errors = []
    language_groups: dict[str, list[int]] = {}
    for case in reviewed:
        review = case.review
        assignment = found.get((review.store, review.review_ref))
        expected = case.expected_language or "unknown"
        group = language_groups.setdefault(expected, [0, 0])
        group[1] += 1
        positive_total += bool(case.positive_evidence_expected)
        if assignment is None:
            errors.append({"review_ref": review.review_ref, "reason": "MISSING"})
            continue
        try:
            validate_assignment(assignment, review, themes)
            fidelity += 1
        except ValueError:
            errors.append({"review_ref": review.review_ref, "reason": "INVALID"})
            continue
        correct += (
            assignment.theme_id == case.expected_theme_id
            and assignment.outcome == case.expected_outcome
        )
        hit = assignment.language.casefold() == expected.casefold()
        language += hit
        group[0] += hit
        positive_hits += bool(case.positive_evidence_expected) and any(
            s.polarity == "positive" for s in assignment.evidence
        )
        accepted += bool(case.evidence_acceptable)
    count = len(reviewed)
    accuracy = correct / count
    language_accuracy = language / count
    positive_recall = positive_hits / positive_total if positive_total else None
    scores = {
        "topic_and_outcome_accuracy": accuracy,
        "language_accuracy": language_accuracy,
        "language_groups": {
            k: {"count": v[1], "accuracy": v[0] / v[1]}
            for k, v in language_groups.items()
        },
        "positive_evidence_recall": positive_recall,
        "reference_and_span_validity": fidelity / count,
        "human_evidence_acceptance": accepted / count,
    }
    passed = (
        (themes.human_reviewed or review_kind == "assistant")
        and not errors
        and fidelity == count
        and accuracy >= dataset.minimum_accuracy
        and language_accuracy >= dataset.minimum_language_accuracy
        and all(
            v[0] / v[1] >= dataset.minimum_language_accuracy
            for v in language_groups.values()
        )
        and positive_recall is not None
        and positive_recall >= dataset.minimum_positive_recall
        and accepted / count >= dataset.minimum_evidence_acceptance
    )
    return {
        "status": ("ASSISTANT_REVIEW_PASSED" if passed else "ASSISTANT_REVIEW_FAILED")
        if review_kind == "assistant"
        else "PASSED"
        if passed
        else "FAILED",
        "passed": passed,
        "review_kind": review_kind,
        "human_acceptance_passed": passed and review_kind == "human",
        "dataset_version": dataset.version,
        "dataset_hash": dataset_hash,
        "prediction_hash": prediction_hash,
        "theme_hash": dataset.theme_hash,
        "evaluation_cases": count,
        "scores": scores,
        "errors": errors,
        "thresholds": dataset.model_dump(exclude={"cases"}),
        "limitations": "Small analyst-labeled baseline; confidence is not calibrated",
    }


def load_evaluation(path: Path) -> EvaluationSet:
    if path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("EVALUATION_TOO_LARGE")
    return EvaluationSet.model_validate_json(path.read_text())


def compare_baseline(result: dict[str, Any], path: Path) -> None:
    if path.stat().st_size > 1024 * 1024:
        raise ValueError("BASELINE_TOO_LARGE")
    baseline = json.loads(path.read_text())
    if (
        baseline.get("theme_hash") != result.get("theme_hash")
        or baseline.get("review_kind", "human") != result.get("review_kind", "human")
        or not baseline.get("dataset_hash")
        or baseline.get("dataset_hash") != result.get("dataset_hash")
        or baseline.get("dataset_version") != result.get("dataset_version")
        or not baseline.get("passed")
    ):
        raise ValueError("BASELINE_MISMATCH_OR_NOT_PASSED")
    keys = (
        "topic_and_outcome_accuracy",
        "language_accuracy",
        "positive_evidence_recall",
        "reference_and_span_validity",
        "human_evidence_acceptance",
    )
    scores = result.get("scores", {})
    previous = baseline["scores"]
    regressions = [k for k in keys if scores.get(k) is None or scores[k] < previous[k]]
    for language, group in previous["language_groups"].items():
        current = scores.get("language_groups", {}).get(language)
        if (
            current is None
            or current["count"] != group["count"]
            or current["accuracy"] < group["accuracy"]
        ):
            regressions.append("language/" + language)
    result["baseline_comparison"] = {
        "regressions": regressions,
        "passed": not regressions,
    }
    if regressions:
        result["passed"] = False
        result["status"] = "FAILED_REGRESSION"


def load_assignments(path: Path) -> list[Assignment]:
    if path.stat().st_size > 100 * 1024 * 1024:
        raise ValueError("ASSIGNMENTS_TOO_LARGE")
    with path.open() as stream:
        return [Assignment.model_validate_json(line) for line in stream if line.strip()]


def verify_prediction_taxonomy(path: Path, theme_hash: str) -> None:
    """Reject saved predictions explicitly identified as another taxonomy version."""
    from groww_pulse.analysis.themes import load_themes

    themes_path = path.parent / "themes.json"
    summary_path = path.parent / "summary.json"
    if themes_path.exists() and load_themes(themes_path).fingerprint() != theme_hash:
        raise ValueError("PREDICTION_TAXONOMY_MISMATCH")
    if summary_path.exists():
        if summary_path.stat().st_size > 1024 * 1024:
            raise ValueError("PREDICTION_METADATA_TOO_LARGE")
        recorded = json.loads(summary_path.read_text()).get("theme_hash")
        if recorded is not None and recorded != theme_hash:
            raise ValueError("PREDICTION_TAXONOMY_MISMATCH")


def write_candidates(path: Path, themes: ThemeSet, reviews: list[Review]) -> None:
    cases = [
        EvaluationCase(
            review=r,
            split="evaluation",
            human_reviewed=False,
            reviewer=None,
            expected_theme_id=None,
            expected_outcome=None,
            expected_language=None,
            positive_evidence_expected=None,
            evidence_acceptable=None,
            notes="Real sanitized candidate; human labels and evidence review required",
        )
        for r in reviews
    ]
    dataset = EvaluationSet(
        version="candidate-1", theme_hash=themes.fingerprint(), cases=cases
    )
    with path.open("x") as stream:
        stream.write(
            json.dumps(dataset.model_dump(mode="json"), ensure_ascii=False, indent=2)
            + "\n"
        )
