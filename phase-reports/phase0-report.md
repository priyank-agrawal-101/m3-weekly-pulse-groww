# Phase 0 — Source and Integration Discovery

## Status and scope

Checked on **November 29, 2026**, using `Asia/Kolkata` for reporting dates.

**Implemented:** public-source discovery, bounded direct Groww review download, schema/coverage inspection, local runtime inventory, SDK dependency-resolution dry run, MCP candidate inspection, and initial workload/quality objectives.

**Deferred by the user:** creating/authenticating the Google Docs and Gmail MCP connectors. No document was published and no email was created or sent. Static candidate-source inspection does not establish authenticated tool availability.

The user clarified that no exports are available and requested direct downloads from the supplied store links. The current collection approach therefore extends the original export-first plan to one-time bounded public retrieval. Store-wide completeness and permission for recurring collection are separate from endpoint reachability.

## Download results

| Source | Saved anonymous reviews | Observed saved range in IST | Coverage outcome |
| --- | --- | --- | --- |
| Google Play, Groww `com.nextbillion.groww` | 12,201 | August 31, 2026, 00:05 through November 28, 2026, 17:08 | 25 public review requests; requested historical boundary reached. |
| Apple App Store, Groww `1404871703`, India | 500 | September 3, 2026, 22:32 through November 27, 2026, 14:17 | All 10 advertised feed pages fetched; available history ends before the requested boundary. |
| Combined | 12,701 | Source ranges above | A collected sample, not a census of all store reviews. |

The default completed reporting week is **November 16–22, 2026**. That week has **834 Google Play reviews and 10 Apple reviews** in the snapshot. Current-week records were retained for future runs but must be excluded when generating this completed-week pulse.

The 12-week reporting context begins August 31, 2026. Apple cannot currently provide that complete window through the feed, and its entry timestamp is an **updated** date, not a proven original creation date. Keep source-specific date semantics and coverage caveats in later comparisons.

### Artifacts

- Downloads: `../data/normalized/2026-11-29_172943/` contains per-store and combined CSV/JSONL files plus `manifest.json`.
- Validation: `../artifacts/phase0/review-validation.json`.
- Public probes: `../artifacts/phase0/phase0-evidence.json`.
- MCP inspection: `../artifacts/phase0/phase0-mcp-evidence.json`.
- SDK resolution: `../artifacts/phase0/phase0-dependencies.json`.

Generated data and reference keys are ignored by Git; documentation and utilities are source files.

## Verification performed

- All saved records have the exact allowlisted schema, a valid 1–5 rating, nonempty text, and a timezone-aware date.
- Anonymous review references are unique within each store and across the combined JSONL file.
- Combined row counts match the two store files. Both sources completed their bounded retrieval without recorded source errors.
- Embedded detected identifiers were redacted in 30 Google records and 5 Apple records. Follow-up scans found no matching email, URL, phone-like, or PAN patterns in saved title/text.
- Reviewer names, profile images/links, original review IDs, developer replies, and opaque continuation tokens were not persisted.
- Automated privacy detection is not exhaustive; manually inspect evidence before publication. CSV formula protection changes the viewing representation, so quotes should use canonical JSONL.

## Other source candidates inspected

| Candidate | Observations | Decision |
| --- | --- | --- |
| [CC0 stock-trading review export](https://www.kaggle.com/datasets/codingloading/stock-trading-app-reviews-zerodha-groww-etc) | Public download succeeded. Fields: `reviewId`, `content`, `score`, `app`; 121,131 rows, including 10,000 Groww rows. No review dates. | Unsuitable for weekly reporting. No dataset was retained. |
| [Apache-2.0 Groww export](https://www.kaggle.com/datasets/jaiprakashsiyyadri/groww-100k-reviews-13-feb-2024) | Public download succeeded. Dated CSV has 100,000 rows, observed February 1–8, 2024, and reviewer identity columns. | Historical importer exercise only, not current coverage. No dataset was retained. |
| [Hugging Face candidate](https://huggingface.co/datasets/Avaneeshkarthik/groww-app-reviews) | Metadata lists `groww_reviews_last5y.csv`; last modified September 28, 2025; no dataset card/license in the inspected metadata. | Not selected; licensing/current coverage unverified. |
| [Official Play Console bulk reports](https://support.google.com/googleplay/android-developer/answer/6135870?hl=en) | Reports are in a private developer-account bucket. | Not a public Groww source available to this project. No developer login attempted. |

Dataset publisher licenses are declarations, not independent provenance verification. None of these exports was used to fabricate current-week data.

## Collection implementation and limits

Google's rendered app page does not expose review records in its JSON-LD. The downloader uses the public review RPC parser from the MIT-licensed `google-play-scraper==1.2.7`, with an English/India request and newest-first pagination.

Source inspection found that this client disables TLS verification and has unbounded/default network behavior inappropriate for this project. The utility replaces that behavior with verified TLS, 20-second timeouts, response limits, no automatic retries, a 30-request ceiling, a runtime limit, explicit errors, and UTC epoch parsing. It stops at the historical boundary; it does not evade a source error or throttling.

Apple uses the public India customer-review feed associated with the supplied app ID. JSON and Atom/XML endpoint responses were verified; the actual download uses JSON and all available pages. A public feed is not a completeness or unrestricted-use guarantee.

Usage review remains open for recurring collection: the inspected US Apple service terms include broad restrictions on automated analysis; the India landing page did not provide comparable readable feed-specific permission in the inspected response. Do not infer India permission or applicability of US wording from these probes. This run was a bounded user-requested download; ongoing collection rules must be resolved before scheduling or production use.

## Runtime and MCP findings

- Default `python3`: **3.9.6**; use the available **Python 3.13.16** for this project.
- `uv` is not installed; Python 3.13 includes pip. No application virtual environment was created in Phase 0.
- A wheel-only, no-install dry run successfully resolved `mcp==2.3.0`, `pydantic==2.14.4`, and `openai==3.60.0` together on Python 3.13. This is dependency compatibility evidence, not executed SDK functionality.
- Current connected tool namespaces include GitHub, Alpha Vantage, and Node REPL. There are **no Google Docs/Gmail tools** exposed or Google server names found in the inspected local MCP configuration.
- A real GitHub MCP read was executed successfully for candidate inspection. Google candidates were inspected at pinned source revisions only. See [mcpIntegration.md](../docs/mcpIntegration.md) for the actual names, signatures, limitations, and setup deferred to later phases.

## Phase 0 exit-check record

| Check | Result |
| --- | --- |
| Usable real review source or explicitly recorded absence | Passed for the requested direct-download approach; actual dated Groww data exists. |
| Apple availability and coverage | Passed as a feed-limited sample; full requested historical coverage is unavailable. |
| MCP capabilities verified where accessible, gaps explicit | Discovery recorded; authenticated Google verification intentionally deferred. Candidate source signatures are not live tool tests. |
| Workload and measurable objectives | Defined in [performance.md](../docs/performance.md); model runtime/cost/quality numbers remain provisional until Phase 3 benchmarks. |

**Next:** Phase 1 application foundation using the actual snapshot and documented contracts. Connector setup stays in phases 6–7. Model access, evaluated model choice, semantic quality, and recurring-source permissions are not claimed as completed by this discovery work.
