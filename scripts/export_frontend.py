"""Export bounded, sanitized UI data without changing M3 state or calling providers."""

import argparse
import hashlib
import json
import re
import sqlite3
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from groww_pulse.analysis.secondary import (
    compare,
    group_report,
    load_snapshot,
    validate_label,
    weekly_metrics,
)
from groww_pulse.analysis.sentiment import SecondaryLabel
from groww_pulse.config import load_settings
from groww_pulse.reporting.contracts import Pulse
from groww_pulse.reporting.export import load_validated_pulse
from groww_pulse.storage import Store

ROOT = Path(__file__).resolve().parents[1]
SCOPES = {
    "all_stores": ("google_play", "app_store"),
    "google_play": ("google_play",),
    "app_store": ("app_store",),
}


def read_json(path: Path) -> Any:
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("FRONTEND_INPUT_TOO_LARGE")
    return json.loads(path.read_text())


def export(config: Path, destination: Path) -> dict[str, Any]:
    settings = load_settings(config)
    # Bypass Store's write-capable initialization; its read methods are reused.
    store = object.__new__(Store)
    store.connection = sqlite3.connect(
        settings.database.resolve().as_uri() + "?mode=ro", uri=True
    )
    store.connection.row_factory = sqlite3.Row
    try:
        index = read_json(settings.pulse_dir / "index.json")
        secondary_dir = ROOT / "data/analyzed/current-secondary"
        secondary = read_json(secondary_dir / "result.json")
        labels_by_analysis = {}
        for key, filename in (
            ("analysis_id", "labels.jsonl"),
            ("previous_analysis_id", "previous-labels.jsonl"),
        ):
            identifier = secondary.get(key)
            if identifier:
                path = secondary_dir / filename
                if path.stat().st_size > 8 * 1024 * 1024:
                    raise ValueError("FRONTEND_LABELS_TOO_LARGE")
                labels_by_analysis[identifier] = [
                    SecondaryLabel.model_validate_json(line)
                    for line in path.read_text().splitlines()
                    if line.strip()
                ]
        weeks = []
        snapshots = {}
        for week, entry in sorted(index["reports"].items()):
            if not re.fullmatch(r"\d{4}-W\d{2}", week):
                raise ValueError("FRONTEND_WEEK_INVALID")
            pulse_path = settings.pulse_dir / f"{week}.json"
            if (
                hashlib.sha256(pulse_path.read_bytes()).hexdigest()
                != entry["file_hashes"]["json"]
            ):
                raise ValueError("FRONTEND_REPORT_HASH_MISMATCH")
            pulse = Pulse.model_validate_json(pulse_path.read_text())
            if pulse.analysis_id != entry["analysis_id"]:
                raise ValueError("FRONTEND_REPORT_ANALYSIS_MISMATCH")
            source_pulse, checked = load_validated_pulse(
                store, settings, Path(entry["source_dir"])
            )
            if (
                source_pulse != pulse
                or checked["content_hash"] != entry["content_hash"]
                or checked["word_count"] != entry["word_count"]
            ):
                raise ValueError("FRONTEND_CANONICAL_REPORT_MISMATCH")
            snapshot = load_snapshot(store, settings, pulse.analysis_id)
            labels = labels_by_analysis.get(pulse.analysis_id)
            if labels is None:
                raise ValueError("FRONTEND_SAVED_LABELS_REQUIRED")
            identities = [(label.store, label.review_ref) for label in labels]
            if len(set(identities)) != len(identities) or set(identities) != set(
                snapshot.reviews
            ):
                raise ValueError("FRONTEND_LABEL_COVERAGE_MISMATCH")
            for label in labels:
                validate_label(label, snapshot.reviews[label.store, label.review_ref])
            for quote in pulse.quotes:
                review = snapshot.reviews[quote.store, quote.review_ref]
                if getattr(review, quote.field)[quote.start : quote.end] != quote.quote:
                    raise ValueError("FRONTEND_QUOTE_MISMATCH")
            snapshots[week] = (snapshot, labels)
            weeks.append((week, entry, pulse))
        output_weeks = []
        for position, (week, entry, pulse) in enumerate(weeks):
            current, labels = snapshots[week]
            previous, earlier = (
                snapshots[weeks[position - 1][0]] if position else (None, [])
            )
            comparisons = {
                name: compare(current, previous, labels, earlier, scope, 20)
                for name, scope in SCOPES.items()
            }
            analytics = {}
            for name, scope in SCOPES.items():
                selected = [label for label in labels if label.store in scope]
                old = [label for label in earlier if label.store in scope]
                groups = {}
                for positive, key in (
                    (False, "requests"),
                    (True, "experiences"),
                ):
                    groups[key] = [
                        {
                            "id": row["group_id"],
                            "name": row["name"],
                            "count": row["current_count"],
                            "previous_count": row["previous_count"],
                            "recurring": row["recurring_in_current_sample"],
                            "refs": row["review_refs"],
                            "hypothesis": row["hypothesis"],
                        }
                        for row in group_report(
                            current, previous, selected, old, comparisons, positive
                        )
                        if row["current_count"]
                    ]
                analytics[name] = {
                    "metrics": weekly_metrics(current, labels, scope),
                    "comparison": comparisons[name],
                    "journeys": dict(Counter(label.journey for label in selected)),
                    "feedback": dict(
                        Counter(t for label in selected for t in label.feedback_types)
                    ),
                    "ungrouped_requests": sum(
                        "feature_request" in label.feedback_types
                        and not label.request_groups
                        for label in selected
                    ),
                    **groups,
                }
            label_map = {(label.store, label.review_ref): label for label in labels}
            evidence = []
            for identity, review in sorted(current.reviews.items()):
                label = label_map[identity]
                assignment = current.assignments.get(identity)
                evidence.append(
                    {
                        "id": review.store + ":" + review.review_ref,
                        "store": review.store,
                        "date": review.date.date().isoformat(),
                        "title": review.title[:500],
                        "text": review.text[:4000],
                        "truncated": len(review.text) > 4000,
                        "rating": review.rating,
                        "theme": assignment.theme_id if assignment else None,
                        "sentiment": label.sentiment,
                        "journey": label.journey,
                        "feedback": label.feedback_types,
                    }
                )
            row = store.connection.execute(
                "SELECT report_key,payload,status FROM runs WHERE execution_id=?",
                (pulse.execution_id,),
            ).fetchone()
            run = json.loads(row["payload"])
            effects = []
            document_url = None
            for table, name in (
                ("doc_effects", "Google Doc"),
                ("gmail_drafts", "Gmail draft"),
                ("gmail_sends", "Gmail send"),
            ):
                verification = (
                    "body_verified" if table == "doc_effects" else "0 AS body_verified"
                )
                records = store.connection.execute(
                    f"SELECT state,outcome,{verification} FROM {table} "
                    "WHERE report_key=?",
                    (row["report_key"],),
                ).fetchall()
                for record in records:
                    outcome = json.loads(record["outcome"] or "{}")
                    verified = bool(record["body_verified"])
                    candidate = outcome.get("document_url", "")
                    if (
                        name == "Google Doc"
                        and record["state"] == "CONFIRMED"
                        and verified
                        and re.fullmatch(
                            r"https://docs\.google\.com/document/d/[\w-]+(?:/edit)?",
                            candidate,
                        )
                    ):
                        document_url = candidate
                    effects.append(
                        {
                            "name": name,
                            "state": record["state"],
                            "body_verified": verified,
                        }
                    )
            stages = [
                {
                    "name": stage["stage"],
                    "status": stage["status"],
                    "seconds": stage["duration_seconds"],
                }
                for stage in store.connection.execute(
                    "SELECT stage,status,duration_seconds FROM stages "
                    "WHERE execution_id=? ORDER BY rowid",
                    (pulse.execution_id,),
                )
            ]
            markdown = (settings.pulse_dir / f"{week}.md").read_text()
            if (
                hashlib.sha256(markdown.encode()).hexdigest()
                != entry["file_hashes"]["md"]
            ):
                raise ValueError("FRONTEND_MARKDOWN_HASH_MISMATCH")
            output_weeks.append(
                {
                    "week": week,
                    "pulse": pulse.model_dump(mode="json"),
                    "markdown": markdown,
                    "word_count": entry["word_count"],
                    "human_accepted": entry["human_acceptance_passed"],
                    "analytics": analytics,
                    "evidence": evidence,
                    "run": {
                        "id": pulse.execution_id,
                        "created_at": run["created_at"],
                        "status": row["status"],
                        "stages": stages,
                        "effects": effects,
                        "document_url": document_url,
                    },
                }
            )
        output = {
            "version": "frontend-1",
            "generated_at": datetime.now(UTC).isoformat(),
            "latest_week": index["latest_week"],
            "weeks": output_weeks,
        }
        payload = json.dumps(output, ensure_ascii=False)
        if len(payload.encode()) > 8 * 1024 * 1024:
            raise ValueError("FRONTEND_OUTPUT_TOO_LARGE")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(".tmp")
        temporary.write_text(payload + "\n")
        temporary.chmod(0o600)
        temporary.replace(destination)
        return {
            "weeks": len(output_weeks),
            "reviews": sum(len(w["evidence"]) for w in output_weeks),
            "bytes": len(payload.encode()),
            "model_calls": 0,
            "external_writes": False,
        }
    finally:
        store.connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", type=Path, default=ROOT / "config/phase8.local.yaml"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "frontend/.data/dashboard.json"
    )
    args = parser.parse_args()
    print(json.dumps(export(args.config, args.output)))
