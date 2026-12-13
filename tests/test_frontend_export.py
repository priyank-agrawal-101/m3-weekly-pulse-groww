"""UI exports preserve source state and reject stale or inconsistent evidence."""

import importlib.util
import json
from pathlib import Path

import pytest
from test_pulse_validation import preview

from groww_pulse.analysis.secondary import run_secondary
from groww_pulse.reporting.export import export_pulse


def prepared(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "frontend_export",
        Path(__file__).resolve().parents[1] / "scripts/export_frontend.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    store, settings, _, _, result, _, _, _ = preview(tmp_path)
    settings.database = tmp_path / "db"
    settings.pulse_dir = tmp_path / "pulse"
    source = Path(result["output_dir"])
    export_pulse(store, settings, source)
    pulse = json.loads((source / "pulse.json").read_text())
    secondary = run_secondary(store, settings, pulse["analysis_id"])
    selected = tmp_path / "data/analyzed/current-secondary"
    selected.parent.mkdir(parents=True)
    selected.symlink_to(secondary["output_dir"], target_is_directory=True)
    store.close()
    module.ROOT = tmp_path
    module.load_settings = lambda _: settings
    destination = tmp_path / "frontend/.data/dashboard.json"
    return module, settings, source, selected, destination


def test_ui_snapshot_is_source_checked_read_only_and_scope_correct(tmp_path):
    module, settings, source, _, destination = prepared(tmp_path)
    database_before = settings.database.read_bytes()
    pulse_before = (source / "pulse.json").read_bytes()
    index_before = (settings.pulse_dir / "index.json").read_bytes()
    result = module.export(tmp_path / "unused.yaml", destination)
    assert result["model_calls"] == 0 and not result["external_writes"]
    assert settings.database.read_bytes() == database_before
    assert (source / "pulse.json").read_bytes() == pulse_before
    assert (settings.pulse_dir / "index.json").read_bytes() == index_before
    payload = destination.read_text()
    data = json.loads(payload)
    week = data["weeks"][0]
    assert week["pulse"] == json.loads(pulse_before)
    for scope in week["analytics"].values():
        metrics = scope["metrics"]
        assert (
            sum(metrics["sentiment"]["counts"].values())
            == metrics["theme_metrics"]["eligible"]
        )
    assert week["analytics"]["app_store"]["metrics"]["theme_metrics"]["eligible"] == 0
    assert week["analytics"]["google_play"]["comparison"]["status"] == "UNAVAILABLE"
    assert str(tmp_path) not in payload
    assert '"request"' not in payload and '"source_dir"' not in payload
    assert destination.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("corruption", ["report", "duplicate_label", "source_hash"])
def test_bad_source_cannot_replace_selected_ui_snapshot(tmp_path, corruption):
    module, settings, _, labels, destination = prepared(tmp_path)
    module.export(tmp_path / "unused.yaml", destination)
    before = destination.read_bytes()
    if corruption == "report":
        report = settings.pulse_dir / "2026-W48.json"
        report.write_text(report.read_text().replace('"working_well":', '"changed":'))
    else:
        path = labels / "labels.jsonl"
        lines = path.read_text().splitlines()
        if corruption == "duplicate_label":
            lines.append(lines[0])
        else:
            label = json.loads(lines[0])
            label["content_hash"] = "0" * 64
            lines[0] = json.dumps(label)
        path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError):
        module.export(tmp_path / "unused.yaml", destination)
    assert destination.read_bytes() == before
