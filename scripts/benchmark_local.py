"""Bounded real-snapshot import benchmark on disposable state; no model/network."""

import argparse
import json
import platform
import statistics
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from groww_pulse.analysis.contracts import digest
from groww_pulse.config import load_settings
from groww_pulse.ingestion.pipeline import import_reviews
from groww_pulse.models import Run
from groww_pulse.storage import Store


def attempt(store, settings):
    identifier = uuid4().hex
    store.create_run(
        Run(
            execution_id=identifier,
            report_key=settings.report_key(),
            week_start=settings.week_start,
            timezone=settings.timezone,
            source_scope=tuple(settings.source_scope),
            snapshot_id=settings.snapshot_id,
            config_hash=settings.fingerprint(),
            code_version="phase8-benchmark",
            created_at=datetime.now(UTC),
        )
    )
    started = time.perf_counter()
    result = import_reviews(store, settings, identifier)
    return result, time.perf_counter() - started, identifier


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=5, choices=range(1, 6))
    args = parser.parse_args()
    settings = load_settings(args.config)
    if len(settings.input_paths) != 1 or settings.input_paths[0].suffix != ".jsonl":
        raise ValueError("benchmark requires one canonical JSONL input")
    profiles = {key: [] for key in ("cold", "cached", "incremental")}
    correctness = []
    for _ in range(args.iterations):
        with tempfile.TemporaryDirectory(prefix="m3-benchmark-") as folder:
            root = Path(folder)
            local = settings.model_copy(deep=True)
            local.database, local.output_dir = root / "db.sqlite3", root / "runs"
            store = Store(local.database)
            cold, elapsed, run_id = attempt(store, local)
            profiles["cold"].append(elapsed)
            cached, elapsed, _ = attempt(store, local)
            profiles["cached"].append(elapsed)
            review = next(store.iter_run_reviews(run_id, True))
            changed = review.model_dump(mode="json")
            changed["review_ref"] = digest([review.review_ref, "benchmark-extra"])[:32]
            # Add a labelled benchmark-only record without altering real evidence.
            addition = root / "incremental.jsonl"
            addition.write_bytes(
                settings.input_paths[0].read_bytes()
                + b"\n"
                + json.dumps(changed, ensure_ascii=False).encode()
                + b"\n"
            )
            local.input_paths, local.snapshot_id = [addition], None
            incremental, elapsed, _ = attempt(store, local)
            profiles["incremental"].append(elapsed)
            correctness.append(
                {
                    "cached_counts_match": all(
                        cold[k] == cached[k]
                        for k in ("usable", "current_week", "invalid", "uncertain")
                    ),
                    "incremental_count_plus_one": incremental["current_week"]
                    == cold["current_week"] + 1,
                    "loaded": cold["loaded"],
                    "weekly": cold["current_week"],
                }
            )
            store.close()
    result = {
        "mode": "real_snapshot_local_import_only",
        "iterations": args.iterations,
        "runtime": platform.python_version(),
        "machine": platform.machine(),
        "profiles": {
            name: {"seconds": values, "median_seconds": statistics.median(values)}
            for name, values in profiles.items()
        },
        "correctness": correctness,
        "provider_calls": 0,
        "provider_tokens": 0,
        "provider_cost_usd": 0,
        "external_writes": False,
        "limitations": "Import timings only; incremental adds one benchmark-only "
        "duplicate-text review; no inference or production tail latency claim",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with args.output.open("x") as stream:
        args.output.chmod(0o600)
        stream.write(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "status": "BENCHMARK_COMPLETE",
                "profiles": {
                    k: v["median_seconds"] for k, v in result["profiles"].items()
                },
                "correctness_passed": all(
                    c["cached_counts_match"] and c["incremental_count_plus_one"]
                    for c in correctness
                ),
            }
        )
    )


if __name__ == "__main__":
    main()
