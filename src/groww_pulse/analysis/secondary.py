"""Read-only secondary analytics from immutable weekly reviews and topic assignments."""

import json
import time
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from pydantic import Field, model_validator

from groww_pulse import __version__
from groww_pulse.agent.tools import EvidenceTools
from groww_pulse.analysis.contracts import Assignment, ThemeSet, digest
from groww_pulse.analysis.evidence import safe_review
from groww_pulse.analysis.feature_requests import EXPERIENCES, REQUESTS, product_labels
from groww_pulse.analysis.journeys import journey
from groww_pulse.analysis.metrics import calculate
from groww_pulse.analysis.sentiment import (
    SECONDARY_VERSION,
    SENTIMENTS,
    SecondaryLabel,
    text_sentiment,
)
from groww_pulse.config import Settings
from groww_pulse.ingestion.privacy import sanitize
from groww_pulse.integrations.google_docs import private_write
from groww_pulse.models import Contract, Review
from groww_pulse.storage import Store


@dataclass
class Snapshot:
    analysis_id: str
    execution_id: str
    week: date
    timezone: str
    themes: ThemeSet
    quality_policy: str
    privacy_policy: str
    provider: str
    reviews: dict[tuple[str, str], Review]
    assignments: dict[tuple[str, str], Assignment]
    sources: dict[str, dict[str, Any]]


def load_snapshot(store: Store, settings: Settings, identifier: str) -> Snapshot:
    tools = EvidenceTools(store, settings, identifier)
    if len(tools.reviews) > settings.max_records:
        raise ValueError("SECONDARY_RECORD_LIMIT")
    for review in tools.reviews.values():
        safe_review(review)
    row = store.connection.execute(
        "SELECT summary FROM analyses WHERE analysis_id=?", (identifier,)
    ).fetchone()
    summary = json.loads(row[0])
    run = store.inspect(tools.execution_id)
    imported = run.get("import_summary", {})
    sources: dict[str, dict[str, Any]] = {name: {} for name in run["source_scope"]}
    for entry in imported.get("inputs", []):
        for name, value in entry.get("manifest", {}).get("sources", {}).items():
            previous = sources.setdefault(name, {})
            previous["source_error_count"] = previous.get(
                "source_error_count", 0
            ) + value.get("source_error_count", 0)
            semantics = value.get("date_semantics")
            if "date_semantics" in previous and previous["date_semantics"] != semantics:
                raise ValueError("SECONDARY_SOURCE_SEMANTICS_CONFLICT")
            previous["date_semantics"] = semantics
            retrieved = entry.get("manifest", {}).get("retrieved_at")
            if retrieved:
                if datetime.fromisoformat(retrieved).tzinfo is None:
                    raise ValueError("SECONDARY_SOURCE_TIME_INVALID")
                previous["retrieved_at"] = retrieved
    return Snapshot(
        identifier,
        tools.execution_id,
        date.fromisoformat(run["week_start"]),
        run["timezone"],
        tools.themes,
        summary.get("quality_policy", "unknown"),
        imported.get("privacy_policy", "unknown"),
        summary.get("provider", "unknown"),
        tools.reviews,
        tools.assignments,
        sources,
    )


class ReviewedLabels(Contract):
    version: str
    policy_version: str
    theme_hash: str
    reviewer: str = Field(min_length=1, max_length=80)
    review_kind: str = Field(pattern=r"^(human|assistant)$")
    labels: list[SecondaryLabel]

    @model_validator(mode="after")
    def unique(self) -> "ReviewedLabels":
        keys = [
            (label.store, label.review_ref, label.content_hash) for label in self.labels
        ]
        if len(set(keys)) != len(keys):
            raise ValueError("SECONDARY_DUPLICATE_REVIEWED_LABEL")
        return self


def validate_label(label: SecondaryLabel, review: Review) -> None:
    safe_review(review)
    if (label.store, label.review_ref, label.content_hash, label.policy_version) != (
        review.store,
        review.review_ref,
        digest(review.model_dump(mode="json")),
        SECONDARY_VERSION,
    ):
        raise ValueError("SECONDARY_SOURCE_OR_POLICY_MISMATCH")
    for cue in label.cues:
        text = getattr(review, cue.field)
        checked = sanitize(cue.text)
        if (
            not 0 <= cue.start < cue.end <= len(text)
            or text[cue.start : cue.end] != cue.text
            or checked.changed
            or checked.uncertain
            or "[redacted]" in cue.text
        ):
            raise ValueError("SECONDARY_INVALID_CUE")
    if (
        not set(label.request_groups) <= REQUESTS.keys()
        or not set(label.positive_experiences) <= EXPERIENCES.keys()
    ):
        raise ValueError("SECONDARY_UNKNOWN_GROUP")
    kinds = {c.kind for c in label.cues}
    required = {
        "positive": {"sentiment:positive"},
        "negative": {"sentiment:negative"},
        "mixed": {"sentiment:positive", "sentiment:negative"},
        "neutral": {"sentiment:neutral"},
        "uncertain": set(),
    }[label.sentiment]
    if not required <= kinds:
        raise ValueError("SECONDARY_SENTIMENT_EVIDENCE_REQUIRED")
    stages = {
        kind.removeprefix("journey:") for kind in kinds if kind.startswith("journey:")
    }
    if (
        label.journey == "cross-journey"
        and len(stages & {"signup", "kyc", "funding", "investing", "withdrawals"}) < 2
    ):
        raise ValueError("SECONDARY_JOURNEY_EVIDENCE_REQUIRED")
    if (
        label.journey not in {"unknown", "cross-journey"}
        and label.journey not in stages
    ):
        raise ValueError("SECONDARY_JOURNEY_EVIDENCE_REQUIRED")
    for feedback in label.feedback_types:
        needed = (
            "sentiment:positive" if feedback == "praise" else "feedback:" + feedback
        )
        if feedback != "other" and needed not in kinds:
            raise ValueError("SECONDARY_FEEDBACK_EVIDENCE_REQUIRED")
    for key in label.request_groups:
        if "request:" + key not in kinds:
            raise ValueError("SECONDARY_REQUEST_EVIDENCE_REQUIRED")
    for key in label.positive_experiences:
        if "experience:" + key not in kinds:
            raise ValueError("SECONDARY_EXPERIENCE_EVIDENCE_REQUIRED")


def classify(review: Review) -> SecondaryLabel:
    sentiment, sentiment_cues = text_sentiment(review)
    stage, journey_cues = journey(review)
    feedback, requests, experiences, product_cues = product_labels(review, sentiment)
    cues = list(
        {
            (c.field, c.start, c.end, c.kind): c
            for c in sentiment_cues + journey_cues + product_cues
        }.values()
    )
    label = SecondaryLabel(
        store=review.store,
        review_ref=review.review_ref,
        content_hash=digest(review.model_dump(mode="json")),
        sentiment=sentiment,
        journey=stage,
        feedback_types=feedback,
        request_groups=requests,
        positive_experiences=experiences,
        cues=cues,
    )
    validate_label(label, review)
    return label


def label_snapshot(
    store: Store,
    snapshot: Snapshot,
    overrides: dict[tuple[str, str, str], SecondaryLabel],
) -> tuple[list[SecondaryLabel], int]:
    labels = []
    hits = 0
    for identity, review in sorted(snapshot.reviews.items()):
        content_hash = digest(review.model_dump(mode="json"))
        override = overrides.get((*identity, content_hash))
        key = digest(
            {
                "mode": "secondary",
                "policy": SECONDARY_VERSION,
                "privacy_policy": snapshot.privacy_policy,
                "classification_policy": snapshot.quality_policy,
                "theme_hash": snapshot.themes.fingerprint(),
                "source_hash": content_hash,
                "primary_outcome": snapshot.assignments[identity].outcome
                if identity in snapshot.assignments
                else None,
                "override": override.model_dump(mode="json") if override else None,
            }
        )
        saved = store.connection.execute(
            "SELECT payload FROM analysis_cache WHERE cache_key=?", (key,)
        ).fetchone()
        label = None
        if saved:
            try:
                label = SecondaryLabel.model_validate_json(saved[0])
                validate_label(label, review)
                hits += 1
            except ValueError:
                label = None
        if label is None:
            label = (
                override.model_copy(update={"provenance": "reviewed"})
                if override
                else classify(review)
            )
            if (
                not override
                and identity in snapshot.assignments
                and snapshot.assignments[identity].outcome == "irrelevant"
            ):
                label = SecondaryLabel(
                    store=review.store,
                    review_ref=review.review_ref,
                    content_hash=content_hash,
                    sentiment="uncertain",
                    journey="unknown",
                    feedback_types=["other"],
                    request_groups=[],
                    positive_experiences=[],
                    cues=[],
                )
            validate_label(label, review)
            with store.connection:
                store.connection.execute(
                    "INSERT OR REPLACE INTO analysis_cache VALUES (?,?)",
                    (key, label.model_dump_json()),
                )
        labels.append(label)
    return labels, hits


def distribution(labels: list[SecondaryLabel]) -> dict[str, Any]:
    counts: Counter[str] = Counter(label.sentiment for label in labels)
    return {
        "denominator": len(labels),
        "counts": {s: counts[s] for s in SENTIMENTS},
        "shares": {s: counts[s] / len(labels) if labels else 0.0 for s in SENTIMENTS},
        "uncertain_in_denominator": True,
    }


def weekly_metrics(
    snapshot: Snapshot, labels: list[SecondaryLabel], scope: tuple[str, ...]
) -> dict[str, Any]:
    reviews = {
        identity: review
        for identity, review in snapshot.reviews.items()
        if review.store in scope
    }
    assignments = [
        a for identity, a in snapshot.assignments.items() if identity in reviews
    ]
    selected = [label for label in labels if (label.store, label.review_ref) in reviews]
    identities = [(label.store, label.review_ref) for label in selected]
    if len(set(identities)) != len(identities):
        raise ValueError("SECONDARY_DUPLICATE_LABEL")
    missing = reviews.keys() - set(identities)
    for identity in sorted(missing):
        review = reviews[identity]
        selected.append(
            SecondaryLabel(
                store=review.store,
                review_ref=review.review_ref,
                content_hash=digest(review.model_dump(mode="json")),
                sentiment="uncertain",
                journey="unknown",
                feedback_types=["other"],
                request_groups=[],
                positive_experiences=[],
                cues=[],
            )
        )
    metrics = calculate(
        assignments, snapshot.themes, len(reviews), len(reviews) - len(assignments)
    )
    theme_labels: dict[str, list[SecondaryLabel]] = {
        t.theme_id: [] for t in snapshot.themes.themes
    }
    theme_labels["unassigned"] = []
    for label in selected:
        assignment = snapshot.assignments.get((label.store, label.review_ref))
        theme_labels[
            assignment.theme_id if assignment and assignment.theme_id else "unassigned"
        ].append(label)
    return {
        "week": str(snapshot.week),
        "scope": list(scope),
        "theme_metrics": metrics,
        "sentiment": distribution(selected),
        "sentiment_failed": len(missing),
        "sentiment_by_theme": {
            name: distribution(items) for name, items in theme_labels.items()
        },
        "store_counts": dict(Counter(r.store for r in reviews.values())),
    }


def compare(
    current: Snapshot,
    previous: Snapshot | None,
    current_labels: list[SecondaryLabel],
    previous_labels: list[SecondaryLabel],
    scope: tuple[str, ...],
    minimum_reviews: int,
) -> dict[str, Any]:
    if (
        not 1 <= minimum_reviews <= 10000
        or not scope
        or len(set(scope)) != len(scope)
        or not set(scope) <= {"google_play", "app_store"}
    ):
        raise ValueError("SECONDARY_COMPARISON_OPTIONS_INVALID")
    result: dict[str, Any] = {
        "scope": list(scope),
        "minimum_reviews_per_store_week": minimum_reviews,
        "status": "UNAVAILABLE",
        "reasons": [],
        "warnings": [
            "Imported samples; not all Groww users. No causal interpretation."
        ],
    }
    if previous is None:
        return result | {"reasons": ["PREVIOUS_WEEK_MISSING"]}
    now, before = (
        weekly_metrics(current, current_labels, scope),
        weekly_metrics(previous, previous_labels, scope),
    )
    result.update(current=now, previous=before)
    reasons = result["reasons"]
    if current.week - previous.week != timedelta(days=7):
        reasons.append("NON_ADJACENT_WEEKS")
    if current.timezone != previous.timezone:
        reasons.append("TIMEZONE_CHANGED")
    if current.themes.fingerprint() != previous.themes.fingerprint():
        reasons.append("TAXONOMY_CHANGED")
    if (
        current.quality_policy == "unknown"
        or current.quality_policy != previous.quality_policy
    ):
        reasons.append("CLASSIFICATION_POLICY_CHANGED_OR_UNKNOWN")
    if (
        current.privacy_policy == "unknown"
        or current.privacy_policy != previous.privacy_policy
    ):
        reasons.append("PRIVACY_POLICY_CHANGED_OR_UNKNOWN")
    for source in scope:
        if not now["store_counts"].get(source) or not before["store_counts"].get(
            source
        ):
            reasons.append("SOURCE_WEEK_EMPTY:" + source)
        elif (
            min(now["store_counts"][source], before["store_counts"][source])
            < minimum_reviews
        ):
            reasons.append("LOW_SAMPLE:" + source)
        a, b = current.sources.get(source, {}), previous.sources.get(source, {})
        if a.get("source_error_count", 0) or b.get("source_error_count", 0):
            reasons.append("SOURCE_ERROR:" + source)
        if not a.get("date_semantics") or a.get("date_semantics") != b.get(
            "date_semantics"
        ):
            reasons.append("DATE_SEMANTICS_CHANGED_OR_UNKNOWN:" + source)
    if now["theme_metrics"]["failed"] or before["theme_metrics"]["failed"]:
        reasons.append("CLASSIFICATION_INCOMPLETE")
    if now["sentiment_failed"] or before["sentiment_failed"]:
        reasons.append("SENTIMENT_LABELING_INCOMPLETE")
    if reasons:
        return result
    for snapshot in (current, previous):
        end = datetime.combine(
            snapshot.week + timedelta(days=7),
            datetime.min.time(),
            ZoneInfo(snapshot.timezone),
        )
        for source in scope:
            retrieved = snapshot.sources.get(source, {}).get("retrieved_at")
            if retrieved and datetime.fromisoformat(retrieved) < end:
                result["warnings"].append(
                    f"{snapshot.week} {source} snapshot predates week end; "
                    "only imported partial samples are compared."
                )
    old = {r["theme_id"]: r for r in before["theme_metrics"]["themes"]}
    result.update(
        status="AVAILABLE_WITH_CAVEATS",
        theme_changes=[
            {
                "theme_id": row["theme_id"],
                "name": row["name"],
                "current_count": row["count"],
                "previous_count": old[row["theme_id"]]["count"],
                "current_denominator": now["theme_metrics"]["eligible"],
                "previous_denominator": before["theme_metrics"]["eligible"],
                "percentage_point_change": 100
                * (
                    row["share_of_eligible"] - old[row["theme_id"]]["share_of_eligible"]
                ),
            }
            for row in now["theme_metrics"]["themes"]
        ],
        sentiment_changes=[
            {
                "sentiment": s,
                "current_count": now["sentiment"]["counts"][s],
                "previous_count": before["sentiment"]["counts"][s],
                "percentage_point_change": 100
                * (now["sentiment"]["shares"][s] - before["sentiment"]["shares"][s]),
            }
            for s in SENTIMENTS
        ],
    )
    if current.provider != previous.provider:
        result["warnings"].append(
            "Primary analysis provenance differs; compare descriptively, "
            "not as an accepted quality trend."
        )
    result["warnings"].append(
        "Sentiment uses uncalibrated conservative rules or supplied "
        "reviewed labels; independent quality acceptance pending."
    )
    per_theme = {}
    for key, current_sentiment in now["sentiment_by_theme"].items():
        old_sentiment = before["sentiment_by_theme"][key]
        if (
            min(current_sentiment["denominator"], old_sentiment["denominator"])
            < minimum_reviews
        ):
            per_theme[key] = {
                "status": "UNAVAILABLE",
                "reason": "LOW_THEME_SAMPLE",
                "current_denominator": current_sentiment["denominator"],
                "previous_denominator": old_sentiment["denominator"],
            }
        else:
            per_theme[key] = {
                "status": "AVAILABLE_WITH_CAVEATS",
                "current_denominator": current_sentiment["denominator"],
                "previous_denominator": old_sentiment["denominator"],
                "changes": [
                    {
                        "sentiment": name,
                        "current_count": current_sentiment["counts"][name],
                        "previous_count": old_sentiment["counts"][name],
                        "percentage_point_change": 100
                        * (
                            current_sentiment["shares"][name]
                            - old_sentiment["shares"][name]
                        ),
                    }
                    for name in SENTIMENTS
                ],
            }
    result["sentiment_changes_by_theme"] = per_theme
    return result


def group_report(
    current: Snapshot,
    previous: Snapshot | None,
    current_labels: list[SecondaryLabel],
    previous_labels: list[SecondaryLabel],
    comparison: dict[str, Any],
    positive: bool = False,
) -> list[dict[str, Any]]:
    catalog = EXPERIENCES if positive else REQUESTS
    attribute = "positive_experiences" if positive else "request_groups"
    rows = []
    for key, (name, _) in catalog.items():
        selected = [
            label for label in current_labels if key in getattr(label, attribute)
        ]
        earlier = [
            label for label in previous_labels if key in getattr(label, attribute)
        ]
        if not selected and not earlier:
            continue
        evidence = []
        for label in selected[:5]:
            cue = next(
                c
                for c in label.cues
                if c.kind == ("experience:" if positive else "request:") + key
            )
            review = current.reviews[label.store, label.review_ref]
            text = getattr(review, cue.field)
            left = (
                max(text.rfind("\n", 0, cue.start), text.rfind(". ", 0, cue.start)) + 1
            )
            following = [
                p
                for p in (text.find("\n", cue.end), text.find(". ", cue.end))
                if p >= 0
            ]
            right = min(following) + 1 if following else len(text)
            start = left + len(text[left:right]) - len(text[left:right].lstrip())
            quote = text[start:right].rstrip()
            if "[redacted]" not in quote and len(quote) <= 1200:
                evidence.append(
                    {
                        "store": label.store,
                        "review_ref": label.review_ref,
                        "field": cue.field,
                        "start": start,
                        "end": start + len(quote),
                        "quote": quote,
                    }
                )
        rows.append(
            {
                "group_id": key,
                "name": name,
                "current_count": len(selected),
                "current_week": str(current.week),
                "previous_count": len(earlier) if previous else None,
                "previous_week": str(previous.week) if previous else None,
                "recurring_in_current_sample": len(selected) >= 2,
                "historical_recurrence_comparable": comparison["all_stores"]["status"]
                == "AVAILABLE_WITH_CAVEATS",
                "by_store": {
                    source: {
                        "current_count": sum(
                            label.store == source for label in selected
                        ),
                        "previous_count": sum(
                            label.store == source for label in earlier
                        )
                        if previous
                        else None,
                        "comparison_available": comparison[source]["status"]
                        == "AVAILABLE_WITH_CAVEATS",
                    }
                    for source in comparison
                    if source != "all_stores"
                },
                "journeys": dict(Counter(label.journey for label in selected)),
                "themes": dict(
                    Counter(
                        current.assignments[label.store, label.review_ref].theme_id
                        or "unassigned"
                        if (label.store, label.review_ref) in current.assignments
                        else "unassigned"
                        for label in selected
                    )
                ),
                "review_refs": [
                    label.store + ":" + label.review_ref for label in selected
                ],
                "evidence": evidence,
                "hypothesis": "Test whether clearer messaging about "
                + name.lower()
                + " helps users understand the product."
                if positive
                else "Review whether addressing "
                + name.lower()
                + " resolves the reported request.",
                "accepted_roadmap": False,
                "business_impact_measured": False,
                "testimonial_permission": False,
            }
        )
    return rows


def run_secondary(
    store: Store,
    settings: Settings,
    current_id: str,
    previous_id: str | None = None,
    reviewed_path: Path | None = None,
    minimum_reviews: int = 20,
) -> dict[str, Any]:
    started = time.perf_counter()
    current = load_snapshot(store, settings, current_id)
    previous = load_snapshot(store, settings, previous_id) if previous_id else None
    overrides: dict[tuple[str, str, str], SecondaryLabel] = {}
    review_metadata: dict[str, Any] = {
        "review_kind": "rules",
        "human_acceptance_passed": False,
    }
    if reviewed_path:
        if reviewed_path.stat().st_size > 10 * 1024 * 1024:
            raise ValueError("SECONDARY_REVIEWED_FILE_LIMIT")
        reviewed = ReviewedLabels.model_validate_json(reviewed_path.read_text())
        check = sanitize(reviewed.reviewer)
        if check.changed or check.uncertain:
            raise ValueError("SECONDARY_REVIEWER_PRIVACY")
        if (
            reviewed.policy_version != SECONDARY_VERSION
            or reviewed.theme_hash != current.themes.fingerprint()
        ):
            raise ValueError("SECONDARY_REVIEWED_VERSION_MISMATCH")
        valid = {
            (r.store, r.review_ref, digest(r.model_dump(mode="json"))): r
            for snapshot in (current, previous)
            if snapshot
            for r in snapshot.reviews.values()
        }
        for label in reviewed.labels:
            key = label.store, label.review_ref, label.content_hash
            if key not in valid:
                raise ValueError("SECONDARY_REVIEWED_UNKNOWN_SOURCE")
            validate_label(label, valid[key])
            overrides[key] = label
        review_metadata.update(
            review_kind=reviewed.review_kind,
            dataset_version=reviewed.version,
            dataset_hash=digest(reviewed.model_dump(mode="json")),
            reviewed_labels=len(overrides),
        )
    labels, hits = label_snapshot(store, current, overrides)
    earlier, old_hits = (
        label_snapshot(store, previous, overrides) if previous else ([], 0)
    )
    scopes = sorted(set(current.sources) | set(previous.sources if previous else {}))
    comparisons = {
        "all_stores": compare(
            current, previous, labels, earlier, tuple(scopes), minimum_reviews
        )
    }
    comparisons.update(
        {
            source: compare(
                current, previous, labels, earlier, (source,), minimum_reviews
            )
            for source in scopes
        }
    )
    result: dict[str, Any] = {
        "version": SECONDARY_VERSION,
        "code_version": __version__,
        "status": "SECONDARY_READY_WITH_CAVEATS",
        "analysis_id": current_id,
        "previous_analysis_id": previous_id,
        "week": str(current.week),
        "theme_hash": current.themes.fingerprint(),
        "classification_policy": current.quality_policy,
        "privacy_policy": current.privacy_policy,
        "current_metrics": weekly_metrics(current, labels, tuple(scopes)),
        "comparisons": comparisons,
        "journeys": dict(Counter(label.journey for label in labels)),
        "feedback_types": dict(
            Counter(t for label in labels for t in label.feedback_types)
        ),
        "feature_requests": group_report(
            current, previous, labels, earlier, comparisons
        ),
        "positive_experiences": group_report(
            current, previous, labels, earlier, comparisons, True
        ),
        "ungrouped_feature_requests": sum(
            "feature_request" in label.feedback_types and not label.request_groups
            for label in labels
        ),
        "review": review_metadata,
        "cache_hits": hits + old_hits,
        "label_count": len(labels) + len(earlier),
        "model_calls": 0,
        "external_writes": False,
        "limitations": [
            "Conservative candidate labels; uncertain outcomes retained.",
            (
                "Request clusters use a versioned reviewed vocabulary, not "
                "measured population demand."
            ),
            (
                "Reviews do not measure conversion, retention or revenue; "
                "hypotheses require product analytics."
            ),
        ],
    }
    if time.perf_counter() - started > settings.max_seconds:
        raise ValueError("SECONDARY_TIME_LIMIT")
    destination = settings.analysis_dir / "secondary" / uuid4().hex
    destination.mkdir(parents=True, mode=0o700)
    result.update(
        output_dir=str(destination), duration_seconds=time.perf_counter() - started
    )
    private_write(
        destination / "result.json",
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
    )
    private_write(
        destination / "labels.jsonl",
        "".join(label.model_dump_json() + "\n" for label in labels),
    )
    private_write(
        destination / "previous-labels.jsonl",
        "".join(label.model_dump_json() + "\n" for label in earlier),
    )
    private_write(destination / "report.md", render_report(result))
    return result


def render_report(result: dict[str, Any]) -> str:
    rows = [
        "# Groww supporting analytics | " + result["week"],
        "",
        "Provisional secondary analysis; independent semantic acceptance pending.",
        "",
        "## Weekly comparisons",
        "",
    ]
    for scope, comparison in result["comparisons"].items():
        rows.append(
            f"- {scope}: {comparison['status']}"
            + (
                " — " + ", ".join(comparison["reasons"])
                if comparison["reasons"]
                else ""
            )
        )
        for theme in comparison.get("theme_changes", []):
            rows.append(
                f"  - {theme['name']}: "
                f"{theme['previous_count']}/{theme['previous_denominator']} → "
                f"{theme['current_count']}/{theme['current_denominator']}; "
                f"{theme['percentage_point_change']:+.2f} percentage points."
            )
        rows.extend("  - Caveat: " + warning for warning in comparison["warnings"])
    rows.extend(
        [
            "",
            "## Text sentiment",
            "",
            "Includes uncertain labels; star ratings are not sentiment labels.",
            "",
        ]
    )
    sentiment = result["current_metrics"]["sentiment"]
    rows.extend(
        f"- {name}: {count}/{sentiment['denominator']}"
        for name, count in sentiment["counts"].items()
    )
    rows.extend(
        [
            "",
            "## Sentiment by primary theme",
            "",
            "| Theme | Positive | Neutral | Negative | Mixed | Uncertain | Total |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for key, values in result["current_metrics"]["sentiment_by_theme"].items():
        cells = [
            key,
            *[str(values["counts"][name]) for name in SENTIMENTS],
            str(values["denominator"]),
        ]
        rows.append("| " + " | ".join(cells) + " |")
    for title, groups in (
        ("Journey stages", result["journeys"]),
        ("Feedback types (overlapping)", result["feedback_types"]),
    ):
        rows.extend(["", "## " + title, ""])
        rows.extend(f"- {name}: {count}" for name, count in groups.items())
    for title, groups in (
        ("Feature requests", result["feature_requests"]),
        ("Valued experiences", result["positive_experiences"]),
    ):
        rows.extend(["", "## " + title, ""])
        for group in groups:
            rows.extend(
                [
                    f"### {group['name']}",
                    "",
                    f"Current sample: {group['current_count']} reviews; "
                    f"previous sample: {group['previous_count']}. "
                    "Historical comparison valid: "
                    f"{group['historical_recurrence_comparable']}.",
                    "",
                    group["hypothesis"]
                    + " This is a proposal; business impact is unmeasured.",
                    "",
                ]
            )
            rows.extend(
                f"- {name}: {values['previous_count']} → "
                f"{values['current_count']} reviews; comparison available: "
                f"{values['comparison_available']}."
                for name, values in group["by_store"].items()
            )
            rows.extend(
                f"- “{q['quote']}” — {q['store']}:{q['review_ref']}"
                for q in group["evidence"]
            )
            rows.append("")
    rows.extend(
        [
            "## Limits",
            "",
            *["- " + line for line in result["limitations"]],
            "- Public reviews do not grant testimonial-reuse permission.",
        ]
    )
    return "\n".join(rows) + "\n"
