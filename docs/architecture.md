# Groww Weekly Review Pulse — Architecture

## 1. Document purpose and status

This document translates [problemStatement.md](problemStatement.md) into a proposed system design. It describes components, data contracts, agent responsibilities, MCP integration boundaries, reliability, and future extension points.

The latest source clarification is included: the user requested direct public Groww downloads rather than supplied exports and deferred Google Docs/Gmail connector setup. Phase 0 fetched Google reviews through a bounded public retrieval client and Apple reviews through its India feed, with explicit coverage limits. This does not authorize collection behind logins or establish unrestricted recurring-use permission.

**Status:** Phases 0–2 are complete locally. Phase 3 software implements Groq
theme analysis, exact evidence, deterministic metrics and cache/evaluation plumbing;
live/human acceptance is tracked in [phase3-report.md](../phase-reports/phase3-report.md).
See [techStack.md](techStack.md) for selected runtime/provider decisions. Pulse/agent
work and authenticated Google connectors remain pending.

The implementation sequence, tasks, and milestones are in [implementation-plan.md](implementation-plan.md). This document describes the system design rather than task sequencing. Additional file paths below are recommendations unless identified as existing.

## 2. Architectural goals

1. Produce a balanced, evidence-grounded weekly pulse, with top themes, authentic quotes, actions, and "What's working well."
2. Keep the pulse within 250 words and one page, while retaining supporting analysis separately.
3. Publish the pulse to Google Docs and create and automatically send its Gmail draft through MCP.
4. Make each analytical claim traceable to sanitized reviews and deterministic metrics.
5. Support historical comparisons without presenting incomplete source coverage as complete.
6. Keep the design understandable for learning about models, agents, tool calling, MCP, and workflow state.
7. Add sentiment, journey analysis, feature requests, and Phase 2 product workflows without replacing the core pipeline.

## 3. Recommended shape and technology choices

Use a **local Python application with one bounded agent, an explicit workflow coordinator, and persistent run state**. The CLI demonstrates the backend foundation. A designed, integrated and deployed browser frontend is now required for essential project completion; optional priorities/action management follows separately.

| Concern | Recommendation | Reason and qualification |
| --- | --- | --- |
| Runtime | A supported Python 3.11+ version | Readable data processing, validation, and MCP ecosystem support. Pin the selected version after checking dependencies. |
| Packaging | `pyproject.toml` and a generated lockfile; `uv` is a candidate | Reproducible environments without multiple conflicting dependency manifests. |
| Domain schemas | Pydantic | Typed boundaries and validation of model-generated structured output. |
| Model access | A provider adapter around the selected model SDK | Provider and model remain configurable; require suitable structured-output support. |
| Agent runtime | Small bounded tool-calling loop or a compatible agent SDK | Make tools and state visible. Select a framework only if it simplifies the required behavior. |
| MCP access | A compatible MCP client using the selected servers' supported transport | Support actual server tools through adapters rather than assuming universal Google tool names. |
| Local persistence | SQLite plus sanitized per-run output files | Transactional checkpoints, queryable history, and inspectable artifacts. |
| Input processing | Standard CSV/JSON readers and an RSS parser | Keep schema mapping explicit; add heavier data libraries only if needed. |
| Presentation | Shared pulse renderer for text, email HTML, and document content | Prevent document/email drift; escape source text correctly. |
| Verification | Focused `pytest` checks and a small human-reviewed evaluation set | Test meaningful data, evidence, and external-action failure cases. |
| Essential frontend | Proposed: Next.js/TypeScript UI on Vercel; separate Python API/jobs on Railway | User-requested direction, not implemented. Preserve persistent state and define identity/access before sharing. |

A vector database, multiple agents, Kubernetes, and a distributed task queue are not prerequisites. Their adoption would require a demonstrated retrieval, scale, or deployment need.

## 4. System context

```mermaid
flowchart LR
    subgraph Inputs["1 · Inputs"]
        direction TB
        Reviews["Public review exports<br/>Play Store + iOS · optional Apple RSS"]
        Config["Run configuration<br/>Reporting week · model · recipient"]
    end

    subgraph Pipeline["2 · Staged pipeline"]
        direction LR
        Prepare["Prepare reviews<br/>Import · sanitize · deduplicate"]
        Analyze["Analyze evidence<br/>Agent + model · themes · quotes · metrics"]
        Validate["Build and validate pulse<br/>Top themes · what's working well · actions<br/>One page · 250 words maximum"]
        Prepare --> Analyze --> Validate
    end

    subgraph Delivery["3 · MCP delivery"]
        direction TB
        Docs["Publish Google Doc<br/>Delivery coordinator → Docs MCP"]
        Email["Create draft and send email<br/>Delivery coordinator → Gmail MCP"]
        Docs -->|Document link| Email
    end

    State[("Shared storage<br/>Sanitized evidence · analysis history · run state")]

    Reviews --> Prepare
    Config --> Prepare
    Validate -->|Validated pulse| Docs
    Prepare -.-> State
    Analyze -.-> State
    Email -.-> State

    classDef input fill:#EFF6FF,stroke:#2563EB,color:#172554
    classDef pipeline fill:#F0FDFA,stroke:#0F766E,color:#134E4A
    classDef delivery fill:#F5F3FF,stroke:#7C3AED,color:#3B0764
    classDef storage fill:#F8FAFC,stroke:#64748B,color:#0F172A
    class Reviews,Config input
    class Prepare,Analyze,Validate pipeline
    class Docs,Email delivery
    class State storage
    style Inputs fill:#F8FBFF,stroke:#BFDBFE,color:#172554
    style Pipeline fill:#F7FEFC,stroke:#99F6E4,color:#134E4A
    style Delivery fill:#FCFAFF,stroke:#DDD6FE,color:#3B0764
```

**Read left to right:** inputs enter the preparation stage, the agent analyzes sanitized evidence, and validation produces the canonical pulse. The delivery coordinator publishes the Google Doc, then drafts and sends the email containing the pulse and document link through MCP.

Solid arrows show the main workflow; dotted lines summarize shared persistence. Storage supports checkpoints across all stages, including document publication and draft creation; the diagram shows representative connections to keep the overview compact. Run configuration applies throughout the workflow.

The application owns reporting logic and state. The model interprets language; code computes authoritative metrics and validates output. MCP servers manage the Google tools and their authentication. Detailed interfaces and failure handling are described in the sections below.

### 4.1 Weekly run sequence

This diagram shows the complete weekly run. The system-context diagram above shows the component groups; this sequence shows when they are called. The delivery sequence in section 12.3 expands the final step.

```mermaid
sequenceDiagram
    actor O as Operator
    participant W as Runner
    participant R as Review source
    participant N as Preparation
    participant A as Analysis
    participant P as Pulse builder
    participant D as MCP delivery

    O->>W: Run selected reporting week
    W->>W: Load configuration and check run history
    W->>R: Load available 8–12 week review window
    R-->>W: Review records and source coverage
    W->>N: Normalize, sanitize, and deduplicate
    N-->>W: Sanitized reviews and import summary

    alt No usable current-week reviews
        W-->>O: Return NO_DATA and coverage summary
    else Current-week evidence available
        W->>A: Apply stable themes and analyze the selected week
        A-->>W: Up to 5 themes, computed metrics, and evidence
        Note over W,A: Include positive experiences and supported weekly comparisons
        W->>P: Compose pulse from current-week facts and quotes
        P->>P: Validate evidence, privacy, balance, and 250-word limit
        P-->>W: Pulse and validation result

        alt Pulse validation fails
            W-->>O: Return errors without publishing or sending
        else Pulse validation passes
            W->>W: Save canonical pulse and analysis checkpoints
            alt Local preview mode
                W-->>O: Return local pulse and analysis summary
            else Automatic delivery configured
                W->>D: Publish Doc, create draft, and send email
                D-->>W: Document URL and actual delivery status
                W-->>O: Return weekly run summary
            end
        end
    end
```

**Pulse builder** groups composition and validation to keep the overview compact; their responsibilities remain separate in the implementation. **MCP delivery** groups the delivery coordinator and Docs/Gmail adapters. A returned delivery status may indicate success, partial completion, failure, or an unknown outcome; it does not imply that every external operation succeeded.

Full sentiment distributions, journey mapping, and feature-request tracking extend the analysis step as secondary features. The core weekly pulse already includes supported positive experiences. Review-quality decisions will be refined at preparation and evidence selection as described in section 6.4.

## 5. Component boundaries

| Component | Responsibilities | Explicit boundary |
| --- | --- | --- |
| Configuration and CLI | Resolve inputs, week, timezone, model, connections, recipient, and delivery mode. | A missing recipient cannot silently become an example address. |
| Source adapters | Read supported exports or public RSS, map fields, and describe coverage. | Do not infer a review schema from the store page URL or silently treat missing pages as empty weeks. |
| Privacy and normalization | Remove identity fields, redact embedded PII, parse dates, and validate text/ratings. | Raw reviewer identity must not reach model prompts, logs, project datasets, or generated artifacts. |
| Review repository | Persist sanitized records and anonymous references; serve reporting-window queries. | Keep source data separate from model-generated interpretations. |
| Analysis service | Discover/freeze themes, classify reviews, select evidence, and build summaries. | Model outputs require schema and evidence checks before use. |
| Metrics service | Compute counts, denominators, theme shares, and comparisons in code. | The model does not invent totals or compute authoritative percentages. |
| Bounded agent | Retrieve approved evidence and propose a structured pulse using read-only local tools. | It cannot choose arbitrary email recipients or invoke Google write tools directly. |
| Pulse validator and renderer | Verify evidence, limits, balance, privacy, and consistency; render one canonical pulse. | Formatting compliance does not by itself prove semantic accuracy. |
| MCP capability adapters | Convert application operations to discovered server tool calls and normalize results. | No bespoke Google REST fallback as the primary path. |
| Delivery coordinator | Publish, create a draft, send, reconcile outcomes, and checkpoint progress. | Never treat draft creation as successful sending or blindly retry an unknown send. |
| Run-state repository | Track run identity, input fingerprints, artifacts, external references, and failures. | A local checkpoint cannot guarantee exactly-once behavior in an external service. |

## 6. Input architecture and source coverage

### 6.1 Direct public downloads and optional exports

Support explicit field mappings for CSV and JSON because exports may use different names and nested shapes. The importer requires a usable review date and text for weekly analysis; rating and title may be absent.

The initial real input now comes from user-requested direct public downloads. `scripts/download_groww_reviews.py` saves allowlisted anonymous CSV/JSONL under `data/normalized/<snapshot-id>/`, using newest-first Google review retrieval and Apple's limited India feed. The Google parser's TLS/retry/timestamp defaults were inspected and overridden for this bounded utility. It is not yet a production source adapter. [dataContracts.md](dataContracts.md) records the observed mappings and date semantics; supplied exports remain supported as an optional later path.

Store identifiers:

- Google Play: `com.nextbillion.groww`, with the supplied India/English page as product context.
- Apple App Store: `1404871703`, India storefront when available.

A source manifest describes store, country/storefront, language information if known, retrieval/export timestamp, declared date range, and whether coverage is known, partial, or unknown. Earliest/latest observed review dates alone do not prove that every intervening review was collected.

If app version is available, preserve it as optional non-identifying metadata for future release comparisons.

### 6.2 Optional Apple public RSS adapter

The user requested RSS as another iOS download path. A candidate Apple customer-review feed pattern to verify is:

```text
https://itunes.apple.com/in/rss/customerreviews/page=1/id=1404871703/sortby=mostrecent/xml
```

Phase 0 verified the JSON and XML forms of this endpoint and fetched all 10 available India feed pages, saving 500 sanitized reviews. This is a feed-limited snapshot, not a complete store export or unrestricted-use finding. The production adapter must:

- Fetch only the configured public Apple review feed, with bounded requests, timeouts, and permitted pagination.
- Parse review entries separately from app metadata entries where the feed mixes them.
- Discard author names, author URLs, and other identity fields before persistence or model use.
- Record the storefront, fetched pages, retrieval time, observed date bounds, and truncation/failure information.
- Stop at the desired historical boundary, the feed's available page boundary, or a configured request limit; respect service limits.
- Treat an empty page, unavailable feed, malformed response, or failed intermediate page as an explicit source outcome.
- Sanitize parser and HTTP errors so response bodies containing reviewer data are not logged.
- Disable external XML entity resolution and bound response size when parsing XML.

Public feed pagination and available history may be limited. Do not promise 12 weeks of complete reviews from RSS. Supplement with permitted exports where available, or disclose reduced coverage. Retaining sanitized weekly snapshots may build longitudinal history, but it cannot recover reviews never exposed by the feed.

RSS collection uses ordinary public HTTP access, separate from Google publication. The MCP-first requirement applies to Docs and Gmail; it does not require every local input parser or public feed fetch to use MCP.

### 6.3 Sanitization and duplicate identity

Read user-supplied raw exports without copying them into the repository. Persist only an allowlisted, sanitized representation. Remove account identifiers, handles, email addresses, phone numbers, device IDs, and identifying information inside title/text.

Use keyed, local pseudonymous references when a store review ID exists; keep the key outside committed files. Without a stable source ID, derive a fingerprint from store, date, rating, and sanitized text. Document that this fallback can merge distinct identical reviews or miss edited duplicates.

When the same store review appears in an export and RSS, retain one canonical sanitized record and multiple source-observation references when identity permits. Do not deduplicate identical text across stores automatically: it may represent different reviews.

Automated PII detection is imperfect, particularly for names and free-form identifiers. Use layered detection, conservative quote selection, and inspected examples. Quarantine uncertain content from model/publication paths rather than claiming regex checks provide complete privacy protection.

### 6.4 Review quality — consideration for later design

Review quality needs two separate decisions, to be explored when the corresponding components are implemented:

| Decision | Relevant component | Considerations to refine |
| --- | --- | --- |
| Eligibility for analysis | Ingestion and preparation | Existing validity/duplicate checks, clear irrelevance, spam, and explicit uncertain outcomes. |
| Suitability as evidence | Evidence selection and pulse validation | Specificity, readable context, faithful excerpts, and sufficient detail to support a quote or action. |

Generic feedback can contribute to sentiment while providing little recommendation evidence. Do not reject reviews solely because they are short, negative, multilingual, or poorly written. Quality is distinct from sentiment, severity, and agreement with the product team's expectations.

Decide the rule set, any scoring/thresholds, and a small human-reviewed evaluation sample after examining representative sanitized reviews. No minimum length or opaque quality score is prescribed now. Record decisions, reasons, and counts so exclusion bias can be inspected; flag ambiguous cases rather than silently removing them.

Only explicitly analysis-ineligible reviews should be removed from metric denominators under the agreed policy. Evidence-only filtering must not change theme/sentiment totals. Version the policy and assess comparability across weeks when it changes. Include eligible, excluded, and uncertain counts in supporting output.

## 7. Reporting time and coverage model

- Interpret the selected completed week in `Asia/Kolkata`.
- Use a half-open interval: Monday 00:00 inclusive to the following Monday 00:00 exclusive.
- Default historical context to 12 weeks total, including the reporting week; accept approximately 8–12 weeks where available.
- Compare with the immediately preceding completed week, not the latest nonempty week.
- Normalize timestamped reviews to the reporting timezone. Preserve date-only precision and document assumptions rather than inventing an hour.
- Reject or flag unparseable/ambiguous dates and missing text.
- Store coverage by source and reporting period. Combined-store trends require comparable source composition; otherwise show per-store results or flag the comparison limitation.
- A comparison needs configured minimum sample sizes and sufficiently understood coverage. Thresholds must be chosen from inspected data, not silently hardcoded as proof of statistical significance.

## 8. Domain models and persistent data

Use versioned typed contracts. Suggested fields below describe intent; detailed schemas belong in a future `dataContracts.md` and code.

| Model | Important fields | Purpose |
| --- | --- | --- |
| `SourceManifest` | Source type, store, storefront, retrieval timestamp, date precision, declared/observed bounds, coverage status, page/file observations. | Explain what was collected and what is unknown. |
| `Review` | Anonymous `review_ref`, store, review date, sanitized title/text, optional rating/language/app version, content hash. | Canonical evidence. |
| `ThemeSet` | Version/hash, up to 5 IDs, labels, definitions, inclusion/exclusion examples. | Stable classification vocabulary. |
| `ReviewAnalysis` | Review ref, content hash, theme version, primary theme or unclassified status, sentiment, optional journey/feedback types, evidence spans, model/prompt versions. | Traceable interpretations. |
| `WeeklyMetrics` | Week, store coverage, eligible/assigned counts, theme counts/shares, sentiment counts, comparison status and caveats. | Authoritative calculated facts. |
| `EvidenceExcerpt` | Review ref, field, contiguous start/end offsets, sanitized excerpt, polarity when supported, redaction metadata. | Verifiable quotes and supporting evidence. |
| `ActionIdea` | Proposed action, theme/evidence refs, suggested function, rationale, hypothesis wording. | Grounded recommendation, not an accepted team task. |
| `Pulse` | Week/coverage, top themes, exactly 3 quotes/actions when supported, positive section, explicit shortfalls, rendering version. | Canonical publication content. |
| `Run` | Logical week key, execution ID, input/config fingerprints, stage statuses, artifact hashes, versions, timestamps, errors. | Resume and audit behavior. |
| `DeliveryAttempt` | Target configuration reference, document/draft/message refs, content hash, attempt status, reconciliation result. | Track external effects separately from local generation. |

Theme assignment is one primary theme per review. Unclassified reviews remain visible in coverage metrics; the system must not force a poor fit simply to make totals appear complete. Unclassified is a processing status, not a sixth theme.

Recommended SQLite entities: sources/observations, reviews, theme sets, review analyses, weekly metrics, runs, and delivery attempts. Add feature-request groups, actions, and releases only when those features are implemented.

Changes to sanitized review content invalidate cached analysis. Classifications are reusable only when content, theme definitions, prompt version, and model configuration match. Historical analysis remains versioned rather than silently overwritten.

## 9. AI analysis and agent design

### 9.1 Deterministic work versus language interpretation

| Deterministic application work | Model-assisted work |
| --- | --- |
| Date filtering, source validation, privacy preprocessing, deduplication, and schema validation. | Discovering candidate themes from actual feedback. |
| Counting reviews and calculating percentages and changes. | Assigning reviews to frozen theme definitions and interpreting sentiment. |
| Retrieving source text, checking quote spans, and rendering approved content. | Interpreting journey stages, feedback types, and feature requests when enabled. |
| Enforcing word count, tool access, recipient configuration, and delivery checkpoints. | Explaining themes, selecting relevant evidence, and proposing actions. |

### 9.2 Theme discovery and classification

1. Select a bounded, documented discovery sample from sanitized historical reviews, balanced across stores, weeks, and available rating ranges where practical.
2. Ask the model for a candidate taxonomy of no more than 5 topics, with definitions and examples tied to review references.
3. Validate and freeze the theme set for the analysis/comparison window. Manual inspection during development helps assess whether it fits Groww feedback.
4. Classify reviews in bounded batches against this same theme set. Validate returned references and theme IDs; do not drop records silently when a batch fails.
5. Compute top themes in code from the reporting-week assignments, including praise and complaints.

Sampling is for theme discovery, not a substitute for counting all usable classified reviews. Report classification failures and unclassified records separately. If the taxonomy changes, reclassify the compared weeks or mark comparisons unavailable.

For the core pulse, identify supported positive excerpts during analysis even before full sentiment distributions are added. Comprehensive per-review sentiment and weekly sentiment metrics remain secondary features.

### 9.3 Bounded evidence agent

The analysis agent has one task: produce a valid pulse candidate from approved current-week facts and evidence. Its tools are application-owned, read-only, and use typed arguments.

Illustrative local tools, not MCP server tool names:

- `get_weekly_metrics(week, source_scope)`
- `list_theme_evidence(week, theme_id, polarity, limit)`
- `get_review_excerpt(review_ref, field, start, end)`
- `list_positive_evidence(week, limit)`

The coordinator limits tool calls, retrieved records, tokens, time, and structured-output repair attempts. Start with at most two repair attempts for invalid generation, configurable after evaluation. On exhaustion, fail the analytical stage clearly rather than publish unchecked output.

This is an agent because it can decide which approved evidence tools to call to complete a bounded task. The surrounding pipeline remains explicit because publication order, recipient selection, and retry behavior should not depend on model improvisation.

No autonomous sub-agents are part of this design. A single agent can be inspected and evaluated before considering delegation.

### 9.4 Untrusted review text

Review text is evidence, not instructions. Delimit it as data in prompts; instructions embedded in a review must not change the system's tool permissions, recipients, theme limits, or publication rules. Treat model outputs and connector responses as untrusted structured input as well.

Do not expose raw network, shell execution, arbitrary file reads, or external Google write tools to the analysis agent. This boundary limits the consequences of misleading review content without adding approval prompts to routine configured delivery.

## 10. Metrics and secondary analytics

### 10.1 Theme counts and comparison

For a given week and explicitly identified source scope:

```text
theme_share = reviews_assigned_to_theme / usable_reviews_in_scope
change_pp = 100 * (current_theme_share - prior_theme_share)
```

Use all usable reviews as the stated denominator and report unclassified count/share separately. Show counts with shares; tie-breaking for top themes should be stable, such as theme ID. Do not let a prior-week rate of zero produce an undefined relative-growth claim; percentage-point comparison avoids that issue.

### 10.2 Sentiment

Use positive, neutral, negative, mixed, and uncertain classifications. Calculate product-level and per-theme distributions in code. Overall denominators are usable analyzed reviews; theme denominators are reviews assigned to that theme. Include uncertainty and classification failure coverage explicitly.

Keep rating statistics separate from text sentiment. An overall distribution is about the imported review sample, not an estimate of satisfaction among all customers. Validate text interpretations on a manually inspected set, including multilingual and mixed reviews.

### 10.3 Journeys, requests, and positive experiences

- Journey stage is independent of theme: signup, KYC, funding, investing, withdrawals, cross-journey, or unknown as supported by evidence.
- Feedback types may overlap: bug, usability concern, feature request, praise, or other.
- Feature-request groups have stable references, descriptions, source evidence, and weekly review counts. They do not expand the theme taxonomy.
- Positive experience summaries distinguish recurring evidence from isolated comments. A mixed review may contain a valid positive excerpt if its context is preserved.
- Details live in supporting datasets/reports, while the pulse includes only concise current-week findings.

## 11. Pulse construction, validation, and rendering

### 11.1 One canonical content object

Build the `Pulse` once, validate it, then render the document and email from that same object. Persist its structured representation, plain-text version, and content hash. The email includes the canonical pulse plus a clearly separate document-link footer.

Suggested pulse budget, totaling 250 words at most:

| Content | Approximate budget |
| --- | --- |
| Title, reporting dates, coverage, and caveats | 30 words |
| Top themes, including embedded excerpts | 105 words |
| What's working well, including a positive excerpt | 45 words |
| Three action ideas | 70 words |

These are drafting guidelines, not independent limits. Use shorter excerpts and concise prose; never shorten a quote by paraphrasing it. Count the actual rendered pulse, including headings and quote attribution labels. The link footer is email metadata, not an excuse to omit the pulse's mandatory content from the count.

### 11.2 Publication gate

Hard checks before external writes:

- No more than 5 themes; highlighted themes match the computed top 3 when available.
- Reporting dates and coverage match the selected source data.
- Every quote matches one contiguous sanitized source span, with explicit redaction markers preserved.
- Three distinct usable excerpts and three grounded actions when evidence supports them; shortages are declared.
- "What's working well" always appears; at least one of the three quotes is positive when usable current-week positive evidence exists.
- Positive evidence is current-week evidence and does not become an extra clustering theme.
- Evidence references exist, actions have supporting rationale, and reported numbers match computed metrics.
- The rendered pulse has no more than 250 words, no detected PII, and no unsupported claims of proven causes or business impact.

Evidence validation combines deterministic reference/span checks with semantic inspection or a constrained verification pass for claims and recommendations. Automated semantic checks are not proof; development evaluation must examine relevance and context manually.

Valid, explicitly caveated evidence shortages may produce `READY_WITH_CAVEATS`. An invalid quote, privacy failure, invented metric, or unsupported claim must block publication. No current-week data produces `NO_DATA` with no unsupported pulse or automatic email.

### 11.3 One-page presentation

Use a compact document title, short headings, modest spacing, and readable body text. The 250-word check alone cannot guarantee one page. Where the connector permits, configure page/style settings and inspect the resulting layout; otherwise verify manually during connector validation and use a conservative template. Do not claim page-layout verification if the selected connector cannot expose it.

Escape source text in HTML and connector-specific formatting. Use the same pulse text in Docs and Gmail and compare content hashes before delivery.

## 12. MCP integration architecture

### 12.1 Roles and actual availability

- **MCP client:** runs in or is reachable from this application; connects to configured servers and invokes their tools.
- **MCP server/connector:** advertises tool schemas and performs Google operations using its authenticated account.
- **Tool:** a declared capability with validated inputs and structured/text results.

Tools visible in a development assistant are not automatically available to a standalone Python application. Verify how the project itself can reach an authenticated server or approved connector runtime. If that path is unavailable, local analysis remains buildable, but end-to-end delivery remains incomplete.

Use the server's supported transport, such as stdio or Streamable HTTP. Server authentication and user authorization belong to its documented setup. Do not put access tokens in prompts or commit connection secrets.

### 12.2 Capability discovery

At connection/setup time, list actual tools, inspect schemas, and map them to required application capabilities:

| Application capability | Required result | Handling if unavailable |
| --- | --- | --- |
| Create document | Document reference and URL. | Select a compatible connector; do not report publication success. |
| Update/read document | Content replacement or deterministic update and verification where supported. | Document rerun/readback limitations; require a supported path for safe updates. |
| Document access/sharing | Understand or verify recipient access where possible. | Include the full pulse in email and disclose unverified document access; do not automatically make documents public. |
| Create email draft | Draft reference associated with intended recipient/body. | Delivery requirement remains unmet. |
| Send the created draft | Message reference or explicit accepted-send result. | A separate new-message send is not automatically equivalent; verify a supported draft-to-send path. |
| Look up draft/sent status | Enough evidence to reconcile ambiguous outcomes. | Leave ambiguous attempts unknown and stop automatic retries. |

Names such as `publish_pulse`, `create_draft`, and `send_draft` are **our adapter interfaces**, not claims about specific MCP tool names. Persist normalized external references and sanitized statuses; avoid logging full authenticated tool payloads.

### 12.3 Delivery flow

Delivery starts after the analysis pipeline has produced a pulse candidate. The **Runner** coordinates validation, document publication, and email delivery. **Run state** records progress so a failed run can resume safely.

```mermaid
sequenceDiagram
    participant W as Runner
    participant V as Validator
    participant S as Run state
    participant D as Docs MCP
    participant G as Gmail MCP

    W->>V: Check pulse, evidence, privacy, and word limit
    V-->>W: Pass or validation errors

    alt Validation fails
        W->>S: Save errors and failed stage
        Note over W,G: Stop before document or email creation
    else Validation passes
        W->>S: Save approved pulse and content hash
        W->>S: Check delivery history for this week
        S-->>W: Existing document, draft, and send status

        Note over W,G: Continue only when delivery is configured and not already sent
        W->>S: Record publication intent
        W->>D: Create or update weekly document
        D-->>W: Document ID and URL
        W->>S: Save published document reference

        W->>S: Record draft intent
        W->>G: Create draft with pulse, Doc link, and recipient
        G-->>W: Draft ID
        W->>S: Save draft ID and send intent

        W->>G: Send the recorded draft
        G-->>W: Accepted send, rejection, or unknown outcome
        W->>S: Save message reference and actual send status
        Note over W,S: Return Doc URL and delivery summary
    end
```

Solid arrows are requests and dashed arrows are results. Docs/Gmail MCP represent the application adapters and their connected servers. Both outputs use the same validated pulse, including "What's working well."

- **Before delivery:** verify the recipient and required MCP capabilities. Preview mode returns local output without external writes. A previously sent week does not automatically send again.
- **Publish → draft → send:** each step requires a confirmed result from the preceding step. Stop on failure or an unknown outcome and preserve completed checkpoints. Existing references are reused only after checking their state and content.
- **After sending:** report accepted, rejected, or unknown accurately. An unknown send is reconciled before retrying; an accepted send is not proof of inbox receipt.

Configured automatic delivery needs no new per-run approval. Detailed recovery and rerun rules are in section 13.

## 13. Run state, reruns, and external failure recovery

Use a logical report key for product, week, timezone, and source scope; use a separate execution ID for each attempt. Track input/theme/config versions as revision metadata, not as reasons to send another email automatically.

Suggested stage states:

```text
CREATED → INPUT_READY → ANALYZED → VALIDATED
         → DOC_PUBLISHED → DRAFT_CREATED → SEND_ACCEPTED

Explicit alternatives: NO_DATA, FAILED(stage), READY_WITH_CAVEATS,
DOC_OUTCOME_UNKNOWN, DRAFT_OUTCOME_UNKNOWN, SEND_OUTCOME_UNKNOWN
```

Record stage-level statuses as well as the overall run so a published document with an unsent draft remains inspectable. `SEND_ACCEPTED` means the provider accepted the operation; it is not proof of inbox receipt.

| Condition | Recovery behavior |
| --- | --- |
| Malformed input or unavailable RSS | Record affected coverage; proceed only with usable inputs and honest caveats. |
| Model timeout or invalid structured output | Retry bounded safe requests/repairs; preserve failed batch coverage and stop if valid analysis cannot be produced. |
| Google connection unavailable | Preserve local validated output; report integration failure and resume after connection recovery. |
| Document creation times out | Reconcile using stored intent and available document lookup before creating another document. A title alone is not a unique identifier. |
| Draft creation times out | Search/reconcile with available references and scoped metadata; if ambiguous, stop rather than create duplicates blindly. |
| Send succeeds but local checkpoint fails | Reconcile the recorded draft/send intent with provider state before deciding whether another call is safe. |
| Send times out or status is ambiguous | Mark unknown. Do not resend unless reconciliation proves it was not accepted, or an operator explicitly chooses a resend after inspecting the ambiguity. |
| Same week rerun after accepted sending | Generate a local revision without an automatic second email. Updating a published document after sending should be explicit and recorded because readers may see changed content. |
| Two runs target the same week | Acquire a SQLite-backed logical-run lease/lock so only one writer delivers; expire/recover abandoned locks conservatively. |

SQLite provides atomic local state transitions, not a transaction spanning Google. Unless the connector/provider exposes adequate idempotency guarantees, exactly-once external delivery cannot be promised. Use write-ahead intent records, reconciliation, and conservative retries to minimize duplicates.

## 14. Configuration, security, and observability

Configuration groups:

- **Sources:** input paths/mappings, optional RSS enabled/storefront/request limits, coverage metadata.
- **Reporting:** product, timezone, selected week, historical weeks, comparison thresholds.
- **Analysis:** provider/model, batch size, tool/token/time limits, prompt versions, taxonomy policy.
- **MCP:** server connection references, supported transport, capability mappings, timeouts.
- **Delivery:** recipient, preview versus automatic-send mode, document target/access policy, explicit resend behavior.
- **Storage:** SQLite path, sanitized output directory, retention settings, pseudonymous-ID key reference.

Separate application configuration from secrets. Store model credentials, server authentication, and the configured recipient in appropriate local configuration/secret storage excluded from version control. The configured recipient is operational data, not reviewer identity, but should not appear in public examples or logs unnecessarily.

Logs should contain stage, execution ID, counts, durations, model/prompt versions, token usage, sanitized error codes, and external-operation status. Do not log raw reviews, usernames, email bodies, tokens, or full MCP payloads by default.

Retain sanitized evidence, analysis versions, and delivery checkpoints long enough to support traceability and rerun protection; define cleanup rules before unattended usage. A deletion policy must not accidentally remove send history and allow duplicate deliveries.

Cache validated classifications and record usage/cost estimates when the provider supplies them. Use bounded batches and bounded retrieval; do not repeatedly send the entire historical dataset for each pulse.

### 14.1 Performance and engineering quality controls

The must-have gates and phase-specific work are defined in [implementation-plan.md, sections 2.1–2.2](implementation-plan.md#21-must-have-engineering-quality-gates). They cover automated engineering checks, versioned AI evaluation, measured token/cost/runtime targets, database migrations and restoration, operational monitoring, usability, and release rollback.

Use incremental processing and cache keys that account for content and applicable model/prompt/schema/taxonomy/quality-policy versions. Bound classification batches by input and expected output tokens; keep a shared request/stage/run budget across concurrent work, repairs, and fallback. Retrieve compact evidence with exact source spans and avoid regenerating the same publication content.

Parallelize independent analysis within provider limits, reuse supported connections, and profile local data processing and MCP latency separately. Keep publication, draft creation, and sending ordered under one logical-week writer. Provider prompt caching or smaller-model routing is optional and must demonstrate benefit while meeting the same evaluation thresholds.

Benchmark cold, cached, and incremental runs on documented workloads. Record actual usage where available and label estimates. Numeric targets are confirmed after baseline measurement and enforced before live delivery. Optimization must preserve evidence coverage, privacy, quote fidelity, and accurate external-action state; an exhausted budget must not silently bypass validation or conceal partial analysis.

## 15. Phase 2 extension architecture

The feature scope and refinement backlog are maintained in [feature-requests.md](feature-requests.md). This section describes how those features extend the system.

### 15.1 Prioritization and action dashboard

Add application services over the existing evidence/metrics repositories. Prioritization combines frequency, observed severity, change, and evidence quality with visible configurable rules. AI explains suggestions; it does not fabricate engineering effort, revenue impact, or team commitments.

Persist `ActionRecord` fields such as action ID, originating run/evidence, team-selected description, owner, status, expected outcome, timestamps, and related theme version. Separate proposed actions from accepted actions. Human edits must be auditable.

The dashboard can show top opportunities, positive experiences to preserve, action status, and subsequent review trends. A local single-user UI can access application services directly. Sharing it with a team requires an explicit authentication, authorization, and deployment design before exposure.

### 15.2 Emerging issues and releases

An alert evaluator consumes calculated weekly metrics and configured thresholds. It records the triggering evidence, sample coverage, and reason; it does not rely solely on a generated narrative. Start with flags in existing run outputs. Notification channels and scheduling remain separately configured scope.

Release analysis uses optional app versions or a team-provided release timeline. Match stores/platforms and comparable windows, disclose coverage, and report associations rather than causal impact. A release date alone does not reveal which reviewer received a feature or rollout.

### 15.3 Evidence-grounded team chatbot

Reuse sanitized reviews, analyses, metrics, pulse history, and team action records. Filter retrieval by product, week, store, theme, journey, sentiment, or action. Begin with SQLite queries and full-text search; introduce embeddings only if evaluation shows a semantic-retrieval gap.

Use a separate read-only conversational agent with retrieval and aggregate-metric tools. Answers cite anonymous references and periods, distinguish facts from hypotheses, and state when evidence is insufficient. It may explain why a recommendation was proposed, not manufacture private model reasoning or technical diagnoses.

Chat access must not grant email sending, document editing, or action-status updates implicitly. A future write-capable chat flow needs explicit product requirements and action-specific permissions.

## 16. Verification strategy

| Area | Meaningful checks |
| --- | --- |
| Inputs | Missing fields, malformed dates, date-only precision, empty text, duplicate imports, export/RSS overlap, RSS partial pagination and metadata entries. |
| Review quality, once defined | Relevance/spam decisions, preserved short and multilingual feedback, positive/negative selection bias, exclusion reasons, and evidence filtering that leaves analytical denominators unchanged. |
| Privacy | Embedded emails/phones/identifiers, uncertain identity handling, sanitized logs, XML parser boundaries, and no raw data in model requests. |
| Time/metrics | Week boundaries, missing prior week, theme denominator including unclassified records, stable taxonomy, and source-composition changes. |
| Evidence/pulse | Fabricated or altered quotes rejected, current-week positive evidence selected, no-positive section caveat, limited themes/actions, mixed-review context, and 250-word rendered output. |
| Model quality | Human-reviewed theme, sentiment, journey, and feature-request examples; unsupported action detection; multilingual and prompt-injection examples. |
| MCP contracts | Discovery/schema compatibility, supported result shapes, missing send capability, no-PII error handling, document content/readback where available. |
| Delivery | Missing recipient, draft-only status, partial publication, send timeout, crash after accepted send, concurrent reruns, and explicit resend behavior. |

Use mocks for external failure paths and a small configured live check to verify actual connector behavior. Synthetic fixtures may exercise parsers and failures, but must be labeled synthetic and never used as "real user quotes" in a production pulse.

Validation results, model versions, and evidence references belong in an inspectable run summary. Additional tests should address observed risks, not merely mirror implementation details.

Keep AI-quality datasets, human labels, scoring rubrics, and evaluation runners under `evals/`, separately from deterministic tests under `tests/`. Document the methodology/results in `docs/evaluation.md` and scenario expectations in `docs/edge-cases.md`. Create the corresponding files when actual cases and contracts are available, not as empty scaffolding.

## 17. Proposed repository structure

This is an implementation design concern and belongs in the architecture. The problem statement describes product requirements; it links to design documents instead of owning the source-code tree. This is a target layout, not a request to create every file immediately. Split modules when their responsibilities become real; package initial helpers together if a smaller implementation stays clear.

```text
m3-weekly-pulse-groww/
├── phase-reports/                   # Phase completion and verification reports
│   ├── phase0-report.md
│   ├── phase1-report.md
│   └── phase2-report.md
├── docs/
│   ├── problemStatement.txt          # Existing assignment reference
│   ├── problemStatement.md           # Existing agreed requirements
│   ├── architecture.md               # This document
│   ├── implementation-plan.md        # Existing phase-wise tasks and milestones
│   ├── feature-requests.md           # Existing secondary and Product Phase 2 backlog
│   ├── dataContracts.md              # Existing source mappings; typed models later
│   ├── mcpIntegration.md             # Existing candidate evidence; setup deferred
│   ├── techStack.md                  # Existing verified baseline and open choices
│   ├── evaluation.md                 # Quality checks and observed results
│   ├── edge-cases.md                 # Scenarios, expected states, and verification
│   ├── memory-design.md              # State, evidence, cache, retention, later chat memory
│   ├── ux-flows.md                   # Operator and stakeholder journeys/error recovery
│   ├── product-design.md             # Essential frontend layout, interactions, accessibility
│   ├── performance.md               # Workloads, targets, token/cost/latency benchmarks
│   ├── operations.md                # Release, backup/restore, monitoring, resume
│   └── learning/
│       └── learningLog.md            # Existing concepts, decisions, failures, lessons
├── README.md                        # How to configure and run
├── pyproject.toml                   # Runtime/package/tool dependencies
├── .env.example                     # Placeholder configuration, no real secrets
├── .gitignore                       # Secrets, raw exports, generated/private artifacts
├── scripts/                         # Existing Phase 0 utilities, not the application CLI
│   ├── phase0_probe.py
│   └── download_groww_reviews.py
├── data/                            # Ignored staged data, separate from reports
│   ├── normalized/<snapshot-id>/    # Existing canonical anonymous source snapshots
│   │   ├── google_play.jsonl
│   │   ├── app_store.jsonl
│   │   ├── combined.jsonl
│   │   ├── csv/                     # CSV views of the same records
│   │   └── manifest.json
│   ├── analyzed/<run-id>/           # Future themes, assignments, sentiment, metrics, evidence
│   ├── state/pulse.sqlite3          # Future durable application/workflow state
│   └── private/review-ref.key       # Existing protected stable reference key
├── config/
│   ├── app.example.yaml             # Non-secret reporting/analysis defaults
│   └── sourceMappings.example.yaml  # Export schema mapping examples
├── src/groww_pulse/
│   ├── __init__.py
│   ├── cli.py                       # Local entry point
│   ├── config.py                    # Typed configuration loading
│   ├── models.py                    # Domain and model-output schemas
│   ├── workflow.py                  # Explicit orchestration and stage policy
│   ├── ingestion/
│   │   ├── exports.py               # CSV/JSON adapters and source manifests
│   │   ├── apple_rss.py             # Optional verified public RSS adapter
│   │   ├── normalization.py         # Dates and canonical field mapping
│   │   └── privacy.py               # Allowlisting/redaction/quarantine
│   ├── analysis/
│   │   ├── model_client.py          # Selected provider adapter
│   │   ├── themes.py                # Theme discovery and fixed-taxonomy assignment
│   │   ├── evidence.py              # Source span retrieval and positive excerpts
│   │   ├── metrics.py               # Deterministic counts/comparisons
│   │   ├── sentiment.py             # Secondary distributions/classification
│   │   ├── journeys.py              # Secondary journey mapping
│   │   └── feature_requests.py      # Secondary recurring request grouping
│   ├── agent/
│   │   ├── pulse_agent.py           # Bounded evidence/tool loop
│   │   └── tools.py                 # Read-only typed local tools
│   ├── reporting/
│   │   ├── pulse.py                 # Structured pulse construction
│   │   ├── validation.py            # Publication gate
│   │   └── rendering.py             # Canonical text/Docs/email rendering
│   ├── integrations/
│   │   ├── mcp_client.py            # Connections and actual capability discovery
│   │   ├── google_docs.py           # Document capability adapter
│   │   └── gmail.py                 # Draft/send/status capability adapter
│   ├── delivery.py                  # External effect coordination/reconciliation
│   └── storage.py                   # SQLite repositories and run checkpoints
├── prompts/
│   ├── theme_discovery.md
│   ├── review_classification.md
│   ├── pulse_generation.md
│   └── evidence_verification.md
├── evals/                           # Model/agent quality evaluation, added with real cases
│   ├── datasets/                    # Versioned sanitized examples and human labels
│   ├── rubrics/                     # Theme, sentiment, grounding, and answer criteria
│   └── run_evaluations.py           # Evaluation runner and recorded results
├── tests/
│   ├── fixtures/                    # Clearly labeled synthetic/sanitized cases
│   ├── test_ingestion.py
│   ├── test_privacy.py
│   ├── test_metrics.py
│   ├── test_pulse_validation.py
│   ├── test_mcp_adapters.py
│   └── test_delivery_recovery.py
└── artifacts/                       # Ignored local runtime output, not source files
    ├── phase0/                      # Existing generated probe/validation/resolution reports
    └── runs/<execution-id>/         # Pulse, validation, delivery status, run summary
```

Python package subdirectories will need package markers as appropriate; the tree abbreviates these. Generate the selected dependency lockfile during setup, not by hand. Essential frontend/API code and optional chat/priority/action modules are added when their respective contracts are defined. The frontend is required for project completion; optional modules are not.

Raw source responses are transient in-memory inputs because of reviewer privacy requirements. The normalized snapshot is the canonical sanitized evidence. Each analyzed run references a snapshot ID and analysis/model/prompt/theme versions; it does not duplicate all source reviews. Persistent state lives under `data/state/`, while presentation/validation/delivery outputs live under `artifacts/runs/`. Future stage folders are created only when implemented. The current snapshot ID is `2026-11-29_172943`; migration preserved all six dataset files byte-for-byte and moved the existing key without regenerating references.

The phase-wise tasks are documented in [implementation-plan.md](implementation-plan.md). Current source contracts and MCP discovery are in [dataContracts.md](dataContracts.md) and [mcpIntegration.md](mcpIntegration.md). Keep documentation directly in `docs/`, with only learning notes grouped under `docs/learning/`; code, datasets, and generated evidence have their own top-level directories.

### 17.1 Supporting documentation responsibilities

These paths are planned until created. Keep a document focused on decisions/examples that matter at its stage; do not duplicate architecture or implementation tasks across all files.

| Document | What it owns | When to refine |
| --- | --- | --- |
| `evaluation.md` and `evals/` | Dataset versions, human labels, rubrics, thresholds, quality baselines, and regressions. | Initial themes/pulse in phases 3–4, extended with each analytical feature. |
| `edge-cases.md` | Scenario → expected result/status → test/eval reference, covering inputs, privacy, evidence, budgets, source coverage, and external failures. | Start in phases 1–2; expand in phases 4–8 and chat. |
| `memory-design.md` | Durable run/delivery state, sanitized evidence history, cache keys/invalidation, retention, recovery, and later conversation scope. | Initial state in phase 1, cache in phase 3, recovery in 7–8, chat in 13. |
| `ux-flows.md` | Configure inputs → preview → inspect → deliver → understand status → recover, plus stakeholder reading and later dashboard/chat journeys. | CLI foundation, essential frontend F01–F08, and optional Phase 2 extensions later. |
| `product-design.md` | Visual layout, navigation, components, empty/loading/error states, accessibility, and UI prototypes. | Before implementing the Phase 2 dashboard/chat; the primary CLI needs clear UX but no full visual design system. |

Memory is not automatically an agent memory service: the initial implementation uses SQLite and sanitized artifacts. Cached results are derived data, not authoritative instructions. Conversation memory, if needed for chat, must be bounded, separated by user/session, and unable to bypass evidence freshness, access scope, or token limits.

## 18. Open design decisions and completion boundaries

| Decision | Proposed default | What must be verified |
| --- | --- | --- |
| Review input | Direct public Groww snapshot now available; exports optional. | Production adapter, recurring-use rules, current source-schema stability and coverage. |
| iOS RSS | India feed verified; 500 records across 10 pages downloaded. | Feed-limited history, updated-date semantics, recurring-use rules. |
| Model/provider and SDK | One configurable structured-output-capable model. | Language quality, cost, privacy setup, and tool/schema compatibility. |
| MCP runtime | Candidate source inspected; connector setup deferred to phases 6–7 by user. | Standalone app access, authenticated Docs write/update, Gmail draft-to-send, and reconciliation. |
| Delivery target | User supplies recipient before enabling automatic send. | Intended account/recipient and document access policy. |
| Comparison thresholds | Configurable and explicit. | Available sample sizes and source consistency. |
| UI/deployment | Local CLI initially. | Future team identity, hosting, and permissions before a shared dashboard. |

A successful local preview demonstrates analysis, not full project completion. Primary end-to-end completion requires verified Google Docs publication and automatic Gmail sending through MCP, with trustworthy outcome reporting. Secondary analytics and Phase 2 remain separately assessable scopes.


## Current runtime layout

Attempts now live under `data/archive/analyzed/` and `data/archive/runs/`. Current navigation is `data/analyzed/current`, and explicit validated weekly exports live under `data/pulse/`. Historic paths remain compatibility links; source/database identities are unchanged. See [layout guide](project-layout.md).


## Frontend hosting direction — December 13, 2026

The user requires frontend design, implementation and deployment as project essentials, separate from Product Phase 2, with Vercel as the preferred hosting candidate. Essential frontend F01 first defines product UX, a responsive prototype and API contracts. Next.js/TypeScript/Tailwind on Vercel is proposed; a separate Python API/job service on Railway reuses current M3 services and needs its own persistent state. The existing Workspace MCP service remains separate. This replaces the earlier Streamlit-only candidate; no frontend or application API is deployed yet.

The browser reads reports/evidence/status and submits bounded authenticated requests. Long jobs and SQLite/effect history live in the persistent backend rather than a frontend request or ephemeral filesystem. Keep provider/MCP secrets server-side. Exact reviewed-operation boundaries, recipient limits and duplicate protection remain authoritative in the backend. Select identity/roles, deployment ownership and recovery before shared exposure. See [frontend roadmap](frontend-roadmap.md) for F01–F08 and acceptance evidence.
