# Groww Weekly Review Pulse — Phase-wise Implementation Plan

## Current implementation — December 12, 2026

User-directed IDE completion now includes a source-first AI review, 16 audited corrections, all 685 reviews accounted for, and a validated 125-word pulse. This is a separate review pass by the same assistant, not independent human acceptance. See [IDE quality report](../phase-reports/phase5-ide-quality-report.md). Groq dynamic tools were tested; its final response was quota blocked. No further Groq calls are required for the selected local IDE workflow. Phase 6's local document package is prepared. The user has now selected their Railway-hosted Google Workspace MCP server; readiness and unauthenticated denial were checked, but authenticated discovery, Google account access and external publication remain unverified. The earlier [Phase 6 report](../phase-reports/phase6-report.md) records the pre-selection status; the updated integration plan below supersedes its setup dependency description.

### Selected Google Workspace MCP — December 12, 2026

- **Repository:** [priyank-agrawal-101/google-workspace-mcp](https://github.com/priyank-agrawal-101/google-workspace-mcp), inspected commit `9399b333a4260f8b3e01816c21dd23b05aa36ac6`. References: [README](https://github.com/priyank-agrawal-101/google-workspace-mcp/blob/9399b333a4260f8b3e01816c21dd23b05aa36ac6/README.md), [registered tools](https://github.com/priyank-agrawal-101/google-workspace-mcp/blob/9399b333a4260f8b3e01816c21dd23b05aa36ac6/src/server.ts), and [Railway settings](https://github.com/priyank-agrawal-101/google-workspace-mcp/blob/9399b333a4260f8b3e01816c21dd23b05aa36ac6/examples/railway.env.example).
- **Service:** `https://google-workspace-mcp-production-2af8bdc2.up.railway.app/`.
- **MCP transport:** authenticated Streamable HTTP at `https://google-workspace-mcp-production-2af8bdc2.up.railway.app/mcp`. The service root and health endpoint are not MCP endpoints. Railway's internal `PORT` is `3000`; the Python client uses public HTTPS on port 443, without `:3000`.
- **Observed readiness:** `GET /readyz` returned HTTP 200 with `{"status":"ok"}`. Source checks storage/credential-file loading and SQLite access; missing Google credentials are a valid preview-only state. This does not establish Google authorization or tool availability.
- **Observed access control:** unauthenticated `GET /mcp` returned HTTP 401, `UNAUTHORIZED`, with `Bearer realm="google-workspace-mcp"`. Bearer mode is indicated by that challenge; confirm deployed settings during setup. No authenticated MCP calls or Google writes were made for this plan update. The deployed code revision has not been matched to the inspected repository commit.

The five tools below are documented and registered in the inspected source. Their deployed `tools/list` schemas and results must still be captured during Phase 6.

| Tool | Documented inputs | Supported behavior and M3 boundary |
| --- | --- | --- |
| `google_auth_status` | Strict empty object `{}`. | Validated Google account/scopes and safety settings; never credentials. Use as preflight, not proof of a successful write. |
| `google_docs_get_document_info` | `document_id` accepts an ID or standard Docs URL; optional `tab_id`. | Title, URL, revision and tab metadata. No document body, page layout or sharing inspection. |
| `google_docs_append_text` | `document_id`, `text`; optional `tab_id`, `separator`, `dry_run`, `confirm_append`, `idempotency_key`. | Plain-text append to an existing Doc. No create, replace or formatting operation. Separator is `none`, `newline` or `blank_line` (default), prefixed exactly without inspecting existing content. |
| `gmail_create_draft` | `to`, `subject`, `body`; optional `cc`, `bcc`, `reply_to`, `dry_run`, `confirm_create_draft`, `idempotency_key`. | Create/preview a plain-text draft without delivery. Live draft creation is still an external write. |
| `gmail_send_email` | Same email fields; `confirm_send` replaces the draft confirmation. | Send/preview a new plain-text email. No `draft_id` input, send-existing-draft, mailbox search or message-status tool. |

Results contain JSON text and `structuredContent`; a result with `status: error` also sets MCP `isError`. Normalize both representations, validate confirmed references and distinguish previews from live success. Schema maximums are not operational limits: the README defaults include 20 recipients, 998 subject UTF-8 bytes, 100000 body UTF-8 bytes, 20000 inserted Unicode code points, a 15000 ms Google request deadline and 20 send reservations per rolling hour. Confirm actual runtime limits and enforce them before dispatch.

**Authentication and deployment prerequisites:** use a private backend `MCP_BEARER_TOKEN` in the `Authorization: Bearer ...` header; never commit it or pass it to the analysis model. Begin with `MCP_BEARER_SCOPES=mcp:read`, global `DRY_RUN=true`, and draft/send/append gates disabled. Live Docs needs `mcp:write:docs`; live Gmail needs `mcp:write:gmail`, in addition to Google consent, the relevant feature gate and exact target allowlists. The separate `MCP_ADMIN_TOKEN` is for credential provisioning and cannot call MCP tools. If credentials are absent, follow the server's documented local-keyring encrypted provisioning procedure, temporarily enabling provisioning with write gates off and disabling it afterward. Keep the encryption key in Railway variables and encrypted credentials/SQLite on a persistent `/data` volume with one replica. M3 does not implement Google OAuth or REST as a fallback.

**Capability decisions before full delivery:** the selected server can support a bounded existing-Doc append pilot and separate draft/direct-send operations. It cannot yet satisfy automatic weekly Doc creation/update, body/layout/access verification, or sending the recorded draft. Full primary acceptance retains those requirements. Extend the selected server for missing capabilities, or explicitly agree and document a narrower product workflow before changing acceptance. Its live-tool descriptions require approval of the exact target/content and confirmation flags; the current automatic-delivery requirement must be reconciled with that server/host approval contract before unattended sending is enabled. A `confirm_*` boolean alone is not evidence of approval.

## Current output navigation

The selected report is [2026-W48.md](../data/pulse/2026-W48.md), with matching JSON and HTML. Current analysis is under `data/analyzed/current`; historical attempts live in `data/archive/`. [Layout guide](project-layout.md) explains compatibility paths and export; [project conventions](project-conventions.md) records the reusable standard. Classification behavior and the approved pulse content are unchanged.

## 1. Purpose and how to use this plan

This plan turns [problemStatement.md](problemStatement.md) and [architecture.md](architecture.md) into incremental implementation work. It also includes the agreed optional Apple public RSS input from the architecture.

Detailed secondary and Product Phase 2 feature requirements are maintained in [feature-requests.md](feature-requests.md). This plan owns implementation sequencing and engineering gates; the feature backlog owns later product refinement.

**Current status:** Phases 0–2 are complete. The snapshot contains 12,201 Google
Play and 500 Apple reviews. Phase 3 software is implemented in v0.3.0, including
Groq discovery/classification, exact evidence, deterministic weekly metrics,
versioned caching, shared budgets and human-label evaluation. Live verification
and human acceptance gates are tracked in [phase3-report.md](../phase-reports/phase3-report.md).
Phase 3 is not accepted solely because software checks pass. Phase 4 pulse generation and Phase 5 agent software are locally verified; independent
quality acceptance and live agent evaluation remain pending. A Railway Google Workspace
MCP server is selected; authenticated setup and the documented capability gaps are
the next Phase 6–7 dependencies. Selection/readiness do not mean delivery is complete.

Work through one phase at a time. Before coding a component, explain its purpose and inspect the relevant inputs. At the end, demonstrate the output, run appropriate checks, and record the learning and decisions. Create further files only as their responsibilities become necessary; do not scaffold the entire target repository at once.

Technology choices in architecture section 3 remain recommendations until dependency and capability checks confirm them. Detailed review-quality rules, sample thresholds, and Phase 2 interfaces will be explored at their corresponding phases.

## 2. Scope and phase overview

Implementation phase numbers are sequencing labels. The product's **Phase 2** scope means the future dashboard, prioritization, alerts, releases, and chatbot features, implemented in phases 11–13 below.

| Phase | Focus | Scope | Demonstrable result |
| --- | --- | --- | --- |
| 0 | Source and integration feasibility | Setup | Documented input and MCP options, with unresolved capabilities clearly identified. |
| 1 | Local project foundation | Primary | Runnable CLI, typed configuration, and local persistence. |
| 2 | Ingestion, privacy, and reporting windows | Primary foundation | Sanitized, date-filtered reviews and an honest coverage summary. |
| 3 | Theme analysis and evidence | Primary | At most 5 stable themes, current-week counts, and anonymous evidence references. |
| 4 | Balanced pulse and validation | Primary | A local one-page pulse of at most 250 words with supported quotes and actions. |
| 5 | Bounded evidence agent | Primary / learning | Inspectable read-only tool calls that produce a grounded pulse. |
| 6 | Railway MCP connection and Google Docs | Primary | Authenticated discovery and an existing-Doc append pilot, then full weekly publication after capability gaps are resolved. |
| 7 | Gmail draft, sending, and full run | Primary | Verified draft workflow and end-to-end delivery after send-draft capability and approval-policy alignment. |
| 8 | Reliability and expanded evaluation | Secondary | Evaluated recovery, reruns, privacy, and quality behavior. |
| 9 | Weekly trends and sentiment | Secondary | Theme and product/theme sentiment comparisons with coverage caveats. |
| 10 | Product / Growth analysis | Secondary | Journey mapping, feature-request tracking, and recurring positive experiences. |
| 11 | Prioritization and action dashboard | Product Phase 2 | Explainable proposals and team-managed actions linked to evidence. |
| 12 | Emerging issues and release comparisons | Product Phase 2 | Evidence-backed flags and contextual before/after release reports. |
| 13 | Team chatbot | Product Phase 2 | Read-only answers with review references, periods, and limitations. |

**Milestones:** local pulse after phase 5; primary end-to-end delivery after phase 7; secondary reporting after phase 10; Product Phase 2 features after their individual acceptance checks.

Minimum privacy, evidence checks, checkpoints, and duplicate-send protection must exist before live delivery. Phase 8 expands them; it does not defer essential safeguards until after email sending. Basic deduplication and traceability are likewise implemented early because accurate counts and authentic quotes depend on them.

### 2.1 Must-have engineering quality gates

These gates apply inside the existing phases, not as extra feature phases. Essential checks must pass before automatic delivery; phase 8 broadens coverage and improves measured performance.

| Gate | Required behavior | Introduce / extend |
| --- | --- | --- |
| Measurable quality and performance | Document the workload, classification/grounding criteria, runtime and cost targets, and enforced resource limits. Benchmark before choosing numeric targets. | Phases 0–3 / 8–9. |
| Automated engineering checks | Formatting, linting, type checking, meaningful tests, a reproducible package build, and dependency/secret checks. Run in CI once a repository is configured; CI uses mocks and never sends real email automatically. | Phase 1 onward. |
| Versioned AI evaluation | Use a fixed human-reviewed evaluation set, separate from prompt-tuning examples, with scoring rubrics and baseline results. Gate model/prompt/routing changes on non-regression checks. | Phases 3–5 / 8–10 and 13. |
| Data recovery | Version schema migrations and back up/restore the database, delivery history, and anonymous-reference key/configuration separately from committed code. Verify that restoration does not permit duplicate sending. | Phase 1 foundation / checks before phase 7 live delivery / expanded phase 8. |
| Operational visibility | Report stage durations, input freshness/coverage, failures, model/tool usage, token/cost estimates, cache behavior, and exact external-operation status. Provide documented inspect/resume commands. | Phase 1 foundation / phases 7–8. |
| Usability | Clear configuration errors, stage progress, useful failure messages, run summaries, and a stakeholder-readable pulse. Verify task completion, not only file creation. | Phases 1 and 4–7 / dashboard phase 11. |
| Release and rollback | Record code, schema, model, prompt, taxonomy, quality policy, and configuration versions. Check a candidate release in preview before enabling live delivery; document compatible rollback and preserve external-effect history. | Phases 3–5 versioning / phase 7 release gate / phase 8 recovery exercises. |
| Shared-app access | Define identity, permissions, data access, deployment, and operational ownership before sharing a dashboard/chat app beyond local single-user use. | Phases 11–13, when shared deployment is introduced. |

For deterministic publication rules, every published pulse must pass quote-span/reference, metric, privacy, and word-count checks. Passing known privacy tests does not prove that all possible PII has been detected; retain conservative handling of uncertain cases. Model-quality thresholds and performance targets are selected from evaluated data and recorded explicitly, not assumed to be industry-standard numbers.

### 2.2 Token optimization, speed, and efficiency

Optimize against a recorded quality baseline. A cheaper/faster configuration cannot pass if it loses required review coverage, quote context, recommendation support, or privacy checks.

**Measure before optimizing:** create a benchmark profile covering a representative historical import, current-week review count, source mix, language mix, and text-length distribution. Compare cold runs, cached reruns, and incremental runs with new/edited reviews separately. Record sample count, hardware/runtime, model/version, input/output tokens, calls, retries, cached-token usage where supported, stage/total duration, cache hit rate, and estimated cost. Use median and tail latency only with enough repeated observations and state the sample limits.

| Technique | Implementation requirement | Quality boundary |
| --- | --- | --- |
| Incremental processing | Normalize/hash inputs once, classify only new/changed records, and reuse matching validated results. | Cache keys include sanitized content, theme/model/prompt/schema/quality-policy versions and relevant analysis scope. Revalidate cached evidence and publication rules. |
| Compact prompts and tool responses | Send required fields, deterministic metrics, and bounded evidence excerpts. Keep stable instructions separate from variable data. | Preserve exact source text/offsets and relevant context; do not summarize a quote into invented wording. |
| Historical context reuse | Cache frozen taxonomy and aggregate history; retrieve only required current-week or comparison evidence for pulse generation. | Discovery may be sampled; authoritative weekly metrics must account for all eligible reviews or disclose incomplete analysis. |
| Token-aware batches | Size classification batches against both input and expected output tokens, schema overhead, and model context limits. Bound records and bytes as well. | Do not silently truncate long reviews. Use explicit chunking/context handling and track incomplete records if necessary. |
| Shared budgets | Enforce per-request/stage/run token, call, retry, cost-estimate, and elapsed-time limits. Reserve estimated capacity before dispatch, including concurrent work and output allowance. | On exhaustion, checkpoint and report incomplete work. Do not bypass validation or publish unacknowledged partial analysis. Token/cost estimates may differ from provider accounting; record actuals where available. |
| Bounded concurrency | Parallelize independent classification batches with configured concurrency/rate limits and backoff. Reuse model/MCP connections and index frequent database queries. | Keep publish → draft → send ordered; one logical-week delivery writer. Avoid duplicate requests and unbounded parallel retries. |
| Evaluated model selection | Consider smaller/faster models for classification only after meeting the same evaluation thresholds. Stronger-model fallback is explicit, bounded, and recorded. | Budget failure does not silently switch to an untested model or relax quality rules. |
| Provider prompt caching | Use stable prompt prefixes when the selected provider supports caching. | Treat cache availability, pricing, and benefits as measured provider behavior, not a guaranteed saving. |

Profile parsing, database work, model requests, agent overhead, rendering, and MCP calls separately to identify the actual bottleneck. Prefer streaming/bounded buffers and batched persistence where appropriate to avoid loading unnecessary raw data or repeatedly recomputing unchanged aggregates. Reuse validated content for Docs and Gmail instead of generating it twice.

**Before live delivery:** define and test workload-specific run-duration targets and token/call/time budgets. If a run exceeds a quality or resource gate, return an actionable status and preserve checkpoints. Performance gates never turn an uncertain external send into a retry. Detailed throughput tuning follows in phase 8 without relaxing the baseline controls.

## 3. Phase 0 — Validate sources and external capabilities

**Goal:** establish a feasible path for real reviews and MCP delivery before investing in connector-specific code.

**Phase 0 record:** completed within the user-clarified scope. Direct public review download replaces the need for a user-supplied export; candidate Google tool/source inspection was recorded and live connector setup was deferred at that time. The selected Railway service above now defines the Phase 6–7 setup work. See [phase0-report.md](../phase-reports/phase0-report.md), [dataContracts.md](dataContracts.md), [mcpIntegration.md](mcpIntegration.md), [techStack.md](techStack.md), and [performance.md](performance.md). Generated evidence lives under `artifacts/phase0/`, actual reviews under `data/normalized/<snapshot-id>/`, and utilities under `scripts/`.

### Work

1. Identify a permitted public source for Groww Play Store reviews and inspect its schema. The user subsequently requested direct public downloads; record the retrieval method, date coverage, storefront, language information, available fields, and known collection limits. Exports remain optional.
2. Investigate an iOS export and the optional public Apple RSS endpoint pattern in architecture section 6.2. Verify availability, usage rules, entry structure, pagination, and history limits. Do not infer complete coverage from successful access to page 1.
3. Determine which authenticated Docs/Gmail MCP servers or connectors the standalone application can actually reach. Tools exposed only inside a development assistant may not provide a usable application runtime.
4. Inspect advertised tool names, schemas, transports, and result shapes. Confirm document creation/update, draft creation, sending that draft, and status lookup/reconciliation capabilities.
5. Record document access/sharing and one-page layout verification limitations.
6. Compare candidate model/provider and runtime choices against structured output, multilingual reviews, tool calling, cost, and dependency compatibility. Select only what the initial implementation needs.
7. Define a representative benchmark workload and provisional quality/performance objectives: review volume/lengths, expected run time, model-call/token/cost budgets, and evaluation approach. Confirm numeric targets after initial phase 3 measurements and before live delivery.

**Files to create/update:** `docs/mcpIntegration.md`, source notes and mappings in `docs/dataContracts.md`, and selected decisions in `docs/architecture.md`. Create `docs/techStack.md` when tools are confirmed; do not duplicate speculative setup instructions.

**Learning checkpoint:** explain the difference between a public review feed, a model API, an MCP client, an MCP server, and an advertised tool. Inspect one actual tool schema rather than relying on an invented tool name.

### Exit checks

- [x] Dated current Groww reviews downloaded from both public sources; schema/date/duplicate checks recorded.
- [x] Apple availability and partial feed coverage documented, with all available pages fetched.
- [x] Current Google tool absence and candidate source signatures/limitations recorded; authenticated connector setup deferred by the user, not claimed verified.
- [x] Actual workload profile and measurable quality/performance objectives documented, with model targets labeled provisional.

Local foundation work can now use the actual sanitized snapshot. Live publication/sending still requires connector setup and capability verification in phases 6–7. Source-use rules for recurring production collection and model access/evaluation remain explicit follow-ups; HTTP access and candidate source inspection do not prove them.

## 4. Phase 1 — Establish the local project foundation

**Depends on:** architecture decisions sufficient to choose a runtime; external credentials need not be ready.

### Work

1. Create a minimal Python package and CLI using the selected supported runtime and dependency tooling. Generate a lockfile after dependency selection.
2. Add typed configuration for input paths, reporting week, `Asia/Kolkata`, historical weeks, model settings, storage, MCP connections, and delivery mode.
3. Default development runs to local preview. The intended automatic-delivery mode is enabled only after recipient configuration, delivery checks and explicit alignment with the selected server/host approval policy. The existing server requires approved exact live actions; do not enable unattended delivery by setting confirmation flags automatically.
4. Define initial contracts for `SourceManifest`, `Review`, `Run`, and stage status. Add analysis and pulse contracts when those components are built.
5. Create SQLite storage for run metadata and sanitized review records. Separate logical weekly report identity from execution/revision identity.
6. Add secret/artifact exclusions and logs containing stage, counts, references, and sanitized error codes rather than source text or authenticated payloads.
7. Configure formatting/linting, type checking, focused tests, package builds, and dependency/secret checks. Add CI when the repository is set up; external tests use mocks and do not access production credentials or send email by default.
8. Add versioned SQLite migrations, a consistent backup mechanism, and a restore procedure. Keep reference-key recovery separate from source control and preserve delivery history across schema changes.
9. Introduce stage timing, resource-budget configuration, clear CLI progress/errors, and run inspection. Treat stage status and latency as observable data from the start.
10. Document initial persistence/memory in `docs/memory-design.md`: run state, sanitized evidence, cache versus source truth, reference keys, retention, and recovery. A separate agent-memory framework is not required.
11. Start `docs/ux-flows.md` with operator configuration, preview, status inspection, and recovery tasks. Start `docs/edge-cases.md` with scenario, expected result/state, and test/evaluation references; expand as each component is implemented.

**Files:** `pyproject.toml`, generated lockfile, `.gitignore`, `.env.example`, `README.md`, `config/app.example.yaml`, `src/groww_pulse/{__init__,cli,config,models,storage}.py`, initial migrations/backup support as needed, `docs/learning/learningLog.md`, and a CI workflow such as `.github/workflows/ci.yml` when GitHub is selected.

**Learning checkpoint:** distinguish a command, configuration value, domain contract, database record, and generated artifact. Explain why missing recipient configuration must never default to a sample email address.

### Exit checks

- [x] The CLI loads valid configuration and rejects invalid settings with a clear message.
- [x] A local run can record and retrieve stage state without network writes.
- [x] Real secrets, raw exports, local databases, and private generated artifacts are excluded from version control.
- [x] Automated engineering checks and a fresh-environment build pass; CI configuration uses safe local/mocked tests.
- [x] A schema migration and basic backup/restore work without losing run state; CLI errors/progress are understandable.

**Completed December 5, 2026.** See [Phase 1 verification](../phase-reports/phase1-report.md). CI is deferred until a Git repository is configured; the same local checks are documented and pass. Next: Phase 2 import/privacy/reporting windows.

## 5. Phase 2 — Import, sanitize, and select reporting data

**Depends on:** phase 1 and a defined source schema. Phase 0's actual sanitized snapshot is available; turn the utility's observed mappings into production ingestion contracts. Use clearly labeled synthetic fixtures for parser/error development and actual reviews for coverage verification.

### Work

1. Implement explicit CSV/JSON field mappings and source manifests. Support missing optional rating/title/version fields without inventing them.
2. Parse timestamps and date-only values with documented assumptions. Select a completed Monday–Sunday week using a half-open interval in `Asia/Kolkata`; default context is 12 weeks including the reporting week.
3. Apply field allowlisting and embedded-PII detection/redaction before records enter prompts, saved project datasets, or generated artifacts. Quarantine uncertain identity content from those paths.
4. Generate anonymous references and deduplicate within a source, recording limitations of fallback fingerprints and edited reviews.
5. Add the Apple RSS adapter only after phase 0 verification. Bound requests, disable XML external entities, separate app metadata from review entries, and record fetched pages and truncation/failures.
6. Reconcile RSS/export overlap where stable identity permits; do not collapse identical text across stores automatically.
7. Produce an import summary with loaded, invalid, duplicate, excluded, uncertain, and usable counts, plus date/store coverage. Distinguish observed date bounds from known complete coverage.
8. Return a clear `NO_DATA` outcome when no usable current-week reviews exist.
9. Bound file/feed sizes and memory use, batch persistence, and avoid reprocessing unchanged source records. Capture import duration, freshness, coverage changes, and excluded/uncertain counts for later monitoring.

### Review-quality exploration at this phase

Inspect representative sanitized records and agree an initial relevance/spam policy. Separate analysis eligibility from later evidence suitability. Preserve short, negative, multilingual, and poorly written feedback unless another explicit eligibility rule applies. Document reasons and counts; uncertain cases need a visible outcome, not silent removal.

Do not prescribe an arbitrary minimum length or opaque quality score before inspecting data. Version any adopted policy and specify how uncertain records affect reported coverage.

**Files:** `ingestion/exports.py`, `ingestion/normalization.py`, `ingestion/privacy.py`, optional `ingestion/apple_rss.py`, `config/sourceMappings.example.yaml`, relevant models/storage, `tests/test_ingestion.py`, `tests/test_privacy.py`, and synthetic/sanitized fixtures. Paths under `src/groww_pulse/` unless otherwise stated.

**Learning checkpoint:** demonstrate a record before/after normalization with a synthetic identity example; explain why the actual raw identity must not be logged. Inspect source coverage and describe what the dataset cannot establish.

### Exit checks

- [x] Real imported records map to typed sanitized reviews and a reproducible weekly window.
- [x] Boundary dates, missing text, malformed fields, duplicate inputs, and any RSS partial pages have explicit outcomes.
- [x] Prompts/persisted data/logs contain no detected reviewer identity; uncertain privacy cases are withheld and layered detection limitations documented.
- [x] Review exclusions and their effect on usable sample size can be inspected.
- [x] Repeated imports preserve identity/deduplication behavior and report new/changed records; input limits and timing are observable.

**Completed December 5, 2026.** See [Phase 2 verification](../phase-reports/phase2-report.md) and [ingestion policy](ingestion.md). Apple feed failure behavior was verified with synthetic responses; the existing real snapshot supplies source coverage evidence. Next is Phase 3 theme analysis and evidence.

## 6. Phase 3 — Build stable themes, metrics, and evidence

**Taxonomy v2 refinement:** Priyank's review notes were applied and all 40 cases
completed through explicitly attributed assistant annotations. Feature Requests
is the fifth theme; account reliability and support are included in the requested
broader categories. These cases are now tuning/refinement data. A separate fresh
20-case validation sample excludes all 40 references. See
[taxonomy-v2-review.md](taxonomy-v2-review.md). Old v1 predictions remain historical;
v2 reclassification and independent acceptance checks are next.

**Implementation record, December 12, 2026:** software is implemented; see
[Phase 3 verification](../phase-reports/phase3-report.md). The user selected Groq
`openai/gpt-oss-120b`. Specific short reviews and interpretable multilingual feedback
are retained; generic/irrelevant/unsupported/unclassified outcomes remain visible.
The exit checks below require live demonstration and actual human evaluation,
not synthetic response tests alone.

**Depends on:** usable sanitized reviews from phase 2.

### Work

1. Add a model-provider adapter and versioned structured-output contracts. Record model/prompt configuration and bounded request policies.
2. Use a documented historical discovery sample to propose no more than 5 topic themes. Inspect definitions and representative positive/negative examples.
3. Freeze a theme-set version for the analysis window. Classify review batches into one primary theme or an explicit unclassified outcome.
4. Preserve review content hashes, theme/model/prompt versions, classification failures, and evidence spans. Reuse cached analysis only when those inputs match.
5. Calculate current-week counts, denominators, shares, and top themes in code. Include unclassified coverage; discovery sampling must not become the denominator for theme metrics.
6. Retrieve verifiable contiguous excerpts and identify usable current-week positive experiences. This supports balanced primary reporting without requiring full sentiment distributions yet.
7. Establish the fixed human-reviewed evaluation set and taxonomy-specific labels/rubrics. Keep prompt-tuning examples separate; record baseline theme fit, uncertainty, language coverage, and known disagreements.
8. Benchmark token-aware batches, cache reuse, and bounded classification concurrency on the workload profile. Record cold/incremental/cached run usage and compare quality before selecting a smaller/faster model or alternate batching strategy.
9. Create `evals/` with real sanitized evaluation examples, human labels, scoring rubrics, and a runner as needed. Keep model-quality evaluation separate from deterministic unit tests and record methodology/results in `docs/evaluation.md`.

### Evidence-quality exploration at this phase

Inspect excerpts for specificity and context. Generic feedback may remain in analytical counts while being unsuitable for an action. Mixed reviews may offer legitimate positive evidence, provided the excerpt preserves its meaning. Evidence-only filtering must leave theme/sentiment denominators unchanged.

**Files:** `analysis/model_client.py`, `analysis/themes.py`, `analysis/metrics.py`, `analysis/evidence.py`, relevant models/storage, `prompts/theme_discovery.md`, `prompts/review_classification.md`, `docs/evaluation.md`, `evals/` datasets/rubrics/runner, and focused metrics tests.

**Learning checkpoint:** inspect one structured model response and its source references. Explain why themes and sentiment are separate fields and why counts are computed in code.

### Exit checks

- [ ] No more than 5 themes are produced; topic definitions cover praise as well as concerns.
- [ ] Every classified review/reference belongs to the input dataset; failures and unclassified records remain visible.
- [ ] Current-week theme ranks and counts reproduce from stored assignments.
- [ ] A small human-reviewed sample checks topic fit, positive evidence, multilingual behavior, and unsupported interpretations. Record findings before expanding the workload.
- [ ] Versioned evaluation results and explicit acceptance thresholds exist; optimized settings meet them and invalidated cache entries are recomputed.
- [ ] Token/call/cost accounting and measured classification duration support confirmed budgets rather than undocumented assumptions.

## 7. Phase 4 — Generate and validate a balanced local pulse

**Depends on:** phase 3 facts and evidence.

### Work

1. Define `Pulse`, `EvidenceExcerpt`, and `ActionIdea` contracts with anonymous evidence links and explicit shortages.
2. Generate a candidate containing reporting dates/coverage, top 3 supported themes, 3 authentic quotes, 3 grounded actions, and a distinct "What's working well" section.
3. Include a positive excerpt among the 3 quotes when current-week evidence permits. If none exists, state the limitation; do not borrow historical praise.
4. Enforce exact contiguous sanitized quote spans, redaction markers, valid references, accurate metrics, and hypothesis wording for suspected causes.
5. Render a canonical plain-text pulse with all headings/caveats within 250 words. Add email HTML escaping and document rendering preparation from the same content object.
6. Allow declared evidence shortfalls; block invented quotes, unsupported actions, privacy failures, or inaccurate statistics. Bound any repair attempts and surface unresolved failures.
7. Persist local pulse JSON/text, its content hash, validation output, and a compact run summary.
8. Define a human-review rubric for theme summaries, quote context, action relevance, and balanced reporting. Score the baseline pulse and retain regression examples before changing prompts/models.
9. Validate usability with a reader: identify the top concerns, valued experiences, and next actions without opening raw reviews. Keep evidence details available separately and avoid another model call to regenerate the same email/document content.
10. Extend `ux-flows.md` with stakeholder reading, evidence inspection, and low-data/validation errors. Add quote/context/positive-section/word-limit scenarios to `edge-cases.md`, linked to concrete tests and evaluation examples.

**Files:** `reporting/pulse.py`, `reporting/validation.py`, `reporting/rendering.py`, `prompts/pulse_generation.md`, `prompts/evidence_verification.md`, `tests/test_pulse_validation.py`, and the initial `docs/evaluation.md`.

**Learning checkpoint:** select a recommendation and follow its references back to reviews. Explain why word-count compliance is deterministic but semantic grounding still needs inspection.

### Exit checks

- [ ] A real-review pulse satisfies required content, privacy, authenticity, and the 250-word budget, or reports specific evidence shortfalls honestly.
- [ ] No-positive, low-data, fabricated-quote, unsupported-action, and oversized-pulse cases produce the expected outcomes.
- [ ] Local preview creates no Google document or Gmail draft. One-page Google layout remains to be verified in phase 6.
- [ ] The pulse meets the recorded semantic-evaluation thresholds and a stakeholder reading check; deterministic checks pass for every approved pulse.

## 8. Phase 5 — Introduce the bounded evidence agent

**Depends on:** working deterministic facts, evidence retrieval, and pulse validation. Do not debug an unconstrained agent and unreliable data processing simultaneously.

### Work

1. Expose typed read-only local tools for weekly metrics, theme evidence, positive evidence, and exact review excerpts.
2. Implement one bounded agent that chooses evidence-tool calls and produces the same structured pulse contract used in phase 4.
3. Configure tool-call, record, token, time, and repair limits. Reject unknown references, invalid arguments, and tool calls outside the allowlist.
4. Keep publication, recipient choice, send retries, and workflow state under deterministic coordinator control. Do not grant the analysis agent Google write, arbitrary network, shell, or file-access tools.
5. Treat review text as untrusted data; inspect prompt-injection examples and error/fallback behavior.
6. Record a sanitized trace of tool names, referenced review IDs, counts, and model versions without exposing raw identities or private reasoning.
7. Enforce shared token/call/time budgets across tool calls, repairs, fallback, and concurrent analysis. Limit retrieval payloads and record why each budget stop occurred.
8. Compare the agent's quality, latency, and token usage with the phase 4 baseline on the same evaluation workload. Tune unnecessary tool calls/context repetition without removing the bounded agent learning objective.

**Files:** `agent/tools.py`, `agent/pulse_agent.py`, `workflow.py`, adapted model/prompt configuration, and focused tool-boundary/evidence tests.

**Learning checkpoint:** demonstrate a tool schema, model tool-call request, application execution, tool result, and final structured response. Explain what the agent chooses and what the coordinator controls.

### Exit checks

- [x] A local run visibly uses approved evidence tools and produces a pulse that passes phase 4 validation.
- [x] Invalid references, budget exhaustion, and malicious review instructions cannot trigger external writes or bypass validation.
- [x] The run summary explains completed stages and limitations. This is the local-pulse milestone, not full project completion.
- [ ] Oversized tool responses and budget exhaustion are tested; agent quality meets the baseline thresholds within configured resource targets.

Offline replay verifies these mechanics; live model quality and the final baseline-quality gate remain pending.

## 9. Phase 6 — Connect Railway MCP and publish to Google Docs

**Depends on:** phase 5 validated pulse, private backend access to the selected `/mcp` endpoint, Google Docs authorization, and an existing permitted document for the append pilot. Full weekly publication also requires resolution of the missing create/update capabilities.

### 6A. Authenticate and verify capabilities without writes

**Implementation status:** v0.6.0's authenticated Railway connection discovered all five tools and passed all three previews (seven HTTP requests, 5.192 seconds, protocol `2025-11-25`). The result is `MCP_PREVIEW_ONLY`: the bearer token works, but Google returns `AUTH_REQUIRED`, global dry run is on and write gates are off. The local server has no saved Google authorization either. Google OAuth/encrypted provisioning remain prerequisites; no external write occurred. See [Phase 6A report](../phase-reports/phase6a-report.md) and [connection commands](mcpIntegration.md).

1. Add typed project connection settings for endpoint, transport, bearer-token environment-variable name, bounded timeouts and payload limits. Store secrets only in ignored local environment files; public examples contain names/placeholders. Select a compatible Python MCP SDK and verify Streamable HTTP JSON/SSE support against this server before adding/pinning the dependency. Reuse the server; no local Node server or Google OAuth implementation is required in M3.
2. Connect from the standalone Python application, initialize MCP and capture sanitized `tools/list` schemas. Compare all five source tools with the deployed contract; record server version and deployed revision when obtainable. Do not treat tools available in the IDE as an application connection.
3. With `mcp:read`, global dry run enabled and write gates off, call `google_auth_status`. Record validated account/scopes and policy gates without logging tokens or personal account details in public artifacts. If authorization is missing, finish the documented encrypted provisioning setup before any live action.
4. Exercise `dry_run=true` previews for append, draft and send using non-sensitive test content. A preview does not establish target access, Google write permissions or a sent message. Use `google_docs_get_document_info` for the supplied test Doc only after Google authorization is verified.
5. Normalize JSON/structured results, MCP errors, HTTP 401/403/429/5xx, and connection failures. Reads may have bounded retries; external writes have no automatic retries. Test that `status: dry_run` and `isError` can never advance live-delivery checkpoints.

### 6B. Existing-document append pilot

**Implementation status:** `prepare-doc`, `preview-doc`, explicit `publish-doc`, a scoped Docs adapter and schema-4 durable publication records are implemented and tested against captured deployed schemas. The selected 125-word pulse was appended to the user-approved dedicated existing Doc on December 13, 2026. Publication is confirmed; same-package replay returned the saved result with zero HTTP requests and no duplicate write. AI-assisted visual inspection checked content and first-page fit; the Doc remains private to its owner. Temporary write settings were restored. Automatic weekly create/update remains Phase 6C work. See [Phase 6B report](../phase-reports/phase6b-report.md).

1. Configure a dedicated, preferably empty Google Doc ID/URL supplied or created manually outside M3. Normalize it, select a tab when needed, and obtain metadata with `google_docs_get_document_info`. Map the reporting week to that stored document reference. The current tool cannot create a weekly document or prove it is empty.
2. Render the canonical selected pulse as plain text, preserving its content and 250-word validation. Use `separator: none` for a known empty pilot document; choose any separator explicitly because the server does not inspect existing body text. HTML styling is not supported by append.
3. Prepare the exact target/tab/text for review before a live call. After authorization, enable only Docs write scope, `DOCS_APPEND_ENABLED=true`, exact `DOCS_ALLOWED_DOCUMENT_IDS`, and `DRY_RUN=false`; then supply `confirm_append=true`, `dry_run=false` and a persisted stable `idempotency_key`.
4. Save logical-week publication intent, exact payload hash, target/tab and operation key before dispatch; checkpoint confirmed outcome/reference afterward. Reuse the same key for the identical action only. A successful same-key rerun must not append again; a changed payload must conflict or require a separately authorized revision operation. Do not append a replacement report blindly.
5. Inspect the Doc manually for exact content, one-page layout and intended recipient access. Metadata cannot perform body readback, formatting or sharing verification. Record manual findings or unresolved limitations, and never make the Doc public automatically.
6. Test same-key replay, changed-payload conflict, disabled gates, disallowed Doc, concurrent intent and timeout/crash after dispatch using mocks. On `OUTCOME_UNKNOWN` or an ambiguous transport failure, stop before Gmail and inspect the external Doc; preserve the key/state rather than create a new attempt automatically.

### 6C. Close the full-publication capability gaps

1. Extend the selected MCP server, in its own repository, for weekly Doc creation and controlled replacement/update if the original automatic workflow is retained. Add body readback, formatting/layout and access-inspection capabilities as needed, with server-side authorization and idempotency tests; otherwise record manual verification limits explicitly.
2. Discover the extended runtime schemas before implementing adapter calls. Add no invented create/update tool names or bespoke Google REST fallback to M3.
3. Align any proposed existing-Doc/manual workflow change with `problemStatement.md`, `architecture.md`, `mcpIntegration.md` and UX/acceptance documents before treating it as full completion. The pilot alone does not change the primary scope.

**Files:** `integrations/mcp_client.py`, `integrations/google_docs.py`, initial `delivery.py`, typed settings/examples, dependency lock, `tests/test_mcp_adapters.py`, expanded storage/run-state records, and updated `docs/mcpIntegration.md`/Phase 6 evidence. Create files only when implementation begins. Server extensions are separate work in `google-workspace-mcp`.

**Learning checkpoint:** trace an actual authenticated schema and dry-run result, then explain the difference between readiness, Google auth status, metadata, append and full weekly publication. Keep external writes under the deterministic coordinator; the evidence agent gets no Google write tools.

### Exit checks

- [x] Standalone Python client and all three forced-preview paths pass offline JSON/SSE integration, refusal and privacy checks.
- [x] Authenticated Railway discovery and all three previews succeed with sanitized evidence and no external writes.
- [x] Google authorization is validated after encrypted provisioning; Docs capability is available for the pilot.
- [x] Canonical pulse preparation, scoped Docs adapter, payload conflicts, atomic claims, replay and unknown-outcome recovery pass offline checks.
- [x] A real selected pulse is appended through MCP to a permitted existing Doc, with confirmed reference/URL and AI-assisted visual content/layout/owner-access findings; additional recipient access remains unverified.
- [ ] Same-key reruns avoid duplicate append; changed content and unknown outcomes stop before Gmail.
- [ ] Connection/result limits, publication timing and confirmed operation state are recorded and preserved across restarts.
- [ ] Missing automatic create/update capabilities are implemented and verified, or a narrower workflow is explicitly agreed and documented. An append pilot is reported separately from full Phase 6 acceptance.

## 10. Phase 7 — Gmail draft workflow, sending, and full weekly run

**Depends on:** Phase 6 publication, Gmail authorization, a configured allowed recipient and approved live-action policy. The current five-tool server permits draft creation and direct new-message sending, but does not meet the recorded-draft sending requirement.

### Work

1. Implement `gmail_create_draft` previews and, after exact-action authorization, live draft creation using `confirm_create_draft=true`, a stable key and the Gmail write scope/gate/recipient allowlist. Capture the actual draft reference; a draft is not a sent email.
2. Implement `gmail_send_email` preview parsing as a separate operation. It accepts recipients, subject and plain-text body, not a draft ID. Do not claim that sending the same body with this tool sends the saved draft. Keep direct live send outside the primary recorded-draft workflow unless a workflow change is explicitly agreed and documented.
3. Extend the selected server with a send-existing-draft operation and suitable reconciliation/status capabilities to preserve the original scope. Verify actual runtime schemas and server-side retry/idempotency semantics before integrating. Until then, report the capability dependency and stop at a draft or preview.
4. Resolve the automatic-delivery policy before implementation enables it. The server currently requires approved final recipients/subject/body and confirmation flags. Retain an exact-action review for initial live demonstrations; unattended delivery requires an explicitly agreed server/host policy and corresponding implementation/tests, not fabricated confirmation. Update related requirements when a workflow change is agreed.
5. Build a plain-text subject/body from the canonical pulse and confirmed Doc URL; avoid sending HTML markup as text. Persist payload hashes, target configuration references and separate draft/send keys without committing recipient details. Enable `GMAIL_DRAFT_ENABLED` and `EMAIL_SEND_ENABLED` only for their respective approved operations, with `mcp:write:gmail`, exact recipient allowlists and global dry run off.
6. Connect the full intended workflow only after capability/policy gates pass: configuration → reviews → analysis → validation → Doc publication → recorded draft → send that draft → summary. Reuse the selected local pulse for connector verification without another Groq run. Save intent/confirmed references around each effect and use one logical-week delivery lock/lease.
7. Stop on no-data, failed validation, missing account/scope/recipient/capability, unknown publication or unapproved action. Prevent duplicate sends for an already-sent week even when content/model changes; deliberate resend needs its own authorization and recorded identity.
8. Test definitive failures and `OUTCOME_UNKNOWN`, crash-after-send, same-key replay, payload conflict, concurrent runs, auth expiry and persistent-state recovery. The inspected server has zero automatic Google write retries and preserves ambiguous operations in SQLite. M3 must also avoid transport-driven write retries. Reconcile manually when no status tool exists; never infer failure from a timeout or service restart, delete uncertain operation records or mint a new key to bypass duplicate protection.
9. After the preceding gates, perform a small authorized live run and capture Doc/draft/message references and accepted/rejected/unknown status separately. Accepted sending is not proof of recipient receipt. A saved draft plus a separately sent new message does not satisfy recorded-draft acceptance.
10. Complete the pre-delivery release gate: engineering checks, versioned AI evaluation, representative preview performance/usage results, and backup/restore verification preserving both M3 delivery state and the server's `/data` operation history. Server idempotency is scoped by account/tool/key; M3's logical-week guard remains necessary across revisions, keys and account changes.
11. Record release versions for M3, dependencies, schemas, model/prompts, taxonomy, quality policy, selected server/deployed contract and non-secret configuration. Document inspect/resume/rollback, token rotation, encrypted credential expiry/provisioning and one-replica volume-backed restarts without erasing external-effect history.
12. Update README, MCP, UX, edge-case, memory and operations documents with the actual workflow and unresolved limits. Report engineering, Google authorization, previews, manual verification and live delivery separately.

**Files:** `integrations/gmail.py`, completed `delivery.py`/`workflow.py`, expanded settings/storage, CLI preflight/preview/delivery/resume options, `tests/test_delivery_recovery.py`, and documentation/release updates. Send-draft/status and any approval-policy extensions belong in the server repository first.

**Learning checkpoint:** explain preview vs draft vs direct send vs sending a saved draft, Google scopes vs MCP scopes, and application vs server duplicate protection. Demonstrate a resumed partial run without duplicate delivery.

### Primary completion checks

- [ ] A real weekly pulse completes the agreed Google Docs and Gmail recorded-draft workflow through discovered MCP capabilities; any agreed scope change is reflected in the requirements first.
- [ ] Document and email contain the same validated balanced pulse and confirmed Doc link, with body/layout/access verification or explicit remaining limitations.
- [ ] The intended no-per-run-approval automatic mode has an explicitly agreed and implemented server/host authorization policy; otherwise report an approved manual pilot only. Preview remains non-delivery.
- [ ] Invalid/no-data/unapproved runs do not write; missing capabilities, failed/unknown outcomes and partial success are reported accurately.
- [ ] Reruns, ambiguous sends and server/client restarts do not cause blind duplicate writes or sends.
- [ ] The learner can explain the pipeline, agent, five current MCP tools, any verified extensions and recorded delivery state.
- [ ] Engineering, AI-quality, performance/budget and recovery gates pass before automatic delivery is enabled.
- [ ] A versioned release and inspect/resume/rollback guide exist; restoration preserves both application and server duplicate protection.

Primary delivery remains incomplete if only a preview/draft exists, a required capability is absent, the workflow/authorization decision is unresolved or a live outcome is unknown. Continue independent local work while recording these dependencies.

## 11. Phase 8 — Expand reliability, quality, and evaluation

**Depends on:** phase 7 baseline delivery behavior. Address an essential safety/correctness gap immediately when found rather than waiting for this phase.

### Work

1. Expand representative sanitized/human-reviewed evaluation cases for privacy, themes, quote context, action grounding, multilingual feedback, and source coverage.
2. Revisit relevance/spam and evidence-quality rules with observed false exclusions and ambiguous cases. Version changes and assess historical comparability.
3. Exercise publication/draft/send timeouts, crashes between calls and checkpoints, stale locks, and concurrent same-week runs.
4. Reconcile external status with available tools; preserve unknown outcomes when the connector cannot prove success/failure.
5. Refine bounded retries, request budgets, cache invalidation, run logging, and cost/latency visibility.
6. Define retention/cleanup for sanitized evidence and generated artifacts without erasing send history and allowing duplicate delivery.
7. Run consistent cold/cached/incremental benchmarks, report token/cost and stage/total latency, and profile memory/database/model/MCP bottlenecks. Add regression checks and tune batching, cache hit rate, context size, and concurrency one variable at a time.
8. Perform expanded database/key/configuration restoration and compatible code/schema rollback exercises. Reconcile restored delivery history with external state before permitting new sends; backups can lag external actions.
9. Define operational health signals and handling for stale inputs, missing source coverage, increased failures, authentication expiry, token/cost overruns, and degraded latency. Record who handles these signals; start with local status/logs and add an external alert channel only when configured.
10. Exercise operator and stakeholder tasks with clear outcomes, including partial failures. Keep evaluation sets versioned and check model/prompt/routing changes against recorded quality thresholds and resource targets.

**Files:** focused test/evaluation additions, existing storage/delivery/quality modules, and `docs/evaluation.md`. Create `docs/reviewQuality.md` only when the policy needs a separate detailed reference.

**Learning checkpoint:** inspect one failure and explain the difference between deterministic tests, model-quality evaluation, and a live connector check.

### Exit checks

- [ ] Evaluated defects and their fixes are documented with representative evidence.
- [ ] Quality exclusions and evidence selection show no unexamined preference for positive/negative or longer English-language reviews.
- [ ] Recovery exercises preserve truthful state and avoid blind duplicate writes; remaining connector limitations are explicit.
- [ ] Measured optimizations meet quality thresholds and agreed runtime/resource targets, with benchmark scope and sample limits disclosed.
- [ ] Restored/rolled-back state is reconciled safely; monitoring and the operator guide cover expected failure/recovery cases.

## 12. Phase 9 — Add weekly comparisons and sentiment

**Depends on:** phase 3 stable taxonomy, phase 8 evaluation foundation, and comparable current/prior-week data. Lack of sufficient history produces unavailable comparisons rather than fabricated trends.

### Work

1. Compute theme shares and percentage-point changes against the immediately preceding week, with counts and usable-review denominators.
2. Agree minimum sample/coverage rules from inspected data. Detect missing weeks, changed store composition, and taxonomy/policy changes; reclassify or mark comparisons unavailable where needed.
3. Add positive, neutral, negative, mixed, and uncertain sentiment labels and human-reviewed examples. Keep text sentiment independent from star ratings.
4. Calculate product-level and per-theme distributions and comparable weekly changes in code. Include uncertainty and classification failures in coverage reporting.
5. Generate supporting metrics and concise trend highlights only where space permits in the same 250-word pulse. Preserve required quotes, actions, and positive section.
6. Extend the held-out evaluation set for sentiment and trend interpretation before changing classification outputs. Reuse compatible per-review classifications and deterministic aggregate history so each weekly comparison does not re-send the entire import window to the model.

**Files:** `analysis/sentiment.py`, extended `analysis/metrics.py`, sentiment/comparison contracts and prompt/schema extensions, focused metrics/sentiment evaluations, and supporting output rendering.

**Learning checkpoint:** calculate one theme-share change by hand and compare it with code. Explain why the output describes sampled reviews rather than all Groww users.

### Exit checks

- [ ] Theme and sentiment comparisons use stable definitions, explicit denominators, and supported source coverage.
- [ ] Missing/low-data comparisons are unavailable with reasons; star ratings do not silently substitute for sentiment.
- [ ] The short pulse remains balanced and within 250 words after optional trend inclusion.

## 13. Phase 10 — Add Product / Growth insights

**Depends on:** phases 8–9 evidence, evaluation, and historical reporting.

### Work

1. Add journey stages separately from themes: signup, KYC, funding, investing, withdrawals, cross-journey, or unknown as justified by evidence.
2. Distinguish overlapping feedback types such as bug, usability issue, feature request, praise, and other.
3. Group semantically similar feature requests with stable references and weekly counts; inspect merges/splits before treating them as roadmap signals.
4. Track recurring positive experiences by theme and journey, distinguishing repeated praise from isolated comments.
5. Produce supporting reports linking opportunities to anonymous reviews; suggest Growth hypotheses without claiming conversion, retention, revenue impact, or testimonial-reuse permission.
6. Extend evaluation rubrics and versioned labels for journeys/request grouping. Benchmark combined versus separate classification passes; adopt a combined pass only if schema reliability and each feature's quality thresholds are preserved.

**Files:** `analysis/journeys.py`, `analysis/feature_requests.py`, extensions to evidence/models/storage, relevant prompts/evaluations, and supporting reports.

**Learning checkpoint:** trace a request group and a positive experience back to source reviews. Explain why journey stage, feedback type, theme, and sentiment need separate fields.

### Exit checks

- [ ] Journey and request grouping do not expand the at-most-5 theme taxonomy.
- [ ] Positive-experience history supports the pulse without substituting historical praise for current-week evidence.
- [ ] Metrics and opportunities are inspectable hypotheses, not claimed funnel measurements or accepted roadmap decisions.

## 14. Phase 11 — Product Phase 2: priorities and action dashboard

**Depends on:** secondary analytical outputs. Define UI/data contracts and detailed acceptance checks before implementing this feature.

### Work

1. Agree visible configurable prioritization factors: frequency, observed severity, change, and evidence quality. Add effort/business-impact inputs only when supplied by the team or another verified data source.
2. Build explanations tied to metrics and review references; preserve uncertainty and allow team overrides.
3. Define action records with proposed/accepted distinction, owner, status, expected outcome, related theme version, source evidence, and edit history.
4. Build a local dashboard showing issues, valued experiences, suggested priorities, accepted actions, and subsequent feedback trends.
5. Keep team input authoritative for ownership and status. Review trends alone cannot establish that an action improved business outcomes.
6. For a shared deployment, define identity, authorization, hosting, and access controls before exposure. A local Streamlit candidate does not by itself solve multi-user access.
7. Make access controls, operational ownership, recovery, readable status/errors, and responsive bounded data queries release gates for a shared dashboard. Evaluate user task completion and performance against the chosen deployment workload.
8. Refine P01/P02 in `feature-requests.md` and create `docs/product-design.md` before UI coding: dashboard layout, navigation, visual hierarchy, components, accessibility, and loading/empty/error states. Update `ux-flows.md` with action acceptance/editing and evidence inspection, then validate a small prototype.

**Candidate files:** refinements to `docs/feature-requests.md`, `docs/product-design.md`, `docs/ux-flows.md`, `product/prioritization.py`, `product/actions.py`, `ui/dashboard.py`, action models/storage migrations, and meaningful scoring/state tests. Final module names depend on the chosen UI design.

**Learning checkpoint:** compare a model explanation with a calculated score and a human override. Explain the boundary between recommendations and recorded team decisions.

### Exit checks

- [ ] Priorities have visible rules and traceable evidence; missing business inputs are not invented.
- [ ] Actions preserve owner/status edits and distinguish AI proposals from accepted work.
- [ ] The dashboard exposes review-based trends without causal business-impact claims.
- [ ] A shared deployment has tested identity/permissions and an operational owner; user task and response-time targets are met.

## 15. Phase 12 — Product Phase 2: emerging issues and releases

**Depends on:** comparable historical metrics; release reporting additionally requires version metadata or a team-supplied timeline. This phase can proceed independently of the dashboard once data contracts are defined.

### Work

1. Agree alert thresholds and baseline rules for new concerns and meaningful changes, including minimum data and coverage checks.
2. Produce flags with counts, periods, evidence, and an explanation. Begin in existing run output; do not add a notification channel or schedule implicitly.
3. Accept platform-specific release dates/versions and analyze comparable before/after windows.
4. Record rollout/source limitations and competing explanations; do not infer which users received a feature from its release date alone.

**Candidate files:** `product/alerts.py`, `product/releases.py`, release inputs/contracts, metrics extensions, and alert/release evaluations. Add notification/scheduling design only if separately scoped.

**Learning checkpoint:** inspect a spike and decide whether sample/coverage changes could explain it. Explain an observed association versus demonstrated causation.

### Exit checks

- [ ] Flags obey documented thresholds and include coverage/evidence, rather than relying on generated urgency alone.
- [ ] Missing release metadata results in an explicit unavailable analysis.
- [ ] Release reports describe associations and sample limits accurately.

## 16. Phase 13 — Product Phase 2: evidence-grounded team chatbot

**Depends on:** retained sanitized reviews, analyses, metrics, and pulse history. Action-related questions additionally depend on phase 11 records.

### Work

1. Define initial question types: theme details, feature requests, positive experiences, recommendation rationale, weekly comparisons, and team action status.
2. Start with structured SQLite filters and full-text retrieval by week, store, theme, sentiment, journey, and action. Introduce embeddings only if a measured retrieval gap justifies them.
3. Expose separate read-only retrieval/metrics tools to a bounded conversational agent. Preserve source scope and reporting period in every answer.
4. Cite anonymous review references, distinguish facts from hypotheses, and return an insufficient-evidence response when appropriate.
5. Evaluate retrieval relevance, citation accuracy, misleading assumptions, prompt injection, and language coverage.
6. Keep chat separate from email sending, document editing, and action updates. Any future write-capable chat flow needs its own explicit requirements and permissions.
7. Bound retrieval/context and turn/session token budgets, cache only scope-compatible results, and record response latency/cost. Test citation relevance and completeness after any model/retrieval optimization; enforce the dashboard's access scope for shared chat.
8. Refine P05 and update memory/UX/design documents for session history, bounded summaries if needed, user/session isolation, freshness, missing evidence, citations, and turn resets. Conversation history must not override review evidence or become shared user memory by default.

**Candidate files:** `chat/retrieval.py`, `chat/agent.py`, `ui/chat.py`, question/answer contracts, chat prompts, and a retrieval/answer evaluation set.

**Learning checkpoint:** follow a question through filter/retrieval → evidence → grounded answer. Explain what retrieval adds beyond asking a model from memory.

### Exit checks

- [ ] Answers cite relevant anonymous evidence and periods and do not invent technical root causes.
- [ ] Unknown or out-of-scope questions produce honest limitations rather than confident fabricated answers.
- [ ] Chat cannot publish, send email, or change team action status through its read-only tools.
- [ ] Citation/answer evaluation passes within recorded response-time/token targets; cached retrieval and shared access preserve the requested scope.

## 17. Dependencies, files, and progress tracking

### Dependency rules

- Phases 1–5 can progress while Google access is unresolved, using real reviews when available and labeled fixtures for local mechanics.
- Phase 6 starts with authenticated Railway discovery and an allowed existing-Doc append pilot; full publication requires the documented create/update and verification gaps to be resolved. Phase 7 requires send-existing-draft capability, recipient configuration and explicit alignment of automatic-delivery approval policy.
- Weekly comparisons require enough comparable data, not merely elapsed project time.
- Product Phase 2 features require their own detailed contracts; they are not prerequisites for primary completion.
- Account setup or a missing external capability is an unresolved dependency, not evidence that a phase passed. Continue unaffected work and record the actual limit.

### Files to create progressively

| When | Recommended documentation |
| --- | --- |
| Source/capability discovery | `dataContracts.md`, `mcpIntegration.md`. |
| Confirming selected tools | `techStack.md` with chosen versions and setup, referencing architecture rationale. |
| Beginning implementation | `learning/learningLog.md`; keep adding short entries throughout. |
| Initial foundation and input handling | `memory-design.md`, `ux-flows.md`, and `edge-cases.md`, expanded as behavior becomes concrete. |
| Evaluating initial model/pulse behavior | `evaluation.md` and versioned datasets/rubrics/runner under `evals/`. |
| Recording benchmark targets and optimized results | `performance.md`, created with phase 3 measurements and maintained through phase 8. |
| Preparing automatic delivery and recovery | `operations.md` for release/rollback, backup/restore, monitoring, and inspect/resume procedures. |
| Refining a substantial quality policy | Optional `reviewQuality.md`. |
| Later feature refinement | Existing `feature-requests.md` with S/P identifiers, dependencies, and acceptance details. |
| Before dashboard/chat UI implementation | `product-design.md` and extensions to `ux-flows.md`; refine Phase 2 edge cases and session memory. |

Design and reference documentation belongs in `docs/`. Keep phase completion and verification reports in the separate top-level `phase-reports/` folder, using `phaseN-report.md`; do not place them in the docs tree. The architecture contains the recommended source-code tree; each phase above identifies the subset needed. Paths are proposals until created. Package markers, migrations, and tests should be added when required by actual implementation rather than as empty placeholders.

### Record at the end of each phase

| Item | What to record |
| --- | --- |
| Status | Not started, in progress, completed, or dependency unresolved. |
| Demonstration | Input scope and the output/result that proves the phase's behavior. |
| Verification | Relevant checks, inspected model examples, and remaining limitations. |
| Quality and efficiency | Evaluation version/results, benchmark workload, stage/total latency, input/output tokens, model/tool calls, cache behavior, estimated cost, and budget outcomes. |
| Release and recovery | Code/prompt/model/schema/configuration references and recovery checks relevant to the phase. |
| Files | Newly created/changed modules and docs. |
| Learning | Concepts explained and decisions/failures understood. |
| Next dependency | What the next phase actually needs. |

Do not mark a phase complete solely because its files exist. Completion requires
demonstrated behavior and exit checks. Phases 0–2 are verified; Phase 3 software
is implemented with live/human acceptance tracked in its report. No document
publication or email sending has been performed.
