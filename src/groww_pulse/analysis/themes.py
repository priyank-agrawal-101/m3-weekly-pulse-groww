"""Deterministic historical sampling and immutable taxonomy proposals."""

from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from groww_pulse.analysis.contracts import (
    SampleReference,
    ThemeProposal,
    ThemeSet,
    digest,
)
from groww_pulse.analysis.evidence import safe_review
from groww_pulse.analysis.model_client import Client
from groww_pulse.config import Settings
from groww_pulse.models import Review
from groww_pulse.storage import Store

PROMPTS = Path(__file__).resolve().parents[1] / "prompts"


def prompt(name: str) -> str:
    return (PROMPTS / (name + ".md")).read_text()


def compact(review: Review) -> dict[str, Any]:
    safe_review(review)
    return {
        "store": review.store,
        "review_ref": review.review_ref,
        "text": review.text,
        "title": review.title,
        "rating": review.rating,
    }


def sample_history(reviews: list[Review], size: int) -> list[Review]:
    strata: dict[tuple[str, int, str, str], deque[Review]] = defaultdict(deque)
    for review in sorted(reviews, key=lambda r: (r.store, r.review_ref)):
        length = "short" if len(review.text.split()) < 6 else "long"
        script = (
            "devanagari"
            if any("\u0900" <= c <= "\u097f" for c in review.text)
            else "non_ascii"
            if not review.text.isascii()
            else "ascii"
        )
        strata[(review.store, review.rating or 0, length, script)].append(review)
    result: list[Review] = []
    groups = [strata[k] for k in sorted(strata)]
    while groups and len(result) < size:
        for group in groups:
            if len(result) == size:
                break
            result.append(group.popleft())
        groups = [g for g in groups if g]
    return result


def discover(
    store: Store, settings: Settings, execution_id: str, client: Client
) -> tuple[ThemeSet, dict[str, Any]]:
    imported = store.inspect(execution_id).get("import_summary")
    if not imported:
        raise ValueError("COMPLETED_IMPORT_REQUIRED")
    history = [
        Review.model_validate_json(r[0])
        for r in store.connection.execute(
            "SELECT payload FROM run_reviews WHERE execution_id=? AND current_week=0 "
            "ORDER BY store,review_ref",
            (execution_id,),
        )
    ]
    if not history:
        raise ValueError("HISTORICAL_DISCOVERY_DATA_REQUIRED")
    sample = sample_history(history, settings.discovery_sample_size)
    instruction = prompt("theme_discovery")
    response = client.complete(
        instruction,
        {"reviews": [compact(r) for r in sample]},
        ThemeProposal.model_json_schema(),
    )
    proposal = ThemeProposal.model_validate(response)
    valid = {(r.store, r.review_ref): r for r in sample}
    for theme in proposal.themes:
        for example in theme.examples:
            if (example.store, example.review_ref) not in valid:
                raise ValueError("UNKNOWN_DISCOVERY_REFERENCE")
        # Model-generated theme text must also pass privacy checks before storage.
        from groww_pulse.ingestion.privacy import sanitize

        for text in (theme.name, theme.definition):
            checked = sanitize(text)
            if checked.changed or checked.uncertain:
                raise ValueError("THEME_PRIVACY_CHECK_FAILED")
    themes = ThemeSet(
        themes=proposal.themes,
        discovery_execution_id=execution_id,
        provider=settings.provider,
        model=settings.model or "test",
        prompt_hash=digest(instruction),
        historical_population=len(history),
        sample=[
            SampleReference(
                store=r.store,
                review_ref=r.review_ref,
                content_hash=digest(r.model_dump(mode="json")),
            )
            for r in sample
        ],
        sampling_method="round-robin store/rating/length/script; refs sorted; "
        "historical only; strata are descriptive, not language/semantic labels",
    )
    return themes, client.usage()


def load_themes(path: Path) -> ThemeSet:
    if path.stat().st_size > 1024 * 1024:
        raise ValueError("THEME_FILE_TOO_LARGE")
    result = ThemeSet.model_validate_json(path.read_text())
    from groww_pulse.ingestion.privacy import sanitize

    for theme in result.themes:
        for text in (theme.name, theme.definition):
            checked = sanitize(text)
            if checked.changed or checked.uncertain:
                raise ValueError("THEME_PRIVACY_CHECK_FAILED")
    return result
