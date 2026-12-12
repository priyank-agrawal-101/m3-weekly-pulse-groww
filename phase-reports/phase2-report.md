# Phase 2 — Ingestion, privacy and reporting windows

Completed December 5, 2026 with application version 0.2.0 and SQLite schema version 2.

Implemented canonical field mappings for CSV, JSONL and JSON-array exports, typed snapshot provenance, UTC normalization with explicit local-date assumptions, completed-week/context filtering, privacy redaction and metadata-only quarantine decisions, source-scoped references/deduplication, immutable run revisions, cached import reuse and observable limits/counts/timing. An optional bounded Apple JSON feed adapter records partial responses and coverage limits.

## Real snapshot demonstration

The November 29 snapshot has 12,701 saved reviews. The selected reporting week is November 23–29, 2026 in Asia/Kolkata. Its half-open UTC window is November 22 at 18.30 through November 29 at 18.30. The 12-week context begins September 7 in local time.

| Outcome | Count |
| --- | --- |
| Submitted records | 12,701 |
| Eligible historical/context records | 11,391 |
| Eligible current-week Google Play records | 669 |
| Eligible current-week App Store records | 16 |
| Eligible current-week total | 685 |
| Excluded outside reporting context | 1,289 |
| Excluded with no usable text after privacy processing | 21 |
| Invalid, privacy-uncertain or duplicate records | 0 |
| Eligible records with redaction flag | 108 |
| Eligible records flagged as generic feedback | 4,245 |

Short, multilingual, negative and emoji reviews were retained. Generic flags leave analytical counts unchanged. No semantic spam/relevance classifier or language filter was introduced. The original normalized files and anonymous-reference key remain the snapshot inputs.

The completed import execution `de2f63aa707a4ce3b2fbbad1fce90e67` took approximately 0.259 seconds. Cached execution `bc855cfa27244f6a9bc7f1b4b7b2f80e` took approximately 0.044 seconds and reported 11,391 unchanged records. These are individual local measurements, not established runtime targets. Release execution `0244d6d580594bb7b059b4ac2a255067` records code version 0.2.0 and `INPUT_READY`. Its 685 typed weekly records were retrieved through the repository and rechecked for residual detected identity patterns and redaction idempotence.

Summary artifacts are under `artifacts/runs/<execution-id>/import-summary.json`. `inspect` exposes the same summary. `import-decisions` exposes category/reason metadata for submitted rows. Rejected text is withheld from these outputs.

## Verification

31 tests passed in both the development environment and a fresh environment installed from locked dependencies and the 0.2.0 wheel. Ruff formatting/lint and strict mypy passed. Source distribution/wheel builds and dependency consistency passed. The project secret heuristic scan passed. Runtime dependencies were unchanged from Phase 1.

Tests cover reporting boundaries, optional rating/date assumptions, explicit mappings, author/email redaction order, ordinary account-opening text, uncertain identity labels, Hindi and emoji preservation, duplicates/conflicting edits, immutable prior evidence, cached older revisions, resource limits, empty-week status, schema migration and mocked partial/oversized Apple feed responses.

The original Phase 1 backup was restored into `data/private/phase2-from-phase1.sqlite3` and migrated to schema 2 with its original foundation checkpoint intact. Existing tests also verify backup/restore of persistent run status and review records. Reference-key recovery remains separate.

## Coverage and limitations

Google's observed eligible maximum is November 28, 2026 and Apple's is November 27. November 29 coverage is unavailable from this snapshot. Google collection is a bounded public sample. Apple is limited to the public feed's available pages and uses updated timestamps. The manifests and import summaries explicitly retain incomplete coverage.

Privacy detection is pattern-based and cannot establish exhaustive identity removal. Generic flags are heuristic and do not establish evidence/action suitability. Fallback references can merge identical timestamp/text/rating records or treat edits as new records. Conflicting payloads for one identity within one import fail atomically. Supplied canonical references are retained; source-ID exports require the private key.

The optional Apple adapter was exercised with synthetic network responses during Phase 2. Real source availability was already established in Phase 0. No new live feed download was necessary for this snapshot. CI remains pending Git repository setup.

Next is Phase 3 theme analysis, deterministic metrics and evidence selection. The importer now supplies typed, versioned current-week and historical records.
