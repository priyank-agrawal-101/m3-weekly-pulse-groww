"""Exact source-span validation and evidence-only selection."""

import unicodedata

from groww_pulse.analysis.contracts import Assignment, ThemeSet
from groww_pulse.ingestion.normalization import generic_feedback, normalize
from groww_pulse.ingestion.privacy import sanitize
from groww_pulse.models import Review

QUOTE_ERRORS = {
    "INVALID_SPAN",
    "UNUSABLE_SPAN",
    "SPAN_PRIVACY_CHECK_FAILED",
    "PARTIAL_WORD_SPAN",
}


def word_character(char: str) -> bool:
    return unicodedata.category(char)[0] in {"L", "M", "N"} or char in "_'’"


def safe_review(review: Review) -> None:
    for text in (review.text, review.title):
        result = sanitize(text)
        if result.changed or result.uncertain:
            raise ValueError("SOURCE_PRIVACY_CHECK_FAILED")


def validate_assignment(
    assignment: Assignment, review: Review, themes: ThemeSet
) -> None:
    if (assignment.store, assignment.review_ref) != (review.store, review.review_ref):
        raise ValueError("UNKNOWN_REFERENCE")
    if assignment.theme_id is not None and assignment.theme_id not in {
        t.theme_id for t in themes.themes
    }:
        raise ValueError("UNKNOWN_THEME")
    metadata = sanitize(assignment.language)
    if metadata.changed or metadata.uncertain:
        raise ValueError("MODEL_METADATA_PRIVACY_CHECK_FAILED")
    safe_review(review)
    for span in assignment.evidence:
        text = getattr(review, span.field)
        if not 0 <= span.start < span.end <= len(text):
            raise ValueError("INVALID_SPAN")
        if (
            span.start
            and word_character(text[span.start - 1])
            and word_character(text[span.start])
        ) or (
            span.end < len(text)
            and word_character(text[span.end - 1])
            and word_character(text[span.end])
        ):
            raise ValueError("PARTIAL_WORD_SPAN")
        excerpt = text[span.start : span.end]
        if "[redacted]" in excerpt or not any(c.isalnum() for c in excerpt):
            raise ValueError("UNUSABLE_SPAN")
        checked = sanitize(excerpt)
        if checked.changed or checked.uncertain:
            raise ValueError("SPAN_PRIVACY_CHECK_FAILED")


def reject_bad_spans(
    assignment: Assignment, review: Review, themes: ThemeSet
) -> tuple[Assignment, list[str]]:
    validate_assignment(assignment.model_copy(update={"evidence": []}), review, themes)
    accepted = []
    rejected = []
    for span in assignment.evidence:
        try:
            validate_assignment(
                assignment.model_copy(update={"evidence": [span]}), review, themes
            )
            accepted.append(span)
        except ValueError as exc:
            if str(exc) not in QUOTE_ERRORS:
                raise
            rejected.append(str(exc))
    return assignment.model_copy(update={"evidence": accepted}), rejected


def evidence_items(
    assignment: Assignment, review: Review, themes: ThemeSet
) -> list[dict[str, object]]:
    validate_assignment(assignment, review, themes)
    # The ingestion flag is an evidence heuristic, never a classification filter.
    _, flags = normalize(
        review.model_dump(mode="json"),
        {k: k for k in Review.model_fields},
        "Asia/Kolkata",
        None,
    )
    if flags["generic_feedback"] and generic_feedback(review.title):
        return []
    return [
        {
            "store": review.store,
            "review_ref": review.review_ref,
            "theme_id": assignment.theme_id,
            **span.model_dump(),
            "text": getattr(review, span.field)[span.start : span.end],
            "preferred_length": len(
                getattr(review, span.field)[span.start : span.end].split()
            )
            >= 6,
            "confidence": assignment.confidence,
        }
        for span in assignment.evidence
    ]
