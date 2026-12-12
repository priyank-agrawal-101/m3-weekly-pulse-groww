# Phase 3 — Theme analysis, metrics and evidence

**Latest user-directed update:** 40 cases are fully annotated (14 partial user
reviews plus 26 remaining assistant reviews), with originals/provenance preserved.
The new five-theme v2 taxonomy adds Feature Requests and broadens account/support
coverage. The 40 cases are now refinement data, not held-out validation. A fresh
20-case validation set is ready. V1 counts are not v2 results; reclassification
and independent validation remain next. Current source checks pass 54 tests,
lint, formatting, strict types, secret checks and package build. No new provider
calls were made for this update. See [v2 review](../docs/taxonomy-v2-review.md).

Software implemented December 12, 2026 in application version 0.3.0 and SQLite
schema 3. **All 685 weekly classifications are complete. Phase acceptance remains
pending actual human evaluation and broader performance checks.**

## Implementation

The user selected Groq `openai/gpt-oss-120b`. The standard-library HTTPS adapter
uses verified TLS, refused redirects, bounded response sizes, strict JSON schema,
safe error codes, low configured reasoning effort, shared token/call/time/cost
reservations, bounded retries respecting `Retry-After`, and configurable request
pacing. Only model commands read the private `.env`; exported variables win.
No SDK dependency was added and runtime dependencies remain unchanged.

Historical-only round-robin sampling records source references and content hashes.
The frozen taxonomy hash covers definitions, examples and provenance. Classification
assigns one primary topic or explicit generic/irrelevant/unsupported/unclassified
outcomes. Exact known generic flags can route without a model call; these policy
decisions use unknown language and confidence 1, not a claimed model probability.
Specific short, negative, English, Hindi and Hinglish feedback remains eligible.

All weekly counts/shares/ranks come from code using all eligible weekly reviews.
Failures remain in denominators; incomplete shares/ranks are explicitly partial.
Source coverage stays incomplete. Evidence uses exact Unicode character spans
with source-reference, bounds, redaction and residual-privacy checks. Six-word
preferences affect evidence ordering only. A separate bounded `select-evidence`
pass enriches spans without changing authoritative topic assignments or counts;
ratings guide retrieval, never infer excerpt polarity.

Schema 3 persists per-attempt assignments, summaries and cache entries. Cache
reuse includes full sanitized review content, taxonomy/provider/model/reasoning,
prompt/schema/privacy/quality versions and revalidates every span. Batches commit
independently. Reruns retain previous attempts and retry failures. Interrupted
attempts can retain `IN_PROGRESS`; this is not a success. Recovery backup before
the real migration is `data/private/phase3-before-migration.sqlite3`.

The CLI exposes `discover-themes`, `analyze`, `select-evidence`, `eval-candidates`
and `evaluate --baseline`. Evaluation rejects unreviewed/insufficient labels,
split overlap, mismatched taxonomies, missing predictions and invalid spans;
it scores topic/outcome, language groups, positive evidence and human evidence
acceptance. Passing baseline comparisons reject any measured regression.

## Live findings

The existing Phase 2 import supplies 685 eligible reviews for November 23–29,
2026. The snapshot remains November 29 and has no November 29 source coverage;
this is not a current December report.

An initial 100-review discovery request exceeded the account's request allowance.
Twenty historical reviews with low reasoning effort and 4,000 output-token room
produced five themes in one successful call: 1,973 input tokens, 1,044 output
tokens, approximately 3.16 seconds. A generic positive-experience theme overlapped
usability; the assistant refined the proposal into four concrete topics and retained
both source/refined files. The refined hash is
`9dddc96a8885d890e625d22e7a3b881d138fef25c7fc7076bcba0cc550aa1a8d`.
The taxonomy is explicitly not marked human-reviewed.

Topics: app performance/reliability; pricing/charges; usability/onboarding;
payments/transaction verification. The limited discovery sample and possible
missing topic coverage require review before accepting the taxonomy.

The first refined weekly attempt processed 136 of 685 reviews, retaining 549
failures (16 HTTP-400 and 533 budget exhaustion). It took approximately 290 seconds,
made 43 requests including failed attempts, and recorded 23,806 input/15,669 output
tokens plus conservative unknown-usage reservations. Its incomplete output is
`data/analyzed/73ce79c4f87144ddb6c165861239aa6a/`. These counts do not establish
complete weekly topic prevalence. The subsequent attempt uses saved valid results,
known generic routing and larger bounded batches; its outcome is recorded below
when finalized.

Groq's account-specific live rejection confirmed an **8,000 TPM** limit, distinct
from the developer-plan quotas in its public model catalog. Public pricing checked
December 12 at <https://console.groq.com/docs/models>: USD **0.33 input / 0.71
output per million tokens**. The local profile has a USD 2 estimated cap. Price
estimates assume full list rates without cache discounts; unknown charged usage
consumes conservative reservations. Preflight diagnostic calls are separate from
the successful discovery/analysis usage totals.

Forty real sanitized weekly evaluation candidates were exported to
`data/analyzed/evaluation-candidates-phase3.json` with null labels and
`human_reviewed: false`. They are not ground truth or a passing model evaluation.

## Engineering verification

52 tests pass, covering references, exact spans, short/Hindi feedback, deterministic
metrics, generic routing, cache reuse/edits, incomplete/resumed batches, concurrent
budget reservations, unknown usage, provider JSON/usage, credential precedence,
baseline regression, evidence selection and backup/restore of schema-3 tables.
Ruff formatting/lint and strict mypy pass. Package build and installed-wheel checks
include packaged prompts. Dependency consistency and the secret heuristic pass.
Tests use synthetic model responses and cannot establish semantic model accuracy.

## Remaining phase exit checks

### Final local handoff

Completed analysis `a667797b11fa46dc8007adaf3b62c567` has 685 processed records,
zero failures: 82 classified, 578 generic, 22 unclassified, 2 irrelevant and 1
unsupported-language record. Topic counts are usability/onboarding 26, performance
25, pricing 21 and payments 10. Stored assignments independently reproduce them.

Reruns reused all 685 records with zero model calls. A subsequent source-boundary
check discarded 44 partial-word quote spans without changing any topic count or
making a model call (`c4511cd2087346628df0d8e90ebae6f9`).

The frozen review bundle at `data/analyzed/phase3-review-bundle/` contains all 685
unchanged classifications and 40 validated saved spans, including 15 model-labeled
positive spans. Its manifest records the saved evidence sources and method. This
is a composite review artifact, not a claim that all supplemental evidence calls
succeeded. Additional requests were deferred when the provider requested waits
beyond the configured allowance. No further API attempts are running.

The real pre-migration Phase 2 backup was restored and migrated to schema 3 with
all 685 weekly reviews intact and SQLite integrity verified. The private target is
`data/private/phase3-restored-verification.sqlite3`.

Human instructions are in `docs/human-review.md`; the readable 40-case view is
`data/analyzed/phase3-review-bundle/human-review-40.md`. Expected labels remain
unreviewed. Software checks do not establish semantic accuracy. The old
`evaluation-result-phase3.json` records `NEEDS_HUMAN_LABELS`.

Finish and inspect the real weekly analysis/evidence, review/freeze the taxonomy,
label the held-out evaluation set and score a baseline with explicit thresholds.
Compare equivalent cold/cached/incremental runs without quality regression before
confirming budgets/performance targets. Privacy is still pattern-based and requires
evidence review. CI awaits Git repository setup. Pulse generation is Phase 4;
agent work and Google Docs/Gmail remain later phases.
