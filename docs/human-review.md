# Phase 3 human review and next steps

**Current workflow:** the original 40 cases were completed through delegated
assistant review and are now the taxonomy-v2 refinement set. See
[taxonomy-v2-review.md](taxonomy-v2-review.md) for current files and next steps.
The instructions below describe the earlier v1 review workflow; new independent
validation uses `data/analyzed/evaluation-candidates-taxonomy-v2.json`.

All 685 eligible reviews for November 23–29 have completed classifications. Human
review establishes whether the topics, language labels and selected evidence are
useful and accurate. It is separate from the passing software tests. Reviewing
files and running `evaluate` are local operations with no Groq calls.

## 1. Review and approve the taxonomy

Open `data/analyzed/themes-phase3-refined.json`. Review the four topic definitions:

| Exact ID | Scope |
| --- | --- |
| `app_performance_issues` | Speed, crashes, glitches, loading, live-data reliability. |
| `pricing_and_extra_charges` | Fees, transaction charges and pricing feedback. |
| `usability_and_user_onboarding` | Navigation, interface, learning and onboarding. |
| `payment_upi_and_verification_issues` | Deposits, withdrawals, UPI and transaction verification. |

Topics should accept specific praise and complaints, be distinguishable, and leave
unclear/out-of-scope feedback unclassified. Record a missing important topic, such
as customer support, rather than forcing it into a weak match. If definitions need
changes, keep `human_reviewed: false` and discuss them before labeling against a
new version. Changed definitions require updated classifications and evaluation
taxonomy identity. If you approve the existing definitions, set the top-level
`human_reviewed` to `true`. Approval alone preserves the theme hash and cache.

## 2. Label the original review independently

Open `data/analyzed/evaluation-candidates-phase3.json`. Keep each `review` object,
`review_ref`, `store`, `split`, `theme_hash` and acceptance thresholds unchanged.
There are 40 cases with `split: evaluation`; all 40 need completed labels. The
minimum of 20 is a minimum dataset size, not permission to leave half of this
40-case dataset unlabeled.

Read title and body before looking at predictions. Fill:

| Field | Value to enter |
| --- | --- |
| `expected_outcome` | `classified`, `generic`, `irrelevant`, `unsupported_language` or `unclassified`. |
| `expected_theme_id` | One exact topic ID for `classified`; JSON `null` otherwise. |
| `expected_language` | `English`, `Hindi`, `Hinglish`, `mixed`, another identifiable language, or `unknown`. |
| `positive_evidence_expected` | `true` if the review supports a specific positive experience; otherwise `false`. |
| `reviewer` | Your initials or another nonempty reviewer identifier. |
| `notes` | Brief rationale, ambiguity, missing topic, or disagreement. |
| `evidence_acceptable` | Fill after checking the saved evidence in step 3. |
| `human_reviewed` | Set to `true` after the case's labels and evidence judgment are complete. |

Outcome rules: specific feedback gets a topic, including useful short feedback.
Generic praise/complaints without a topic are `generic`. Advertising/unrelated
content is `irrelevant`. Use `unsupported_language` when language cannot reliably
be interpreted, and `unclassified` when a meaningful topic remains uncertain or
the taxonomy does not cover it. Missing-topic feedback is still valuable; note it.

Label language from the review itself. Use Hindi for Devanagari Hindi and Hinglish
for Roman Hindi or English/Hindi mixtures consistently. Emoji-only or genuinely
ambiguous text can be `unknown`. Do not copy a model's `unknown` when English is
clear; that should count as an evaluation failure to fix.

Positive evidence is separate from rating and topic. “Deposits arrive instantly”
supports a specific positive experience. “Good app” is generic praise. “Easy to use,
but withdrawals fail” contains a specific positive experience despite a complaint.
Preserve qualifications and mixed context.

Illustrative metadata for the synthetic sentence “Withdrawal pending for three
days”, assuming its saved negative quote is correct:

```json
{
  "human_reviewed": true,
  "reviewer": "PA",
  "expected_theme_id": "payment_upi_and_verification_issues",
  "expected_outcome": "classified",
  "expected_language": "English",
  "positive_evidence_expected": false,
  "evidence_acceptable": true,
  "notes": "Withdrawal delay is the primary issue; the quote preserves it."
}
```

Use actual review judgments for each case. JSON booleans are unquoted `true` and
`false`; absent topics use `null`. After labeling, change the dataset `version`
from `candidate-1` to `human-v1` and freeze its reviews, expected labels and thresholds.

## 3. Review saved predictions and quotes

Open `data/analyzed/phase3-review-bundle/human-review-40.md`. Cases are in the same
order and identified by store/ref. It contains original text, saved predictions
and actual source-sliced quotes. The corresponding frozen prediction file is
`data/analyzed/phase3-review-bundle/assignments.jsonl`.

Set `evidence_acceptable: true` when the evidence is relevant, faithfully copied,
preserves negation/context, has sensible excerpt polarity, and exposes no identifiers
or redaction markers. Set it to `false` for misleading/irrelevant excerpts or missing
needed evidence. An empty quote list can be correct for generic, irrelevant or
genuinely unclassifiable feedback. Record why in notes.

The bundle combines validated saved evidence from attempts against the same frozen
topics. Its manifest records provenance. It is not a claim that every supplemental
quote request succeeded. Provider limits deferred additional requests; some cases
have no usable saved quote. Judge that honestly so the baseline exposes gaps.

## 4. Run the local evaluation

From the project directory:

```bash
cd '/Users/priyank/Downloads/Priyank Explore/m3-weekly-pulse-groww'
.venv/bin/python -m json.tool data/analyzed/evaluation-candidates-phase3.json >/dev/null
.venv/bin/groww-pulse evaluate data/analyzed/evaluation-candidates-phase3.json \
  --themes data/analyzed/themes-phase3-refined.json \
  --assignments data/analyzed/phase3-review-bundle/assignments.jsonl \
  --output data/analyzed/evaluation-result-human-v1.json
```

The output must be a new file. Use a new result filename for subsequent attempts;
keep the fixed dataset version when its ground truth is unchanged.

`NEEDS_HUMAN_LABELS` means incomplete labels/reviewer fields or too few cases.
`FAILED` means a quality gate failed; inspect scores and errors. `PASSED` means
all implemented gates passed on this small reviewed set, not universal accuracy.

Initial gates: 85% topic-and-outcome accuracy, 80% language accuracy overall and
within each represented group, 80% positive-evidence recall, 90% human evidence
acceptance, and 100% reference/span validity. At 40 cases, topic accuracy requires
34 correct and evidence acceptance 36 approved cases. At least one case must have
genuine positive evidence to measure positive recall. These are explicit proposed
thresholds; do not lower them merely to pass a result.

Expected labels remain fixed for model/prompt comparisons. Rejudge
`evidence_acceptable` for each changed prediction; this candidate-specific score
does not change ground-truth identity. Results record hashes of the fixed truth
and predictions. `evaluate --baseline PREVIOUS_PASSING_RESULT.json` enforces
non-regression with the same truth, taxonomy and thresholds.

## 5. Next work

Send the saved result or confirm that labeling is complete. We can inspect the
baseline locally, group the mistakes, and fix specific language/topic/evidence
issues. Extra model work waits until the provider limit clears. If necessary,
`select-evidence ANALYSIS_ID --dataset DATASET.json` retrieves evidence for all
classified held-out cases without sending human labels to the model.

After Phase 3 acceptance, Phase 4 generates a local pulse of at most 250 words:
top three supported themes, three authentic quotes with positive evidence when
available, three grounded actions, and “What's working well”. It adds exact-quote,
metric, privacy and word-count validation. Phase 5 adds the bounded read-only
evidence agent. Phases 6–7 integrate Google Docs and Gmail.
