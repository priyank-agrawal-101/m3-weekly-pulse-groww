"""Comparison accounting and conservative sentiment/product evidence boundaries."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from test_analysis import FixtureClient, imported, taxonomy
from test_pulse_validation import preview

from groww_pulse.analysis.contracts import digest
from groww_pulse.analysis.pipeline import analyze
from groww_pulse.analysis.secondary import (
    ReviewedLabels,
    classify,
    compare,
    load_snapshot,
    run_secondary,
    validate_label,
    weekly_metrics,
)
from groww_pulse.analysis.secondary_evaluation import (
    SecondaryCase,
    SecondaryEvaluation,
    evaluate_secondary,
    evaluate_secondary_files,
    write_secondary_candidates,
)
from groww_pulse.analysis.sentiment import SECONDARY_VERSION
from groww_pulse.models import Review
from groww_pulse.reporting.trends import make_trend_pulse


def review(text, rating=1, ref="a" * 32):
    return Review(
        review_ref=ref,
        store="google_play",
        app_id="com.nextbillion.groww",
        storefront="in",
        date=datetime(2026, 11, 23, tzinfo=UTC),
        text=text,
        rating=rating,
    )


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Good app", "positive"),
        ("Good app", "positive"),
        ("Not good", "negative"),
        ("not bad", "positive"),
        ("No hidden charges", "positive"),
        ("No bugs", "positive"),
        ("Easy to use but withdrawals fail", "mixed"),
        ("for trading", "neutral"),
        ("xyz", "uncertain"),
        ("अच्छा ऐप", "positive"),
        ("पैसे नहीं मिले", "negative"),
        ("withdrawal nahi hua", "negative"),
    ],
)
def test_text_sentiment_preserves_negation_and_never_uses_rating(text, expected):
    first, second = classify(review(text, 1)), classify(review(text, 5))
    assert first.sentiment == second.sentiment == expected
    assert all(
        c.text == getattr(review(text), c.field)[c.start : c.end] for c in first.cues
    )


def test_mixed_feedback_preserves_positive_context_without_negated_praise():
    label = classify(review("Easy to use but withdrawals fail"))
    assert label.journey == "withdrawals"
    assert {"praise", "bug"} <= set(label.feedback_types)
    assert label.positive_experiences == ["simple-navigation"]
    rejected = classify(review("Good app but not easy to use"))
    assert rejected.sentiment == "mixed" and not rejected.positive_experiences
    rejected = classify(review("Good app but instant withdrawal is not working"))
    assert not rejected.positive_experiences


def test_requests_have_stable_groups_and_do_not_turn_chart_bugs_into_features():
    label = classify(
        review("Please bring back brother and sister options in family accounts")
    )
    assert label.request_groups == ["sibling-account-relations"]
    assert "feature_request" in label.feedback_types
    assert classify(review("Charts fail to load")).request_groups == []
    assert classify(
        review("Please add multiple charts and increase watchlist capacity")
    ).request_groups == ["multi-chart-view", "watchlist-capacity"]
    assert classify(review("Good app")).request_groups == []
    assert (
        classify(review("Brother and sister options were removed")).journey == "unknown"
    )
    assert "bug" not in classify(review("No bugs")).feedback_types
    assert classify(review("No need to add multiple charts")).request_groups == []
    assert classify(review("Please add watchlist colors")).request_groups == []
    assert classify(
        review("Do not add multiple charts but please add Hindi language")
    ).request_groups == ["hindi-news-statements"]


def test_journey_is_independent_and_preserves_cross_journey_or_unknown():
    assert (
        classify(review("KYC completed, but deposits fail")).journey == "cross-journey"
    )
    assert classify(review("Good app")).journey == "unknown"
    assert classify(review("Account opening is quick")).journey == "signup"
    assert classify(review("Net banking add money failed")).journey == "funding"


def snapshot(tmp_path):
    store, settings = imported(tmp_path)
    result = analyze(store, settings, "input", taxonomy(), FixtureClient())
    current = load_snapshot(store, settings, result["analysis_id"])
    current.sources = {
        "google_play": {
            "source_error_count": 0,
            "date_semantics": "source_epoch_timestamp",
        },
        "app_store": {"source_error_count": 0, "date_semantics": "updated_timestamp"},
    }
    previous = replace(current, week=current.week - timedelta(days=7))
    labels = [classify(r) for r in current.reviews.values()]
    return store, settings, current, previous, labels


def test_comparisons_use_all_eligible_counts_and_explicit_per_store_availability(
    tmp_path,
):
    store, _, current, previous, labels = snapshot(tmp_path)
    result = compare(current, previous, labels, labels, ("google_play",), 1)
    assert result["status"] == "AVAILABLE_WITH_CAVEATS"
    assert result["theme_changes"][0]["current_count"] == 2
    assert result["theme_changes"][0]["current_denominator"] == 3
    assert result["theme_changes"][0]["percentage_point_change"] == 0
    assert (
        compare(current, previous, labels, labels, ("app_store", "google_play"), 1)[
            "status"
        ]
        == "UNAVAILABLE"
    )
    metrics = weekly_metrics(current, labels, ("google_play",))
    assert sum(metrics["sentiment"]["counts"].values()) == 3
    assert sum(v["denominator"] for v in metrics["sentiment_by_theme"].values()) == 3
    store.close()


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"week": date(2026, 11, 1)}, "NON_ADJACENT_WEEKS"),
        ({"quality_policy": "changed"}, "CLASSIFICATION_POLICY_CHANGED_OR_UNKNOWN"),
        ({"privacy_policy": "changed"}, "PRIVACY_POLICY_CHANGED_OR_UNKNOWN"),
        ({"timezone": "UTC"}, "TIMEZONE_CHANGED"),
        (
            {
                "sources": {
                    "google_play": {
                        "source_error_count": 1,
                        "date_semantics": "source_epoch_timestamp",
                    }
                }
            },
            "SOURCE_ERROR:google_play",
        ),
        (
            {"sources": {"google_play": {"date_semantics": "changed"}}},
            "DATE_SEMANTICS_CHANGED_OR_UNKNOWN:google_play",
        ),
    ],
)
def test_invalid_comparisons_have_reasons_instead_of_trends(tmp_path, change, reason):
    store, _, current, previous, labels = snapshot(tmp_path)
    result = compare(
        replace(current, **change), previous, labels, labels, ("google_play",), 1
    )
    assert result["status"] == "UNAVAILABLE" and reason in result["reasons"]
    assert "theme_changes" not in result
    store.close()


def test_low_data_missing_week_and_failed_classification_do_not_compare(tmp_path):
    store, _, current, previous, labels = snapshot(tmp_path)
    assert (
        "LOW_SAMPLE:google_play"
        in compare(current, previous, labels, labels, ("google_play",), 20)["reasons"]
    )
    assert compare(current, None, labels, [], ("google_play",), 1)["reasons"] == [
        "PREVIOUS_WEEK_MISSING"
    ]
    assignments = dict(current.assignments)
    assignments.pop(next(iter(assignments)))
    assert (
        "CLASSIFICATION_INCOMPLETE"
        in compare(
            replace(current, assignments=assignments),
            previous,
            labels,
            labels,
            ("google_play",),
            1,
        )["reasons"]
    )
    store.close()


def test_snapshot_before_week_end_is_explicitly_a_partial_sample(tmp_path):
    store, _, current, previous, labels = snapshot(tmp_path)
    current.sources["google_play"]["retrieved_at"] = "2026-11-26T12:00:00Z"
    result = compare(current, previous, labels, labels, ("google_play",), 1)
    assert result["status"] == "AVAILABLE_WITH_CAVEATS"
    assert any(
        "snapshot predates week end" in warning for warning in result["warnings"]
    )
    store.close()


def test_invalid_cues_and_changed_source_cannot_enter_reviewed_cache():
    source = review("Easy to use")
    label = classify(source)
    with pytest.raises(ValueError, match="SECONDARY_SOURCE_OR_POLICY"):
        validate_label(label, source.model_copy(update={"text": "Changed"}))
    label.cues[0].text = "invented"
    with pytest.raises(ValueError, match="SECONDARY_INVALID_CUE"):
        validate_label(label, source)
    with pytest.raises(ValueError, match="SECONDARY_JOURNEY_EVIDENCE_REQUIRED"):
        validate_label(
            classify(source).model_copy(update={"journey": "funding"}), source
        )


def test_pipeline_cached_rerun_preserves_source_topics_and_delivery(tmp_path):
    store, settings, current, _, _ = snapshot(tmp_path)
    before = [tuple(r) for r in store.connection.execute("SELECT * FROM assignments")]
    one = run_secondary(store, settings, current.analysis_id, minimum_reviews=1)
    two = run_secondary(store, settings, current.analysis_id, minimum_reviews=1)
    assert one["model_calls"] == two["model_calls"] == 0
    assert two["cache_hits"] == two["label_count"] == 3
    assert one["current_metrics"] == two["current_metrics"]
    assert before == [
        tuple(r) for r in store.connection.execute("SELECT * FROM assignments")
    ]
    assert (
        store.connection.execute("SELECT COUNT(*) FROM doc_effects").fetchone()[0] == 0
    )
    assert Path(one["output_dir"], "report.md").exists()
    store.close()


def test_reviewed_labels_require_matching_identity_policy_and_taxonomy(tmp_path):
    store, settings, current, _, labels = snapshot(tmp_path)
    reviewed = ReviewedLabels(
        version="assistant-1",
        policy_version=SECONDARY_VERSION,
        theme_hash=current.themes.fingerprint(),
        reviewer="IDE reviewer",
        review_kind="assistant",
        labels=labels,
    )
    path = tmp_path / "reviewed.json"
    path.write_text(reviewed.model_dump_json())
    result = run_secondary(
        store, settings, current.analysis_id, reviewed_path=path, minimum_reviews=1
    )
    assert (
        result["review"]["reviewed_labels"] == 3
        and not result["review"]["human_acceptance_passed"]
    )
    document = json.loads(path.read_text())
    document["theme_hash"] = digest("changed")
    path.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="SECONDARY_REVIEWED_VERSION"):
        run_secondary(store, settings, current.analysis_id, reviewed_path=path)
    store.close()


def test_percentage_point_change_with_different_denominators_is_exact(tmp_path):
    store, _, current, previous, labels = snapshot(tmp_path)
    generic = next(r for r in current.reviews.values() if r.text == "Good app")
    extra = generic.model_copy(update={"review_ref": "e" * 32})
    reviews = dict(current.reviews)
    reviews[extra.store, extra.review_ref] = extra
    assignments = dict(current.assignments)
    assignments[extra.store, extra.review_ref] = current.assignments[
        generic.store, generic.review_ref
    ].model_copy(update={"review_ref": extra.review_ref})
    result = compare(
        replace(current, reviews=reviews, assignments=assignments),
        previous,
        labels + [classify(extra)],
        labels,
        ("google_play",),
        1,
    )
    change = result["theme_changes"][0]
    assert change["percentage_point_change"] == pytest.approx((2 / 4 - 2 / 3) * 100)
    assert (change["previous_denominator"], change["current_denominator"]) == (3, 4)
    store.close()


def test_missing_secondary_predictions_remain_in_uncertain_denominator(tmp_path):
    store, _, current, previous, labels = snapshot(tmp_path)
    result = weekly_metrics(current, labels[:1], ("google_play",))
    assert result["sentiment_failed"] == 2 and result["sentiment"]["denominator"] == 3
    assert result["sentiment"]["counts"]["uncertain"] >= 2
    assert (
        "SENTIMENT_LABELING_INCOMPLETE"
        in compare(current, previous, labels[:1], labels, ("google_play",), 1)[
            "reasons"
        ]
    )
    with pytest.raises(ValueError, match="SECONDARY_DUPLICATE_LABEL"):
        weekly_metrics(current, labels + labels, ("google_play",))
    store.close()


def test_unreviewed_secondary_evaluation_never_passes(tmp_path):
    store, _, current, _, labels = snapshot(tmp_path)
    dataset = SecondaryEvaluation(
        version="synthetic-candidates",
        theme_hash=current.themes.fingerprint(),
        minimum_cases=1,
        cases=[SecondaryCase(review=r) for r in current.reviews.values()],
    )
    result = evaluate_secondary(dataset, labels)
    assert result["status"] == "NEEDS_HUMAN_LABELS" and not result["passed"]
    store.close()


def test_assistant_evaluation_checks_missing_and_changed_evidence_without_human_claim(
    tmp_path,
):
    store, _, current, _, labels = snapshot(tmp_path)
    cases = []
    for source in current.reviews.values():
        positive = source.text == "Good app"
        cases.append(
            SecondaryCase(
                review=source,
                reviewer="synthetic rubric",
                expected_sentiment="positive" if positive else "negative",
                expected_journey="unknown" if positive else "withdrawals",
                expected_feedback_types=["praise"] if positive else ["other"],
                expected_request_groups=[],
                expected_positive_experiences=[],
                evidence_acceptable=True,
            )
        )
    dataset = SecondaryEvaluation(
        version="synthetic-assistant",
        theme_hash=current.themes.fingerprint(),
        minimum_cases=3,
        cases=cases,
    )
    result = evaluate_secondary(dataset, labels, "assistant")
    assert result["passed"] and not result["human_acceptance_passed"]
    assert not evaluate_secondary(dataset, labels[:-1], "assistant")["passed"]
    broken = labels[0].model_copy(deep=True)
    broken.cues[0].text = "invented"
    assert not evaluate_secondary(dataset, [broken, *labels[1:]], "assistant")["passed"]
    store.close()


def test_trend_draft_keeps_original_content_and_does_not_publish(tmp_path):
    store, settings, _, _, result, _, _, _ = preview(tmp_path)
    source = Path(result["output_dir"])
    original = (source / "pulse.json").read_bytes()
    blocked = make_trend_pulse(
        store, settings, source, result["analysis_id"], minimum_reviews=1
    )
    assert (
        blocked["status"] == "TREND_UNAVAILABLE"
        and "NON_ADJACENT_WEEKS" in blocked["reasons"]
    )
    assert (source / "pulse.json").read_bytes() == original
    assert (
        store.connection.execute("SELECT COUNT(*) FROM doc_publications").fetchone()[0]
        == 0
    )
    store.close()


def test_secondary_baseline_rejects_regression_and_changed_truth(tmp_path):
    source = review("Good app")
    label = classify(source)
    dataset = SecondaryEvaluation(
        version="synthetic-baseline",
        theme_hash=digest("themes"),
        minimum_cases=1,
        cases=[
            SecondaryCase(
                review=source,
                reviewer="synthetic rubric",
                expected_sentiment="positive",
                expected_journey="unknown",
                expected_feedback_types=["praise"],
                expected_request_groups=[],
                expected_positive_experiences=[],
                evidence_acceptable=True,
            )
        ],
    )
    dataset_path = tmp_path / "dataset.json"
    dataset_path.write_text(dataset.model_dump_json())
    labels_path = tmp_path / "labels.jsonl"
    labels_path.write_text(label.model_dump_json() + "\n")
    (tmp_path / "result.json").write_text(
        json.dumps({"theme_hash": dataset.theme_hash})
    )
    baseline = tmp_path / "baseline.json"
    assert evaluate_secondary_files(dataset_path, labels_path, baseline, "assistant")[
        "passed"
    ]
    labels_path.write_text(
        label.model_copy(
            update={"sentiment": "uncertain", "feedback_types": ["other"]}
        ).model_dump_json()
        + "\n"
    )
    result = evaluate_secondary_files(
        dataset_path, labels_path, tmp_path / "regression.json", "assistant", baseline
    )
    assert (
        result["status"] == "FAILED_REGRESSION"
        and "sentiment_exact_accuracy" in result["baseline_comparison"]["regressions"]
    )
    changed = dataset.model_copy(update={"version": "changed"})
    dataset_path.write_text(changed.model_dump_json())
    with pytest.raises(ValueError, match="SECONDARY_BASELINE_MISMATCH"):
        evaluate_secondary_files(
            dataset_path, labels_path, tmp_path / "mismatch.json", "assistant", baseline
        )


def test_heldout_candidates_exclude_tuning_references(tmp_path):
    store, _, current, _, _ = snapshot(tmp_path)
    source = next(iter(current.reviews.values()))
    tuning = SecondaryEvaluation(
        version="synthetic-tuning",
        theme_hash=current.themes.fingerprint(),
        cases=[SecondaryCase(review=source)],
    )
    path = tmp_path / "tuning.json"
    path.write_text(tuning.model_dump_json())
    output = tmp_path / "heldout.json"
    result = write_secondary_candidates(current, output, 20, path)
    heldout = SecondaryEvaluation.model_validate_json(output.read_text())
    assert result["excluded_references"] == 1 and len(heldout.cases) == 2
    assert all(case.review.review_ref != source.review_ref for case in heldout.cases)
    assert all(
        not case.human_reviewed and case.expected_sentiment is None
        for case in heldout.cases
    )
    store.close()
