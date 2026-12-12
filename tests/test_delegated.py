"""Offline completion preserves provider checkpoints and validates IDE inputs."""

import json

import pytest
from test_analysis import FixtureClient, imported, taxonomy

from groww_pulse.analysis.contracts import digest
from groww_pulse.analysis.delegated import import_delegated
from groww_pulse.analysis.pipeline import analyze


def setup_decision(tmp_path):
    store, settings = imported(tmp_path)
    parent = analyze(store, settings, "input", taxonomy(), FixtureClient())
    row = store.connection.execute(
        "SELECT store,review_ref,payload FROM assignments WHERE analysis_id=? LIMIT 1",
        (parent["analysis_id"],),
    ).fetchone()
    review = store.get_review(row[0], row[1])
    document = {
        "theme_hash": taxonomy().fingerprint(),
        "count": 1,
        "human_reviewed": False,
        "evaluation_inputs_used": False,
        "rows": [
            {
                "assignment": json.loads(row[2]),
                "content_hash": digest(review.model_dump(mode="json")),
            }
        ],
    }
    with store.connection:
        store.connection.execute(
            "DELETE FROM assignments WHERE analysis_id=? AND store=? AND review_ref=?",
            (parent["analysis_id"], row[0], row[1]),
        )
    path = tmp_path / "decisions.json"
    path.write_text(json.dumps(document))
    return store, settings, parent, document, path


def test_completion_retains_parent_and_provider_cache(tmp_path):
    store, settings, parent, _, path = setup_decision(tmp_path)
    cached = list(store.connection.execute("SELECT * FROM analysis_cache"))
    result = import_delegated(store, settings, parent["analysis_id"], path)
    assert result["metrics"]["failed"] == 0
    assert result["usage"]["api_calls_this_completion"] == 0
    assert result["classification_sources"]["ide_assistant"] == 1
    assert not result["human_acceptance_passed"]
    assert list(store.connection.execute("SELECT * FROM analysis_cache")) == cached
    assert (
        store.connection.execute(
            "SELECT count(*) FROM assignments WHERE analysis_id=?",
            (parent["analysis_id"],),
        ).fetchone()[0]
        == result["metrics"]["processed"] - 1
    )
    store.close()


@pytest.mark.parametrize("invalid", ["duplicate", "changed_source", "evaluation_leak"])
def test_invalid_decisions_never_create_analysis(tmp_path, invalid):
    store, settings, parent, document, path = setup_decision(tmp_path)
    if invalid == "duplicate":
        document["rows"] *= 2
    elif invalid == "changed_source":
        document["rows"][0]["content_hash"] = "0" * 64
    else:
        document["evaluation_inputs_used"] = True
    path.write_text(json.dumps(document))
    before = store.connection.execute("SELECT count(*) FROM analyses").fetchone()[0]
    with pytest.raises(ValueError, match="DELEGATED_"):
        import_delegated(store, settings, parent["analysis_id"], path)
    assert (
        store.connection.execute("SELECT count(*) FROM analyses").fetchone()[0]
        == before
    )
    store.close()
