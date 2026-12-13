# Weekly comparisons and Product/Growth analytics

M3 v0.10.0 implements Phases 9–10 as local supporting analysis. It reuses immutable reviews and primary assignments, preserves the five-theme taxonomy and never publishes, sends email or changes the selected pulse automatically. Text sentiment, journey stages, feedback types, request groups and positive experiences are separate fields. Default labels are conservative rules; reviewed labels can be supplied explicitly. Independent semantic acceptance remains pending.

## Generate supporting output

```sh
.venv/bin/groww-pulse --config config/phase8.local.yaml secondary-analysis \
  52289eaec08748da9a03c50ebeb7e169 \
  --previous-analysis 55ba28e7c60746f3a9667e1bf699c09e
```

The current example compares W49 with W48. JSON/Markdown and current/previous per-review labels go to a new private `data/archive/analyzed/secondary/<attempt>/` directory. Existing input, primary assignments, reports and effect histories remain intact. Saved labels are revalidated; cache identity includes source hash, primary outcome, taxonomy, classification/privacy/secondary policies and any reviewed override.

`--minimum-reviews` defaults to 20 per store/week and per theme for sentiment comparisons. This is a configurable operational floor, not a significance or confidence threshold. Missing/non-adjacent weeks, missing sources, low counts, changed taxonomy/policy/timezone/date semantics, source errors and incomplete classification/labeling make comparisons unavailable with explicit reasons. Complete sampled coverage is not assumed. Different primary analysis provenance is a visible caveat rather than proof of a product change.

W48 has 669 Google Play and 16 Apple reviews; W49 has 793 Google Play and no Apple reviews. Google Play comparisons are available with caveats. Apple and combined-store comparisons are unavailable. Theme shares use **all eligible scoped reviews**, including generic, unclassified and failed records. W48’s snapshot was retrieved before the week ended; that temporal limitation is recorded in both supporting output and the optional draft. Changes are percentage points, with both counts and denominators. They describe imported samples, not all Groww users or causal improvement.

Sentiment uses positive, neutral, negative, mixed and uncertain text labels. Ratings are never a sentiment input. Product and per-theme counts retain uncertainty; missing predictions become uncertain and expose a failure count. Per-theme sentiment shares use that theme's own denominator; low-data theme comparisons are unavailable. Negated expressions, mixed praise/complaints and objective requests retain exact cues. The finite English/Hindi/Hinglish/Tamil vocabulary is not comprehensive language understanding.

## Journey, requests and valued experiences

Journey labels are signup, KYC, funding, investing, withdrawals, cross-journey and unknown. Cross-journey requires evidence for multiple stages; generic praise is not forced into a stage. Family-account options are not interpreted as investment options. Every non-unknown journey and non-other feedback type requires an exact supporting cue.

Feedback types overlap: bug, usability issue, feature request, praise and other. The versioned request catalog covers sibling-account relationships, portfolio fields, multiple charts, indicators, live stop-loss/target controls, watchlist capacity, Hindi-language support and commodities. Candidate matches need an actual request/missing-feature cue in the same clause. Negated requests and unrelated watchlist-color requests do not become capacity requests. Unmatched explicit requests remain visible as ungrouped; clusters are candidates for merge/split review, not accepted roadmap demand.

Positive-experience groups cover navigation, transfers, performance, support and account setup. Repeated praise means at least two distinct current-week reviews, not multiple cues in one review. A negated experience cannot become praise merely because another clause is positive. Group outputs include weekly/per-store counts, theme/journey distributions, anonymous references and complete source excerpts where safe. Historical cross-store recurrence is unavailable when source composition differs; per-store comparisons remain explicit. Current praise is never replaced by historical evidence.

Opportunities are hypotheses for further testing. Reviews do not measure conversion, churn, retention or revenue, do not imply accepted actions, and do not grant marketing testimonial permission.

## Reviewed labels and evaluation

`--reviewed-labels FILE` accepts a strict versioned envelope with `version`, `policy_version`, `theme_hash`, an identified `reviewer`, declared `review_kind` (`human`/`assistant`) and a list of `SecondaryLabel` records. Each record carries store/ref/source hash, sentiment, journey, overlapping feedback types, catalog request/experience IDs and exact field/start/end/text/kind cues. Wrong source/taxonomy/policy, duplicate labels, unknown groups or missing support are rejected. Review metadata alone is not independent human acceptance.

```sh
.venv/bin/groww-pulse --config config/phase8.local.yaml secondary-eval-candidates \
  ANALYSIS_ID NEW_DATASET.json --size 60 --exclude-dataset TUNING_DATASET.json
.venv/bin/groww-pulse --config config/phase8.local.yaml evaluate-secondary \
  REVIEWED_DATASET.json LABEL_DIRECTORY/labels.jsonl --output NEW_RESULT.json
```

Candidate labels begin null. Label sentiment from text, preserve mixed/negated qualifiers, mark unclear sentiment/stages uncertain/unknown, distinguish malfunction from desired functionality, inspect cluster merges/splits and score evidence context separately. Keep source records, thresholds and expected labels fixed. Initial explicit gates are 20 reviewed cases, at least 85% exact accuracy for each field, at least 90% evidence acceptance and 100% source/cue validity. These are local starting gates, not established industry thresholds. `--baseline PASSING_RESULT.json` requires identical truth/version/taxonomy/review kind and no score regression. Assistant reviews never become human acceptance.

The 31-case source-first assistant sample is **tuning**, with preserved before/after results. After refinements it scores 96.8% sentiment/feedback and 100% journey/request/experience/source checks. Sixty fresh candidates exclude those 31 references and remain `NEEDS_HUMAN_LABELS`. Do not present the tuning score as held-out accuracy.

## Optional pulse trend and performance

```sh
.venv/bin/groww-pulse --config config/phase8.local.yaml trend-pulse \
  data/analyzed/current-pulse --previous-analysis PREVIOUS_ANALYSIS_ID
```

This prepares a separate validated local draft with one supported scoped comparison. It preserves quotes, actions and the positive section, checks the 250-word/privacy limits, and declines an unavailable/oversized result. W49's example is 160 words, including the earlier-snapshot caveat. Its published 132-word source, Google Doc and current navigation remain unchanged. Promotion is explicit, and existing weekly effect guards still prevent silently republishing altered content.

`scripts/benchmark_secondary.py` records local combined/separate-pass timing, source corpus identity, runtime and field equality. The combined path includes source/contract validation; the separate path only computes labels, so their timings are not equivalent workloads or an LLM comparison. No combined-model optimization is enabled. The measured 1,478-review fields match across both paths, and an unchanged pipeline rerun revalidates all cached labels with zero model calls.
