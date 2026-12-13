# Groww Weekly Review Pulse

Public Groww reviews → classified themes → evidence-backed weekly pulse.

## Latest report

The latest local report is `data/pulse/2026-W48.md`, with matching HTML and JSON. Generated reports, downloaded reviews and private runtime state are excluded from this public repository.

The validated 125-word pulse covers 685 reviews and includes three themes, three quotes and three proposed actions. User-directed IDE review is complete for the local preview. The approved Google Docs append pilot is confirmed and visually checked; Gmail delivery remains pending. The review is AI-assisted, not independent human acceptance.

Authenticated Railway discovery, Google authorization and all three dry-run previews pass. Encrypted credentials and operation history use a persistent `/data` volume; Google authorization survived the tested redeploy. Provisioning is disabled, global dry run remains on and write gates remain off. Phase 6B includes validated Doc packages, a scoped adapter and durable append checkpoints; the existing-Doc live pilot passed, including saved-result replay with no duplicate append. See the [connection guide](docs/mcpIntegration.md) and [latest Phase 6B findings](phase-reports/phase6b-report.md).

## Project layout

```text
config/              Runtime settings and examples
src/groww_pulse/      Application modules
scripts/             Input discovery and maintenance utilities
tests/               Engineering checks
docs/                Design, setup and reusable conventions
phase-reports/       Phase results and unresolved dependencies
data/
  raw/               Input policy; raw identities are not persisted
  normalized/        Canonical sanitized snapshots
  analyzed/          Current analysis, themes and quality review
  pulse/             User-facing reports named by ISO week
  archive/           Historical analyses, attempts and migration records
  state/             SQLite runtime state (private)
  private/           Credentials/reference keys (private)
```

In the local workspace, current analysis is at `data/analyzed/current`, report metadata at `data/analyzed/current.json`, themes at `data/analyzed/themes.json`, and quality review at `data/analyzed/quality-review.md`. Historic paths remain available through compatibility links.

## Local commands

For installation, configuration and input acquisition, see the [setup guide](docs/project-history.md). A fresh clone does not contain the saved review snapshot or private local YAML files; acquire inputs and configure local paths before running analysis.

```sh
.venv/bin/groww-pulse --config config/phase5.local.yaml check-config
.venv/bin/groww-pulse --config config/phase5.local.yaml export-pulse data/analyzed/current-pulse
.venv/bin/groww-pulse --config config/phase6.example.yaml mcp-preflight
.venv/bin/groww-pulse --config config/phase6.example.yaml prepare-doc data/analyzed/current-pulse
.venv/bin/pytest -q
.venv/bin/ruff check src tests
.venv/bin/mypy src
```

`export-pulse` revalidates the selected local report and writes its JSON, Markdown and HTML under `data/pulse/`. It uses no model or external service. The latest index and current-analysis pointers update only for the latest week. Attempts stay in the archive; exporting is explicit so an experimental draft does not replace the selected report automatically.

## Documentation

- [Implementation plan](docs/implementation-plan.md)
- [Reusable project conventions](docs/project-conventions.md)
- [Layout and migration guide](docs/project-layout.md)
- [Agent commands](docs/agent.md)
- [IDE quality completion](phase-reports/phase5-ide-quality-report.md)
- [Google Docs dependency status](phase-reports/phase6-report.md)
- [Phase 6A connection verification](phase-reports/phase6a-report.md)
- [Phase 6B Docs preparation](phase-reports/phase6b-report.md)
- [Previous setup/history](docs/project-history.md)

Review datasets, runtime archives, database state, credentials and private keys are excluded from version control. Configuration examples contain no secrets.
