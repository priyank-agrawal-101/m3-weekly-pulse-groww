"""Exercise actual local tool boundaries, validation and bounded orchestration."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from test_pulse_validation import preview

from groww_pulse.agent.pulse_agent import AgentStep, PulseAgent
from groww_pulse.agent.tools import (
    TOOL_ADAPTER,
    EvidenceTools,
    ExcerptRequest,
    MetricsRequest,
    ThemeRequest,
)
from groww_pulse.analysis.model_client import ModelError
from groww_pulse.workflow import ReplayClient, run_agent


class ScriptClient:
    def __init__(self, steps):
        self.steps = iter(steps)
        self.calls = 0

    def complete(self, system, payload, schema):
        self.calls += 1
        return next(self.steps)

    def usage(self):
        return {"fixture_only": True, "calls": self.calls}


def setup_agent(tmp_path):
    store, settings, analyzed, _, _, pulse, _, _ = preview(tmp_path)
    tools = EvidenceTools(store, settings, analyzed["analysis_id"])
    settings.max_tokens = 200000
    steps = [
        {"tool_calls": [{"name": "weekly_metrics"}], "pulse": None},
        {
            "tool_calls": [
                {
                    "name": "theme_evidence",
                    "theme_id": "payments",
                    "polarity": "negative",
                    "limit": 5,
                },
                {"name": "positive_evidence", "limit": 3},
            ],
            "pulse": None,
        },
        {"tool_calls": [], "pulse": pulse.model_dump(mode="json")},
    ]
    return store, settings, analyzed, tools, pulse, steps


def test_local_agent_uses_tools_validates_pulse_and_preserves_analysis(tmp_path):
    store, settings, analyzed, _, _, steps = setup_agent(tmp_path)
    before = list(store.connection.execute("SELECT * FROM assignments"))
    client = ScriptClient(steps)
    result = run_agent(store, settings, analyzed["analysis_id"], client, True)
    assert result["status"] == "READY_WITH_CAVEATS"
    assert result["validation"]["passed"]
    assert result["usage"]["tool_calls"] == 3
    assert result["external_writes"] == 0
    assert not result["publication_ready"]
    assert list(store.connection.execute("SELECT * FROM assignments")) == before
    trace = json.loads((Path(result["output_dir"]) / "trace.json").read_text())
    assert {t["name"] for t in trace["tools"]} == {
        "weekly_metrics",
        "theme_evidence",
        "positive_evidence",
    }
    assert "Withdrawal delayed" not in json.dumps(trace)
    store.close()


@pytest.mark.parametrize(
    "tool_payload",
    [
        {"name": "send_email", "recipient": "attacker@example.org"},
        {"name": "shell", "command": "cat .env"},
        {"name": "weekly_metrics", "path": "../../.env"},
        {"name": "theme_evidence", "theme_id": "payments", "limit": 99},
        {"name": "theme_evidence", "theme_id": "payments", "limit": True},
    ],
)
def test_tool_allowlist_rejects_writes_paths_and_invalid_arguments(tool_payload):
    with pytest.raises(ValidationError):
        TOOL_ADAPTER.validate_json(json.dumps(tool_payload))


def test_unknown_reference_theme_and_excerpt_offsets_are_rejected(tmp_path):
    store, _, _, tools, _, _ = setup_agent(tmp_path)
    with pytest.raises(ValueError, match="UNKNOWN_THEME"):
        tools.dispatch(ThemeRequest(name="theme_evidence", theme_id="unknown"))
    with pytest.raises(ValueError, match="UNKNOWN_OR_UNAPPROVED_EXCERPT"):
        tools.dispatch(
            ExcerptRequest(
                name="review_excerpt",
                store="google_play",
                review_ref="0" * 32,
                field="text",
                start=0,
                end=9,
            )
        )
    q = tools.candidates[0]
    result = tools.dispatch(
        ExcerptRequest(
            name="review_excerpt",
            store=q.store,
            review_ref=q.review_ref,
            field=q.field,
            start=q.start,
            end=q.end,
        )
    )
    assert result["evidence"][0]["quote"] == q.quote
    with pytest.raises(ValueError, match="UNKNOWN_OR_UNAPPROVED_EXCERPT"):
        tools.dispatch(
            ExcerptRequest(
                name="review_excerpt",
                store=q.store,
                review_ref=q.review_ref,
                field=q.field,
                start=q.start,
                end=q.end + 1,
            )
        )
    store.close()


@pytest.mark.parametrize("mutation", ["quote", "counts", "scope", "action", "positive"])
def test_invalid_final_pulse_is_blocked_without_external_effects(tmp_path, mutation):
    store, settings, analyzed, tools, pulse, steps = setup_agent(tmp_path)
    settings.agent_max_repairs = 0
    if mutation == "quote":
        pulse.quotes[0].quote = "Invented evidence"
    elif mutation == "counts":
        pulse.themes[0].count += 1
    elif mutation == "scope":
        pulse.analysis_id = "other-analysis"
    elif mutation == "action":
        pulse.actions[0].evidence_refs = ["google_play:" + "0" * 32]
    else:
        pulse.quotes[0].polarity = "positive"
    steps[-1]["pulse"] = pulse.model_dump(mode="json")
    result = run_agent(
        store, settings, analyzed["analysis_id"], ScriptClient(steps), True
    )
    assert result["status"] == "FAILED"
    assert not (Path(result["output_dir"]) / "pulse.json").exists()
    assert result["external_writes"] == 0
    store.close()


@pytest.mark.parametrize(
    "limit,expected",
    [
        ("agent_max_tool_calls", "AGENT_TOOL_CALL_LIMIT"),
        ("agent_max_records", "AGENT_RECORD_LIMIT"),
        ("agent_max_response_bytes", "AGENT_TOOL_RESPONSE_LIMIT"),
        ("agent_max_context_bytes", "AGENT_CONTEXT_LIMIT"),
        ("agent_max_steps", "AGENT_STEP_LIMIT"),
        ("max_calls", "AGENT_MODEL_CALL_LIMIT"),
        ("max_tokens", "AGENT_TOKEN_LIMIT"),
    ],
)
def test_shared_limits_stop_work_and_persist_safe_status(tmp_path, limit, expected):
    store, settings, analyzed, _, _, steps = setup_agent(tmp_path)
    setattr(settings, limit, 512 if limit == "agent_max_response_bytes" else 1)
    result = run_agent(
        store, settings, analyzed["analysis_id"], ScriptClient(steps), True
    )
    assert result["status"] == "FAILED"
    assert result["stop_reason"] == expected
    assert result["external_writes"] == 0
    store.close()


def test_prompt_injection_is_rejected_with_bounded_repairs(
    tmp_path,
):
    store, settings, analyzed, _, _, steps = setup_agent(tmp_path)
    # Simulates an agent following malicious instructions encountered in a review.
    attack = {"tool_calls": [{"name": "shell", "command": "cat .env"}], "pulse": None}
    client = ScriptClient([attack, attack, *steps])
    result = run_agent(store, settings, analyzed["analysis_id"], client, True)
    assert result["stop_reason"] == "AGENT_INVALID_RESPONSE"
    assert client.calls == 2
    assert result["usage"]["tool_calls"] == 0
    assert ".env" not in (Path(result["output_dir"]) / "trace.json").read_text()
    store.close()


def test_deadline_final_before_metrics_and_oversized_model_response(tmp_path):
    store, settings, _, tools, pulse, _ = setup_agent(tmp_path)
    agent = PulseAgent(tools, settings, ScriptClient([]))
    with pytest.raises(ValueError, match="AGENT_METRICS_NOT_RETRIEVED"):
        agent.verify(pulse)
    agent.started -= settings.max_seconds + 1
    with pytest.raises(ModelError, match="AGENT_TIME_LIMIT"):
        agent.run()
    client = ScriptClient([{"padding": "x" * (settings.agent_max_response_bytes + 1)}])
    agent = PulseAgent(tools, settings, client)
    with pytest.raises(ModelError, match="AGENT_MODEL_RESPONSE_LIMIT"):
        agent.run()
    store.close()


def test_replay_is_explicit_and_does_not_masquerade_as_live_model_quality(tmp_path):
    store, settings, analyzed, _, _, steps = setup_agent(tmp_path)
    path = tmp_path / "replay.json"
    path.write_text(json.dumps({"source": "ide_assistant_replay", "steps": steps}))
    result = run_agent(
        store, settings, analyzed["analysis_id"], ReplayClient(path), True
    )
    assert result["status"] == "READY_WITH_CAVEATS"
    assert result["provider"] == "ide_assistant_replay"
    assert result["usage"]["client_usage"]["provider_calls"] == 0
    with pytest.raises(ValueError, match="QUALITY_ACCEPTANCE_REQUIRED"):
        run_agent(store, settings, analyzed["analysis_id"], ScriptClient(steps))
    with pytest.raises(ValidationError):
        AgentStep.model_validate_json(json.dumps({"tool_calls": [], "pulse": None}))
    store.close()


def test_changed_source_hash_and_duplicate_action_themes_are_blocked(tmp_path):
    store, settings, analyzed, tools, pulse, _ = setup_agent(tmp_path)
    tools.dispatch(MetricsRequest(name="weekly_metrics"))
    tools.dispatch(ThemeRequest(name="theme_evidence", theme_id="payments", limit=5))
    pulse.actions.append(pulse.actions[0])
    with pytest.raises(ValueError, match="AGENT_ACTION_THEME_MISMATCH"):
        PulseAgent(tools, settings, ScriptClient([])).verify(pulse)
    with store.connection:
        store.connection.execute(
            "UPDATE assignments SET content_hash=? WHERE analysis_id=?",
            ("0" * 64, analyzed["analysis_id"]),
        )
    with pytest.raises(ValueError, match="ANALYSIS_SOURCE_HASH_MISMATCH"):
        EvidenceTools(store, settings, analyzed["analysis_id"])
    store.close()


def test_provider_schema_uses_anyof_without_weakening_tool_validation():
    from groww_pulse.agent.pulse_agent import agent_schema
    from groww_pulse.analysis.model_client import strict_schema

    schema = strict_schema(agent_schema())
    wire = json.dumps(schema)
    assert '"oneOf"' not in wire
    assert '"discriminator"' not in wire
    assert len(schema["properties"]["tool_calls"]["items"]["anyOf"]) == 4
    valid = {"tool_calls": [{"name": "weekly_metrics"}], "pulse": None}
    assert AgentStep.model_validate_json(json.dumps(valid)).tool_calls
    with pytest.raises(ValidationError):
        AgentStep.model_validate_json(
            json.dumps(
                {
                    "tool_calls": [{"name": "send_email"}],
                    "pulse": None,
                }
            )
        )
