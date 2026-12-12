# Previous project notes

Historical setup and phase notes from the earlier README. Current navigation and status are in [README](../README.md). Legacy paths remain supported through compatibility links.

# Groww Weekly Review Pulse

Latest: user-directed IDE quality review is complete for the local preview: 31 source-first cases, 19 additional reviews and 16 audited corrections. All 685 reviews are processed; the revised 125-word pulse passes validation. Review is by the same assistant, not independent human acceptance. No new Groq calls were needed. A Google Docs document package is prepared; publication is blocked by missing connectors. See [quality report](../phase-reports/phase5-ide-quality-report.md) and [Phase 6 status](../phase-reports/phase6-report.md).

Learning project for evidence-grounded AI agents and MCP: public Groww reviews → balanced weekly pulse → Google Docs → automatic Gmail delivery.

## Current state

**Latest refinement:** all 40 review cases have been completed through user-directed
assistant annotation, preserving Priyank's original edits. Taxonomy v2 has five
themes, including Feature Requests and expanded account/support scope. The 40
cases are now a refinement set; a separate fresh 20-case validation set is prepared.
The latest v2 analysis is complete using local/Groq/IDE results and audited corrections. The original validation cases are now tuning. See [v2 review](taxonomy-v2-review.md)
and the private `data/analyzed/delegated-review-completion.md` report.

Phases 0–2 are complete. Phase 3 software is implemented in version 0.3.0:
historical theme discovery, bounded weekly classification, exact evidence spans,
deterministic metrics, checkpointed cache reuse and human-label evaluation.
Live model measurements and human review determine Phase 3 acceptance; see its
report. Google Docs/Gmail and pulse generation remain later phases.

The November 29, 2026 snapshot contains **12,201 Google Play reviews and 500 App Store reviews**. It is stored at `data/normalized/2026-11-29_172943/`. Apple coverage is limited to its available 10-page feed; store-wide completeness is not guaranteed.

## Project layout

```text
docs/                Requirements, architecture, implementation plan, design references
phase-reports/       Separate phase completion and verification reports
docs/learning/       Learning notes
scripts/             Read-only feasibility and review download utilities
data/normalized/     Versioned sanitized snapshots; JSONL, CSV views, and manifest (ignored)
data/analyzed/       Future run-specific themes, assignments, metrics, and evidence
data/state/          SQLite run state, sanitized reviews and import summaries
data/private/        Private stable review-reference key (ignored)
artifacts/phase0/    Generated probe, dependency, and validation reports (ignored)
```

Review data, reference keys, and generated evidence are excluded from Git. Do not commit raw exports, credentials, or reviewer identities.

## Downloaded files

- [Google Play CSV](../data/normalized/2026-11-29_172943/csv/google_play.csv) / [JSONL](../data/normalized/2026-11-29_172943/google_play.jsonl)
- [App Store CSV](../data/normalized/2026-11-29_172943/csv/app_store.csv) / [JSONL](../data/normalized/2026-11-29_172943/app_store.jsonl)
- [Combined CSV](../data/normalized/2026-11-29_172943/csv/combined.csv) / [JSONL](../data/normalized/2026-11-29_172943/combined.jsonl)
- [Manifest](../data/normalized/2026-11-29_172943/manifest.json) — snapshot identity, relative file paths, dates, source coverage, requests, and errors

JSONL is canonical for analysis and quotes. CSV text beginning with spreadsheet formula characters is prefixed with an apostrophe for safe viewing.

## Repeating the Phase 0 utilities

The verified interpreter on this machine is `/opt/homebrew/bin/python3.13`; the default `python3` is an older version. Application environment setup belongs to phase 1.

The download utility needs `google-play-scraper==1.2.7`. For the Phase 0 run it was installed only in `/private/tmp/groww-phase0-tools`. This temporary dependency is not a permanent application environment.

```bash
/opt/homebrew/bin/python3.13 scripts/phase0_probe.py --output artifacts/phase0/phase0-evidence.json
/opt/homebrew/bin/python3.13 scripts/download_groww_reviews.py --client-dir /private/tmp/groww-phase0-tools
```

The first command performs public feasibility reads and writes aggregate metadata only. The second creates a **new timestamped snapshot** under `data/normalized/` and reuses `data/private/review-ref.key`. Existing snapshot directories are rejected to preserve earlier downloads. You can set `--snapshot-id` explicitly; `--data-dir` changes the data root. It uses verified TLS, bounded requests/pagination, and no store login. It does not bypass rate limits, publish documents, or send email. Review the applicable collection rules before recurring use.

Raw source responses are processed in memory rather than persisted with reviewer identities. `data/analyzed/`, `data/state/`, and run-report folders are created only when their producing phases are implemented.

## Documentation

- [Requirements](problemStatement.md)
- [Architecture](architecture.md)
- [Implementation plan](implementation-plan.md)
- [Later features](feature-requests.md)
- [Phase 0 findings](../phase-reports/phase0-report.md)
- [Phase 1 verification](../phase-reports/phase1-report.md)
- [Phase 2 verification](../phase-reports/phase2-report.md)
- [Phase 3 implementation and verification](../phase-reports/phase3-report.md)
- [Model evaluation and rubric](evaluation.md)
- [Ingestion and eligibility](ingestion.md)
- [Data contracts](dataContracts.md)
- [MCP integration findings](mcpIntegration.md)
- [Technology decisions](techStack.md)
- [Performance and quality objectives](performance.md)
- [Learning log](learning/learningLog.md)

## Phase 1: install and run locally

From this project directory:

```bash
/opt/homebrew/bin/python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-deps --no-build-isolation -e .
cp config/app.example.yaml config/app.local.yaml
.venv/bin/groww-pulse --config config/app.local.yaml check-config
.venv/bin/groww-pulse --config config/app.local.yaml preview
.venv/bin/groww-pulse --config config/app.local.yaml runs
.venv/bin/groww-pulse --config config/app.local.yaml inspect EXECUTION_ID
.venv/bin/groww-pulse --config config/app.local.yaml backup data/private/backup.sqlite3
.venv/bin/groww-pulse restore data/private/backup.sqlite3 data/state/restored.sqlite3
```

Preview records only a `FOUNDATION_READY` checkpoint. It does not import the snapshot or generate a pulse. Backup/restore destinations must be new files. Paths in YAML resolve relative to that YAML file. See [operator flows](ux-flows.md) and [recovery/key handling](memory-design.md). No `.env` values are loaded in Phase 1.

Run engineering checks:

```bash
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy
.venv/bin/pytest -q
.venv/bin/python -m pip check
.venv/bin/python -m build --no-isolation
.venv/bin/pip-audit -r requirements.lock --no-deps --disable-pip
.venv/bin/python scripts/check_project_secrets.py
```

`requirements.lock` pins runtime and development dependencies for the verified Python 3.13/macOS environment; it is not a cross-platform or hash-verified lock. CI awaits repository setup. Secret scanning checks project code/config/docs only and excludes private runtime data; it is a heuristic, not proof of absence.

## Phase 2 import

Use the existing combined snapshot with the example configuration, or copy it to local YAML and select another completed reporting Monday.

```bash
.venv/bin/groww-pulse import-reviews
.venv/bin/groww-pulse inspect EXECUTION_ID
.venv/bin/groww-pulse import-decisions EXECUTION_ID --limit 100
```

The result includes eligible historical/current-week counts, exclusions and privacy uncertainty, observed date bounds, source provenance, policy versions and rerun timings. Run-specific sanitized evidence is stored in SQLite. Import summaries are written to `artifacts/runs/<execution-id>/import-summary.json`. See `docs/ingestion.md` for field mappings, date assumptions, limits and optional Apple feed downloads.

## Phase 3 theme analysis

The selected provider/model is Groq `openai/gpt-oss-120b`. Add `GROQ_API_KEY` to
private project `.env`; only model commands read it. Exported values take precedence.
`--env-file PATH` selects another private file. No values are logged or expanded
as shell commands. The default file is relative to the command's working directory.

For the saved snapshot, use `config/phase3.local.yaml` with reporting Monday
`2026-11-23`. Omitted dates select the last completed week and will not make old
reviews current. Start with the known completed import below:

```bash
.venv/bin/groww-pulse --config config/phase3.local.yaml discover-themes \
  0244d6d580594bb7b059b4ac2a255067 data/analyzed/themes-phase3.json
```

The new file is a model proposal, with sampled historical references/content hashes.
Inspect definitions and examples, set `human_reviewed: true` only after actual
review, and freeze it. Then:

```bash
.venv/bin/groww-pulse --config config/phase3.local.yaml analyze \
  0244d6d580594bb7b059b4ac2a255067 --themes data/analyzed/themes-phase3.json
.venv/bin/groww-pulse --config config/phase3.local.yaml select-evidence ANALYSIS_ID
.venv/bin/groww-pulse --config config/phase3.local.yaml eval-candidates \
  0244d6d580594bb7b059b4ac2a255067 --themes data/analyzed/themes-phase3.json \
  data/analyzed/evaluation-candidates.json --size 40
.venv/bin/groww-pulse evaluate data/analyzed/evaluation-candidates.json \
  --themes data/analyzed/themes-phase3.json \
  --assignments data/analyzed/ANALYSIS_ID/assignments.jsonl \
  --output data/analyzed/evaluation-result.json
```

Fill real human labels before evaluation. For an optimized candidate add
`--baseline data/analyzed/previous-passing-result.json` to enforce non-regression.
Use new filenames for discovery/evaluation outputs; existing files are protected.

Analysis writes `themes.json`, `assignments.jsonl`, exact-offset `evidence.json`
and `summary.json` under `data/analyzed/<analysis-id>/`. `inspect` shows recent
summaries, usage and coverage. All eligible weekly reviews remain in metric
denominators. Short/multilingual reviews remain eligible; generic/irrelevant/
unsupported/unclassified outcomes and failures are explicit. No pulse is produced.

`select-evidence` retrieves up to three high-rating and three other classified
reviews per topic, then asks for exact context-preserving spans and excerpt polarity.
Ratings guide retrieval only. A versioned subdirectory contains enriched
assignments/evidence and usage; original topic assignments and metrics are unchanged.
Evidence retrieval is sampled; failure/absence of positive spans remains explicit.
Use its enriched assignments file when reviewing evidence or evaluating positive recall.

Rerun `analyze` with the same import/themes/config to reuse revalidated successful
assignments; failed records retry within the new budget. Every attempt gets a new
analysis ID and retains earlier evidence. Model/prompt/theme/privacy/schema/input
changes invalidate relevant cache entries. SQLite schema 3 stores assignments,
cache and analysis summaries, and migration preserves earlier imports. Backup
before upgrading; restore includes schema-3 tables.

Input admission uses conservative UTF-8 byte estimates with schema/output room.
Configure batch, token/call/time, concurrency and retry limits for the actual
provider quota. Unknown failed-request usage consumes its reservation. An
incomplete analysis returns exit code 3 and keeps valid checkpoints; it never
reports complete metrics. Cost remains unknown until verified price fields are
configured; `max_cost_usd` requires both prices. See the Phase 3 report for the
measured local profile and the evaluation document for acceptance gates.
