# Phase 1 — Local foundation verification

Completed December 5, 2026. The application now has a Python 3.13 package and `groww-pulse` entry point, validated YAML settings, initial domain contracts, SQLite run/review repositories, schema migration, stage timing/inspection, and consistent backup/new-file restore.

## Demonstration and checks

- Installed the wheel into a separate fresh virtual environment from exact locked dependencies; `check-config` and all 14 tests passed there.
- Executed a real local `preview`; status `FOUNDATION_READY`, execution `dea1751e1e5d41db8a20cc38c2cbfd5c`, reporting Monday November 23, 2026. Recorded foundation duration approximately 0.00037 seconds. This is checkpoint timing only, not an ingestion/model performance benchmark.
- Ruff lint/format and strict mypy passed. Source distribution and wheel builds succeeded. Dependency consistency check passed.
- Public vulnerability audit returned no known vulnerabilities for locked dependencies. Heuristic code/config/docs secret scan passed; this does not establish exhaustive secret or privacy detection.
- Tests verify invalid configuration, report/config identity, timezone-aware review contracts, rejected raw identity fields, SQLite checkpoint rollback, review persistence, migration version, backup/new-file restore, preserved synthetic delivery status, and safe CLI errors.

No network access occurs in application commands or imports. Dependency installation/audit used public package services. Preview has no model calls, tokens or external operations. Resource budgets are validated configuration for later consuming stages, not a claim of implemented model-budget enforcement.

The private downloaded snapshots/reference key were preserved. Review repository objects must already be sanitized; Phase 2 owns actual snapshot mapping, privacy/deduplication, and eligible reporting data. SourceManifest is the initial typed provenance envelope, not yet an adapter for the full Phase 0 manifest. No pulse or real delivery state was generated.

CI awaits Git repository setup (the local project has no `.git` directory). Setup and checks are in README; operator flows, recovery and edge cases have dedicated documents. The pinned lock targets the verified Python 3.13/macOS environment and is not hash-verified/cross-platform. Model/MCP packages are deferred to their consuming stages.

Next dependency: Phase 2 can now import the sanitized snapshot through explicit privacy, provenance and week-window checks.
