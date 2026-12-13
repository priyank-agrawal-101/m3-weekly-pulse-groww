# M3 frontend and deployment roadmap

December 13, 2026 · User-required **project essentials**, separate from Product Phase 2. F01 now has a [product design and local data contract](product-design.md), supplied `DESIGN.md`, and a responsive clickable [Next.js implementation](../frontend/README.md). F03 is implemented locally against sanitized real W48/W49 snapshots; production API integration remains pending. **Next: F02 authenticated API/durable jobs and F04 persistent settings/reviewed operations.** A deployed M3 API and Vercel site do not yet exist.

The deployment foundation now has a locally verified read-only Python API and
implemented Google owner-login/server-side API integration. Live Google OAuth,
Railway/Vercel services and durable write jobs remain separate dependencies.
Follow [deployment-plan.md](deployment-plan.md) in D01–D06 order; current evidence
is in the [deployment foundation report](../phase-reports/deployment-step1-report.md).

## Proposed stack and hosting

| Component | Proposed choice | Responsibility |
| --- | --- | --- |
| Frontend | Next.js 16.4, React 19.3, TypeScript and CSS tokens | Responsive dashboard, reports/evidence, settings and reviewed workflow controls. |
| Frontend hosting | Vercel | Preview deployments, then production frontend. This is the user's proposed destination, not an existing deployment. |
| Application API/jobs | Separate Python service on Railway | Reuse M3 services for data access, durable jobs, validation and reviewed operations. |
| Persistent state | Separate Railway volume-backed SQLite initially | Preserve current checkpoints under one application replica; evaluate migration only if shared-write/replica needs justify it. |
| Google integration | Existing Railway Workspace MCP | Retain connector-managed authorization and scoped tools. Keep credentials out of the browser. |

Vercel serves the frontend and short server-side proxy requests. Long analysis jobs, SQLite and operation history must not depend on an ephemeral frontend filesystem or an HTTP request staying open. Start durable backend jobs and read progress/status from the UI. The application backend needs its own service/volume; do not reuse the Workspace MCP's state as the M3 database. Frontend login is distinct from Google connector authorization.

## Ordered tasks

| ID | Task | Completion evidence |
| --- | --- | --- |
| F01 — Locally demonstrated | Design the screens, navigation and API contract | `product-design.md`, desktop/mobile prototype, component/state specification and typed payloads. |
| F02 — Partial | Implement Python API and durable jobs | Read endpoints locally verified; durable operation requests and hosted recovery/access checks remain. Reuse current services/week guards. |
| F03 | Build the responsive frontend | Overview, weekly pulse, trends/sentiment, Product/Growth evidence and run history; sanitized fixtures first, then the real API. |
| F04 | Add settings and reviewed delivery controls | Validated 1–5 recipient entry; exact report/target/recipient review; truthful Doc/draft/send outcomes. No automatic allowlist/gate changes. |
| F05 | Validate essential user journeys | Responsive/keyboard/accessibility checks, UI/API tests and real report/evidence/recipient walkthroughs. |
| F06 | Deploy Vercel preview plus backend | Connected repository, passing builds, protected access, preview/production isolation, persistent backend and working preview URL. |
| F07 | Release production | Reviewed preview, authenticated API and working production URL; verify supported workflow outcomes and recovery. |
| F08 | Demonstrate essential project completion | End-to-end frontend/API/report/delivery walkthrough, operational owner, monitoring, backups and compatible rollback. |

F01 design and contracts were recorded before coding. The local implementation demonstrates seven views including Methodology, week selection, Google Play analytics, theme sentiment filters, source evidence, canonical Markdown download, recorded effects and a 1–5-recipient review preview. It exports 1,478 saved reviews without provider calls or historical-state changes. Recipient lists remain in browser memory; the UI cannot publish/send/resume or change backend gates. Local behavior is not production frontend completion. Verification is recorded in [frontend local report](../phase-reports/frontend-local-report.md).

**Essential completion:** a designed, implemented, validated and deployed frontend is required to call the project complete. It does not depend on implementing optional P01/P02 prioritization/action management.

## Essential screens

1. **Overview:** selected completed week, coverage/freshness, top themes, valued experiences and latest run/publication status.
2. **Weekly pulse:** canonical short report, exact quotes/actions, Doc link and validation/review state. Expand evidence into a detail panel.
3. **Trends and sentiment:** week selection and Google Play theme/sentiment filters, counts/denominators and percentage-point changes; unavailable reasons and uncertain sentiment remain visible.
4. **Product/Growth insights:** journeys, feedback types, request groups and recurring praise with anonymous evidence. Opportunities remain proposals.
5. **Run history:** stage progress, confirmed/failed/uncertain outcomes and safe inspection/resume. Unknown writes require reconciliation.
6. **Settings and review:** reporting period, connected-service status, private recipient chips and exact-action previews. Do not offer unattended mode as implemented.
7. **Methodology:** collection/classification steps, coverage and interpretation limits, workspace capabilities, and learning-project attribution. Keep caveats here in ordinary text rather than prominent alert banners.

Optional later: **priorities/actions** follow P01/P02 in Product Phase 2. Their absence does not postpone the essential frontend.

Reports and analytics now use public access; Google sign-in protects owner administration.
The visitor-email flow and held completion backlog are recorded in
[public access and email](public-access-and-email.md). Recipient access to the currently private Google Doc remains a visible delivery limitation until verified. Alerts/releases and chat remain Phases 12/13, not implicit MVP features.

## F01 deliverables

- User goals, navigation and screen hierarchy, prioritizing reading a pulse and inspecting evidence.
- Responsive wireframes and a small clickable prototype; visual style, typography, spacing, colors and reusable components.
- Week selection, Google Play scope and theme/sentiment filters, coverage/provisional indicators, evidence panels, recipient chips, progress states and confirmation previews.
- Keyboard/focus behavior, contrast, chart/table alternatives and accessible form errors.
- API payloads/access boundaries for reports, analytics, evidence, jobs, recipients and exact confirmations; no credentials/raw provider errors in responses.
- Authentication/roles and private-state handling, including no shared caching of recipient/operation details.
- Measured UI/API targets based on actual workload, verified during implementation rather than assumed.

## Deployment dependencies

Choose frontend authentication and owner/team allowlists before exposing real data. Vercel preview protection depends on the chosen plan; application/API authorization is still required. Confirm backend hosting, its own persistent volume, one-replica operation and async-job recovery. Configure origins, server-side environment variables and preview/production isolation; `NEXT_PUBLIC_*` must never contain provider/MCP credentials.

Preserve publication/send guards, restore fences, recipient limits, source caveats and independent-quality limitations. Hosting the UI does not enable unattended sending or resolve Doc access. Define production ownership, health inspection, backups and compatible rollback before launch.

See [implementation plan](implementation-plan.md), [feature requirements](feature-requests.md), [secondary analytics](secondary-analytics.md) and [operations](operations.md).
