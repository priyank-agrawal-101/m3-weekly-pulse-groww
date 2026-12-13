# Phase 8 — Reliability, recovery and evaluation foundation

December 13, 2026 · M3 **0.8.0**, schema **9**. Local engineering/recovery/monitoring work is implemented and verified. The separately approved new-week Docs live pilot passed. Independent human quality acceptance, production inference targets and full server-volume restoration remain unresolved; this report does not mark those gates accepted.

## Implemented defects and recovery

- Schema-8 restore previously omitted validation of `weekly_workflows`. A malformed backup now fails before creating a destination.
- A stale PREPARED backup could predate an external action. Restored databases now retain all records and block new preparation/claims until explicit external-reconciliation acknowledgement. Confirmed replays/reads remain available; unknown effects are never retried automatically.
- A real new-Doc body read failed with Google's `INVALID_ARGUMENT`. The approved two-line server fix removed an optional body-read projection and updated its request test. All 145 server tests, type/build and lint of changed files passed; the initial restricted test attempt could not bind loopback sockets, and the bounded local-network rerun passed. The unrelated existing full-server lint check has three unused-parameter findings in `tests/unit/send-draft.test.ts`; those files were not changed by this fix. Approved commit [`0ce5bbc`](https://github.com/priyank-agrawal-101/google-workspace-mcp/commit/0ce5bbcbf288239949f498a0ecb398c41e3c2943) deployed to the existing Railway service, then real body read succeeded.

Fourteen new checks cover malformed workflow backups, stale pre-dispatch restoration, recovery fencing/acknowledgement, safe health signals, process-crash lock release, short/multilingual/mixed feedback preservation and uncertain identifiers. The existing 194 checks include write timeouts, atomic claims, concurrent keys, restored uncertainty, zero-request replay, revision conflicts, missing/mismatched status, budget enforcement and source-span/context constraints. All **208 M3 tests** pass; lint/format, strict mypy, dependency consistency, package build, secret heuristic and whitespace checks pass.

## Real workload and review provenance

A bounded six-page Google Play refresh saved 3,000 sanitized reviews; Apple returned an empty feed with no reported source error. The November 30–December 6 window contains **793 eligible reviews**. All source coverage remains sampled/incomplete. Earlier W48 inputs, reports, append and saved-email history were preserved.

Two bounded Groq attempts used seven total calls, 10,656 reported input tokens, 10,724 reported output tokens, and 87,971 reserved tokens for unknown failed usage; configured-list-price estimated spend was **USD 0.05232095** across attempts. Four transport failures/provider deferrals limited completion to 618 saved assignments. Those include deterministic generic routing, not 618 separate Groq predictions. A source-first review by this assistant completed the 175 deferred cases and replayed the combined decisions under a distinct IDE-assistant provider/cache identity. No new provider call occurred during that review or report generation. This is neither independent human acceptance nor a fully live-Groq run.

Final analysis accounts for 793/793: 120 classified, 635 generic, 34 irrelevant and four unclassified. Theme counts are 37 usability/support, 31 reliability, 23 feature requests, 19 pricing and ten payments. The final 132-word pulse contains three exact quotes, a supported positive section and three evidence-backed actions; metrics, source spans, privacy, coverage and word count pass.

## Expanded evaluation and performance

A fresh 60-case sanitized candidate set was exported with null labels. It remains `NEEDS_HUMAN_LABELS`; no threshold was lowered or fake reviewer added. A source/length/script/language coverage audit accounts for all 793 cases: 621 short and 172 long; 654 ASCII, 129 non-ASCII and ten Devanagari. Specific short and Hindi evidence are retained. The audit records outcomes and positive/negative evidence by group. These descriptive distributions do not establish fairness or semantic accuracy; English report quotes do not remove other languages from metrics. Classification/taxonomy/privacy policies were not silently changed to optimize timing.

Five real-snapshot import runs on disposable databases measured medians of **58.4 ms cold**, **6.4 ms cached**, and **57.0 ms incremental**. Cached counts matched and one benchmark-only duplicate-text addition increased the weekly count by exactly one. The original snapshot was not changed. This measures import, not live inference or production tail latency. A real unchanged analysis rerun revalidated **793 cache hits**, produced identical metrics in **80.6 ms** and made zero model calls. Raw timings/profiles remain in private evidence; no unmeasured 1,000-review throughput/cost guarantee is claimed.

## Recovery, monitoring and live Docs

A private recovery bundle contains the actual database, reference key, configuration and integrity hashes. A restored copy preserved every Doc publication/effect, draft, send and workflow row and was fenced from writes. The source database was backed up before schema migration. This does not restore Railway's encrypted credentials/volume or prove long-term OAuth refresh. The operator guide defines retention without deleting evidence/effect history, compatible rollback, acknowledgement, expected statuses and local ownership.

`health` reports local freshness, missing source weeks, incomplete analysis, budget/runtime/cost limits and uncertain effects with no review/recipient/credential content and no HTTP/model calls. Current status is `HEALTH_WITH_WARNINGS` solely for incomplete coverage and the empty Apple week. Google access is separately verified through MCP; no external alert/scheduler was added.

The user approved the exact W49 content, temporary Docs-only permissions and the tested server fix. Creation returned `DOC_CREATE_CONFIRMED` (five requests); revision preparation passed after the server fix (five requests); filling/readback returned `DOC_UPDATE_CONFIRMED`, `body_verified=true` (seven requests). Confirmed replacement replay used **zero requests**. Restored settings are `DRY_RUN=true`, Docs create/replace off, bearer scope `mcp:read`, and empty temporary title allowlist; Gmail/append/provisioning remained off. Post-restoration read-only verification passed (five requests), with all five write gates off and Google authorization validated. No W49 Gmail draft/email was created or sent. The Doc is private to its owner; additional recipient access remains unverified.

## Acceptance and next dependency

Implemented/verified: documented defects, local recovery without blind duplicate writes, process-lock cleanup, actual cached correctness/performance, monitoring, operator/retention/rollback guidance and approved new-week Docs publication. Pending: independent semantic labels/quality thresholds, production inference targets, full server `/data` restore, recipient access and unattended-delivery authorization. Phase 9 comparisons/sentiment should retain these limitations and add its own evaluation before claiming product acceptance.
