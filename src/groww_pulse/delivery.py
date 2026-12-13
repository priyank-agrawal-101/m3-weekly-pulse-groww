"""Resume reviewed delivery of an existing validated pulse, one effect at a time."""

import fcntl
import json
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

from groww_pulse import __version__
from groww_pulse.config import Settings
from groww_pulse.integrations.gmail import (
    GmailDraft,
    SavedDraftSend,
    confirmed_document,
    email_values,
    load_email,
    load_saved_send,
    prepare_email,
    prepare_saved_send,
    recipients,
)
from groww_pulse.integrations.google_docs import private_write
from groww_pulse.integrations.weekly_docs import (
    PACKAGE_FILES,
    WeeklyDocs,
    load_update_package,
    load_weekly_package,
    package_values,
    prepare_weekly_document,
)
from groww_pulse.storage import Store

ACTIONS = ("create-doc", "replace-doc", "create-draft", "send-draft")


@contextmanager
def weekly_lock(settings: Settings, week: str) -> Iterator[None]:
    """OS releases locks on crashes; never expire a live writer's lease."""
    # Scope the lock to the resolved database, independent of output directory.
    directory = settings.database.resolve().parent / (
        settings.database.name + ".workflow-locks"
    )
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if len(week) != 64 or any(c not in "0123456789abcdef" for c in week):
        raise ValueError("WORKFLOW_KEY_INVALID")
    with (directory / week).open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("WORKFLOW_BUSY") from exc
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def start_weekly(
    store: Store, settings: Settings, source: Path, to: list[str]
) -> dict[str, Any]:
    manifest, _, _ = package_values(store, settings, source)
    week = str(manifest["report_key"])
    identity = {
        "source": str(source.resolve()),
        "content_hash": manifest["canonical_content_hash"],
        "configuration_hash": settings.fingerprint(),
        "to": recipients(to),
        "code_version": __version__,
    }
    with weekly_lock(settings, week):
        store.prepare_workflow(week, identity)
    return inspect_weekly(store, settings, week)


def inspect_weekly(store: Store, settings: Settings, week: str) -> dict[str, Any]:
    """Read local authoritative checkpoints; no MCP or model calls."""
    workflow = store.weekly_workflow(week)
    identity, packages = workflow["identity"], workflow["packages"]
    if identity["configuration_hash"] != settings.fingerprint():
        raise ValueError("WORKFLOW_CONFIGURATION_CHANGED")
    manifest, _, text = package_values(store, settings, Path(identity["source"]))
    if (
        manifest["report_key"] != week
        or manifest["canonical_content_hash"] != identity["content_hash"]
    ):
        raise ValueError("WORKFLOW_SOURCE_CHANGED")
    legacy_row = store.connection.execute(
        "SELECT state FROM doc_publications WHERE report_key=?", (week,)
    ).fetchone()
    legacy = dict(legacy_row) if legacy_row else None
    created = store.document_effect(week, "create")
    updated = store.document_effect(week, "replace")
    draft, sent = store.email_draft(week), store.email_send(week)
    rows = {
        "legacy-doc": legacy,
        "create-doc": created,
        "replace-doc": updated,
        "create-draft": draft,
        "send-draft": sent,
    }
    result: dict[str, Any] = {
        "report_key": week,
        "status": "WORKFLOW_READY_TO_PREPARE",
        "checkpoints": {
            name: row["state"] if row else None for name, row in rows.items()
        },
        "external_writes": False,
        "http_requests": 0,
        "model_calls": 0,
        "automatic_delivery": False,
        "limitations": [
            "independent quality acceptance",
            "page layout",
            "recipient access",
        ],
    }
    for name, row in rows.items():
        if row and row["state"] in {"UNKNOWN", "IN_FLIGHT", "FAILED"}:
            return result | {
                "status": "WORKFLOW_BLOCKED",
                "blocked_stage": name,
                "error": "WORKFLOW_RECONCILE_REQUIRED",
            }
    if legacy and legacy["state"] != "CONFIRMED":
        return result | {
            "status": "WORKFLOW_BLOCKED",
            "blocked_stage": "legacy-doc",
            "error": "WORKFLOW_LEGACY_PUBLICATION_PENDING",
        }
    if not legacy and (not created or created["state"] != "CONFIRMED"):
        action = "create-doc"
    elif not legacy and (not updated or updated["state"] != "CONFIRMED"):
        action = "replace-doc"
    elif not legacy and updated and not updated["body_verified"]:
        action = "verify-doc"
    else:
        confirmed_document(
            store, week, text, identity["content_hash"], manifest["title"]
        )
        # A coordinator must not silently adopt a different recipient package.
        for row in (draft, sent):
            if row and row["request"]["to"] != identity["to"]:
                raise ValueError("WORKFLOW_RECIPIENT_CONFLICT")
        if draft:
            _, expected = email_values(
                store, settings, Path(identity["source"]), identity["to"]
            )
            if draft["request"] != expected:
                raise ValueError("WORKFLOW_EMAIL_CONFLICT")
            if sent and any(
                sent["request"].get(k) != expected[k] for k in ("to", "subject", "body")
            ):
                raise ValueError("WORKFLOW_EMAIL_CONFLICT")
        if not draft or draft["state"] != "CONFIRMED":
            action = "create-draft"
        elif not sent or sent["state"] != "CONFIRMED":
            action = "send-draft"
        else:
            return result | {"status": "WORKFLOW_SEND_CONFIRMED", "email_sent": True}
    package = packages.get(action)
    return result | {
        "status": "WORKFLOW_READY_TO_VERIFY"
        if action == "verify-doc"
        else "WORKFLOW_REVIEW_REQUIRED"
        if package
        else "WORKFLOW_READY_TO_PREPARE",
        "next_action": action,
        "package_dir": package,
    }


async def resume_weekly(
    store: Store,
    settings: Settings,
    week: str,
    env_file: Path,
    confirm_action: str | None = None,
    reviewed_package: Path | None = None,
) -> dict[str, Any]:
    """No approval applies to a package generated later in this invocation."""
    started = time.monotonic()
    with weekly_lock(settings, week):
        before = inspect_weekly(store, settings, week)
        if bool(confirm_action) != bool(reviewed_package):
            raise ValueError("WORKFLOW_EXACT_REVIEW_REQUIRED")
        if before["status"] in {"WORKFLOW_BLOCKED", "WORKFLOW_SEND_CONFIRMED"}:
            if confirm_action:
                raise ValueError("WORKFLOW_ACTION_NOT_PENDING")
            return before
        if store.recovery_required():
            return before | {
                "status": "WORKFLOW_BLOCKED",
                "error": "RESTORED_STATE_RECONCILIATION_REQUIRED",
            }
        workflow = store.weekly_workflow(week)
        packages = workflow["packages"]
        source = Path(workflow["identity"]["source"])
        action = before["next_action"]
        if confirm_action:
            if (
                confirm_action != action
                or not before["package_dir"]
                or reviewed_package is None
                or reviewed_package.resolve() != Path(before["package_dir"]).resolve()
            ):
                raise ValueError("WORKFLOW_EXACT_REVIEW_REQUIRED")
            result = await perform_action(
                store, settings, reviewed_package, action, env_file
            )
        elif before["package_dir"] and action != "verify-doc":
            # Validate the existing package before offering it for another review.
            validate_package(store, settings, Path(before["package_dir"]), action)
            return before
        elif action == "create-doc":
            result = prepare_weekly_document(store, settings, source)
        elif action == "verify-doc" and before["package_dir"]:
            result = await perform_action(
                store, settings, Path(before["package_dir"]), action, env_file
            )
        elif action in {"replace-doc", "verify-doc"}:
            if "create-doc" not in packages:
                prepared = prepare_weekly_document(store, settings, source)
                store.workflow_package(
                    week, "create-doc", Path(prepared["package_dir"])
                )
                packages = store.weekly_workflow(week)["packages"]
            package = Path(packages["create-doc"])
            updated = store.document_effect(week, "replace")
            if updated:
                # Recover a package pointer lost after the intent was committed.
                load_weekly_package(store, settings, package)
                output = settings.output_dir / "weekly-doc-updates" / uuid4().hex
                output.mkdir(parents=True, mode=0o700)
                for name in PACKAGE_FILES:
                    private_write(output / name, (package / name).read_text())
                private_write(
                    output / "update-request.json",
                    json.dumps(updated["request"], indent=2) + "\n",
                )
                result = {"status": "DOC_UPDATE_PREPARED", "package_dir": str(output)}
            else:
                result = await perform_action(
                    store, settings, package, "prepare-update", env_file
                )
            if action == "verify-doc" and "package_dir" in result:
                store.workflow_package(week, action, Path(result["package_dir"]))
                result = await perform_action(
                    store, settings, Path(result["package_dir"]), "verify-doc", env_file
                )
        elif action == "create-draft":
            result = prepare_email(store, settings, source, workflow["identity"]["to"])
        else:
            if "create-draft" not in packages:
                prepared = prepare_email(
                    store, settings, source, workflow["identity"]["to"]
                )
                store.workflow_package(
                    week, "create-draft", Path(prepared["package_dir"])
                )
                packages = store.weekly_workflow(week)["packages"]
            result = prepare_saved_send(store, settings, Path(packages["create-draft"]))
        if "package_dir" in result:
            store.workflow_package(week, action, Path(result["package_dir"]))
        output = settings.output_dir / "workflows" / uuid4().hex / "result.json"
        output.parent.mkdir(parents=True, mode=0o700)
        private_write(output, json.dumps(result, indent=2) + "\n")
        after = inspect_weekly(store, settings, week)
        return after | {
            "operation_status": result["status"],
            "operation_error": result.get("error", result.get("warning")),
            "external_writes": result.get("external_writes", False),
            "http_requests": result.get("http_requests", 0),
            "duration_seconds": round(time.monotonic() - started, 3),
            "evidence_path": str(output),
        }


def validate_package(
    store: Store, settings: Settings, package: Path, action: str
) -> None:
    if action in {"create-doc", "replace-doc", "verify-doc"}:
        manifest, _, text = load_weekly_package(store, settings, package)
        if action != "create-doc":
            load_update_package(store, package, manifest, text)
    else:
        manifest, request = load_email(store, settings, package)
        if action == "send-draft":
            load_saved_send(store, manifest, request, package)


async def perform_action(
    store: Store, settings: Settings, package: Path, action: str, env_file: Path
) -> dict[str, Any]:
    connection = settings.workspace_mcp
    if connection is None:
        raise ValueError("MCP_NOT_CONFIGURED")
    if action in {"create-doc", "replace-doc", "prepare-update", "verify-doc"}:
        manifest, request, text = load_weekly_package(store, settings, package)
        update = (
            load_update_package(store, package, manifest, text)
            if action in {"replace-doc", "verify-doc"}
            else None
        )
        mode = {
            "create-doc": "create",
            "replace-doc": "update",
            "prepare-update": "prepare-update",
            "verify-doc": "verify",
        }[action]
        return await WeeklyDocs(
            connection,
            store,
            manifest,
            request,
            text,
            mode,
            package,
            settings.output_dir,
            update,
        ).run(env_file)
    manifest, request = load_email(store, settings, package)
    if action == "create-draft":
        return await GmailDraft(
            connection, store, manifest, request, "create-draft"
        ).run(env_file)
    send = load_saved_send(store, manifest, request, package)
    return await SavedDraftSend(connection, store, manifest, request, "send", send).run(
        env_file
    )
