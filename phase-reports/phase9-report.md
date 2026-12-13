# Phase 9 — Weekly comparisons and sentiment

December 13, 2026 · M3 v0.10.0, secondary policy `secondary-1.2`, unchanged client schema 9. Software and real local outputs are implemented/verified. Comparisons and semantic labels remain provisional; independent acceptance is not claimed.

The coordinator reuses 685 W48 and 793 W49 reviews/primary assignments with the same five-theme taxonomy and `classification-3` policy. It computes scoped counts, eligible-review shares, percentage-point changes, overall/per-theme text sentiment and unavailable reasons. Star ratings do not determine sentiment. Exact cue/source contracts, reviewed-label import, versioned caching and a fixed evaluation runner are implemented.

| Google Play theme | W48 count / 669 | W49 count / 793 | Change, percentage points |
| --- | ---: | ---: | ---: |
| Usability/onboarding/support | 62 | 37 | −4.60 |
| Reliability | 33 | 31 | −1.02 |
| Feature requests | 28 | 23 | −1.28 |
| Pricing | 15 | 19 | +0.15 |
| Payments | 9 | 10 | −0.08 |

These are topic mentions including praise, not complaint-only counts or causal changes. Google Play comparison is `AVAILABLE_WITH_CAVEATS`; Apple and combined-store comparisons are `UNAVAILABLE` because W49 has no Apple reviews (W48 had 16). The default operational floor is 20 per store/week and per-theme sentiment comparison; it is configurable and not a significance threshold. Policy/taxonomy/coverage/date/source failures and missing predictions block unsupported trends. Primary analysis provenance differs and remains disclosed. The W48 snapshot also predates week end, so this is explicitly an imported partial-sample comparison, not a closed-week product trend.

W49 text-sentiment counts are 558 positive, five neutral, 55 negative, 12 mixed and 163 uncertain, denominator 793. For Google Play W48 the corresponding counts are 468/2/36/6/157, denominator 669. These are conservative rule labels, not population satisfaction estimates. Every theme has its own sentiment denominator, and low-data theme sentiment comparisons are unavailable. Irrelevant records stay in the denominator as uncertain; generic praise remains analyzable.

A separate **160-word local trend draft** retains the original three quotes, three actions and positive section. It adds the verified Google Play usability/support count/share comparison. The selected 132-word W49 pulse, published Doc, report index and external effects are preserved; no promotion or Google/email write occurred.

The 31-case source-first assistant tuning check initially failed (64.5% sentiment and 58.1% feedback exact accuracy). General negation/request/multilingual refinements raise both to 96.8%, with 100% journey/request/experience/source checks on the same source judgments. The before/after evidence is retained. This is tuning by the implementing assistant, not held-out or human acceptance. A disjoint 60-case evaluation set remains `NEEDS_HUMAN_LABELS`; its output cannot pass unlabeled cases. Fixed-truth baseline comparison rejects score regression or changed truth.

Engineering checks cover exact percentage arithmetic with differing denominators, per-store availability, policy/timezone/date/source changes, incomplete classifications, missing/duplicate labels, rating independence, negation/mixed/multilingual text, source/cue rejection and baseline regression. See the shared [Phase 10 report](phase10-report.md) for full test count and benchmark. The [operator guide](../docs/secondary-analytics.md) documents commands, contracts and limits.
