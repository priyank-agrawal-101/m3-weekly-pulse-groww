# Groww Weekly Review Pulse — Project Requirements

## 1. Purpose

Build an AI-assisted workflow that turns public Groww mobile-store review exports into a weekly pulse: what users discuss most, what they value, what they actually said, and what the team can do next. Publish the pulse to Google Docs and automatically email it to a configurable recipient through Gmail, using MCP integrations.

This is also a learning project. Implementation should explain and demonstrate the fundamentals of AI agents, evidence-grounded generation, tool calling, MCP, and reliable workflow execution. A working outcome and an understandable implementation are both goals.

## 2. Audience

| Audience | Intended benefit |
| --- | --- |
| Product / Growth | Prioritize fixes and improvements using review evidence. |
| Support | Understand recurring concerns and align messaging. |
| Leadership | Read a short weekly health check without inspecting raw reviews. |

## 3. Sources and collection boundaries

- **Google Play:** [Groww Stocks, Mutual Fund, IPO](https://play.google.com/store/apps/details?id=com.nextbillion.groww&hl=en_IN), app ID `com.nextbillion.groww`.
- **Apple App Store:** [Groww Stocks, Mutual Fund, IPO — India](https://apps.apple.com/in/app/groww-stocks-mutual-fund-ipo/id1404871703#productRatings), app ID `1404871703`.
- Start with bounded direct public review downloads from the supplied store links, as clarified by the user during Phase 0. Google uses a public review retrieval client; Apple uses its public India customer-review feed. CSV/JSON exports remain optional inputs.
- Import approximately 8–12 weeks of reviews; default to 12 weeks when available.
- Use both stores when accessible within the collection rules. App Store feed coverage may be limited; disclose missing history, omitted sources, and reasons in the run summary.
- An accessible store page does not by itself establish export availability or permission for automated collection.
- Do not collect reviews behind store logins or use automation that violates store terms.
- Phase 0 performed a one-time bounded public download. Endpoint reachability does not establish unrestricted recurring-use permission or store-wide completeness; record source limits and resolve applicable rules before production/scheduled collection.
- Preserve available non-identifying fields: store, review date, rating, title, text, and an anonymous source reference. Do not require fields an export does not supply; missing dates or usable text must be handled explicitly.

## 4. Reporting period and comparisons

- Generate the pulse for one selected completed week.
- Default to Monday through Sunday in `Asia/Kolkata`; allow the reporting week to be selected explicitly.
- Use the remaining imported weeks as historical context. Do not summarize the whole import window as though it were the reporting week.
- Compare the reporting week with the immediately preceding week when both have sufficient coverage.
- Rank current-week themes by review frequency, with counts and sample size available for verification.
- Keep theme definitions stable across the weeks being compared. If definitions change, reclassify the comparison data or mark the comparison unavailable.
- Show review counts alongside percentage comparisons. Describe changes in theme share as percentage-point changes.
- Missing reviews are not evidence of zero issues. Label incomplete or insufficient comparison data instead of inventing a trend.

## 5. Primary requirements — core delivery

### 5.1 Import and prepare reviews

1. Load permitted public review exports for the selected historical window.
2. Normalize dates and available review fields.
3. Exclude or flag invalid records, empty review text, and records outside the selected window.
4. Strip identifiable reviewer data before it reaches model prompts or generated artifacts.
5. Make the usable current-week reviews available for analysis.

### 5.2 Group feedback into themes

- Use at most **5 themes** across the analyzed dataset.
- Choose themes from actual Groww feedback; examples such as onboarding, KYC, payments, statements, and withdrawals are illustrative.
- Keep assignments traceable to anonymous review references.
- Highlight the **top 3 current-week themes** in the pulse when the evidence supports three.
- Do not force three distinct themes when fewer are supported.
- Themes describe topics, not sentiment. Include positive, negative, and mixed feedback when ranking them; the top themes must not be selected only from complaints.

### 5.3 Generate the weekly pulse

The pulse must be scannable, fit on one page, and contain **no more than 250 words**, including its title, reporting dates, and any coverage caveat.

Include:

1. The reporting week and covered store sources.
2. The top 3 supported themes, with concise explanations.
3. **3 authentic user quotes**, preferably illustrating the highlighted themes.
4. **3 concrete action ideas**, grounded in review evidence.
5. A distinct **"What's working well"** section describing one or two positive experiences supported by current-week reviews.

Balanced reporting rules:

- Keep the positive-experiences section inside the same one-page, 250-word budget. It must appear in both the document and emailed pulse.
- When usable positive feedback exists, include at least one positive excerpt among the 3 required quotes. It can appear in "What's working well" and counts toward the total; a fourth quote is not required.
- Positive experiences may come from any of the at-most-5 themes, including a theme outside the top 3. The positive section is not an additional clustering theme.
- Do not force equal amounts of praise and criticism. Represent the evidence proportionately and distinguish recurring praise from isolated positive comments.
- If no usable positive evidence exists for the reporting week, retain the section and state that limitation briefly. Do not substitute historical praise or invent a positive story.
- A grounded action may preserve or strengthen a valued experience, or propose testing a messaging hypothesis, as well as investigate a problem.

Suggested compact structure: reporting week and coverage → top themes → what's working well → three next actions. Embed the three short quotes in the relevant sections and keep detailed analytics outside the pulse.

Quote rules:

- Use verbatim excerpts from imported reviews. Do not fabricate, paraphrase, or translate text and label it as a verbatim quote.
- Omit usernames and other identifying information.
- Prefer excerpts without personal information. If redaction is necessary, mark the removed portion explicitly with `[redacted]`.
- Do not stitch unrelated fragments together or remove context that changes the meaning.
- When fewer than three usable excerpts exist, report the limitation and use only supported quotes.

Action rules:

- Link each suggested action to an observed theme or review evidence.
- Frame suspected causes as hypotheses to investigate. Reviews alone do not prove a technical root cause.
- Recommendations are proposals; the system does not execute product changes or claim that a team has accepted them.
- If evidence cannot support three distinct actions, flag the shortfall instead of inventing recommendations.

### 5.4 Publish to Google Docs through MCP

- Create or update a Google Doc containing the final weekly pulse.
- Use a discoverable title containing the product and reporting week.
- Return the document URL after successful publication.
- Use available Google Docs MCP server or connector tools as the primary integration path.
- Let the connector manage authentication; do not build a bespoke Google OAuth and REST integration as the primary path.
- Verify the actual connector's document creation, update, and sharing capabilities before committing to its implementation. A document URL alone does not grant recipients access.

### 5.5 Draft and automatically send email through Gmail MCP

**User clarification:** this project's required behavior extends the original draft-only wording. Compose the email, create its Gmail draft, and automatically send it to the configured recipient.

- Configure the recipient later; do not hardcode an example address as a real recipient.
- Use a subject containing Groww and the reporting week.
- Include the weekly pulse and a clear Google Docs link in the email.
- Create the draft and send it through the available Gmail MCP server or connector.
- Once automatic delivery is configured, routine runs should send without a separate per-run approval step.
- Do not send until the recipient is configured and the pulse has passed validation and been published successfully.
- Confirm that the selected connector supports draft creation and sending. A connector that only creates drafts does not fulfill this project's delivery requirement.
- Return the delivery status and message reference when provided by the connector. A created draft is not a sent email; an accepted send request does not prove inbox delivery.

### 5.6 Essential frontend and deployment

**User clarification — December 13, 2026:** the frontend is required for project essentials, not Product Phase 2. Design, implement, integrate, validate and deploy a responsive interface for the M3 workflow before calling the project complete.

- Provide overview/pulse/evidence, available analytics, run status/history and recipient/delivery controls, with responsive and accessible loading/empty/error/uncertain states.
- Support one to five valid distinct recipients and the currently supported exact-action review/status flow; preserve backend validation and duplicate protection.
- Connect an authenticated application API with durable processing/state. The existing CLI/Workspace MCP is not by itself a deployed application API.
- Vercel is the proposed frontend host; Next.js plus a separate persistent Python backend on Railway is proposed. Confirm deployment details during implementation.
- Demonstrate a working preview and production frontend, end-to-end operation, recovery and operational ownership. Keep credentials server-side.
- Optional P01/P02 priority/action management, alerts/releases and chat remain Product Phase 2 and do not block essential frontend completion.

See [frontend-roadmap.md](frontend-roadmap.md) for the required F01–F08 tasks. This records an agreed project requirement; the original assignment text remains unchanged.

## 6. Secondary requirements — reliability and analysis

Detailed feature requirements are maintained in [feature-requests.md, secondary enhancements](feature-requests.md#3-secondary-enhancement-index).

| ID | Enhancement |
| --- | --- |
| S01 | Expanded data quality, traceability, and review-quality evaluation. |
| S02 | Theme metrics and weekly comparison. |
| S03 | Product/theme sentiment and weekly comparison. |
| S04 | Expanded repeatability and failure recovery. |
| S05 | Customer journey mapping. |
| S06 | Review-derived feature-request tracking. |
| S07 | Recurring positive-experience discovery and Growth hypotheses. |

These enhancements follow primary delivery, while essential privacy, validation, deduplication, anonymous evidence references, no-data handling, and duplicate-send protection must exist before live sending. The primary "What's working well" section is retained regardless of the later positive-experience feature.

**Review quality:** refine analysis eligibility during ingestion and evidence suitability during quote/action selection. Preserve short, negative, multilingual, and poorly written reviews unless another explicit rule applies; document exclusions and uncertain cases. Detailed rules remain to be explored at the appropriate stage (S01).

## 7. Learning-driven implementation approach

Build in small, reviewable stages. At each stage, explain the concepts, inspect the inputs and outputs, and document what was learned before adding complexity.

| Stage | Build and inspect | Learning objective |
| --- | --- | --- |
| 1. Inputs and deterministic preparation | Load a sample export, sanitize records, and select reporting dates. | Understand data contracts, preprocessing, and which tasks do not need an LLM. |
| 2. Evidence-grounded analysis | Assign themes and generate a balanced local pulse, including positive experiences and anonymous evidence references. | Understand prompts, structured outputs, grounding, and model limitations. |
| 3. MCP fundamentals | Discover actual tools and inspect their schemas; publish a sample document. | Understand the roles of MCP client, server, tools, authentication, and tool results. |
| 4. Agent orchestration and delivery | Connect analysis, validation, document publication, draft creation, and configured sending. | Understand agent tool calling, workflow state, side effects, and recovery. |
| 5. Evaluation and reliability | Inspect real quotes, privacy handling, invalid inputs, and rerun behavior. | Understand how to evaluate AI output and verify external actions. |
| 6. Secondary analytics | Add theme and sentiment comparisons, journey mapping, feature-request tracking, and positive experience discovery. | Understand classification evaluation and the limits of trend and growth interpretation. |
| 7. Phase 2 product workflows | Add prioritization, action tracking, alerts, release comparisons, and evidence-grounded questions in stages. | Understand persistent agent state, retrieval, human decisions, and outcome evaluation. |

The initial design may use a single orchestrator with explicit workflow steps. Multiple agents, an agent framework, or a vector database are not required simply to demonstrate AI agents. Choose them later only when a concrete need justifies their complexity.

Keep a concise project learning log explaining design decisions, important prompts and tool schemas, observed failures, and fixes. Use sanitized examples only.

## 8. Phase 2 — product decisions and follow-through

The detailed roadmap is in [feature-requests.md, Product Phase 2](feature-requests.md#5-product-phase-2-feature-requests). These features are not initial delivery acceptance criteria:

- **P01:** explainable prioritization assistant.
- **P02:** action-item dashboard and action-to-outcome tracking.
- **P03:** emerging issue alerts.
- **P04:** release impact comparisons.
- **P05:** evidence-grounded team chatbot.

Define each feature's data contracts, UX, edge cases, and acceptance checks before implementing it. Reviews support hypotheses; conversion, churn, revenue, and acquisition measurements require additional product analytics. Scheduling, competitor analysis, reviewer replies, and ticketing integrations remain outside the initial scope.

## 9. Acceptance criteria

### Primary completion

- [ ] Design, implement, integrate, validate and deploy the essential responsive frontend and persistent application backend, with a working production URL.
- [ ] Demonstrate core report/evidence/run/recipient flows, accessible states, authentication and safe recovery from the frontend.

- [ ] Import a permitted review export covering approximately 8–12 weeks, or explicitly disclose limited available coverage.
- [ ] Select a completed reporting week and identify source coverage.
- [ ] Prepare usable reviews without exposing identifiable reviewer data in generated artifacts.
- [ ] Use no more than 5 themes and highlight the top 3 supported current-week themes.
- [ ] Produce a one-page pulse of at most 250 words with 3 authentic quotes and 3 grounded action ideas, or explicitly report evidence shortfalls.
- [ ] Include a distinct "What's working well" section and a positive quote among the 3 quotes when current-week evidence permits; disclose missing positive evidence without fabrication.
- [ ] Publish the pulse to Google Docs through MCP and return its URL.
- [ ] Create a Gmail draft and automatically send the email through MCP to a configured recipient.
- [ ] Report publication and send outcomes accurately; do not mark an unsent draft as completed delivery.
- [ ] Explain the implementation stages and demonstrate what the agent and MCP tools do.

### Secondary completion

- [ ] Validate imports, remove duplicates, and preserve anonymous evidence references.
- [ ] Report theme counts, shares, and supported weekly comparisons.
- [ ] Report product and theme sentiment, with supported weekly comparisons.
- [ ] Map feedback to customer journey stages without conflating stages with clustering themes.
- [ ] Track recurring feature requests with anonymous evidence and weekly counts.
- [ ] Track positive experiences and use them to support balanced reporting and Growth hypotheses.
- [ ] Handle low data, partial failures, and reruns without unsupported claims or unintended duplicate sends.

## 10. Configuration and dependencies to resolve during implementation

These are setup decisions, not reasons to delay building the local analysis workflow:

- The permitted export source and available CSV/JSON schema for each store.
- Actual historical coverage, review language distribution, and missing fields.
- Availability and capabilities of Google Docs and Gmail MCP servers or connectors, including sending and recipient access to the document.
- Recipient email address, supplied before enabling real email delivery.
- Model/provider, runtime, and minimal local interface.
- A practical minimum sample size for comparisons, chosen after inspecting available data and documented with the results.
- For Phase 2: team-maintained action records, prioritization rules, alert thresholds, and release metadata where available.

The original `problemStatement.txt` remains the assignment reference. This document records the agreed project interpretation and additions, including automatic email sending, balanced positive reporting, and the Product/Growth feature roadmap.
