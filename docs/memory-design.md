# Phase 1 persistence and recovery

SQLite stores execution metadata, stage checkpoints/durations/error codes, and sanitized review contracts. `PRAGMA user_version` identifies the schema; migrations run in one serialized transaction. Each execution has a UUID; the logical report key hashes product, reporting Monday, timezone and sorted store scope. Model/config revisions do not create a new weekly identity. Configuration is stored as a hash, not a secret-bearing payload.

The existing JSONL snapshots remain source evidence. Phase 1 does not import them. The review repository requires already-sanitized Review objects; typed fields alone cannot detect embedded personal information. Phase 2 must implement privacy checks and provenance before using it. No analysis cache or conversational memory exists yet.

Use `groww-pulse backup NEW_FILE` for SQLite's consistent online backup. Use `groww-pulse restore BACKUP NEW_DATABASE` to restore into a new file, then point local YAML configuration at that file. Existing destinations are refused. Stop writers during recovery and verify `runs` and `inspect` before switching databases. Never reset delivery history to permit a retry. Phase 7 must add intent/reconciliation and duplicate-send checks before live delivery.

Back up `data/private/review-ref.key` separately into private protected storage. Database backup does not include this key, configuration, snapshots, or artifacts. Keep their corresponding versions together; losing the key breaks stable reference regeneration. Retention is manual in this local foundation: no automatic deletion, and delivery records must survive future retention/migrations. Backups contain review text and operational state; protect them like the original database.

## Phase 2 schema and evidence revisions

Schema version 2 migrates existing Phase 1 databases transactionally. It adds import summaries, metadata-only rejected-record decisions, and immutable per-run sanitized review payloads with content hashes and week flags. The mutable reviews table provides latest-source comparison; the run-specific records provide evidence for reproducible analysis. Validated import reuse includes policy/window/mapping/input/reference-key versions in its fingerprint. There is no model-analysis cache yet.

Backup includes these tables. Version 1 backups can restore into a new database and migrate on opening. The reference key and original snapshots still require separate private recovery. Run records deliberately retain sanitized evidence revisions for reproducibility; there is no automatic retention deletion.
# Phase 3 persistence extension

SQLite schema 3 adds `analyses`, immutable per-attempt `assignments` and
`analysis_cache`. Classification reuse keys include sanitized full review content,
theme-set hash, provider/model/reasoning effort, prompt hash and schema/privacy/
quality versions. Cache hits are checked again against the current immutable run
review and exact evidence spans. A mismatched or corrupt cache result is recomputed.
Generic and unclassified outcomes are valid reusable results; failed batches are
not cached. All prior attempts remain inspectable. Cache is derived data, not a
replacement for source evidence or human labels.

Run-specific themes, assignments, evidence and summary artifacts are under ignored
`data/analyzed/<analysis-id>`. Human evaluation files and passing baselines also
belong to private runtime storage. Credentials are read only from environment or
the explicit private `.env` file, never stored in analysis records. Schema-3
backup/restore includes all new tables and preserves earlier import checkpoints.
An interrupted attempt may remain `IN_PROGRESS` while successful batch cache
entries remain available; a subsequent attempt produces a new final summary.

