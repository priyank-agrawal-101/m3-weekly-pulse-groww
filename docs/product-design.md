# M3 frontend product design

December 13, 2026. F01 design and a local F03 frontend, using the supplied
[`DESIGN.md`](../DESIGN.md). This is an owner-only local application; authenticated
backend jobs and production deployment remain F02/F04/F06–F08 dependencies.

## Goals and layout

Help Product, Growth, Support and Leadership read the selected weekly pulse,
understand the sampled feedback, inspect evidence, and assess delivery readiness.
Use a navy sidebar, white/cool-gray workspace, indigo pill buttons, subtle mesh
in the overview header, thin display headings and tabular numbers. Use installed
system fonts rather than requiring a proprietary font or a network font request.

Desktop: 224px sidebar → page title and completed-week selector → Google Play sample count → screen content. Mobile: compact
brand header → horizontally scrollable navigation → stacked filters/cards.
Evidence opens in a native modal dialog with anonymous references and exact text.

| View | Content and task |
| --- | --- |
| Overview | Processed reviews, key theme count, positive feedback, feature requests, top themes, praise and recommended actions; links to pulse and evidence. |
| Weekly pulse | Canonical report, three quotes and supported proposals; download canonical Markdown, inspect source evidence and recorded publication state. Preserve the canonical report independently of analytics. |
| Trends | Source-scoped theme/sentiment counts, denominators, shares and immediately preceding-week percentage-point changes. Five sentiment labels including uncertain; per-theme sentiment table. |
| Product insights | Candidate requests, recurring praise, journey and overlapping feedback counts. Evidence and Growth hypotheses; no inferred revenue/retention or accepted roadmap claims. |
| Run history | Selected report's actual source execution/stages and recorded effects. Never treat archived attempts as a new run or imply sending from a created draft. |
| Methodology | Collection and classification, coverage/denominators, comparison limits, workspace capabilities, and learning-project credit to Priyank Agrawal. Caveats use ordinary text rather than alert styling. |
| Settings | Timezone, data freshness, connections; 1–5 validated distinct recipient chips and an exact local review preview. Recipients stay in component memory. No persistence, publish/send or resume operation is simulated. |

## Available evidence and semantics

W48 has 669 Google Play and 16 Apple reviews; W49 has 793 Google Play and zero
Apple reviews. Show zero as missing sampled coverage, not absence of issues.
Google Play W49/W48 comparisons are provisional: W48 was retrieved before week
end and analysis provenance differs. Apple and combined-store comparisons are
unavailable. W48 has no saved preceding-week analysis. Keep these reasons visible.
Topic shares divide by all eligible scoped reviews, not just classified themes.
Sentiment uses text labels, not stars. Unknown journeys and uncertain sentiment
remain included. Analytics use Google Play only; there is no source selector. Each theme exposes positive, negative, neutral, mixed and uncertain counts. Clicking a count opens that theme’s reviews with the matching sentiment selected; the evidence dialog supports switching sentiment and text search. Historical Apple inputs and canonical reports remain unchanged.

The loader reuses immutable report/analysis/snapshot inputs and validated saved
secondary labels. Generated browser payloads exclude identities, credentials,
recipients, provider errors, private paths and full operation requests. Historical
files and current report navigation are never changed. The snapshot is ignored by
Git and not placed in `public/`. Missing inputs yield an explicit setup state.

## Interaction and accessibility

All navigation and filters are labeled native controls. Focus-visible outlines,
skip link, native dialog focus trapping/Escape, text labels beside chart colors,
tables beside bars, form errors in a live region, and reduced-motion support.
Loading/error boundaries permit retry. Empty week/group/sentiment data gets a reason.
Week changes reset the evidence/review dialog. Sentiment filters operate within the opened evidence set; canonical pulse and recorded execution state remain tied to the selected week.

## Contract and deployment boundary

The local Next server reads a versioned, bounded `.data/dashboard.json` snapshot
and passes a typed [`DashboardData`](../frontend/src/lib/contracts.ts) to the client. No public data API or write route
is exposed. The refresh script opens SQLite read-only and performs no model calls
or external writes. This local contract is not an authenticated production API.

Future API: authenticated `GET /weeks`, `GET /reports/{week}`,
`GET /analytics/{week}?store=…`, bounded/paginated `GET /evidence`,
`GET /jobs/{id}`, private `GET/PUT /recipients`, and explicit reviewed operation
requests returning durable job IDs. Every write binds report content hash, week,
target and recipient list; preserve existing validation, allowlists, deduplication,
unknown-write reconciliation and restore fences. Never expose MCP tokens or
accept client-side readiness as authorization. Owner identity, origins, Railway
volume and job recovery must be verified before real data is deployed on Vercel.

Validation targets: desktop/mobile without horizontal page overflow; core
read/filter/evidence/download/review journeys by keyboard; consistent counts
against stored inputs; useful missing-data behavior; production build and type
checks. Report measured browser outcomes separately from future hosting checks.

The overview uses “Understand what matters. Know where to focus next.” instead of quote/proposal counts. Topic coverage remains transparent in Methodology, where its meaning is explained; it is not treated as a confidence score or headline KPI. The footer identifies this as a learning project by Priyank Agrawal.
