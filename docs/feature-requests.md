# Groww Weekly Review Pulse — Feature Requests and Roadmap

## 1. Purpose and status

This file is the detailed reference for the agreed secondary enhancements and Product Phase 2 features. [problemStatement.md](problemStatement.md) remains the product scope and primary acceptance reference; [architecture.md](architecture.md) describes the design; [implementation-plan.md](implementation-plan.md) defines sequencing and engineering gates.

These are agreed roadmap items, not implemented features. Detailed thresholds, interfaces, and feature-specific acceptance examples are refined when the relevant implementation stage begins. This project backlog is distinct from the Groww user feature requests that the application will analyze.

## 2. Scope boundary

**Frontend design, implementation, API integration and deployment are project essentials.** F01–F08 form a primary-completion track, independent of Product Phase 2 P01–P05. Next is F01 design/API refinement; see [frontend roadmap](frontend-roadmap.md).

Primary delivery already includes the balanced 250-word pulse, real quotes, grounded actions, Google Docs publication, and automatic Gmail sending through MCP. The required "What's working well" section is primary, not deferred to the positive-experience enhancement.

Basic privacy, validation, deduplication, anonymous traceability, no-data handling, durable checkpoints, and duplicate-send protection remain essential before live delivery. The secondary entries below expand those foundations; moving their details here does not postpone essential controls. Evals, resource budgets, recovery, and release checks remain mandatory engineering gates in the implementation plan.

## 3. Secondary enhancement index

| ID | Feature | Main implementation phases |
| --- | --- | --- |
| S01 | Expanded data quality, traceability, and quality-policy refinement | 2–4 foundations; 8 expanded evaluation. |
| S02 | Theme metrics and weekly comparison | 3 basic counts; 9 comparison. |
| S03 | Product/theme sentiment and weekly comparison | 9. |
| S04 | Expanded repeatability and failure recovery | 1, 6–7 essential state; 8 expanded recovery. |
| S05 | Customer journey mapping | 10. |
| S06 | Review-derived feature-request tracking | 10. |
| S07 | Recurring positive-experience discovery | 3–4 primary positive evidence; 10 deeper analysis. |

## 4. Secondary feature details

**Implementation status — December 13, 2026:** S02/S03/S05/S06/S07 software is implemented in v0.10.0 as local supporting analytics. Comparisons retain source/provenance limits, candidate groups retain exact anonymous references, and all opportunities are hypotheses. Independent labels and team/roadmap acceptance remain separate gates. See [usage and validation](secondary-analytics.md).

### S01 — Data quality and traceability

- Remove duplicate imported reviews using stable source references where available, with a documented fallback otherwise.
- Produce an import summary: records loaded, duplicates removed, excluded records, usable reviews, date coverage, and store coverage.
- Keep anonymous internal references connecting themes, quotes, and recommendations to source reviews. These supporting records live outside the 250-word pulse.
- Validate quote authenticity, theme limits, word count, privacy, and evidence support before publication and sending.
- Avoid logging or persisting identifying source fields. User-supplied exports may contain them; sanitize data before creating project-controlled datasets and artifacts.

**Review-quality consideration — refine at the relevant implementation stage:** distinguish eligibility for analysis from suitability as quote/action evidence. During ingestion design, explore relevance and spam handling alongside existing validity and duplicate checks. During evidence selection, explore specificity, context, and informativeness. Generic feedback may remain useful for sentiment without supporting an action. Do not exclude reviews solely for being short, negative, multilingual, or poorly written. Record exclusion reasons and counts; flag uncertain cases rather than silently discard them. Detailed rules, thresholds, and evaluation examples remain to be decided after inspecting representative reviews.

### S02 — Theme metrics and weekly comparison

- Show current-week counts and shares for each theme.
- Use one primary theme per review for the initial implementation so counts and percentages have a clear denominator. If multi-label analysis is added later, explicitly explain overlapping counts.
- Compare theme shares and review volume with the preceding week when coverage permits.
- State the denominator and sample limitations. These metrics describe the imported review sample, not all Groww users.
- Put detailed metrics in supporting output; include only the most useful comparison in the short pulse when space permits.

### S03 — Sentiment analysis

- Classify review sentiment using a documented set such as positive, neutral, negative, and mixed; allow an uncertain outcome rather than forcing a label.
- Report sentiment distributions for the product overall and for each theme.
- Compare those distributions with the previous week when sufficient data exists.
- Show counts and denominators, including uncertain classifications.
- Treat star ratings as a separate signal; do not assume that rating and text sentiment always agree.
- Keep sentiment claims tied to the reviewed sample and avoid presenting them as overall customer satisfaction measurements.
- Validate the approach on a small manually inspected sample before relying on generated sentiment trends.

### S04 — Repeatability and failure handling

- Allow the reporting week, input files, and recipient to be configured.
- Reuse or update the document for a rerun of the same reporting week where appropriate.
- Record completed publication and send steps to prevent duplicate documents and automatic duplicate emails.
- A rerun should not send an already-sent weekly email again by default; intentional resend should be explicit.
- If sending times out with an unknown outcome, check available message status before retrying. Do not assume failure and blindly send again.
- Report partial success accurately, such as a created document with an unsent draft.
- With no usable current-week reviews, return a clear no-data status rather than generating an unsupported pulse.

### S05 — Customer journey mapping

- Map feedback to relevant journey stages, such as signup, KYC, funding, investing, and withdrawals; use an unknown or cross-journey outcome where appropriate.
- Treat journey stage as a separate analysis field from theme and sentiment so it does not expand the 5-theme limit.
- Identify reported friction and positive experiences at each stage, with anonymous supporting evidence.
- Use these observations to propose acquisition, activation, or retention hypotheses. Reviews alone do not measure conversion, funnel drop-off, or churn.

### S06 — Feature-request tracking

- Distinguish feature requests from bugs, usability complaints, praise, and other feedback; allow multiple feedback types when a review supports them.
- Group semantically similar requests, preserve anonymous evidence references, and track review counts and recurrence by week.
- Keep request groups as supporting analysis, not extra pulse themes.
- Present requests for roadmap consideration without claiming that they are validated demand across the entire customer base or accepted roadmap commitments.

### S07 — Positive experience discovery

- Track recurring praise and valued experiences by theme and journey stage, with authentic supporting excerpts.
- Feed the current-week findings into the required "What's working well" section.
- Identify opportunities to preserve valued behavior and propose Growth messaging hypotheses for later validation.
- Do not infer acquisition performance from praise or treat a public review as permission to reuse a testimonial in marketing.

## 5. Product Phase 2 feature requests

These features follow the primary workflow and secondary analysis. They are not primary delivery acceptance criteria. Before implementation, define the specific data contracts, UI/UX, access rules, and measurable acceptance checks. Architecture section 15 contains extension boundaries.

| ID / feature | Required behavior | Evidence and boundaries |
| --- | --- | --- |
| P01 — Prioritization assistant | Suggest a shortlist based on review frequency, severity, weekly change, and evidence quality; explain each suggestion. | Make scoring rules visible and editable. Team members decide priorities; effort, revenue impact, and business value require explicit team or analytics inputs. |
| P02 — Action-item dashboard and outcome tracking | Record team-selected actions, owner, status, related theme, expected outcome, and subsequent feedback trend. | Keep AI proposals separate from accepted actions. Status and ownership come from team input; feedback changes alone do not prove business impact. |
| P03 — Emerging issue alerts | Flag new concerns and meaningful increases using configurable sample thresholds and comparison rules. | Explain the evidence and low-data limitations. Start with flags in run output; a separate notification channel or schedule needs configuration. |
| P04 — Release impact tracking | Compare relevant feedback before and after a release using app versions or supplied release dates when available. | Preserve available app-version fields and accept a release timeline. Report associations, sample coverage, and competing explanations rather than claiming causation. |
| P05 — Team chatbot | Answer questions about themes, feature requests, positive experiences, priorities, and recommendation evidence. | Cite anonymous review references and reporting periods. Explain uncertainty and refrain from inventing technical root causes or unsupported answers. |

### Dependencies and sequencing

- **P01 / P02:** implementation phase 11. Prioritization needs trustworthy review metrics and visible scoring rules; action tracking needs team-maintained owner/status records. A shared dashboard needs tested identity, permissions, and operational ownership.
- **P03 / P04:** implementation phase 12. Alerts require comparable history and configured thresholds; releases require platform/version metadata or a supplied release timeline. This work does not depend on a finished dashboard when contracts are available.
- **P05:** implementation phase 13. Chat requires retained sanitized evidence, retrieval evaluation, and scoped read-only tools. Questions about actions additionally depend on P02 records.

The intended decision loop is: **review evidence → suggested priority → team-selected action → owner and status → subsequent feedback trend**.

### Product boundaries

- Scheduled unattended execution, competitor analysis, reviewer replies, and ticketing-system integrations remain outside the initial scope.
- Additional notification channels or schedules must be configured rather than assumed.
- Funnel conversion, churn, revenue impact, and acquisition performance require additional product analytics. Review feedback supports hypotheses, not those measurements by itself.
- Public review evidence does not authorize testimonial reuse in marketing.
- Read-only chat does not gain document/email writes or action-status editing implicitly.

## 6. Refinement checklist for each feature

When a feature reaches implementation, record its ID, user problem, expected outcome, scope, dependencies, typed data contracts, UX flow, edge cases, evaluation examples, performance/token budget, and acceptance checks. Include privacy/access controls where relevant and the demonstration needed to call it complete.

Track status as planned, in refinement, implementing, evaluated, or complete. Do not assign completion solely because source files exist. Keep requirement changes here aligned with the scope summary in the problem statement and phase tasks in the implementation plan.


## Recipient entry — user requirement, December 13, 2026

The frontend must let the user enter one to at most five recipient email addresses. Show add/remove controls, prevent a sixth entry, and validate missing/invalid/duplicate addresses before preparing the email. Preserve the reviewed recipient list through draft creation and saved-draft sending. Enforce the same 1–5 boundary in M3 and the production server; the UI must not widen allowlists or enable write gates automatically. Recipient details remain private. This requirement is recorded for the frontend phase; no frontend is claimed implemented by the CLI validation change.


## Frontend and hosting — user requirement, December 13, 2026

A designed, implemented, integrated and deployed responsive frontend is required for essential M3 project completion. It is not Product Phase 2. Core views cover overview/pulse, trends/sentiment, Product/Growth evidence, run history and recipient/delivery settings; P01/P02 follow their contracts. Design navigation, components, accessibility and loading/empty/error/uncertain states before coding. Vercel is the proposed frontend destination. Define/verify the API/jobs, persistent state, identity and operational ownership separately. Deployment does not resolve unattended delivery, Doc access or independent-quality gates. Track F01–F08 in the [frontend roadmap](frontend-roadmap.md).
