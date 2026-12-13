# Next completion action plan

Prepared December 13, 2026 (Asia/Kolkata). **Status: on hold.**

## Resume rule

This document prepares future work; it does not authorize starting implementation,
deployment, provider calls, scheduled jobs or external delivery. Resume only when
the user explicitly asks to continue M3 completion work. On resumption, inspect
current code and the latest deployment evidence before choosing the first
unfinished step. Do not repeat already-confirmed publication or email pilots.

Work in the order below, completing each applicable gate before enabling the
dependent capability. Continue authorized local preparation when an external
dependency is missing. Ask only for genuinely missing information or authorization
needed for a concrete prepared action; preserve authorization already given in
the session. Never infer permission for unattended sending from a manual pilot.

## Ordered backlog

| Order | Action | Completion evidence | Importance |
| --- | --- | --- | --- |
| 1 | Reconcile current production status and operational deadlines | Record deployed versions, public/API/owner access, volume and worker topology, and visitor delivery status without sending a test email. Verify the Railway configuration migration flagged for January 1, 2027; prepare and validate any required change. Refresh stale status summaries. | Critical for continued hosting; first step |
| 2 | Complete recovery and operational readiness | Back up application state, keys/configuration and both connector histories privately. Exercise full server-volume restoration in isolation with sending disabled, reconcile stale/unknown effects, and verify compatible rollback. Record operational owner, health checks and failure handling. Preserve confirmed sends and daily quotas. | Critical before expanded automation |
| 3 | Establish independent quality acceptance and inference targets | Obtain actual independent labels for the fixed 60-case set; evaluate against the existing versioned thresholds. Review quote context, action grounding, privacy, sentiment and language/length bias. Measure bounded live inference against agreed runtime/cost targets. Fix failures without relabeling predictions as ground truth or lowering thresholds to pass. | Critical before decision-grade automatic reports |
| 4 | Implement durable weekly refresh and analysis jobs | Reuse existing ingestion, analysis, validation and workflow services. Persist job IDs/checkpoints, support inspect/resume, preserve canonical report promotion, and expose truthful progress/failure states. Verify restart, concurrency, no-data and quota exhaustion. Complete an on-demand job before enabling a schedule; configure reporting timezone and freshness expectations. | Essential for recurring weekly use |
| 5 | Complete owner settings and frontend workflow | Persist reporting settings and private 1–5 recipients. Integrate authenticated job controls and exact Doc/draft/send review packages. Preserve backend recipient validation, week guards and unknown-outcome fences. Verify hosted owner/denied-user, responsive and accessible journeys. Check intended recipients can access any linked private Doc. | Essential for the original owner workflow |
| 6 | Resolve and implement unattended weekly delivery | Agree the server/host authorization policy explicitly, then implement the supported validated-report → Docs → recorded Gmail draft → send-existing-draft workflow. Verify idempotency, ambiguous outcomes, auth expiry and restart recovery. Enable scheduling/delivery only after the preceding quality, recovery and access gates pass. | Critical for original automatic-delivery completion |
| 7 | Complete production acceptance and handover | Prepare the exact live acceptance run for applicable authorization, demonstrate the frontend-to-delivery workflow, capture separate confirmed/failed/unknown outcomes, and verify safe rerun/recovery. Record versions, monitoring, backup/restore/rollback instructions and remaining limitations. Update primary acceptance checks only from evidence. | Essential final completion gate |

## Scope and boundaries

Public browsing and the separate three-per-India-day visitor email flow are already
deployed. One visitor send, duplicate replay and persistence after redeployment
were confirmed. They do not establish recurring analysis or owner bulk delivery.
Keep this working flow intact while completing the owner workflow.

Product Phase 2 prioritization, action tracking, emerging-issue alerts, release
impact and team chat are optional. Do not add them to this completion sequence
unless the user expands scope. Existing secondary analytics need acceptance,
not automatic reimplementation.

Report engineering checks, local behavior, hosted behavior, independent quality
review and external delivery separately. Gmail confirmation establishes sending,
not inbox receipt. Keep incomplete source coverage and private-Doc access limits
visible; do not claim complete collection or independent review without evidence.

## Source of truth

- [Deployment status and deadlines](deployment-plan.md)
- [Public access, visitor delivery and held work](public-access-and-email.md)
- [Original completion gates](implementation-plan.md)
- [Frontend requirements](frontend-roadmap.md)
- [Evaluation requirements](evaluation.md)
- [Operational workflow and recovery](operations.md)

Use the latest dated evidence when older sections conflict. This plan does not
mark any unfinished gate complete or change the project's on-hold status.
