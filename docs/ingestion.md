# Phase 2 ingestion and eligibility

Run `groww-pulse import-reviews` with configured input paths. CSV, JSONL and JSON-array exports support canonical-to-source field mappings through `source_mapping`. JSON arrays have an 8 MiB limit, files collectively default to 100 MiB, individual records to 64 KiB and imports to 100,000 records. Parsing is streaming for CSV/JSONL. The importer persists in one transaction and rolls back on file, limit or identity-conflict failures. SQLite writes are grouped within that transaction.

Dates with offsets normalize to UTC. Date-only and naive timestamps assume the configured reporting timezone, with an assumption count in the summary. Ambiguous/nonexistent local DST timestamps are rejected. Missing or malformed dates have invalid outcomes. Missing rating, title and version remain absent or empty. Missing app ID and storefront use this project's explicit Groww/storefront defaults. Explicit different products are excluded. Store is required, or must be supplied by the export before import.

The selected week is a completed Monday through the following Monday, with an exclusive end. History includes the configured number of weeks ending at that same boundary. Future/current-incomplete-week records remain in the original snapshot and are excluded from this run. Original snapshots are preserved. The reporting timezone defaults to Asia/Kolkata.

## Initial policy

`eligibility-1.1` retains short, negative, multilingual, poorly written and emoji feedback. There is no minimum length, language exclusion, semantic spam classifier or opaque quality score. Recognized generic phrases and non-alphanumeric feedback receive a `generic_feedback` flag for later evidence selection. This flag is a narrow heuristic. It does not prove that other comments are specific or actionable. Language interpretation and evidence suitability are evaluated in Phase 3.

Exclusion reasons include empty text, no remaining usable text after redaction, another product, and records outside the selected source/context. Invalid dates, fields and ratings have invalid outcomes. Privacy-uncertain records are withheld. Rejected records retain input index, row number, category and reason only, allowing inspection without persisting their text. Outcome precedence follows validation/privacy checks before context selection, so exclusion totals describe the whole submitted input.

`privacy-2.0` removes unmapped fields and redacts known email/URL/phone/PAN/UPI/explicit identity-label patterns, supplied author names and explicit name introductions. A residual marker scan withholds uncertain cases. Version fields are constrained to version-like characters. Detection can miss identifiers, especially unsupported languages or unusual formats, and can redact ordinary text matching its patterns. Manual evidence review remains part of later publication checks.

Source IDs are replaced by the same store-scoped HMAC scheme used in Phase 0. Existing canonical references are retained. Source-ID overlap within a store deduplicates; identical text across stores is retained. Fallback references hash sanitized text/title, timestamp and rating with the private key. Identical fallback records may collide across different reviewers, and edited fallback records may look new. Different content for the same identity inside one import fails atomically because posting time does not reliably order edits. Separate imports record changed content and preserve previous run revisions.

## Storage and reruns

Schema version 2 adds immutable run reviews, import summaries/fingerprints and metadata-only decisions. The latest sanitized review repository supports new/changed/unchanged comparison. Per-run content hashes preserve evidence revisions. `Store.iter_run_reviews(execution_id, current_week=True)` supplies typed current-week reviews to the next phase.

Input fingerprints include file hashes, mapping, scope/windows, policies, input formats/limits and reference-key hash. Matching inputs reuse validated run records and decisions. Cached reruns compare these records with the latest repository to report edits accurately. The cache contains sanitized source records and is scoped by privacy/quality policy versions. Source files are hashed again before committing a newly parsed import.

`inspect EXECUTION_ID` includes the import summary. `import-decisions EXECUTION_ID --limit 100` lists rejected/duplicate row metadata. A summary artifact is also written under `artifacts/runs/<execution-id>/import-summary.json`. No eligible current-week records produces `NO_DATA`; a failed import records `FAILED` with a safe error code. Prior run state remains inspectable.

## Coverage and optional Apple feed

Snapshot manifests are mapped to a typed, allowlisted provenance envelope containing retrieval time, source counts, stop reasons, page/error counts and source date semantics. Exports without manifests have unknown provenance/coverage. Observed date bounds and weekly counts are reported per source, including empty source scopes. Coverage completeness remains false for these public samples.

`groww-pulse fetch-apple NEW_SNAPSHOT_DIRECTORY --max-pages 10` optionally downloads the verified Apple public RSS service's JSON representation. It uses verified TLS, a fixed host/app/storefront, refused redirects, bounded page/response sizes and request timeouts. JSON parsing avoids XML entity processing. App metadata entries are excluded, source failures/partial pages are recorded, and only normalized sanitized records are saved. Apple dates are updated timestamps. The existing private reference key is required. Import the resulting app_store.jsonl through a local configuration to apply the selected reporting context. No live Phase 2 feed request was needed for the existing snapshot; the adapter's failure paths are tested with synthetic responses.
