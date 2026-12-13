# Groww Weekly Review Pulse

Public Groww reviews → classified themes → evidence-backed weekly pulse.

## Current access change

Public reports and analytics are live at https://m3-weekly-pulse-groww.vercel.app.
Google sign-in protects owner administration. Visitor report email delivery uses
separate persistent ledgers, an isolated Gmail MCP capability and a shared
three-per-India-day allowance. One controlled live W49 send was confirmed; replay
reused its receipt and did not consume another slot. Both private ledgers were
backed up. Broader completion work remains on hold. The ordered
[next action plan and resume rule](docs/next-action-plan.md) is saved for later. See
[public access and email](docs/public-access-and-email.md), the
[deployment plan](docs/deployment-plan.md), and
[implementation verification](phase-reports/public-access-email-report.md).

## Latest report

The latest local report is `data/pulse/2026-W49.md`, with matching HTML and JSON. The validated 132-word pulse accounts for 793/793 reviews for November 30–December 6, with three exact quotes, three supported actions and a positive section. Apple returned no reviews; sample coverage is incomplete. The review combines saved Groq/policy assignments and source-first IDE review, not independent human acceptance.

The approved W49 Google Docs create/update pilot passed exact body readback, zero-request replay and AI-assisted first-page inspection. The Doc is private to its owner; additional recipient access is unverified. Temporary Docs permissions were restored, and authenticated verification confirms global dry run on and all write gates off. The earlier W48 append and saved-draft email pilots remain preserved; no W49 email was sent.

M3 **v0.10.0 / schema 9** adds Phase 9 weekly comparisons/sentiment and Phase 10 journey, request and positive-experience supporting analysis. All **242 tests**, lint/format, strict type checks and package build pass. The local report compares Google Play W48/W49 with explicit partial-snapshot/provenance caveats; Apple and combined-store comparisons are unavailable. It includes 1,478 versioned labels, eight candidate request groups, five positive-experience groups and a separate validated 160-word trend draft. The published 132-word pulse remains unchanged. See [secondary analytics](docs/secondary-analytics.md), [Phase 9](phase-reports/phase9-report.md) and [Phase 10](phase-reports/phase10-report.md). Sixty independent evaluation candidates remain unlabeled; a passing 31-case assistant tuning check is not human acceptance.

Reviewed weekly delivery, stale-backup fencing and local health remain intact; the [operator guide](docs/operations.md) and [Phase 8 report](phase-reports/phase8-report.md) document recovery and acceptance limits.

Workspace server v0.3.0 exposes ten tools. The approved two-line body-read fix is deployed at commit `0ce5bbcbf288239949f498a0ecb398c41e3c2943`; all 145 server tests pass and real Doc readback succeeds. Unattended authorization, independent quality acceptance and broader server recovery remain separate gates.

The essential frontend now has a [product design and data contract](docs/product-design.md) and a working [local Next.js interface](frontend/README.md), using the supplied `DESIGN.md` and real W48/W49 evidence. Six views cover the pulse, trends, Product/Growth insights, recorded run outcomes and a local recipient review preview. Start with `cd frontend`, `npm ci`, `npm run data:refresh`, then `npm run dev`; open `http://127.0.0.1:3003`. Authenticated API/jobs, live frontend delivery and Vercel/Railway deployment remain unfinished. Frontend delivery is required for project completion; optional Product Phase 2 priorities/action tracking remain separate. See [frontend roadmap](docs/frontend-roadmap.md).

The deployment foundation now includes a locally verified authenticated read-only Python API and Google owner-login/server-side API integration. All 269 Python tests, five frontend policy tests, one synthetic-session API integration test and ten browser journeys pass. Actual Google OAuth, Railway/Vercel hosting and durable write jobs remain pending. See the [deployment plan](docs/deployment-plan.md) and [foundation report](phase-reports/deployment-step1-report.md).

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
- [Phase 6C server extensions and M3 integration](phase-reports/phase6c-report.md)
- [Weekly Doc commands and recovery](docs/weekly-docs.md)
- [Gmail draft commands and recovery](docs/gmail-drafts.md)
- [Weekly workflow, inspection and recovery](docs/operations.md)
- [Phase 8 recovery, evaluation and live Docs results](phase-reports/phase8-report.md)
- [Previous setup/history](docs/project-history.md)

Review datasets, runtime archives, database state, credentials and private keys are excluded from version control. Configuration examples contain no secrets.
