# Weekly workflow and recovery

M3 v0.7.2 coordinates delivery of an existing validated pulse. Input import, classification and pulse generation retain their existing commands and budgets; `run-weekly` does not rerun them. This is a reviewed delivery workflow. Automatic delivery, scheduling, sharing changes and recipient receipt verification are not implemented.

## Start and inspect

Use the same configured database, source evidence and settings throughout the workflow. The source must contain `pulse.json` and `validation.json`; evidence, metrics, privacy, action support and the word limit are rechecked at every inspection/resume. Recipients are private, explicit and limited to 1–5 valid distinct addresses.

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  run-weekly VALIDATED_REPORT_DIRECTORY --to reader@example.com
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  inspect-weekly REPORT_KEY
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  resume-weekly REPORT_KEY
```

Replace the example recipient with the intended address; repeat `--to` as needed. Start pins the source path, validated content hash, full configuration hash, recipients and starting code version in schema 8's `weekly_workflows` table. A changed identity conflicts. Inspection reads local checkpoints only and reports the next action, saved package path, blocked stage or confirmed sending. CLI exit 2 means invalid input/configuration/review, and exit 3 means a blocked operation or connector error/warning. Exit 0 with `WORKFLOW_REVIEW_REQUIRED` means preparation succeeded, not delivery.

## Review and advance

An ordinary resume prepares the next package without writing to Google. Review the saved title, document text, target/revision or email recipients/subject/body. Then execute exactly that pending action and package:

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  resume-weekly REPORT_KEY --confirm-action create-doc \
  --reviewed-package EXACT_PACKAGE_DIRECTORY
```

The ordered actions are `create-doc`, `replace-doc`, `create-draft`, `send-draft`. Each confirmation executes at most one effect. Resume again without confirmation to prepare the following package. A confirmation cannot approve a package that has yet to be generated, another stage or a different directory. Packages are revalidated against the original pulse and durable request before dispatch.

After empty-Doc creation, preparing replacement reads the exact target, tab and current revision through MCP. Replacing confirms the write before exact body readback. If readback fails, the next ordinary resume performs `verify-doc`, which only reads; it never repeats replacement. Sending uses the recorded draft ID. Confirmed stages are skipped. An already-sent week returns `WORKFLOW_SEND_CONFIRMED` with zero requests, including the existing W48 append/draft/send pilot. The coordinator can adopt matching existing connector checkpoints, but refuses conflicting content or recipients.

Live actions retain all server gates, scopes, target/recipient allowlists and exact-action approval requirements described in [weekly Docs](weekly-docs.md) and [Gmail](gmail-drafts.md). This coordinator does not change Railway settings. Restore preview mode and temporary gates after a reviewed pilot. Inspect page layout and recipient Doc access separately.

## Recovery and versions

One OS file lock per database/report key serializes workflow start/resume. A crash releases the lock; its file remains and must not be deleted to evade a live writer. Connector atomic claims protect individual effects. UNKNOWN, IN_FLIGHT and FAILED checkpoints stop advancement. Missing server status is not proof of failure. Use the existing read-only `inspect-email-draft`/`inspect-email-send` commands to reconcile exact saved packages, then inspect/resume again. Doc uncertainty requires external reconciliation; no automatic fresh-key retry exists.

Schema 8 preserves prior Doc/draft/send history and adds workflow identity/package paths. Back up the database with the previously installed version or SQLite's backup API **before opening it with v0.7.2**. The CLI opens/migrates the database even for inspection. Retain private immutable source evidence, analysis, packages, configuration and the anonymous-reference key separately, and back up the server's encrypted credentials and `/data` operation history. Application restoration cannot undo Google writes or restore server history. A backup older than an external effect needs reconciliation before any new action.

Private attempt evidence lives at `data/archive/runs/workflows/<attempt>/result.json`; package pointers are durable SQLite state. If a crash loses a pointer after an intent was saved, resume reconstructs a matching package from the saved intent, including the original revision. It does not refresh the revision or create a new operation identity. Preserve paths/configuration during restore. Relocation/configuration revision needs a deliberate migration; deleting workflow or effect history is not recovery.

The release is M3 0.7.2, client schema 8, deployed Workspace server 0.3.0 with ten discovered tools and its existing schema-2 effect history. Python dependencies remain pinned in `pyproject.toml`; model/prompts/taxonomy stay those of the selected canonical analysis. Earlier M3 versions cannot open schema 8. Roll back only to compatible code; never restore stale history to permit another send. Long-term server backup/restore, independent quality acceptance, new-week live create/replace and unattended authorization remain acceptance work.

## Phase 8 recovery fence and local monitoring

M3 **0.8.0 / schema 9** adds a restored-state guard. `restore` validates the schema-8 workflow table, preserves existing effect records, and fences the destination from every new Doc/draft/send preparation or claim. This also protects stale backups whose PREPARED records predate actual external dispatch. Confirmed replay and read-only inspection remain available. A guard does not assert that anything was sent; it requires reconciliation before further writes.

```sh
.venv/bin/groww-pulse --config config/phase8.local.yaml health
.venv/bin/groww-pulse --config config/phase8.local.yaml \
  acknowledge-recovery --confirm-reconciled
```

The second command is an operator acknowledgement after comparing local records, exact packages and the server/Google history. It does not perform reconciliation or prove missing actions failed. Missing/uncertain status never justifies clearing the guard to resend. Keep uncertain claims and confirmed references. Earlier releases cannot open schema 9; compatible code rollback preserves the guard and external-effect history. Restore the matching private reference key/configuration and verify their bundle hashes before using the database. The Phase 8 recovery exercise copied these files to a new private bundle and retained all Doc/draft/send/workflow rows, with the restored copy fenced.

`health` reads local freshness, coverage, empty source weeks, latest analysis failures, provider deferral, runtime/token/cost limits and uncertain/failed effects. It emits codes/counts, no review text, credentials or recipients, and makes zero network/model calls. Seven days is an explicit freshness warning threshold, not proof that a report is current. Google authorization is `not_checked`; use authenticated preflight/read-only verification to inspect current scopes/gates. The local project operator handles warnings; no external alert channel or scheduler is configured.

**Retention:** no automatic pruning is enabled. Keep delivery/operation history indefinitely; never clear week guards or server reservations. Keep canonical inputs, anonymous-reference key, analyses, exact packages and recovery/configuration records for every retained publication. Review unused attempts quarterly; remove only unreferenced, backed-up copies after checking current pointers and workflow/package/reference dependencies. Redundant file removal cannot remove SQLite effect history or server `/data`. Recovery snapshots older than external actions remain fenced until reconciled.

Use `scripts/benchmark_local.py --config CONFIG --output NEW_RESULT.json` for bounded cold/cached/incremental import measurement on temporary state. Its incremental profile adds one explicitly benchmark-only duplicate-text record; it does not create a new production review or measure inference. Phase 8's five-run medians were 58.4/6.4/57.0 ms, with matching cached counts and the exact +1 increment. Real unchanged classification revalidated all 793 cached records in 80.6 ms with identical metrics and zero provider calls. No tail latency or 1,000-review live inference target is claimed.

The new-week W49 create/replace/body-verification pilot now passed. Its discovered server remains version 0.3.0, with the approved read fix at commit `0ce5bbcbf288239949f498a0ecb398c41e3c2943`; Railway deployment `4d62c561-fd46-44c8-9e14-9777ebafb4f1` was visibly ACTIVE. Its optional body-read projection caused Google rejection; removing that projection fixed the real read. Server-side scope/gate/target/revision/size controls remain intact. All temporary settings were restored and authenticated body verification passed afterward. Independent quality labels, broader server backup restoration and unattended policy remain separate acceptance gates.
