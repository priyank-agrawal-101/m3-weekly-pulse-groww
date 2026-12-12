# Review Data Contracts

## Status

Phase 0 contracts describe the actual public download snapshot. Typed review/provenance/run contracts, database migrations and privacy-aware import are implemented through Phase 2. See [ingestion policy](ingestion.md) for date assumptions, eligibility and per-run revisions. Source access/schema may change; keep provenance and validation explicit.

Canonical files are JSONL under `data/normalized/<snapshot-id>/`; CSV is a viewing/import convenience. See [phase0-report.md](../phase-reports/phase0-report.md) for observed dates/counts and [architecture.md](architecture.md) for the planned domain models.

## Canonical downloaded review

| Field | Type | Rule |
| --- | --- | --- |
| `review_ref` | String | 32-character local HMAC reference scoped by store; original store ID is not saved. |
| `store` | Enum | `google_play` or `app_store`. |
| `app_id` | String | `com.nextbillion.groww` or `1404871703`. |
| `storefront` | String | Requested `in` storefront; not a verified reviewer location. |
| `date` | ISO-8601 timestamp | Timezone-aware UTC; original source date semantics are in the manifest. |
| `rating` | Integer | 1–5. Rating is independent of text sentiment. |
| `title` | String | Sanitized title; empty for Google when unavailable. |
| `text` | String | Nonempty sanitized review text; canonical quote source. |
| `app_version` | String or null | Available source version; not invented. |
| `redacted` | Boolean | Indicates changes to text/title during detected-PII removal. |

No reviewer name, email, image, profile URL, raw review ID, device/account ID, developer reply, or continuation token is part of this saved contract. The local HMAC key is under `data/`, ignored by Git and created with restrictive file permissions. Back it up with private state if stable references must survive a restore.

The key's current path is `data/private/review-ref.key`. Snapshots live at `data/normalized/<snapshot-id>/`, with `google_play.jsonl`, `app_store.jsonl`, `combined.jsonl`, CSV views under `csv/`, and `manifest.json`. The existing snapshot is `2026-11-29_172943`. Download reruns create new directories and preserve the key; snapshot overwrites are rejected.

Derived analysis goes under `data/analyzed/<run-id>/`, durable workflow state under `data/state/`, and generated pulse/validation/delivery outputs under `artifacts/runs/<run-id>/`. Record snapshot and analysis versions in every run. Raw identity-bearing responses are not archived.

## Actual source mappings

| Canonical field | Google public RPC/client | Apple India customer-review feed |
| --- | --- | --- |
| Reference input, discarded after HMAC | `reviewId` | `id.label`. |
| Date | Raw epoch value from the review record, interpreted as UTC. | `updated.label`, including its supplied offset, normalized to UTC. |
| Rating | `score` | `im:rating.label`, parsed as integer. |
| Title | Unavailable in this client result. | `title.label`. |
| Text | `content` | `content.label`. |
| Version | `appVersion` / `reviewCreatedVersion`. | `im:version.label`. |
| Author for in-memory echoed-name redaction only | `userName` | `author.name.label`; never persisted. |

Google's client normally creates naive local timestamps; this downloader uses the raw epoch to avoid that ambiguity. Apple provides an updated timestamp: do not relabel it as an independently verified original posting time or infer review edit history.

## Reporting window

- Default week: last completed Monday–Sunday in `Asia/Kolkata`.
- Use `[Monday 00:00, following Monday 00:00)` and compare normalized timestamps, not string date prefixes.
- Default history: 12 weeks including the reporting week. The current download additionally retains current incomplete-week records for future reporting; filter them out for the selected completed week.
- Snapshot selection: November 16–22, 2026; historical start August 31, 2026.
- The snapshot contains 834 Google and 10 Apple reviews in the selected week. Store coverage and sampling limitations accompany every later combined comparison.

## Source manifest

`data/normalized/2026-11-29_172943/manifest.json` records product, retrieval time, history start, selected week/timezone, collection mode, privacy limitations, and per-source metadata:

- Original public product link and selected country/locale.
- Number of requests or fetched pages, observed/saved date bounds, saved count, and redacted count.
- Stop reason such as `historical_boundary_reached`, `feed_page_limit`, `source_error`, or a request/runtime limit.
- Sanitized error categories/status codes and source-specific date semantics.
- Explicit lack of store-wide completeness guarantees.
- Snapshot ID, layout version, and relative canonical/CSV file paths; the key path is recorded without key contents.

Observed minimum/maximum dates do not prove complete coverage between them. A successful bounded request, empty page, or no continuation is not proof that a source exposed every review.

## Invalid records and quality

Reject/record invalid timestamps, missing/empty text, malformed ratings, and source-contract failures. Duplicate references are consolidated within a snapshot; edited-review version history and incremental database updates belong to Phase 2 ingestion design.

Analysis eligibility and quote/action suitability are separate policies. Generic or short feedback remains eligible for sentiment unless another explicit rule applies. Record uncertain and excluded counts when the quality policy is implemented; do not hide negative or multilingual reviews by default.

The Phase 0 utility performs allowlisting, echoed-reviewer-name removal, and detectable identifier redaction. It is not a complete name/entity detector. Inspect selected evidence and expand evaluated privacy controls before publication. CSV formula-neutralization adds a leading apostrophe to certain text cells; **use JSONL text for verbatim quote validation**.

## Later contracts

Add `ThemeSet`, `ReviewAnalysis`, `WeeklyMetrics`, `EvidenceExcerpt`, `ActionIdea`, `Pulse`, `Run`, and `DeliveryAttempt` as their components are implemented. Version content/prompt/model/theme/schema/quality policy for caching and comparisons. Do not introduce a vector database or conversation-memory schema without a concrete retrieval need.
# Phase 3 contracts

`ThemeSet` stores up to five unique topic IDs, names/definitions, referenced
positive/negative examples, discovery run/model/prompt identity, historical
population, exact sampled review references/content hashes and explicit human-review
status. Its full content hash is the taxonomy version. Topic examples are model
proposals until reviewed; sampled review references are not polarity labels.

`Assignment` stores source/ref, one theme or null, classified/generic/irrelevant/
unsupported-language/unclassified outcome, descriptive language, uncalibrated
confidence and at most three evidence spans. Each span stores text/title field,
zero-based Unicode start and exclusive end, and excerpt polarity. Exact quotes
are sliced from immutable sanitized source fields; they are never model-written
paraphrases. Non-topic assignments cannot carry topic evidence. All references,
themes and spans are checked before persistence/cache reuse.

An analysis summary includes full weekly denominators, counts/shares/outcomes,
failures, source coverage, configuration/model/prompt/schema/quality versions,
usage, resource limits and cache statistics. Incomplete shares are observed lower
bounds, not complete prevalence. Model failures never disappear from denominators.
Evidence selection may enrich spans in separate versioned artifacts without changing
topic assignments. Human evaluation files carry frozen taxonomy/dataset versions,
split, reviewer, expected labels and evidence judgements; null labels cannot pass.

