# Phase 1 edge cases

| Scenario | Outcome | Verification |
| --- | --- | --- |
| Invalid timezone, unfinished/non-Monday week, invalid budgets, unknown fields | Reject configuration | `test_bad_config` |
| Changed model configuration for same week | Same report identity, different config hash | `test_paths_and_identity` |
| Paths loaded from another working directory | Resolve against YAML location | `test_paths_and_identity` |
| Raw reviewer fields or naive review date | Reject contract | `test_review_rejects_raw_identity_and_naive_date` |
| Text contains embedded identity | Contract alone cannot detect it; Phase 2 privacy gate required | Deferred to Phase 2 |
| Checkpoint references missing execution | Foreign key rejects and transaction rolls back | `test_orphan_checkpoint_rolls_back` |
| Restore or backup would overwrite a file | Refuse destination | `test_checkpoint_backup_restore` |
| Restored delivery state | Preserve status and reviews, do not clear history | `test_checkpoint_backup_restore` (synthetic only) |
| Invalid setting contains private value | Error omits input value | `test_cli_safe_error` |
| Database newer than app | Reject schema rather than downgrade | Migration guard; future migration tests expanded with schema changes |

The synthetic delivery checkpoint tests persistence only. No Google operation, safe resend behavior, privacy classification, or completed review import is claimed in Phase 1.

## Phase 2 checks

| Scenario | Outcome | Verification |
| --- | --- | --- |
| Reporting Monday and following Monday boundaries | Include start, exclude end | `test_partition_boundaries_and_multilingual` |
| Short, Hindi and emoji feedback | Retain; generic flag where recognized | Ingestion and emoji tests |
| Missing rating/date | Rating optional, date invalid | Mapping/reference tests |
| Residual identity marker | Withhold text, retain decision metadata | Privacy and partition tests |
| Stable duplicate or conflicting edit | Deduplicate equal payloads; rollback conflicts | Revision test |
| Rerun old input after a later edit | Preserve per-run evidence and report changed latest state | Cached revision test |
| Empty reporting week | `NO_DATA` | Limits/empty-week test |
| Oversized record or import | Fail transaction | Limit test |
| Apple feed metadata, partial response, oversized page | Save sanitized reviews with explicit source limits/errors | Mocked feed tests |
| Phase 1 database opened after upgrade | Migrate to version 2 | Migration test |
# Phase 3 cases

| Scenario | Expected result | Verification |
| --- | --- | --- |
| Short specific or Hindi feedback | Eligible; topic and exact spans can be assigned | `test_metrics_multilingual_short_cache_and_recovery` |
| Generic feedback | Explicit generic outcome; metric denominator retained | Same test |
| Unknown/missing/duplicate model reference | Whole batch fails; no invented assignment | `test_duplicate_and_missing_batch_references` |
| Out-of-bounds or redacted span | Reject quote and record it; independently valid topic remains | `test_reference_spans_and_generic_evidence`, `test_invalid_quotes_are_rejected_without_losing_valid_topics` |
| Partial batch failure | Checkpoint valid results; rerun retries only missing records | `test_partial_batch_resume_reuses_only_valid_assignments` |
| Budget exhaustion with concurrent reservations | Fail before dispatch; unknown charged usage consumes reservation | `test_budget_reservation_unknown_usage_and_cost` |
| Changed prompt/model/theme/input | Different cache key; revalidate/recompute | `test_reference_spans_and_generic_evidence` |
| No historical discovery data | Reject discovery, do not fabricate taxonomy | Discovery contract; weekly no-data stays explicit |
| Model response truncated/refused | Reject response and record actual reported usage | `test_transport_structured_usage_and_safe_errors` |
| Evaluation without reviewed labels | Cannot pass | `test_evaluation_requires_human_labels_and_matching_content` |
| Regression against passing baseline | Fail candidate | `test_baseline_comparison_detects_regression` |



## Phase 5 cases

`tests/test_agent.py` covers unknown/write-capable tools, arbitrary paths, invalid types/limits, unknown references/themes/offsets, changed source hashes, fabricated quotes/counts, wrong scope, unsupported or duplicate action themes, prompt-injection tool attempts, response/context/token/call/record/time/step exhaustion, bounded repair and explicit replay provenance. Failures cannot create a pulse or external write.
