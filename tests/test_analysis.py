"""Synthetic responses verify orchestration, not model semantic quality."""

import json
from datetime import date

import pytest
from pydantic import ValidationError
from test_ingestion import attempt, row, setup

from groww_pulse.analysis.contracts import (
    Assignment,
    Example,
    Theme,
    ThemeSet,
    digest,
)
from groww_pulse.analysis.environment import load_model_environment
from groww_pulse.analysis.evaluation import (
    EvaluationSet,
    compare_baseline,
    evaluate,
    write_candidates,
)
from groww_pulse.analysis.evidence import evidence_items, validate_assignment
from groww_pulse.analysis.metrics import calculate
from groww_pulse.analysis.model_client import (
    Budget,
    JSONClient,
    ModelError,
    strict_schema,
)
from groww_pulse.analysis.pipeline import analyze, cache_key, classify_batch
from groww_pulse.analysis.selection import select_evidence
from groww_pulse.analysis.themes import discover, prompt
from groww_pulse.config import Settings
from groww_pulse.storage import Store, restore


def taxonomy():
    return ThemeSet(
        themes=[
            Theme(
                theme_id="payments",
                name="Payments",
                definition="Deposit and withdrawal experiences, praise or concerns",
                examples=[
                    Example(
                        store="google_play", review_ref="a" * 32, polarity="negative"
                    )
                ],
            )
        ],
        discovery_execution_id="synthetic",
        provider="groq",
        model="test",
        prompt_hash=digest("test"),
        sample=[],
        historical_population=1,
        sampling_method="synthetic test only",
        human_reviewed=True,
    )


class FixtureClient:
    def __init__(self, corrupt=False):
        self.calls = 0
        self.corrupt = corrupt

    def usage(self):
        return {"calls": self.calls, "fixture_only": True}

    def complete(self, system, payload, schema):
        self.calls += 1
        if "themes" not in payload:
            return {"themes": [taxonomy().themes[0].model_dump(mode="json")]}
        result = []
        for review in payload["reviews"]:
            specific = review["text"] != "Good app"
            result.append(
                {
                    "store": review["store"],
                    "review_ref": review["review_ref"],
                    "theme_id": "payments" if specific else None,
                    "outcome": "classified" if specific else "generic",
                    "language": "Hindi" if "पैसे" in review["text"] else "English",
                    "confidence": 0.9,
                    "evidence": [
                        {
                            "field": "text",
                            "start": 0,
                            "end": len(review["text"]) + (5 if self.corrupt else 0),
                            "polarity": "negative",
                        }
                    ]
                    if specific
                    else [],
                }
            )
        return {"assignments": result}


class EvidenceFixture(FixtureClient):
    def complete(self, system, payload, schema):
        assignment = super().complete(system, payload, schema)["assignments"][0]
        return {k: assignment[k] for k in ("store", "review_ref", "evidence")}


def imported(tmp_path):
    store, settings = setup(
        tmp_path,
        [
            row(text="Withdrawal delayed"),
            row(review_ref="b" * 32, text="Good app"),
            row(review_ref="c" * 32, text="पैसे नहीं निकल रहे"),
            row(
                review_ref="d" * 32,
                text="Deposits are quick",
                date="2026-11-15T00:00:00Z",
            ),
        ],
    )
    settings.analysis_dir = tmp_path / "analyzed"
    settings.provider = "groq"
    settings.model = "test"
    settings.batch_size = 2
    attempt(store, settings, "input")
    return store, settings


def test_metrics_multilingual_short_cache_and_recovery(tmp_path):
    store, settings = imported(tmp_path)
    client = FixtureClient()
    result = analyze(store, settings, "input", taxonomy(), client)
    assert result["status"] == "ANALYZED"
    assert result["metrics"]["eligible"] == 3
    assert result["metrics"]["themes"][0]["count"] == 2
    assert result["metrics"]["themes"][0]["share_of_eligible"] == 2 / 3
    assert result["metrics"]["outcomes"] == {"classified": 2, "generic": 1}
    assert result["publication_ready"] is False
    assert result["coverage_complete"] is False
    evidence = json.loads(
        (settings.analysis_dir / result["analysis_id"] / "evidence.json").read_text()
    )
    assert len(evidence) == 2
    assert any(e["text"] == "पैसे नहीं निकल रहे" for e in evidence)
    cached_client = FixtureClient()
    cached = analyze(store, settings, "input", taxonomy(), cached_client)
    assert cached["cache_hits"] == 3
    assert cached_client.calls == 0
    assert store.inspect("input")["status"] == "ANALYZED"
    backup = tmp_path / "backup"
    store.backup(backup)
    store.close()
    restore(backup, tmp_path / "recovered")
    recovered = Store(tmp_path / "recovered")
    assert len(recovered.inspect("input")["analyses"]) == 2
    assert (
        recovered.connection.execute("SELECT COUNT(*) FROM assignments").fetchone()[0]
        == 6
    )
    recovered.close()


def test_invalid_quotes_are_rejected_without_losing_valid_topics(tmp_path):
    store, settings = imported(tmp_path)
    result = analyze(store, settings, "input", taxonomy(), FixtureClient(corrupt=True))
    assert result["status"] == "ANALYZED"
    assert result["metrics"]["failed"] == 0
    assert len(result["evidence_rejections"]) == 2
    assert result["deterministic_generic"] == 1
    assert result["metrics"]["eligible"] == 3
    assert store.inspect("input")["status"] == "ANALYZED"
    resumed = analyze(store, settings, "input", taxonomy(), FixtureClient())
    assert resumed["status"] == "ANALYZED"
    store.close()


def test_discovery_historical_only_and_missing_history(tmp_path):
    store, settings = imported(tmp_path)

    class HistoryClient(FixtureClient):
        def complete(self, system, payload, schema):
            assert len(payload["reviews"]) == 1
            assert payload["reviews"][0]["review_ref"] == "d" * 32
            theme = taxonomy().themes[0].model_dump(mode="json")
            theme["examples"][0]["review_ref"] = "d" * 32
            return {"themes": [theme]}

    themes, _ = discover(store, settings, "input", HistoryClient())
    assert themes.historical_population == 1
    assert themes.human_reviewed is False
    assert themes.sample[0].review_ref == "d" * 32
    with pytest.raises(ValueError, match="UNKNOWN_DISCOVERY_REFERENCE"):
        discover(store, settings, "input", FixtureClient())
    store.close()


def test_reference_spans_and_generic_evidence(tmp_path):
    store, settings = imported(tmp_path)
    review = next(store.iter_run_reviews("input", current_week=True))
    assignments = classify_batch(FixtureClient(), taxonomy(), [review], "test")
    assignment = assignments[0]
    validate_assignment(assignment, review, taxonomy())
    bad = assignment.model_copy(update={"review_ref": "f" * 32})
    with pytest.raises(ValueError, match="UNKNOWN_REFERENCE"):
        validate_assignment(bad, review, taxonomy())
    with pytest.raises(ValueError, match="INVALID_SPAN"):
        classify_batch(FixtureClient(True), taxonomy(), [review], "test")
    generic = review.model_copy(update={"text": "Good app"})
    forged = assignment.model_copy(
        update={"evidence": [assignment.evidence[0].model_copy(update={"end": 8})]}
    )
    assert evidence_items(forged, generic, taxonomy()) == []
    assert cache_key(review, taxonomy(), settings, "a") != cache_key(
        review, taxonomy(), settings, "b"
    )
    edited = review.model_copy(update={"text": "Withdrawal now fixed"})
    assert cache_key(review, taxonomy(), settings, "a") != cache_key(
        edited, taxonomy(), settings, "a"
    )
    store.close()


def test_budget_reservation_unknown_usage_and_cost():
    settings = Settings(
        week_start=date(2026, 11, 23),
        max_tokens=100,
        max_calls=2,
        input_usd_per_million=1,
        output_usd_per_million=2,
        max_cost_usd=0.001,
    )
    budget = Budget(settings)
    cost = budget.reserve(50, 40)
    with pytest.raises(ModelError, match="BUDGET_EXHAUSTED"):
        budget.reserve(5, 10)
    budget.finish(50, 40, cost, {"prompt_tokens": 10, "completion_tokens": 5})
    failed = budget.reserve(50, 30)
    budget.finish(50, 30, failed, None)
    assert budget.snapshot()["unknown_usage_reserved_tokens"] == 80
    with pytest.raises(ModelError):
        budget.reserve(1, 1)
    with pytest.raises(ValidationError):
        Settings(max_cost_usd=1)


def test_evaluation_requires_human_labels_and_matching_content(tmp_path):
    store, _ = imported(tmp_path)
    reviews = list(store.iter_run_reviews("input", current_week=True))
    candidates = tmp_path / "cases.json"
    write_candidates(candidates, taxonomy(), reviews)
    dataset = EvaluationSet.model_validate_json(candidates.read_text())
    assert evaluate(dataset, taxonomy(), [])["status"] == "NEEDS_HUMAN_LABELS"
    dataset.minimum_cases = 1
    for case in dataset.cases:
        case.human_reviewed = True
        case.reviewer = "synthetic-test"
        case.expected_theme_id = "payments" if case.review.text != "Good app" else None
        case.expected_outcome = "classified" if case.expected_theme_id else "generic"
        case.expected_language = "Hindi" if "पैसे" in case.review.text else "English"
        case.positive_evidence_expected = case.expected_theme_id is not None
        case.evidence_acceptable = True
    predictions = classify_batch(FixtureClient(), taxonomy(), reviews, "test")
    assert evaluate(dataset, taxonomy(), predictions)["passed"] is False
    for assignment in predictions:
        for span in assignment.evidence:
            span.polarity = "positive"
    assert evaluate(dataset, taxonomy(), predictions)["passed"] is True
    dataset.cases[0].review.text = "Edited"
    assert evaluate(dataset, taxonomy(), predictions)["passed"] is False
    store.close()


def test_duplicate_and_missing_batch_references(tmp_path):
    store, _ = imported(tmp_path)
    reviews = list(store.iter_run_reviews("input", current_week=True))

    class Missing(FixtureClient):
        def complete(self, system, payload, schema):
            result = super().complete(system, payload, schema)
            result["assignments"] = result["assignments"][:1]
            return result

    with pytest.raises(ValueError, match="BATCH_REFERENCE_MISMATCH"):
        classify_batch(Missing(), taxonomy(), reviews, prompt("review_classification"))
    with pytest.raises(ValueError, match="INCOMPLETE_ACCOUNTING"):
        calculate([], taxonomy(), 3, 0)
    store.close()


def test_changed_import_reclassifies_only_edited_review(tmp_path):
    store, settings = imported(tmp_path)
    first = analyze(store, settings, "input", taxonomy(), FixtureClient())
    records = [
        json.loads(line) for line in settings.input_paths[0].read_text().splitlines()
    ]
    records[0]["text"] = "Withdrawal now fixed"
    settings.input_paths[0].write_text("".join(json.dumps(r) + "\n" for r in records))
    attempt(store, settings, "changed")
    client = FixtureClient()
    changed = analyze(store, settings, "changed", taxonomy(), client)
    assert changed["cache_hits"] == 2
    assert client.calls == 1
    old_evidence = (
        settings.analysis_dir / first["analysis_id"] / "evidence.json"
    ).read_text()
    assert "Withdrawal delayed" in old_evidence
    new_evidence = (
        settings.analysis_dir / changed["analysis_id"] / "evidence.json"
    ).read_text()
    assert "Withdrawal now fixed" in new_evidence
    store.close()


def test_taxonomy_approval_does_not_invalidate_classification_inputs():
    themes = taxonomy()
    approved = themes.fingerprint()
    themes.human_reviewed = False
    assert themes.fingerprint() == approved
    themes.themes[0].definition += " Changed boundaries."
    assert themes.fingerprint() != approved


def test_model_metadata_cannot_persist_detected_identifiers(tmp_path):
    store, _ = imported(tmp_path)
    review = next(store.iter_run_reviews("input", True))
    assignment = classify_batch(FixtureClient(), taxonomy(), [review], "test")[0]
    assignment.language = "name@example.test"
    with pytest.raises(ValueError, match="MODEL_METADATA_PRIVACY_CHECK_FAILED"):
        validate_assignment(assignment, review, taxonomy())
    store.close()


def test_cached_partial_word_quotes_are_removed_without_model_calls(tmp_path):
    store, settings = imported(tmp_path)
    analyze(store, settings, "input", taxonomy(), FixtureClient())
    review = next(store.iter_run_reviews("input", True))
    key = cache_key(review, taxonomy(), settings, prompt("review_classification"))
    cached = Assignment.model_validate_json(
        store.connection.execute(
            "SELECT payload FROM analysis_cache WHERE cache_key=?", (key,)
        ).fetchone()[0]
    )
    cached.evidence[0].start = 1
    with pytest.raises(ValueError, match="PARTIAL_WORD_SPAN"):
        validate_assignment(cached, review, taxonomy())
    with store.connection:
        store.connection.execute(
            "UPDATE analysis_cache SET payload=? WHERE cache_key=?",
            (cached.model_dump_json(), key),
        )
    client = FixtureClient()
    corrected = analyze(store, settings, "input", taxonomy(), client)
    assert client.calls == 0
    assert corrected["cache_hits"] == 3
    assert corrected["metrics"]["themes"][0]["count"] == 2
    assert corrected["evidence_rejections"][0]["reason"] == "PARTIAL_WORD_SPAN"
    assert store.connection.execute(
        "SELECT payload FROM analysis_cache WHERE cache_key=?", (key,)
    ).fetchone()[0]
    store.close()


def test_heldout_evidence_does_not_leak_labels_or_accept_edits(tmp_path):
    store, settings = imported(tmp_path)
    analyzed = analyze(store, settings, "input", taxonomy(), FixtureClient())
    dataset = tmp_path / "evaluation.json"
    write_candidates(dataset, taxonomy(), list(store.iter_run_reviews("input", True)))
    payload = json.loads(dataset.read_text())
    payload["cases"][0]["expected_theme_id"] = "hidden_evaluation_label"
    dataset.write_text(json.dumps(payload))

    class Heldout(EvidenceFixture):
        def complete(self, system, request, schema):
            assert "hidden_evaluation_label" not in json.dumps(request)
            return super().complete(system, request, schema)

    result = select_evidence(
        store, settings, analyzed["analysis_id"], Heldout(), dataset
    )
    assert result["status"] == "EVIDENCE_SELECTED"
    assert result["selected_reviews"] == 2
    assert result["evaluation_dataset_version"] == "candidate-1"
    payload["cases"][0]["review"]["text"] += " synthetic edit"
    dataset.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="EVALUATION_SOURCE_MISMATCH"):
        select_evidence(store, settings, analyzed["analysis_id"], Heldout(), dataset)
    store.close()


def test_long_provider_wait_defers_the_operation_without_repeated_calls(monkeypatch):
    import urllib.error

    monkeypatch.setenv("GROQ_API_KEY", "synthetic-not-a-real-key")
    client = JSONClient(Settings(provider="groq", model="test"))

    class Limited:
        calls = 0

        def open(self, request, timeout):
            self.calls += 1
            raise urllib.error.HTTPError(
                request.full_url, 429, "limited", {"Retry-After": "3600"}, None
            )

    opener = Limited()
    client.opener = opener
    for _ in range(2):
        with pytest.raises(ModelError, match="MODEL_RETRY_DEFERRED"):
            client.complete("test", {}, {"type": "object"})
    assert opener.calls == client.usage()["calls"] == 1
    assert client.usage()["provider_retry_after_seconds"] == 3600


def test_evaluation_truth_hash_excludes_candidate_judgements(tmp_path):
    store, _ = imported(tmp_path)
    path = tmp_path / "cases.json"
    write_candidates(path, taxonomy(), list(store.iter_run_reviews("input", True)))
    dataset = EvaluationSet.model_validate_json(path.read_text())
    first = evaluate(dataset, taxonomy(), [])
    dataset.cases[0].evidence_acceptable = True
    dataset.cases[0].reviewer = "another reviewer"
    assert evaluate(dataset, taxonomy(), [])["dataset_hash"] == first["dataset_hash"]
    dataset.cases[0].expected_theme_id = "payments"
    assert evaluate(dataset, taxonomy(), [])["dataset_hash"] != first["dataset_hash"]
    store.close()


def test_v2_noise_language_and_meaningful_title_routing(tmp_path):
    store, settings = setup(
        tmp_path,
        [
            row(text="👍"),
            row(review_ref="b" * 32, text="Good app"),
            row(review_ref="c" * 32, text="Good app", title="Withdrawal stuck"),
        ],
    )
    settings.analysis_dir = tmp_path / "analyzed"
    settings.model = "test"
    attempt(store, settings, "input")

    class Titles(FixtureClient):
        def complete(self, system, payload, schema):
            result = super().complete(system, payload, schema)
            for a, r in zip(result["assignments"], payload["reviews"], strict=True):
                if r["title"]:
                    a.update(
                        outcome="classified",
                        theme_id="payments",
                        evidence=[
                            {
                                "field": "title",
                                "start": 0,
                                "end": len(r["title"]),
                                "polarity": "negative",
                            }
                        ],
                    )
            return result

    client = Titles()
    result = analyze(store, settings, "input", taxonomy(), client)
    assert client.calls == 1
    assert result["metrics"]["outcomes"] == {
        "classified": 1,
        "generic": 1,
        "irrelevant": 1,
    }
    records = [
        Assignment.model_validate_json(r[0])
        for r in store.connection.execute(
            "SELECT payload FROM assignments WHERE analysis_id=?",
            (result["analysis_id"],),
        )
    ]
    assert next(a for a in records if a.outcome == "generic").language == "English"
    assert next(a for a in records if a.outcome == "irrelevant").language == "unknown"
    store.close()


def test_saved_predictions_cannot_claim_a_changed_taxonomy(tmp_path):
    from groww_pulse.analysis.evaluation import verify_prediction_taxonomy

    themes = taxonomy()
    (tmp_path / "themes.json").write_text(themes.model_dump_json())
    verify_prediction_taxonomy(tmp_path / "assignments.jsonl", themes.fingerprint())
    themes.themes[0].definition += " Changed topic boundaries."
    with pytest.raises(ValueError, match="PREDICTION_TAXONOMY_MISMATCH"):
        verify_prediction_taxonomy(tmp_path / "assignments.jsonl", themes.fingerprint())


def test_strict_schema_and_key_error_no_network(monkeypatch):
    schema = strict_schema(Assignment.model_json_schema())
    assert set(schema["required"]) == set(schema["properties"])
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    client = JSONClient(Settings(provider="groq", model="test"))
    with pytest.raises(ModelError, match="MODEL_KEY_REQUIRED"):
        client.complete("test", {}, schema)


def test_environment_is_bounded_no_expansion_and_exported_value_wins(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("GROQ_API_KEY", "exported-test")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    path = tmp_path / ".env"
    path.write_text(
        'GROQ_API_KEY=file-test\nOPENAI_API_KEY="literal-$HOME"\n'
        "UNRELATED_KEY=ignored\n"
    )
    load_model_environment(path)
    import os

    assert os.environ["GROQ_API_KEY"] == "exported-test"
    assert os.environ["OPENAI_API_KEY"] == "literal-$HOME"
    assert "UNRELATED_KEY" not in os.environ
    path.write_text("x" * 65537)
    with pytest.raises(ValueError, match="ENV_FILE_TOO_LARGE"):
        load_model_environment(path)


def test_partial_batch_resume_reuses_only_valid_assignments(tmp_path):
    store, settings = imported(tmp_path)
    settings.batch_size = 1

    class Partial(FixtureClient):
        def complete(self, system, payload, schema):
            if payload["reviews"][0]["review_ref"] == "a" * 32:
                raise ModelError("BUDGET_EXHAUSTED")
            return super().complete(system, payload, schema)

    partial = analyze(store, settings, "input", taxonomy(), Partial())
    assert partial["metrics"]["processed"] == 2
    assert partial["failures"][0]["reason"] == "BUDGET_EXHAUSTED"
    client = FixtureClient()
    resumed = analyze(store, settings, "input", taxonomy(), client)
    assert resumed["cache_hits"] == 2
    assert client.calls == 1
    assert resumed["metrics"]["failed"] == 0
    store.close()


def test_transport_structured_usage_and_safe_errors(monkeypatch):
    import io

    monkeypatch.setenv("GROQ_API_KEY", "synthetic-not-a-real-key")
    client = JSONClient(Settings(provider="groq", model="test"))
    response = {
        "choices": [
            {"finish_reason": "stop", "message": {"content": '{"assignments":[]}'}}
        ],
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "prompt_tokens_details": {"cached_tokens": 4},
        },
    }

    class Opener:
        def open(self, request, timeout):
            assert request.full_url.startswith("https://api.groq.com/")
            assert timeout <= 60
            body = json.loads(request.data)
            assert body["response_format"]["json_schema"]["strict"] is True
            return io.BytesIO(json.dumps(response).encode())

    client.opener = Opener()
    assert client.complete("test", {}, {"type": "object"}) == {"assignments": []}
    assert client.usage()["provider_cached_tokens"] == 4
    response["choices"][0]["finish_reason"] = "length"
    with pytest.raises(ModelError, match="MODEL_INCOMPLETE_OR_REFUSED"):
        client.complete("test", {}, {"type": "object"})
    assert client.usage()["calls"] == 2


def test_baseline_comparison_detects_regression(tmp_path):
    scores = {
        k: 1.0
        for k in (
            "topic_and_outcome_accuracy",
            "language_accuracy",
            "positive_evidence_recall",
            "reference_and_span_validity",
            "human_evidence_acceptance",
        )
    }
    scores["language_groups"] = {"Hindi": {"count": 3, "accuracy": 1.0}}
    baseline = {
        "theme_hash": "fixed",
        "dataset_hash": "fixed",
        "dataset_version": "fixed",
        "passed": True,
        "scores": scores,
        "status": "PASSED",
    }
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps(baseline))
    candidate = json.loads(json.dumps(baseline))
    compare_baseline(candidate, path)
    assert candidate["passed"]
    candidate["scores"]["topic_and_outcome_accuracy"] = 0.9
    compare_baseline(candidate, path)
    assert candidate["status"] == "FAILED_REGRESSION"
    candidate["dataset_hash"] = "changed-labels-or-thresholds"
    with pytest.raises(ValueError, match="BASELINE_MISMATCH_OR_NOT_PASSED"):
        compare_baseline(candidate, path)


def test_evidence_selection_preserves_topics_and_reuses_cache(tmp_path):
    store, settings = imported(tmp_path)
    analyzed = analyze(store, settings, "input", taxonomy(), FixtureClient())
    selected = select_evidence(
        store, settings, analyzed["analysis_id"], EvidenceFixture()
    )
    assert selected["status"] == "EVIDENCE_SELECTED"
    assert selected["selected_reviews"] == 2
    assert selected["evidence_spans"] == 2
    assert selected["positive_spans"] == 0
    client = FixtureClient()
    cached = select_evidence(store, settings, analyzed["analysis_id"], client)
    assert cached["cache_hits"] == 2
    assert client.calls == 0
    original = json.loads(
        store.connection.execute(
            "SELECT summary FROM analyses WHERE analysis_id=?",
            (analyzed["analysis_id"],),
        ).fetchone()[0]
    )
    assert original["metrics"] == analyzed["metrics"]
    store.close()


def test_rejected_provider_json_still_requires_exact_source_validation(
    tmp_path, monkeypatch
):
    import io
    import urllib.error

    monkeypatch.setenv("GROQ_API_KEY", "synthetic-not-a-real-key")
    store, settings = imported(tmp_path)
    review = next(store.iter_run_reviews("input", True))
    client = JSONClient(settings)
    candidate = FixtureClient().complete(
        "test",
        {
            "themes": [],
            "reviews": [
                {"store": review.store, "review_ref": "f" * 32, "text": review.text}
            ],
        },
        {},
    )

    class Rejected:
        def open(self, request, timeout):
            payload = {
                "error": {
                    "code": "json_validate_failed",
                    "failed_generation": json.dumps(candidate),
                }
            }
            raise urllib.error.HTTPError(
                request.full_url,
                400,
                "rejected",
                {},
                io.BytesIO(json.dumps(payload).encode()),
            )

    client.opener = Rejected()
    with pytest.raises(
        ValueError, match="MODEL_REFERENCE_INDICES_INVALID|MODEL_HTTP_400"
    ):
        classify_batch(client, taxonomy(), [review], "test")
    assert client.usage()["schema_rejection_candidates"] == 1
    assert client.usage()["unknown_usage_reserved_tokens"] > 0
    store.close()
