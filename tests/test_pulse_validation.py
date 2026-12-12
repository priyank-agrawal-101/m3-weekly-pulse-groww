"""Real-source fidelity, numeric gates and explicit draft limits."""

import json
from pathlib import Path

import pytest
from test_analysis import FixtureClient, imported, taxonomy

from groww_pulse.analysis.contracts import Assignment, digest
from groww_pulse.analysis.model_client import prepare_request, restore_references
from groww_pulse.analysis.pipeline import analyze
from groww_pulse.analysis.themes import prompt
from groww_pulse.reporting.contracts import EvidenceExcerpt, Pulse
from groww_pulse.reporting.pulse import make_pulse
from groww_pulse.reporting.rendering import render_html
from groww_pulse.reporting.validation import validate_pulse


def preview(tmp_path):
    store, settings = imported(tmp_path)
    settings.output_dir = tmp_path / "outputs"
    analyzed = analyze(store, settings, "input", taxonomy(), FixtureClient())
    reviews = {
        (r.store, r.review_ref): r for r in store.iter_run_reviews("input", True)
    }
    quoted = []
    for r in reviews.values():
        if r.text == "Good app":
            continue
        quoted.append(
            EvidenceExcerpt(
                store=r.store,
                review_ref=r.review_ref,
                theme_id="payments",
                field="text",
                start=0,
                end=len(r.text),
                quote=r.text,
                polarity="negative",
                content_hash=digest(r.model_dump(mode="json")),
            ).model_dump(mode="json")
        )
    evidence = tmp_path / "evidence.json"
    evidence.write_text(
        json.dumps({"theme_hash": taxonomy().fingerprint(), "evidence": quoted})
    )
    result = make_pulse(store, settings, analyzed["analysis_id"], evidence, True)
    pulse = Pulse.model_validate_json(
        (Path(result["output_dir"]) / "pulse.json").read_text()
    )
    assignments = {
        (a.store, a.review_ref): a
        for a in (
            Assignment.model_validate_json(r[0])
            for r in store.connection.execute(
                "SELECT payload FROM assignments WHERE analysis_id=?",
                (analyzed["analysis_id"],),
            )
        )
    }
    return store, settings, analyzed, evidence, result, pulse, reviews, assignments


def test_local_draft_declares_shortages_and_has_no_external_operations(tmp_path):
    store, _, _, _, result, pulse, _, _ = preview(tmp_path)
    assert result["validation"]["passed"]
    assert result["validation"]["word_count"] <= 250
    assert result["model_calls"] == result["external_operations"] == 0
    assert not result["validation"]["publication_ready"]
    assert "no specific positive evidence available" in pulse.shortages
    assert "fewer than three usable quotes" in pulse.shortages
    assert "fewer than three supported actions" in pulse.shortages
    store.close()


def test_fabricated_quote_wrong_count_and_oversized_pulse_are_blocked(tmp_path):
    store, _, analyzed, _, _, pulse, reviews, assignments = preview(tmp_path)
    pulse.quotes[0].quote = "Invented quotation"
    pulse.themes[0].count += 1
    pulse.working_well = "word " * 260
    result = validate_pulse(
        pulse, taxonomy(), reviews, assignments, analyzed["metrics"], False
    )
    assert {
        "QUOTE_SOURCE_MISMATCH",
        "THEME_METRIC_MISMATCH",
        "WORD_LIMIT_EXCEEDED",
    } <= set(result["errors"])
    store.close()


def test_preview_requires_explicit_provisional_mode_and_escapes_html(tmp_path):
    store, settings, analyzed, evidence, _, pulse, _, _ = preview(tmp_path)
    with pytest.raises(ValueError, match="QUALITY_ACCEPTANCE_REQUIRED"):
        make_pulse(store, settings, analyzed["analysis_id"], evidence)
    pulse.working_well = "<script>alert(1)</script>"
    assert "<script>" not in render_html(pulse)
    assert "&lt;script&gt;" in render_html(pulse)
    store.close()


def test_index_transport_restores_only_known_unique_references():
    from groww_pulse.analysis.contracts import BatchResponse

    reviews = [
        {
            "store": "google_play",
            "review_ref": "a" * 32,
            "text": "Bad",
            "title": "",
            "rating": 1,
        }
    ]
    _, wire, schema, references = prepare_request(
        prompt("review_classification"),
        {"reviews": reviews, "themes": []},
        BatchResponse.model_json_schema(),
    )
    assert "review_ref" not in wire["reviews"][0]
    assert "review_ref" not in schema["$defs"]["Assignment"]["properties"]
    restored = restore_references(
        {"assignments": [{"index": 0, "outcome": "generic"}]}, references
    )
    assert restored["assignments"][0]["review_ref"] == "a" * 32
    with pytest.raises(ValueError, match="MODEL_REFERENCE_INDICES_INVALID"):
        restore_references({"assignments": [{"index": 2}]}, references)
