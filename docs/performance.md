# Workload, Quality, and Performance Objectives

## Phase 0 baseline

The downloaded snapshot contains 12,701 reviews: 12,201 Google and 500 Apple. The selected completed week has 844 reviews, so a **1,000-review weekly benchmark** is a practical initial target. Use the actual sanitized data when permitted for evaluation; preserve storefront, time, language, and generic-versus-specific feedback variation.

| Observed text length | Google | Apple |
| --- | --- | --- |
| Median words | 2 | 5 |
| 95th percentile words | 30 | 57 |
| Maximum words | 116 | 249 |

These are word counts, **not model tokens**. Actual tokenization depends on model and language. The short-review distribution makes quality filtering particularly important: short praise must not disappear from sentiment, while generic text should not manufacture actionable recommendations.

No LLM benchmark, token usage, inference cost, classification score, or agent latency has been measured yet. Probe/network download timings are not model/application performance measurements.

## Workload profiles

| Profile | Input and intent |
| --- | --- |
| Small | 100 representative sanitized reviews for contract and prompt iteration. |
| Weekly | Approximately 1,000 current-week reviews, with frozen themes/history and exact metrics. |
| Cold history | The current 12,701-review snapshot, analyzed once in bounded batches. This is a distinct higher-cost run. |
| Cached rerun | Same content/theme/prompt/model/schema/policy versions; revalidate and reuse compatible results. |
| Incremental | Up to 100 new/edited records plus reused compatible historical analysis. |
| Long/multilingual cases | A clearly labeled additional evaluated sample when actual cases exist; do not claim synthetic examples are Groww quotes. |

Compare equivalent workloads and state how many runs were measured. Record model/runtime/hardware, input lengths, context/output tokens, source scope, batch/concurrency settings, retries, cache hits, and quality results. Do not infer reliable tail latency from one or two runs.

## Provisional numeric objectives — confirm in Phase 3

These are **starting proposals**, not measured promises or production settings. Adjust them from tokenization/quality/cost benchmarks, document changes, and set enforced limits before live delivery.

| Objective | Initial proposal | Qualification |
| --- | --- | --- |
| Weekly analysis/pulse time | At most 5 minutes for the 1,000-review profile. | Network/provider conditions and actual schema/quality workload remain unmeasured. |
| Unchanged local preview | At most 30 seconds, ideally zero model calls when a validated unchanged pulse can be reused. | Excludes external publication and cannot bypass freshness/validation. |
| Weekly model requests | At most 60 including classification, composition, evidence checks, and repairs. | Batches must remain within model context/output limits. Cold history has a separate budget. |
| Weekly tokens | Initial combined input/output allowance of 300,000 tokens for the 1,000-review profile. | Count actual model usage; reserve output/concurrent capacity and label estimates. Long/multilingual data may require a different verified profile. |
| Weekly inference spend | Proposed USD 2 maximum estimate per 1,000-review run. | Not a quote or observed cost; price/model access must be verified before configuring it. |
| Classification concurrency | Begin at 2 independent calls, increase only from rate-limit/latency and quality measurements. | Publication/draft/send remain sequential under one logical-week writer. |
| Repairs | At most 2 structured-output repairs initially. | No relaxation of evidence/privacy gates on exhaustion. |

Do not apply the weekly budget blindly to the cold historical import. Preflight that workload with the selected tokenizer/pricing and a separate explicit cap; stop/checkpoint rather than silently analyze only a fraction and present complete metrics.

## Non-negotiable correctness gates

- Every publication passes reference/quote-span, calculated-metric, required-section, privacy, and 250-word checks.
- No detected PII is accepted in prompts/public artifacts; uncertainty remains explicit because automated detection is imperfect.
- No invalid quote or unsupported metric is repaired by inventing evidence.
- Unclassified/excluded/failed coverage is visible; evidence-only filtering leaves analytical denominators unchanged.
- Budget exhaustion and unknown external outcomes remain explicit statuses, not reported success.
- No automatic duplicate send or blind retry after an ambiguous send.

## AI evaluation targets to refine

Build a fixed human-reviewed evaluation set separately from prompt-tuning examples. Record label disagreements and a rubric before setting quantitative acceptance thresholds for themes, sentiment, recommendation relevance, balance, and uncertainty. Proposed initial labels are not validated ground truth merely because a model supplied them.

Later model/prompt/routing optimizations must meet the same thresholds and compare against the saved baseline. Keep exact quote fidelity and deterministic correctness as hard gates; evaluate semantic relevance and action usefulness with human labels/rubrics.

## Optimization sequence

1. Establish correct validated output and actual token/latency/cost baseline.
2. Reuse version-compatible classifications and aggregates; avoid resending the whole history.
3. Size batches using input and expected output tokens; retain explicit long-text handling.
4. Keep tool responses compact with exact evidence spans; do not generate Docs/email content twice.
5. Profile independent stages, then tune bounded concurrency, connection reuse, prompt caching where supported, and evaluated smaller-model routing.
6. Repeat quality and workload benchmarks after each meaningful change. Never trade evidence coverage or privacy for an apparently faster run.


## Phase 5 local replay measurement

The same 685-review baseline is reproduced with five decisions, six tools and five returned records; provider calls/tokens are zero. Conservative reservations are about 70,000 tokens across repeated schemas/context and are not billed usage. Loop timing is milliseconds locally, excluding retrieval initialization and live inference. No live model latency/cost or quality superiority is claimed. The persisted run has `baseline-comparison.json`.

## Phase 8 — December 13, 2026

The bounded fresh snapshot has 3,000 Google Play reviews and no returned Apple reviews. Import selects 793 current-week and 2,303 contextual usable records. Five disposable-state measurements produced median import times of 58.4 ms cold, 6.4 ms cached and 57.0 ms incremental; cached counts match and one benchmark-only addition increases the weekly count by exactly one. This is local ingestion, not inference; no tail latency claim is made.

The two paced/deferred Groq attempts took approximately 11 and 140 seconds and reported seven calls, 10,656 input tokens, 10,724 output tokens, 87,971 reserved tokens for unknown usage and USD 0.05232095 estimated list-price cost. They stopped short of full classification. The IDE source-first review completed 175 deferred cases using saved decisions under a distinct provider/cache identity; it is not measured live inference or independent semantic acceptance. A real unchanged full-analysis rerun validates 793 cached assignments in 80.6 ms with identical metrics and zero provider calls. The proposed unchanged-local 30-second target is satisfied on this measured workload. The 1,000-review live model/quality targets remain unaccepted.

The live Docs pilot used five requests for creation, five for successful revision preparation after the read fix and seven for replacement/body readback. Saved confirmed replacement replay uses zero requests. Post-restoration verification uses five read-only requests. These are separate from model/ingestion timings. See [Phase 8](../phase-reports/phase8-report.md) and `scripts/benchmark_local.py` for reproducible scope and limits.
