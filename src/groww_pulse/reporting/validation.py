"""Hard source/metric/privacy/word checks; semantic acceptance is separate."""

from typing import Any

from groww_pulse.analysis.contracts import Assignment, Span, ThemeSet, digest
from groww_pulse.analysis.evidence import validate_assignment
from groww_pulse.ingestion.privacy import sanitize
from groww_pulse.models import Review
from groww_pulse.reporting.contracts import Pulse
from groww_pulse.reporting.rendering import render_text


def validate_pulse(
    pulse: Pulse,
    themes: ThemeSet,
    reviews: dict[tuple[str, str], Review],
    assignments: dict[tuple[str, str], Assignment],
    metrics: dict[str, Any],
    positive_available: bool,
) -> dict[str, Any]:
    errors = []
    if pulse.theme_hash != themes.fingerprint():
        errors.append("THEME_VERSION_MISMATCH")
    if (
        pulse.eligible_reviews != metrics["eligible"]
        or pulse.processed_reviews != metrics["processed"]
    ):
        errors.append("REVIEW_COUNT_MISMATCH")
    expected = metrics["top_themes"]
    if len(pulse.themes) != len(expected):
        errors.append("THEME_COUNT_MISMATCH")
    for actual, original in zip(pulse.themes, expected, strict=False):
        if (
            actual.theme_id != original["theme_id"]
            or actual.name != original["name"]
            or actual.count != original["count"]
            or abs(actual.share - original["share_of_eligible"]) > 1e-10
        ):
            errors.append("THEME_METRIC_MISMATCH")
    quoted = set()
    for quote in pulse.quotes:
        identity = quote.store, quote.review_ref
        review, assignment = reviews.get(identity), assignments.get(identity)
        if review is None or assignment is None:
            errors.append("UNKNOWN_QUOTE_REFERENCE")
            continue
        if (
            quote.content_hash != digest(review.model_dump(mode="json"))
            or quote.quote != getattr(review, quote.field)[quote.start : quote.end]
            or quote.theme_id != assignment.theme_id
        ):
            errors.append("QUOTE_SOURCE_MISMATCH")
        try:
            validate_assignment(
                assignment.model_copy(
                    update={
                        "evidence": [
                            Span(
                                field=quote.field,
                                start=quote.start,
                                end=quote.end,
                                polarity=quote.polarity,
                            )
                        ]
                    }
                ),
                review,
                themes,
            )
        except ValueError:
            errors.append("INVALID_QUOTE_SPAN")
        if quote.quote in quoted:
            errors.append("DUPLICATE_QUOTE")
        quoted.add(quote.quote)
    if (
        len(pulse.quotes) < 3
        and "fewer than three usable quotes" not in pulse.shortages
    ):
        errors.append("UNDECLARED_QUOTE_SHORTAGE")
    if (
        len(pulse.actions) < 3
        and "fewer than three supported actions" not in pulse.shortages
    ):
        errors.append("UNDECLARED_ACTION_SHORTAGE")
    if positive_available and not any(q.polarity == "positive" for q in pulse.quotes):
        errors.append("AVAILABLE_POSITIVE_EVIDENCE_OMITTED")
    if (
        not positive_available
        and "no specific positive evidence available" not in pulse.shortages
    ):
        errors.append("UNDECLARED_POSITIVE_SHORTAGE")
    for action in pulse.actions:
        for reference in action.evidence_refs:
            store, _, ref = reference.partition(":")
            assignment = assignments.get((store, ref))
            if assignment is None or assignment.theme_id != action.theme_id:
                errors.append("UNSUPPORTED_ACTION_REFERENCE")
    for text in [
        pulse.working_well,
        pulse.coverage_note,
        *([pulse.trend_note] if pulse.trend_note else []),
        *(a.text for a in pulse.actions),
        *(q.quote for q in pulse.quotes),
    ]:
        checked = sanitize(text)
        if checked.changed or checked.uncertain or "[redacted]" in text:
            errors.append("REPORT_PRIVACY_FAILED")
    text = render_text(pulse)
    words = len(text.split())
    if words > 250:
        errors.append("WORD_LIMIT_EXCEEDED")
    if metrics["failed"] and not pulse.provisional:
        errors.append("INCOMPLETE_ANALYSIS_NOT_DECLARED")
    return {
        "passed": not errors,
        "errors": sorted(set(errors)),
        "word_count": words,
        "content_hash": digest(text),
        "human_acceptance_passed": False,
        "publication_ready": False,
        "semantic_review": "requires an identified reviewer and recorded rubric",
    }
