# M3 deployment plan

December 13, 2026. Proceed in verified steps: Railway application API, owner login,
frontend integration, hosted preview, then reviewed jobs/delivery and production.
Google sign-in with an explicit owner allowlist is the selected access model.
The existing Google Workspace MCP remains a separate backend integration.

## Architecture and access

Browser → authenticated Next.js server on Vercel → authenticated M3 Python API
on Railway → private persistent read model and, later, existing SQLite/workflows.
The browser never receives `M3_API_TOKEN`, MCP tokens or provider credentials.
The Railway application service has its own volume and one replica; it must not
reuse the Workspace MCP service or volume. Public reviews are sanitized before
they enter the read model. No review data or runtime state is committed to Git.

Start the API with the validated, bounded `frontend-1` dashboard export as a
read model on its volume. This preserves the current frontend contract and the
selected canonical reports without porting analysis into HTTP request handlers.
The original SQLite database/evidence remain authoritative for future jobs;
serving this snapshot does not implement live analysis or durable job execution.

Google login will request only OpenID/profile/email, require a verified email,
and check the exact normalized email against `M3_OWNER_EMAILS` on the server.
Use a separate OAuth client for the frontend; it does not authorize Drive/Gmail.
Implement secure HttpOnly sessions, CSRF protection and server-side checks before
loading report data. Denied accounts must receive no private dashboard payload.
Configure callback URLs for the approved Vercel preview and production domains;
avoid granting arbitrary deployment domains access. Configure preview and
production secrets/owner scopes separately. Do not rely on paid preview protection
as a replacement for application authentication.

## Ordered steps and status

| Step | Work | Exit evidence | Status |
| --- | --- | --- | --- |
| D01 / F02a | Authenticated read-only Python API, typed read model, pagination/filtering, health/readiness, Railway runtime files | Local contract/access/privacy/error tests; real W48/W49 smoke; fail closed on absent/invalid credentials or data | Locally verified; image/hosting pending |
| D02 / F02b–F03 | Google owner sign-in and server-side frontend API loader | Verified allowlisted login, denied-account checks, no token in browser, API error/loading behavior | Code/local integration verified; live Google login pending OAuth setup |
| D03 / F06a | New Railway M3 service and private volume; securely seed verified read model | Hosted health/readiness, authenticated reads, denied reads, persistence/restart and one-replica checks | Blocked: observed Railway past-due subscription notice |
| D04 / F06b | Vercel preview with `frontend` root and server-only API configuration | Protected working URL; owner walkthrough; desktop/mobile/accessibility tests against hosted services | Blocked: Vercel signed out; separate account connection needs approval |
| D05 / F02c–F04 | Durable jobs and recipient settings, exact reviewed workflow controls | Persistent job IDs/state, idempotency, recovery/restore fences, recipient boundaries and truthful outcomes | Planned |
| D06 / F07–F08 | Production promotion and operations | Working production URL, owner/monitoring/backups/restore/rollback and end-to-end acceptance | Planned |

D01 does not expose write routes, automatic sending, live connector status or a
public job queue. Complete one step's exit checks before moving to the next.
Track engineering checks, local behavior, hosted behavior and external delivery
separately. Deployment remains unfinished until the relevant hosted checks pass.

## D01 API contract

All `/v1/*` endpoints require `Authorization: Bearer <M3_API_TOKEN>` from a trusted
server. Use a separate randomly generated credential of at least 32 characters;
reject missing/weak configuration at startup. No browser CORS allowlist is needed:
the Next server calls Railway. Responses are private/no-store, include no raw
provider errors or filesystem paths, and reject unsupported writes.

| Endpoint | Scope |
| --- | --- |
| `GET /healthz` | Public liveness only; no report or identity data |
| `GET /readyz` | Public ready/unavailable status without private details |
| `GET /v1/dashboard` | Bounded typed bootstrap matching the current frontend |
| `GET /v1/weeks` | Selected report weeks, periods and recorded status |
| `GET /v1/reports/{week}` | Canonical pulse, Markdown and recorded word count |
| `GET /v1/analytics/{week}` | Google Play analytics with original comparison limits |
| `GET /v1/evidence/{week}` | Google Play evidence; optional theme/sentiment/search, offset and limit (1–100) |
| `GET /v1/runs/{week}` | Canonical report's recorded run/effect state |

Read-model bounds: at most 8 MiB, 52 unique weeks, unique anonymous review IDs,
validated nested fields, count/denominator consistency and valid reporting weeks.
Unknown extra fields are removed at the API boundary. Missing/corrupt data is
unavailable, not an empty successful report or silently retained stale result.
Never infer Google publication/delivery from a frontend request.

## Hosting configuration and seed

Railway: Python 3.13, the API package extra, `$PORT`, `M3_API_TOKEN`, and
`M3_API_SNAPSHOT=/data/service/dashboard.json`. Mount a private volume at `/data`.
Use `/healthz` for initial service boot; confirm `/readyz` after secure seed.
The image contains code only and runs as UID 10001. Give that UID read access to
the seeded file (mode 0600) and its parent directories on the volume. Export and verify the read model locally with
`scripts/export_frontend.py --output ...`; transfer it through an authenticated
private deployment channel. Preserve bytes/hash and mode, replace atomically, and
verify authenticated reads. No unauthenticated upload endpoint is planned.

Vercel (D02–D04): root `frontend`; Next.js build; server-only `M3_API_URL`,
`M3_API_TOKEN`, Google OAuth client credentials, session secret and owner allowlist.
No secrets use the `NEXT_PUBLIC_` prefix. Remote API mode must fail closed; never
fall back to a local snapshot if remote authentication/configuration fails.

Required before hosted work: confirmed Railway/Vercel account access, selected
service/project/region/volume, approved owner email(s), Google OAuth client and
callback domains. These are setup dependencies, not fabricated completion.

The stable `next-auth` 4.24.15 package supports Next.js 16/React 19 and implements
the selected Google flow; no beta auth package is used. Configure
`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `NEXTAUTH_SECRET`, `NEXTAUTH_URL` and
`M3_OWNER_EMAILS`. The private owner allowlist is saved locally. OAuth credentials
are still missing, so a synthetic-session integration test is not actual Google
sign-in acceptance. See the [step report](../phase-reports/deployment-step1-report.md).

## Release and recovery

Keep preview and production isolation explicit. Record code/contract/snapshot
hashes, back up private state separately, and retain compatible prior releases.
Exercise restart and restored-state checks before write-capable jobs go live.
Preserve all existing operation identity, validation, recipient allowlist,
duplicate-send protection and unknown-write reconciliation rules. Monitoring
should report readiness and failed requests without tokens or review text.

See [frontend roadmap](frontend-roadmap.md), [operations](operations.md),
[product design](product-design.md) and [deployment step 1 report](../phase-reports/deployment-step1-report.md).

## Observed account dependencies

Native Chrome inspection found the existing Railway workspace signed in, with a
past-due subscription notice. Resolve billing before adding the M3 service; no
payment or existing MCP configuration was changed. Vercel is on its login screen.
Automatic approval review rejected starting Vercel Google sign-in because app-owner
login approval did not cover connecting that Google account to Vercel. Explicit
permission for that hosting-account sign-in is required before retrying.
