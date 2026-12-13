# Phase 3 model evaluation

Phase 3 implementation uses Groq `openai/gpt-oss-120b`, selected by the user.
Access, strict schema support, quality, latency and cost require live verification.
Synthetic response tests check software behavior only; they are not semantic scores.

## Taxonomy and evidence review

Discovery proposes one to five topics from a reproducible historical-only sample.
It samples round-robin by store, rating, word-length band and script band. Script
bands are not language detection. Review references and full-content hashes record
the sample. This sample cannot establish weekly topic prevalence.

Inspect definitions, overlaps, and the referenced positive/negative examples using
the discovery run's immutable review records. A missing polarity is acceptable when
the sample does not support it. Set `human_reviewed: true` only after an analyst
has actually reviewed the taxonomy. Approval is audit metadata and preserves the
theme identity/cache; changes to definitions/examples/provenance change the hash.
Freeze the reviewed topic definitions before classification and evaluation.

Weekly classification retains specific short feedback and interpretable English,
Hindi, Hinglish and other languages. No eight-word or English-only gate exists.
Generic, irrelevant, unsupported-language and uncertain outcomes are explicit.
Every eligible weekly review contributes to the denominator, including failed
records. Generic evidence heuristics and six-word quote preferences do not change
classification counts. Confidence values are model estimates, not calibrated.

## Fixed human-reviewed set

Export 40 actual sanitized weekly candidates with `eval-candidates`. They have no
invented labels and start with `human_reviewed: false`. Keep this dataset fixed
and versioned in private runtime storage, with the frozen theme hash. Use separate
references marked `split: tuning` for prompt development; evaluation rejects
duplicate references across splits. Never tune on the held-out evaluation labels.

Each evaluation case requires an actual reviewer identifier, primary topic or null,
outcome, descriptive language, whether specific positive evidence is available,
and an analyst judgement of the predicted spans' specificity/context. Record
ambiguities and disagreements in notes. Include short, generic, negative,
positive, mixed, Hindi/Hinglish and longer reviews. Review ambiguous cases with a
second analyst where possible. Do not reinterpret reviewer rating as topic or
excerpt polarity. A changed input revision requires new predictions and dataset
versioning.

Initial proposed acceptance thresholds (not validated industry standards): at
least 20 held-out reviewed cases, topic-and-outcome accuracy >=85%, language
accuracy >=80% overall and within each represented language group, positive
evidence recall >=80%, analyst evidence acceptance >=90%, and 100% reference/span
validity with no missing predictions. Include positive cases; absence of positive
cases cannot pass the positive-evidence gate. Review language sample sizes before
generalizing scores. Thresholds are explicit dataset fields and should be frozen
before comparing configurations, rather than adjusted to pass a candidate.

`evaluate` outputs scores, group sizes, thresholds and failure details, returns
exit code 3 on a failed/incomplete gate, and refuses to score unreviewed candidates
as passing. Record baseline output next to the private dataset. For model/prompt
optimizations compare identical held-out inputs and thresholds; require every gate
to pass and investigate any score regression before accepting the change.
Use `evaluate --baseline PREVIOUS_RESULT.json` to require no regression on any
recorded scalar score or represented language group, with matching taxonomy and
dataset versions. Preserve the baseline and use fresh output filenames.

## Measurement and remaining verification

Discovery and analysis record actual provider token usage, calls, failed-request
reservations, estimated spend (only with configured verified prices), cache hits,
batch/concurrency limits and elapsed time. Cost estimates use full list prices,
without assuming cache discounts. UTF-8 byte counts plus schema and an allowance
are a conservative admission estimate, not a tokenizer or observed token count.

Measure cold weekly classification, an identical cached rerun and an incremental
run with explicitly edited/new inputs separately. Classify all eligible weekly
reviews; only discovery samples historical records. Do not claim the entire
historical population has been classified. A new taxonomy needs reclassification.
Compare multiple equivalent runs before asserting median/tail performance. No
live baseline or human-reviewed semantic score has been established yet.


## Phase 5 acceptance

The 685-review IDE replay uses actual read-only tools and matches the Phase 4 content hash with structural validation passing. This is mechanics/consistency validation, not independent model-quality evaluation. Live inference, a fresh independent evaluation set and semantic action/quote/positive-balance review remain pending. Corrected twenty-case labels are tuning. See [Phase 5 report](../phase-reports/phase5-report.md).

## Phase 8 evaluation foundation

A new 60-case sanitized W49 candidate set is at `data/archive/analyzed/phase8-candidates-2026-12-13.json`; labels remain null and status is `NEEDS_HUMAN_LABELS`. Keep it fixed and separate from tuning. The assistant's 175 source-first deferred classifications and saved Groq/policy decisions are predictions, not independent labels. No reviewer identity or acceptance flag was fabricated and no threshold was lowered. Classification, taxonomy and privacy policy versions remain unchanged.

`phase8-coverage-audit.json` accounts for every one of the 793 reviews and records outcomes/evidence across script, language and length bands. There are 621 short and 172 long reviews; specific short feedback, Devanagari and other-language records remain in analysis. Group distributions alone cannot demonstrate equal semantic accuracy or fairness. The English report quotes preserve readable exact context, while other-language reviews remain in metrics. Independent labeling should specifically inspect generic/non-topic routing, short positive/negative evidence, mixed qualifiers and missing-topic ambiguity.

Fourteen additional software cases cover uncertain identifiers, specific Hindi/Hinglish/mixed text preservation, malformed/stale backup recovery, local health privacy and OS-lock crash release. Existing source/quote/action/budget/prompt-injection cases remain. All 208 tests pass; those results measure deterministic behavior. The 132-word W49 report passes exact source, metrics, action-reference, privacy and coverage checks and has been written/read back through Google Docs. Its semantic review is AI-assisted, not independent human acceptance. See [Phase 8](../phase-reports/phase8-report.md).


## Phases 9–10 secondary evaluation

`SecondaryEvaluation` freezes source reviews, taxonomy, secondary policy and expected sentiment/journey/overlapping feedback/request/experience labels. Candidate values start null; `evaluate-secondary` refuses unreviewed candidates and checks exact source/cues. Initial gates are 20 reviewed cases, 85% per-field exact accuracy, 90% evidence acceptance and 100% source/cue validity. These are local starting thresholds, not population promises. Passing-result baseline comparison requires the same truth/version/taxonomy/review kind and no score regression.

The 31 source-first assistant cases are tuning. Preserved initial results failed at 64.5% sentiment and 58.1% feedback; grammar/context refinements score 96.8% for both and 100% for journey/request/experience/source checks on the same judgments. This is not independent or held-out accuracy. Sixty new candidates exclude all 31 tuning references and remain `NEEDS_HUMAN_LABELS`. Review request-vocabulary coverage, ambiguous stages, multilingual/neutral/mixed tone and experience qualifiers before accepting product insights. See [secondary analytics](secondary-analytics.md) and the Phase 9/10 reports.
