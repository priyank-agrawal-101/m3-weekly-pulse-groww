"""Local review imports, checkpoints, recovery and optional public Apple download."""

import argparse
import asyncio
import csv
import json
import sqlite3
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import yaml
from pydantic import ValidationError

from groww_pulse import __version__
from groww_pulse.analysis.environment import load_model_environment
from groww_pulse.analysis.evaluation import (
    compare_baseline,
    evaluate,
    load_assignments,
    load_evaluation,
    verify_prediction_taxonomy,
    write_candidates,
)
from groww_pulse.analysis.model_client import JSONClient, ModelError
from groww_pulse.analysis.pipeline import analyze
from groww_pulse.analysis.selection import select_evidence
from groww_pulse.analysis.themes import discover, load_themes, sample_history
from groww_pulse.config import load_settings
from groww_pulse.ingestion.apple_rss import download_apple
from groww_pulse.ingestion.normalization import reporting_window
from groww_pulse.ingestion.pipeline import import_reviews
from groww_pulse.models import Run, StageStatus
from groww_pulse.reporting.export import export_pulse
from groww_pulse.reporting.pulse import make_pulse
from groww_pulse.storage import Store, restore
from groww_pulse.workflow import ReplayClient, run_agent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/app.example.yaml"))
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help="private credential file; read only for model/MCP commands",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check-config")
    preflight = sub.add_parser(
        "mcp-preflight",
        help="authenticate/discover MCP tools and force dry-run previews",
    )
    preflight.add_argument(
        "--output", type=Path, help="new sanitized evidence JSON file"
    )
    prepare_doc = sub.add_parser(
        "prepare-doc",
        help="prepare an immutable validated plain-text Doc append package",
    )
    prepare_doc.add_argument("source", type=Path)
    prepare_doc.add_argument("--document", help="dedicated existing Doc URL or ID")
    prepare_doc.add_argument("--tab-id")
    prepare_doc.add_argument(
        "--separator", choices=["none", "newline", "blank_line"], default="none"
    )
    prepare_doc.add_argument("--output", type=Path, help="new package directory")
    preview_doc = sub.add_parser(
        "preview-doc", help="read Doc metadata and preview append"
    )
    preview_doc.add_argument("package", type=Path)
    publish_doc = sub.add_parser(
        "publish-doc", help="append a reviewed package explicitly"
    )
    publish_doc.add_argument("package", type=Path)
    publish_doc.add_argument(
        "--confirm-append",
        action="store_true",
        help="confirm the exact prepared Doc/tab/text after reviewing the package",
    )
    sub.add_parser("preview", help="record a foundation checkpoint; no analysis yet")
    sub.add_parser("import-reviews", help="sanitize exports and select reporting data")
    discovery = sub.add_parser(
        "discover-themes", help="propose historical topic taxonomy"
    )
    discovery.add_argument("execution_id")
    discovery.add_argument("destination", type=Path)
    analysis = sub.add_parser("analyze", help="classify all eligible weekly reviews")
    analysis.add_argument("execution_id")
    analysis.add_argument("--themes", type=Path, required=True)
    evidence = sub.add_parser(
        "select-evidence", help="retrieve balanced exact topic evidence"
    )
    evidence.add_argument("analysis_id")
    evidence.add_argument(
        "--dataset",
        type=Path,
        help="retrieve held-out evidence without exposing human labels",
    )
    candidates = sub.add_parser(
        "eval-candidates", help="export real unlabeled evaluation"
    )
    candidates.add_argument("execution_id")
    candidates.add_argument("--themes", type=Path, required=True)
    candidates.add_argument("destination", type=Path)
    candidates.add_argument("--size", type=int, default=40)
    evaluation = sub.add_parser(
        "evaluate", help="score predictions against human labels"
    )
    evaluation.add_argument("dataset", type=Path)
    evaluation.add_argument("--themes", type=Path, required=True)
    evaluation.add_argument("--assignments", type=Path, required=True)
    evaluation.add_argument("--output", type=Path, required=True)
    evaluation.add_argument(
        "--review-kind", choices=["human", "assistant"], default="human"
    )
    pulse = sub.add_parser(
        "make-pulse", help="compose an evidence-grounded local preview"
    )
    pulse.add_argument("analysis_id")
    pulse.add_argument("--evidence", type=Path, required=True)
    pulse.add_argument("--allow-provisional", action="store_true")
    export = sub.add_parser(
        "export-pulse", help="export a validated local ISO-week report"
    )
    export.add_argument(
        "source", type=Path, help="folder containing pulse.json/validation.json"
    )
    agent = sub.add_parser(
        "agent-pulse", help="run the bounded read-only evidence agent"
    )
    agent.add_argument("analysis_id")
    agent.add_argument("--allow-provisional", action="store_true")
    agent.add_argument(
        "--replay",
        type=Path,
        help="replay explicit IDE decisions without provider calls",
    )
    evaluation.add_argument(
        "--baseline",
        type=Path,
        help="require non-regression against a passing saved result",
    )
    apple = sub.add_parser(
        "fetch-apple", help="download a bounded public Apple JSON feed snapshot"
    )
    apple.add_argument("destination", type=Path)
    apple.add_argument("--max-pages", type=int, default=10)
    decisions = sub.add_parser("import-decisions")
    decisions.add_argument("execution_id")
    decisions.add_argument("--limit", type=int, default=100)
    sub.add_parser("runs")
    sub.add_parser("inspect").add_argument("execution_id")
    sub.add_parser("backup").add_argument("destination", type=Path)
    recovery = sub.add_parser("restore")
    recovery.add_argument("source", type=Path)
    recovery.add_argument("destination", type=Path)
    args = parser.parse_args()
    store = None
    active_execution = None
    started = time.monotonic()
    try:
        if args.command == "restore":
            restore(args.source, args.destination)
            print(json.dumps({"status": "RESTORED"}))
            return 0
        settings = load_settings(args.config)
        if args.command == "mcp-preflight":
            from groww_pulse.integrations.mcp_client import WorkspacePreflight

            if settings.workspace_mcp is None:
                print(json.dumps({"error": "MCP_NOT_CONFIGURED"}), file=sys.stderr)
                return 2
            destination = args.output or (
                settings.output_dir / "mcp" / uuid4().hex / "preflight.json"
            )
            if destination.exists():
                raise FileExistsError("preflight evidence must be a new file")
            result = asyncio.run(
                WorkspacePreflight(settings.workspace_mcp).run(args.env_file)
            )
            destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with destination.open("x") as stream:
                destination.chmod(0o600)
                stream.write(json.dumps(result, indent=2) + "\n")
            print(json.dumps({**result, "evidence_path": str(destination)}))
            return 0 if result["status"] == "MCP_PREFLIGHT_READY" else 3
        if args.command in {"discover-themes", "analyze", "select-evidence"}:
            load_model_environment(args.env_file)
        if args.command == "agent-pulse" and args.replay is None:
            load_model_environment(args.env_file)
        if args.command == "evaluate":
            verify_prediction_taxonomy(
                args.assignments, load_themes(args.themes).fingerprint()
            )
            result = evaluate(
                load_evaluation(args.dataset),
                load_themes(args.themes),
                load_assignments(args.assignments),
                args.review_kind,
            )
            if args.baseline is not None:
                compare_baseline(result, args.baseline)
            with args.output.open("x") as stream:
                stream.write(json.dumps(result, indent=2) + "\n")
            print(json.dumps(result))
            return 0 if result["passed"] else 3
        if args.command == "check-config":
            print(
                json.dumps(
                    {
                        "status": "CONFIG_VALID",
                        "week_start": str(settings.week_start),
                        "timezone": settings.timezone,
                        "delivery_mode": "preview",
                    }
                )
            )
            return 0
        if args.command == "fetch-apple":
            assert settings.week_start is not None
            history, _, _ = reporting_window(
                settings.week_start, settings.timezone, settings.historical_weeks
            )
            result = download_apple(
                args.destination,
                settings.reference_key.read_bytes(),
                history,
                args.max_pages,
                settings.max_seconds,
            )
            print(json.dumps(result))
            return 0
        store = Store(settings.database)
        if args.command == "prepare-doc":
            from groww_pulse.integrations.google_docs import prepare_document

            print(
                json.dumps(
                    prepare_document(
                        store,
                        settings,
                        args.source,
                        args.document,
                        args.tab_id,
                        args.separator,
                        args.output,
                    )
                )
            )
        elif args.command in {"preview-doc", "publish-doc"}:
            from groww_pulse.integrations.google_docs import GoogleDocs, load_package

            if settings.workspace_mcp is None:
                print(json.dumps({"error": "MCP_NOT_CONFIGURED"}), file=sys.stderr)
                return 2
            if args.command == "publish-doc" and not args.confirm_append:
                print(
                    json.dumps({"error": "DOC_CONFIRMATION_REQUIRED"}), file=sys.stderr
                )
                return 2
            manifest, request = load_package(store, settings, args.package)
            result = asyncio.run(
                GoogleDocs(
                    settings.workspace_mcp,
                    store,
                    manifest,
                    request,
                    live=args.command == "publish-doc",
                ).run(args.env_file)
            )
            destination = (
                settings.output_dir / "doc-checks" / uuid4().hex / "result.json"
            )
            destination.parent.mkdir(parents=True, mode=0o700)
            with destination.open("x") as stream:
                destination.chmod(0o600)
                stream.write(json.dumps(result, indent=2) + "\n")
            print(json.dumps({**result, "evidence_path": str(destination)}))
            return (
                0
                if result["status"] in {"DOC_PREVIEW_READY", "DOC_APPEND_CONFIRMED"}
                else 3
            )
        elif args.command == "export-pulse":
            print(json.dumps(export_pulse(store, settings, args.source)))
        elif args.command == "agent-pulse":
            result = run_agent(
                store,
                settings,
                args.analysis_id,
                ReplayClient(args.replay) if args.replay else JSONClient(settings),
                args.allow_provisional,
            )
            print(json.dumps(result))
            return 0 if result["status"] == "READY_WITH_CAVEATS" else 3
        elif args.command == "make-pulse":
            print(
                json.dumps(
                    make_pulse(
                        store,
                        settings,
                        args.analysis_id,
                        args.evidence,
                        args.allow_provisional,
                    )
                )
            )
        elif args.command == "discover-themes":
            if args.destination.exists():
                raise ValueError("destination must be a new file")
            themes, usage = discover(
                store, settings, args.execution_id, JSONClient(settings)
            )
            with args.destination.open("x") as stream:
                stream.write(themes.model_dump_json(indent=2) + "\n")
            with args.destination.with_suffix(".usage.json").open("x") as stream:
                stream.write(json.dumps(usage, indent=2) + "\n")
            print(
                json.dumps(
                    {
                        "status": "THEMES_PROPOSED",
                        "theme_hash": themes.fingerprint(),
                        "human_reviewed": False,
                        "usage": usage,
                    }
                )
            )
        elif args.command == "select-evidence":
            result = select_evidence(
                store, settings, args.analysis_id, JSONClient(settings), args.dataset
            )
            print(json.dumps(result))
            return 0 if result["status"] == "EVIDENCE_SELECTED" else 3
        elif args.command == "analyze":
            result = analyze(
                store,
                settings,
                args.execution_id,
                load_themes(args.themes),
                JSONClient(settings),
            )
            brief = {k: v for k, v in result.items() if k != "failures"}
            brief["failure_reasons"] = dict(
                Counter(f["reason"] for f in result["failures"])
            )
            print(json.dumps(brief))
            return 0 if result["status"] in {"ANALYZED", "NO_DATA"} else 3
        elif args.command == "eval-candidates":
            if not 20 <= args.size <= 200:
                raise ValueError("evaluation size must be 20–200")
            reviews = sample_history(
                list(store.iter_run_reviews(args.execution_id, current_week=True)),
                args.size,
            )
            write_candidates(args.destination, load_themes(args.themes), reviews)
            print(json.dumps({"status": "NEEDS_HUMAN_LABELS", "cases": len(reviews)}))
        elif args.command in {"preview", "import-reviews"}:
            started = time.monotonic()
            assert settings.week_start is not None
            run = Run(
                execution_id=uuid4().hex,
                report_key=settings.report_key(),
                week_start=settings.week_start,
                timezone=settings.timezone,
                source_scope=tuple(settings.source_scope),
                snapshot_id=settings.snapshot_id,
                config_hash=settings.fingerprint(),
                code_version=__version__,
                created_at=datetime.now(UTC),
            )
            store.create_run(run)
            active_execution = run.execution_id
            print(f"stage=foundation execution_id={run.execution_id}", file=sys.stderr)
            store.record_stage(
                run.execution_id,
                "foundation",
                StageStatus.FOUNDATION_READY,
                time.monotonic() - started,
            )
            if args.command == "import-reviews":
                print(
                    f"stage=ingestion execution_id={run.execution_id}", file=sys.stderr
                )
                summary = import_reviews(store, settings, run.execution_id)
                output = settings.output_dir / run.execution_id
                output.mkdir(parents=True, exist_ok=False)
                (output / "import-summary.json").write_text(
                    json.dumps(summary, indent=2) + "\n"
                )
                store.record_stage(
                    run.execution_id,
                    "ingestion",
                    StageStatus(summary["status"]),
                    summary["duration_seconds"],
                )
            print(json.dumps(store.inspect(run.execution_id)))
            active_execution = None
        elif args.command == "import-decisions":
            if not 1 <= args.limit <= 1000:
                raise ValueError("decision limit must be 1–1000")
            store.inspect(args.execution_id)
            print(
                json.dumps(
                    [
                        dict(row)
                        for row in store.connection.execute(
                            "SELECT input_index,row_number,category,reason "
                            "FROM import_decisions "
                            "WHERE execution_id=? ORDER BY rowid LIMIT ?",
                            (args.execution_id, args.limit),
                        )
                    ]
                )
            )
        elif args.command == "inspect":
            print(json.dumps(store.inspect(args.execution_id)))
        elif args.command == "runs":
            print(json.dumps(store.list_runs()))
        elif args.command == "backup":
            store.backup(args.destination)
            print(json.dumps({"status": "BACKED_UP"}))
        return 0
    except ModelError as exc:
        print(
            json.dumps(
                {
                    "error": str(exc),
                    "hint": "Configure provider/model and export its API key in this "
                    "process. Check request budgets and provider capabilities.",
                }
            ),
            file=sys.stderr,
        )
        return 2
    except ValidationError as exc:
        if store is not None and active_execution is not None:
            store.record_stage(
                active_execution,
                "ingestion",
                StageStatus.FAILED,
                time.monotonic() - started,
                "INVALID_INPUT",
            )
        # Do not echo input values, which may contain operational secrets.
        print(
            json.dumps(
                {
                    "error": "INVALID_INPUT" if active_execution else "INVALID_CONFIG",
                    "fields": [
                        ".".join(map(str, e["loc"])) or "settings" for e in exc.errors()
                    ],
                }
            ),
            file=sys.stderr,
        )
        return 2
    except (
        OSError,
        ValueError,
        sqlite3.Error,
        yaml.YAMLError,
        csv.Error,
        UnicodeError,
    ):
        if store is not None and active_execution is not None:
            store.record_stage(
                active_execution,
                "ingestion",
                StageStatus.FAILED,
                time.monotonic() - started,
                "IMPORT_FAILED",
            )
        print(
            json.dumps(
                {
                    "error": "LOCAL_OPERATION_FAILED",
                    "hint": "Check configuration, execution ID and file permissions; "
                    "backup/restore destinations must be new files.",
                }
            ),
            file=sys.stderr,
        )
        return 2
    finally:
        if store is not None:
            store.close()


if __name__ == "__main__":
    raise SystemExit(main())
