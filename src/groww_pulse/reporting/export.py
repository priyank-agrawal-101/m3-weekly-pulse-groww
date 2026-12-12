"""Explicitly promote a validated local pulse to readable ISO-week filenames."""

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any
from uuid import uuid4

from groww_pulse.agent.tools import EvidenceTools
from groww_pulse.analysis.contracts import digest
from groww_pulse.config import Settings
from groww_pulse.reporting.contracts import Pulse
from groww_pulse.reporting.rendering import render_html, render_text
from groww_pulse.reporting.validation import validate_pulse
from groww_pulse.storage import Store


def atomic_write(path: Path, content: str) -> None:
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as stream:
        temporary = Path(stream.name)
        stream.write(content)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def load_validated_pulse(
    store: Store, settings: Settings, source: Path
) -> tuple[Pulse, dict[str, Any]]:
    """Recheck the canonical report against immutable source evidence."""
    source = source.resolve()
    pulse = Pulse.model_validate_json((source / "pulse.json").read_text())
    recorded = json.loads((source / "validation.json").read_text())
    if not recorded.get("passed"):
        raise ValueError("VALIDATED_PULSE_REQUIRED")
    tools = EvidenceTools(store, settings, pulse.analysis_id)
    if (
        pulse.execution_id != tools.execution_id
        or pulse.week_start != tools.week_start
        or pulse.week_end != tools.week_end
    ):
        raise ValueError("EXPORT_SCOPE_MISMATCH")
    checked = validate_pulse(
        pulse,
        tools.themes,
        tools.reviews,
        tools.assignments,
        tools.metrics,
        any(q.polarity == "positive" for q in tools.candidates),
    )
    if not checked["passed"] or recorded.get("content_hash") != checked["content_hash"]:
        raise ValueError("EXPORT_CONTENT_CHANGED_OR_INVALID")
    for action in pulse.actions:
        for ref in action.evidence_refs:
            if not any(
                q.store + ":" + q.review_ref == ref
                and q.polarity == "negative"
                and q.theme_id == action.theme_id
                for q in tools.candidates
            ):
                raise ValueError("EXPORT_ACTION_EVIDENCE_REQUIRED")
    return pulse, checked


def export_pulse(store: Store, settings: Settings, source: Path) -> dict[str, Any]:
    source = source.resolve()
    pulse, checked = load_validated_pulse(store, settings, source)
    year, week, _ = pulse.week_start.isocalendar()
    label = f"{year}-W{week:02}"
    output = settings.pulse_dir
    output.mkdir(parents=True, exist_ok=True)
    text = render_text(pulse)
    headings = {
        "Top themes",
        "Observed themes (partial)",
        "What's working well",
        "Review evidence",
        "Next actions",
    }
    markdown = (
        "\n".join(
            "# " + line if i == 0 else "## " + line if line in headings else line
            for i, line in enumerate(text.splitlines())
        )
        + "\n"
    )
    # Preserve the user-approved formatted document exactly when it exists.
    document = source / "document-package" / "document-preview.html"
    if document.exists():
        manifest = json.loads(
            (document.parent / "publication-manifest.json").read_text()
        )
        rendered = document.read_text()
        if (
            manifest["document_html_hash"] != digest(rendered)
            or manifest["canonical_content_hash"] != checked["content_hash"]
        ):
            raise ValueError("EXPORT_DOCUMENT_CHANGED")
    else:
        rendered = render_html(pulse)
    content = {
        "json": (source / "pulse.json").read_text(),
        "md": markdown,
        "html": rendered,
    }
    files = {kind: output / f"{label}.{kind}" for kind in content}
    index_path = output / "index.json"
    index = (
        json.loads(index_path.read_text()) if index_path.exists() else {"reports": {}}
    )
    for kind, value in content.items():
        atomic_write(files[kind], value)
    entry = {
        "analysis_id": pulse.analysis_id,
        "source_dir": str(source),
        "content_hash": checked["content_hash"],
        "word_count": checked["word_count"],
        "files": {kind: path.name for kind, path in files.items()},
        "file_hashes": {
            kind: hashlib.sha256(value.encode()).hexdigest()
            for kind, value in content.items()
        },
        "publication_ready": False,
        "human_acceptance_passed": False,
    }
    index["reports"][label] = entry
    index["latest_week"] = max(index["reports"])
    if index["latest_week"] == label:
        views = output.parent / "analyzed"
        views.mkdir(parents=True, exist_ok=True)
        for name, target in {
            "current": settings.analysis_dir / pulse.analysis_id,
            "current-pulse": source,
        }.items():
            temporary = views / ("." + name + "-" + uuid4().hex)
            try:
                temporary.symlink_to(target, target_is_directory=True)
                os.replace(temporary, views / name)
            finally:
                temporary.unlink(missing_ok=True)
        atomic_write(
            views / "current.json",
            json.dumps({"week": label, **entry}, indent=2) + "\n",
        )
    atomic_write(index_path, json.dumps(index, indent=2) + "\n")
    return {
        "status": "EXPORTED_LOCAL",
        "week": label,
        "output_dir": str(output),
        "files": {k: str(v) for k, v in files.items()},
        "content_hash": checked["content_hash"],
        "model_calls": 0,
        "external_operations": 0,
    }
