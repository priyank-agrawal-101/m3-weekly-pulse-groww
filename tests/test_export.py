"""Stable reports preserve validated content and do not rerun models."""

import json
from pathlib import Path

import pytest
from test_pulse_validation import preview

from groww_pulse.reporting.export import export_pulse


def test_week_export_is_repeatable_and_preserves_original(tmp_path):
    store, settings, _, _, result, _, _, _ = preview(tmp_path)
    settings.pulse_dir = tmp_path / "pulse"
    source = Path(result["output_dir"])
    original = (source / "pulse.json").read_bytes()
    first = export_pulse(store, settings, source)
    second = export_pulse(store, settings, source)
    assert first == second
    assert first["week"] == "2026-W48"
    assert first["model_calls"] == first["external_operations"] == 0
    assert (settings.pulse_dir / "2026-W48.json").read_bytes() == original
    assert (source / "pulse.json").read_bytes() == original
    assert (settings.pulse_dir / "2026-W48.md").read_text().startswith("# Groww")
    index = json.loads((settings.pulse_dir / "index.json").read_text())
    assert index["latest_week"] == "2026-W48"
    assert not index["reports"]["2026-W48"]["publication_ready"]
    store.close()


def test_changed_pulse_cannot_replace_validated_week_export(tmp_path):
    store, settings, _, _, result, _, _, _ = preview(tmp_path)
    settings.pulse_dir = tmp_path / "pulse"
    source = Path(result["output_dir"])
    export_pulse(store, settings, source)
    saved = (settings.pulse_dir / "2026-W48.json").read_bytes()
    pulse = json.loads((source / "pulse.json").read_text())
    pulse["working_well"] = "Changed without recorded validation"
    (source / "pulse.json").write_text(json.dumps(pulse))
    with pytest.raises(ValueError, match="EXPORT_CONTENT_CHANGED_OR_INVALID"):
        export_pulse(store, settings, source)
    assert (settings.pulse_dir / "2026-W48.json").read_bytes() == saved
    store.close()
