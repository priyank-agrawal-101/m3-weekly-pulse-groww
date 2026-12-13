# Weekly Docs in M3

M3 v0.6.1 uses the deployed server's create/read/replace tools through the existing bounded MCP connection. Creation and filling are separate reviewed actions. Automatic delivery remains disabled.

1. Prepare a validated report package. This rechecks evidence, metrics, privacy and the 250-word limit; it makes no model or Google call.

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  prepare-weekly-doc VALIDATED_REPORT_DIRECTORY
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  preview-weekly-doc PACKAGE_DIRECTORY
```

The title is `Groww Weekly Pulse — YYYY-Www`, derived from the report's actual week. The package contains `document.txt`, canonical Pulse/validation JSON and an exact creation request with a stable key. Preview checks authenticated runtime schemas and Google authorization, then forces dry-run creation and replacement; it does not check target access or create a document.

If the week already has a legacy append record, preparation returns `DOC_EXISTING_PUBLICATION` and produces a preview-only package. A live create stops with zero HTTP requests. Conversely, a new weekly creation intent prevents legacy append preparation for that week. The selected 2026-W48 report is already confirmed through the append pilot and remains protected. Do not change its week, key or stored record to bypass this guard.

2. Review the exact title/package before creating an empty Doc. Live creation needs an exact title in the server's `DOCS_ALLOWED_DOCUMENT_TITLES`, `DOCS_CREATE_ENABLED=true`, `mcp:write:docs`, global dry run off and explicit exact-action approval. Enable only the required action, keeping other gates off. Then:

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  create-weekly-doc PACKAGE_DIRECTORY --confirm-create
```

A confirmed creation saves the Doc ID/URL before any filling action. A confirmed rerun returns the saved ID without an HTTP request. Missing/ambiguous references are unknown outcomes; stop and reconcile externally. A failed filling step never authorizes a fresh creation.

3. Read that confirmed Doc and prepare its exact replacement request:

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  prepare-doc-update PACKAGE_DIRECTORY
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  preview-doc-update UPDATE_PACKAGE_DIRECTORY
```

This reads bounded paragraph text, tab and revision through MCP, then saves a new immutable review package and a separate replacement intent. The intended text comes from the validated Pulse; body content is not passed to a model or printed in the run summary. A non-text body, missing revision or unexpected target stops preparation. The dedicated newly created Doc normally has one tab; the server refuses an implicit multi-tab selection. A selected returned tab is preserved in the replacement and readback calls.

4. Review `document.txt` and `update-request.json`, including the target/tab/revision. Replacement needs `DOCS_REPLACE_ENABLED=true`, the connected account's allowed/server-created target, Docs write scope, global dry run off and exact-action approval. It replaces the selected plain body destructively; use a dedicated report Doc. Then:

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  publish-doc-update UPDATE_PACKAGE_DIRECTORY --confirm-replace
```

M3 reads the current revision before dispatch; the server also uses Google's required revision during the atomic delete/insert batch. Stale revisions stop before client dispatch. A confirmed update is checkpointed before readback. Exact readback requires the rendered report plus Google's mandatory final newline. Writing successfully and verifying the body are separate recorded facts.

A confirmed update with failed readback is retained and reported with `body_verified=false` and a warning, with CLI exit 3. A replay does not repeat the write. Retry only the read:

```sh
.venv/bin/groww-pulse --config config/phase6.example.yaml \
  verify-weekly-doc UPDATE_PACKAGE_DIRECTORY
```

5. Restore global dry run and all write gates after an approved pilot. Inspect one-page layout and recipient access manually; body readback does not establish either. This workflow never changes sharing, creates Gmail drafts or sends email.

## Checkpoints, inspection and recovery

Schema 5 adds `doc_effects`, keyed by logical report week and operation (`create` or `replace`). Each stores an immutable payload hash/key/request, PREPARED/IN_FLIGHT/CONFIRMED/UNKNOWN/FAILED state, confirmed references and independent body-verification flag. An atomic claim precedes each effect. Changed content, revision, target or key for an existing intent conflicts. Unknown, in-flight and definitive failed actions stop rather than retry; there is no automatic write retry or new-key recovery escape. A deliberately revised publication needs a separately designed and approved workflow.

Each connector command writes private, sanitized evidence under `data/archive/runs/weekly-doc-checks/<attempt>/result.json`; packages live under `weekly-documents` and `weekly-doc-updates`. Results record server/schemas, scopes/gates, timing, HTTP count and precise action status, excluding credentials, account identity and raw body/error text. Preserve these and the server's volume-backed operation history during recovery.

Back up before schema migration. M3 backup/restore includes both legacy publications and new effects, preserving in-flight/unknown guards. v0.6.0 cannot open schema 5; keep compatible code when rolling back and never restore an older history to permit another external effect. Restoring M3 does not restore Railway's history or undo a Google write. Long-term/server restoration and operational reconciliation remain broader delivery work.
