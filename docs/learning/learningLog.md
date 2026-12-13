# Learning Log

## November 29, 2026 — Phase 0: real sources and MCP feasibility

### What was built and inspected

- A standard-library public feasibility probe that stores schemas, counts, bounds, metadata, and errors rather than raw reviews.
- A bounded direct Groww downloader: 12,201 Google reviews and 500 Apple feed reviews saved anonymously as CSV/JSONL.
- Dataset integrity/date/duplicate checks and detected-PII scans.
- Python/runtime inventory and a no-install SDK dependency-resolution check.
- Public Google MCP candidate source/tool signatures; authenticated connector setup explicitly deferred.

### Concepts demonstrated

**A public page is not necessarily a review API.** Google's app-page JSON-LD contained app metadata but no review entries. Fetching actual reviews required the public review RPC parser. Apple's review feed exposed entries directly but only within its pagination limit.

**Accessibility, completeness, and permission are different questions.** HTTP 200 proves a response was received. It does not prove full historical coverage, unrestricted ongoing use, or original creation-date semantics. Apple feed timestamps are updated dates; store samples need provenance.

**A schema can make or break a source.** The CC0 CSV had 10,000 Groww reviews but no dates, so it could not support weekly reporting. Another dated export covered only February 2024. Actual current review downloads replaced those unsuitable candidates.

**Anonymous evidence needs stable references.** The downloader HMACs store IDs using a private local key, keeps allowlisted fields, and redacts detectable embedded identifiers. JSONL preserves the canonical sanitized text; spreadsheet formula protection affects only CSV rendering.

**MCP does not make authentication disappear.** A client discovers and calls a server's tools; the server handles service authentication/HTTP. Account authorization still needs one-time setup later. Tools in an assistant are not automatically reachable by the standalone application.

**Similar tool names can mean different actions.** Workspace's draft and send-new-message tools do not send an existing recorded draft. A separate inspected Gmail candidate exposes `send_draft(draft_id)`. Source inspection is useful discovery, not an authenticated runtime test.

**Third-party defaults need inspection.** The Google review client's TLS/no-timeout defaults were replaced for the one-time utility. A candidate Gmail server retries writes internally, so client-side retry limits alone would not protect delivery state.

**Dependency resolution is not implementation.** The Python 3.13 SDK dry run passed without installing the application stack. Phase 1 still needs a proper environment, lockfile, imports, typed contracts, and tests.

### Decisions and remaining work

- Use real current store snapshots rather than ask the user for unavailable exports.
- Keep docs directly under `docs/`, learning notes here, scripts under `scripts/`, reviews under `data/normalized/<snapshot-id>/`, and generated evidence under `artifacts/phase0/`.
- Defer Google connector creation/authentication to phases 6–7; no email/doc write was performed.
- Begin application foundation next. Model access/selection, semantic evals, full privacy evaluation, and recurring-source rules remain to be verified.

## November 29, 2026 — Versioned data stages

The existing anonymous review download was moved to `data/normalized/2026-11-29_172943/`. JSONL is canonical, CSV views are in `csv/`, and the manifest carries snapshot identity and relative paths. All six data files retained their original bytes, and the existing reference key moved to `data/private/review-ref.key` without regeneration.

Future analysis outputs belong under `data/analyzed/<run-id>/`; persistent state belongs under `data/state/`; pulse/validation/delivery reports belong under `artifacts/runs/<run-id>/`. Raw reviewer-identifying responses remain transient. This separates source evidence, derived analysis, durable state, and presentation while allowing every run to reference its exact input snapshot.

Downloader reruns now create unique snapshots and reject an existing destination. If snapshots exist but the reference key is missing, the downloader asks for restoration rather than silently producing incompatible review references. No new reviews were fetched during this reorganization.

## December 5, 2026 — Phase 1 local foundation

Implemented a Python package/CLI, Pydantic contracts, YAML configuration, SQLite schema migration, stage durations, inspection and consistent backup/new-file restore. A command invokes behavior; configuration selects its settings; a contract validates domain structure; a database record persists state; an artifact is a generated file. None of these implies review analysis has run.

Separate weekly identity from execution identity: retrying the same week creates a new attempt, not a new delivery entitlement. Persisting state is necessary but does not yet implement external-send reconciliation. Missing recipients have no default address; automatic delivery stays unavailable until phases 6–7 provide capability and recipient checks.

Runtime dependencies are limited to Pydantic/PyYAML. Model and MCP SDKs are deferred to their consuming phases instead of installing unused integrations. The exact development dependencies are frozen in requirements.lock for Python 3.13 on the verified macOS environment. SQLite recovery is tested separately from private reference-key recovery.

## December 5, 2026 — Phase 2 ingestion

Implemented explicit export mappings and reporting windows. Naive/date-only inputs use the configured timezone and record that assumption. The original snapshot provides the source baseline; each import creates an inspectable run-specific sanitized revision.

Inspection found 4,699 one-word records and 2,372 records containing non-ASCII characters in the full snapshot. Non-ASCII content alone does not establish language. Short/negative/multilingual/emoji feedback stays eligible. Recognized generic comments are flagged for evidence selection. The initial quality policy excludes empty/unusable text and invalid/out-of-scope data, with explicit reason counts.

Privacy tests exposed two implementation issues before the real import. Replacing an author name before email redaction could leave an email suffix, and overly broad account patterns could remove ordinary account-opening feedback. Redaction order and explicit identity-label matching were corrected. Residual uncertain markers retain metadata only. Pattern detection still needs later evidence review and broader language evaluation.

A cached source revision must be compared with the current review repository when another import has edited that source. Reusing the old evidence alone would incorrectly label it unchanged. The importer now calculates new/changed/unchanged outcomes during cache reuse and preserves every run's immutable evidence.

Phase 2 passed 31 tests, lint/type/build/fresh-install checks and a real old-backup restore/migration. The current snapshot supplies 685 eligible reviews for November 23–29. Source coverage stops before that week's last day, so weekly metrics must carry the source caveat. See the separate Phase 2 report for outcomes and verification.


## December 12, 2026 — Phase 3 software and live model integration

Implemented Groq theme discovery, structured classification, deterministic weekly
metrics, exact evidence retrieval, caching and human-label evaluation. Short and
multilingual feedback remains eligible. Known generic flags can avoid model calls;
topic counts still use all eligible weekly reviews.

An overall-positive-experience discovery category overlapped usability, so the
assistant refined it into concrete topics that can include praise and complaints.
Human taxonomy approval remains an explicit audit field and does not invalidate
unchanged classification inputs. Topic definition changes do invalidate the cache.

Public model catalogs advertise developer-plan quotas; live account errors exposed
an 8,000 TPM limit. Smaller requests, low reasoning effort and paced requests
resolved quota failures. Failed requests reserve unknown usage conservatively.
Shared reservations prevent concurrent requests from overspending a configured cap.

Reject invalid quotes without discarding independently valid topic assignments.
Exact source/ref/theme checks still apply, and quote rejections remain explicit.
A separate bounded evidence pass can retrieve context-preserving positive/negative
spans. Rating is a retrieval proxy, never a substitute for excerpt polarity.

Synthetic tests verify software contracts and recovery, not semantic accuracy.
Forty real sanitized held-out candidates have null labels until actual human
review. Human-label evaluation and non-regression gates cannot be declared passed
from unit tests or file creation alone. See the Phase 3 report for final live runs.


## Phase 5 — December 12, 2026

A structured model tool request is a proposal, not execution. The application validates an allowlisted request, reads scoped evidence and returns untrusted results. The agent chooses excerpts/actions; the coordinator validates facts, budgets and final Pulse before local persistence. Offline replay demonstrates this boundary without provider quota, but cannot establish live model quality, inference latency or independent acceptance.


## Phase 6C — December 13, 2026

Creating a Doc and writing its content are two external effects. Persist the confirmed creation ID and reuse it when replacement fails; a fresh creation key would risk duplicate weekly Docs. A Google revision is an edit precondition, not an idempotency key: the revision prevents overwriting intervening edits, while the key prevents repeating the same request after replay or a lost reply. Replacement deletes only the selected plain paragraph body, preserving Google's final newline and using API-provided UTF-16 offsets. A confirmed batch still needs exact text readback. Body text does not establish page layout or recipient access.

The selected MCP server now has locally verified create/read/replace tools and eight-tool discovery. M3 must discover their deployed schemas before adding adapter calls. Offline tests (135 server tests) verify policy, endpoint construction and recovery, not actual Google creation or full delivery acceptance. No model call, Google write, deployment or Gmail action occurred during this increment.


Phase 6C deployment follow-up: the user approved the v0.2.0 release. Railway's active deployment matched the pushed GitHub commit. Authenticated discovery verified all eight schemas and forced five dry-run previews; Google authorization and all gates remained correct after an explicit container restart with the same volume. A running service, discovered capability, successful preview and completed Google write are separate outcomes. This step demonstrated the first three and authorization persistence, not document creation or delivery.


M3 integration follow-up: the application now saves creation and replacement separately. Replaying a confirmed creation returns its saved Doc ID; an unknown action stops with no new request. The report's actual week identifies publication, so an old append and a new creation cannot both publish the same week. Revision checking protects against intervening edits; payload/key checking protects against changed retries. Exact body readback is recorded after confirmed replacement, and readback failures retry only a read. All 155 tests and a Railway forced preview using the validated 125-word report passed; its existing confirmed publication was protected, not republished.


## Phase 7 — December 13, 2026

An email preview is not a saved draft, and a saved draft is not a sent email. Sending a new message with the same body does not send the recorded draft. M3 now prepares exact report/link/recipient packages and records draft creation separately from sending, reusing the confirmed document and avoiding another model run. Explicit recipient correction is safe before dispatch; after an external effect may have occurred, keep its identity/state and reconcile rather than invent a new key. All 171 tests and real-report draft/send previews passed in a single bounded session; no email was delivered.


Critical send follow-up: sending the saved draft now uses its recorded ID, while the exact approved MIME content is supplied in the same drafts.send request. A request key alone cannot prevent another key from repeating the same draft, so the server also reserves account/draft identity and M3 guards logical week. Status reconciliation compares canonical payload hashes and references before accepting success; missing server history is not evidence of failure. All 145 server tests, 185 client tests and deployed forced previews passed, without any live email action.


Live pilot follow-up: the reviewed Gmail draft was created, then that same saved draft was sent once. Separate confirmed draft and send records persisted through the restoration redeploy; read-only status matched the message reference, and replay made zero HTTP requests. Gmail's accepted send is not independent proof of receipt or Doc access. All temporary permissions were restored, while the user's new maximum of five recipients was retained in server configuration and M3 validation. Future frontend entry must enforce the same 1–5 constraint.

Coordinator follow-up: a workflow's progress comes from confirmed effect checkpoints, rather than a guessed stage counter. Schema 8 pins its report/configuration/recipient identity and retains package paths. The OS releases a writer lock after a crash, while uncertain durable claims keep writes blocked. Recovering a missing package pointer reuses the saved revision; a failed body readback retries only a read. Each approval names one already-prepared action/package. All 194 tests and isolated real-W48 replay pass; no new live effect occurred. Import/analysis remain separately bounded, and unattended delivery remains unresolved.


## Phase 8 — December 13, 2026

A restored PREPARED checkpoint can lag a real write, so restoration now fences all new effects until the operator reconciles external history. Confirmed replay remains available. The source database/key/configuration bundle retained every effect row after restore, with the guard active. A crashed process releases its OS lock without deleting the lock file. Health signals remain local and content-free.

The fresh snapshot supplied 793 weekly reviews. Groq deferral was preserved, then the IDE assistant reviewed the remaining 175 with explicit separate provenance. A fresh 60-case set remains unlabeled; deterministic checks and group audits do not establish independent semantic acceptance. Five cold/cached/incremental import measurements and 793-hit analysis revalidation preserve counts/metrics with zero extra provider calls.

The approved W49 Doc was created once. Google rejected the original body-read projection; a tested two-line fix was separately approved/published/deployed, and the same Doc then read successfully. Revision-guarded filling and exact readback passed; replay made zero requests. Browser inspection showed first-page fit/private-owner access, and all temporary permissions were restored and verified. All 208 M3 tests and 145 server tests pass. Broader server restoration, independent labels and unattended authorization remain separate gates.


## Phases 9–10 — December 13, 2026

Theme share is computed from scoped eligible reviews, not generated arithmetic. Google Play W48/W49 counts are 669/793; Apple’s missing week blocks Apple and pooled comparisons. The old snapshot predates week end, so the trend is explicitly a partial imported-sample comparison. A separate 160-word validated draft preserves the selected published report.

Sentiment, journey, feedback types and request/experience groups are independent fields. Ratings are not text sentiment. Exact cues and uncertain/unknown outcomes keep the finite-rule baseline inspectable. A source-first 31-case tuning check exposed negation, requests, locale vocabulary and family-option ambiguities; preserved refinements pass that sample without claiming human acceptance. Sixty disjoint candidates remain unlabeled.

Stable candidate groups retain anonymous evidence and current/per-store historical counts. Repeated praise means distinct reviews; hypotheses are not measured conversion/retention/revenue or accepted roadmap work. All 242 tests pass, local combined/separate fields agree, and cached reruns reuse all 1,478 labels with no provider calls. No Google/email write or primary-classification change occurred.
