"""Deterministic local coordinator; the evidence agent receives no write tools."""

import json
from importlib.resources import files
from pathlib import Path
from typing import Any
from uuid import uuid4

from groww_pulse import __version__
from groww_pulse.agent.pulse_agent import PulseAgent
from groww_pulse.agent.tools import EvidenceTools
from groww_pulse.analysis.contracts import digest
from groww_pulse.analysis.model_client import Client, ModelError
from groww_pulse.config import Settings
from groww_pulse.models import StageStatus
from groww_pulse.reporting.rendering import render_html, render_text
from groww_pulse.storage import Store


class ReplayClient:
    """Replay explicit IDE decisions for offline mechanics; not live model quality."""

    def __init__(self, path: Path):
        if path.stat().st_size > 1024 * 1024:
            raise ValueError("AGENT_REPLAY_TOO_LARGE")
        document = json.loads(path.read_text())
        if document.get("source") != "ide_assistant_replay":
            raise ValueError("AGENT_REPLAY_PROVENANCE_REQUIRED")
        self.steps = document["steps"]
        if not isinstance(self.steps, list) or len(self.steps) > 20:
            raise ValueError("AGENT_REPLAY_INVALID")
        self.calls = 0

    def complete(
        self, system: str, payload: dict[str, Any], schema: dict[str, Any]
    ) -> dict[str, Any]:
        if self.calls >= len(self.steps):
            raise ModelError("AGENT_REPLAY_EXHAUSTED")
        result: dict[str, Any] = self.steps[self.calls]
        self.calls += 1
        return result

    def usage(self) -> dict[str, Any]:
        return {
            "mode": "ide_assistant_replay",
            "decision_steps": self.calls,
            "provider_calls": 0,
            "provider_tokens": 0,
            "limitation": "offline replay; no live model-quality measurement",
        }


def run_agent(
    store: Store,
    settings: Settings,
    analysis_id: str,
    client: Client,
    allow_provisional: bool = False,
) -> dict[str, Any]:
    if not allow_provisional:
        raise ValueError("QUALITY_ACCEPTANCE_REQUIRED_USE_EXPLICIT_LOCAL_PREVIEW")
    tools = EvidenceTools(store, settings, analysis_id)
    agent = PulseAgent(tools, settings, client)
    identifier = uuid4().hex
    output = settings.output_dir / tools.execution_id / "agents" / identifier
    output.mkdir(parents=True, exist_ok=False)
    result: dict[str, Any] = {
        "agent_run_id": identifier,
        "analysis_id": analysis_id,
        "execution_id": tools.execution_id,
        "theme_hash": tools.themes.fingerprint(),
        "provider": settings.provider,
        "model": settings.model,
        "configuration_hash": settings.fingerprint(),
        "code_version": __version__,
        "prompt_hash": digest(
            (files("groww_pulse") / "prompts" / "pulse_agent.md").read_text()
        ),
        "output_dir": str(output),
        "external_writes": 0,
        "publication_ready": False,
        "human_acceptance_passed": False,
        "limitations": "Local preview; independent quality acceptance pending",
    }
    try:
        pulse, validation = agent.run()
        (output / "pulse.json").write_text(pulse.model_dump_json(indent=2) + "\n")
        (output / "pulse.txt").write_text(render_text(pulse))
        (output / "pulse.html").write_text(render_html(pulse))
        (output / "validation.json").write_text(json.dumps(validation, indent=2) + "\n")
        result.update(status="READY_WITH_CAVEATS", validation=validation)
    except ModelError as exc:
        code = str(exc)
        result.update(
            status="FAILED",
            stop_reason=code
            if code.startswith(("AGENT_", "MODEL_", "BUDGET_"))
            else "AGENT_FAILED",
        )
        # No extra model retry/fallback is launched outside the shared budget.
        # A prior validated local pulse remains available to the operator.
    result["usage"] = agent.usage()
    if isinstance(client, ReplayClient):
        result.update(provider="ide_assistant_replay", model="IDE decisions replayed")
    trace = {
        "events": agent.events,
        "tools": tools.trace,
        "model": result["model"],
        "provider": result["provider"],
    }
    (output / "trace.json").write_text(json.dumps(trace, indent=2) + "\n")
    (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    store.record_stage(
        tools.execution_id,
        "agent/" + identifier,
        StageStatus.READY_WITH_CAVEATS
        if result["status"] == "READY_WITH_CAVEATS"
        else StageStatus.FAILED,
        result["usage"]["duration_seconds"],
        result.get("stop_reason"),
    )
    return result
