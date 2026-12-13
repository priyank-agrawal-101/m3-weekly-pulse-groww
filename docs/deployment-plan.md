# M3 deployment plan

December 13, 2026. The selected access model now opens reports and analytics
without login, with Google sign-in retained only for owner administration.
Visitor email delivery uses a separate persistent three-per-day India-calendar
quota and dedicated Gmail MCP capability. No bot verification is required for now.
See [public access and email rollout](public-access-and-email.md) for the current
interfaces, configuration, companion patch, verification and manual deployment steps.

**On hold:** remaining project-completion work, including scheduled refresh,
owner bulk-delivery controls, persistent owner settings, independent quality
acceptance and broader operational finalization. The visitor queue is included
in the current implementation; it does not resume that broader backlog.

The new implementation is local. Existing hosted deployment observations below
remain historical evidence; no new production deployment or live mail is claimed.

## Architecture and access

Public browser → Next.js server on Vercel → scoped M3 Python API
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
loading administration data. Public reports do not require a session; denied
accounts must receive no private administration payload.
Configure callback URLs for the approved Vercel preview and production domains;
avoid granting arbitrary deployment domains access. Configure preview and
production secrets/owner scopes separately. Do not rely on paid preview protection
as a replacement for application authentication.

## Foundation steps and historical status

| Step | Work | Exit evidence | Status |
| --- | --- | --- | --- |
| D01 / F02a | Authenticated read-only Python API, typed read model, pagination/filtering, health/readiness, Railway runtime files | Local contract/access/privacy/error tests; real W48/W49 smoke; fail closed on absent/invalid credentials or data | Locally verified; image/hosting pending |
| D02 / F02b–F03 | Google owner sign-in and server-side frontend API loader | Verified allowlisted login, denied-account checks, no token in browser, API error/loading behavior | Code/local integration verified; live Google login pending OAuth setup |
| D03 / F06a | New Railway M3 service and private volume; securely seed verified read model | Hosted health/readiness, authenticated reads, denied reads, persistence/restart and one-replica checks | Hosted health/readiness and unauthenticated access protection verified; restart/persistence acceptance pending |
| D04 / F06b | Vercel preview with `frontend` root and server-only API configuration | Protected working URL; owner walkthrough; desktop/mobile/accessibility tests against hosted services | Production frontend Ready (user-verified); hosted report API connection pending |
| D05 / F02c–F04 | Durable jobs and recipient settings, exact reviewed workflow controls | Persistent job IDs/state, idempotency, recovery/restore fences, recipient boundaries and truthful outcomes | On hold |
| D06 / F07–F08 | Production promotion and operations | Working production URL, owner/monitoring/backups/restore/rollback and end-to-end acceptance | On hold |

D01 does not expose write routes, automatic sending, live connector status or a
public job queue. Complete one step's exit checks before moving to the next.
Track engineering checks, local behavior, hosted behavior and external delivery
separately. Deployment remains unfinished until the relevant hosted checks pass.

## Current implementation steps

| Step | Work | Status |
| --- | --- | --- |
| P01 | Public report projection, anonymous dashboard/permalinks, Google owner administration | Implemented and locally verified; production rollout pending |
| P02 | Visitor self-addressed report emails, persistent shared cap, duplicate/unknown recovery | Implemented and locally verified; delivery disabled until setup |
| P03 | Isolated visitor Gmail MCP lane and sender-side cap | Tested companion patch prepared; connector deployment pending |
| P04 | Manual public rollout followed by controlled live email acceptance | Documented in public-access-and-email.md; not executed |

See [implementation verification](../phase-reports/public-access-email-report.md).
The existing Railway config continues to work until January 1, 2027; track its
required Infrastructure-as-Code migration with the held operational work.

## D01 API contract (owner foundation)

The original owner `/v1/*` endpoints require `Authorization: Bearer <M3_API_TOKEN>` from a trusted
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

Vercel access update: the user authorized Vercel sign-in, and subsequent native Chrome inspection confirmed an existing signed-in session and the Priyank Hobby project dashboard at `vercel.com/priyank18`. No additional login or account connection was needed. The earlier Vercel sign-in dependency is resolved; Railway billing and application OAuth/API setup remain to be completed.

## OAuth and import preparation

Google Cloud is now on the selected owner account and My First Project. The
existing Desktop Client NL Project is unchanged. An additional Web application
client draft named M3 Review Pulse Web is prepared with local callback
`http://localhost:3003/api/auth/callback/google`; Create has not been submitted.
Creating the persistent OAuth credential requires confirmation at that step. Add
the Vercel callback only after the exact project URL is verified.

The Vercel import form is prepared for `m3-weekly-pulse-groww`, branch `main`,
root `frontend`, with Next.js detected. It has not been deployed. Automatic
approval review could not verify the Build and Output Settings control and
rejected opening it; existing Next.js defaults are retained. Railway was
rechecked and still displays a past-due subscription notice. No payment, new
service, credential creation, or deployment was performed.

## Hosted API verification — December 13, 2026

The supplied M3 service at
`https://m3-weekly-pulse-groww-production.up.railway.app` was checked directly:
`/healthz` returns 200/ok, `/readyz` returns 503/unavailable, and unauthenticated
`/v1/weeks` returns 401/UNAUTHORIZED. The application is deployed and protects
report reads; the selected snapshot is not yet available to its runtime.
Next: verify `/data` volume ownership/path, securely seed the validated local
`frontend/.data/dashboard.json` at `/data/service/dashboard.json`, confirm
readiness/authenticated reads, then configure Vercel's server-only API URL/token.
The frontend primary production domain was reported Ready by the user at
`https://m3-weekly-pulse-groww.vercel.app`; Google callback/NEXTAUTH_URL were
configured manually. Browser automation remains paused.

## Seeded API and frontend redeployment verification

The user uploaded the selected dashboard snapshot through authenticated SSH and
redeployed Vercel after setting its server-only API URL/token. Direct checks now
confirm Railway `/readyz` returns 200/ready, unauthenticated `/v1/weeks` returns
401, and the primary Vercel page returns the protected Google sign-in screen.
The hosted authenticated owner-dashboard walkthrough, volume restart persistence,
and durable jobs/delivery acceptance remain separate checks.

## Public rollout started — December 13, 2026

The verified public-access implementation is being prepared for the main-branch
release. Railway CLI access confirms project proud-enjoyment, the existing M3
service, one replica and its /data volume. A distinct private public-read token
is configured in Railway Production, with visitor email explicitly disabled.
These variable updates skipped deployment; the existing snapshot was preserved.
Vercel CLI authentication is required before matching Production configuration
and deployment. No new public deployment or live email is claimed at this point.

Vercel CLI device sign-in completed with the user's authorization. The verified
account can access the existing priyank18/m3-weekly-pulse-groww project, whose
Production branch is main and root directory is frontend. Its Production
public-read secret now matches Railway, and M3_PUBLIC_ORIGIN is the primary
HTTPS app origin. Existing Google owner authentication settings were retained.
The implementation commit is 9ba1bce; main-branch release and hosted verification
are the next checks. Local Vercel linkage and generated private credentials are
ignored by Git. Email delivery remains disabled.

## Public production acceptance — December 13, 2026

Main commit b2704a1 deployed successfully to Railway and Vercel. Live checks
confirmed API health/readiness 200, the public projection with two saved weeks
and no run/analysis/execution identifiers, anonymous dashboard and W49 report
pages returning 200, and an anonymous /admin sign-in screen. The public pages
contained no read token. The existing snapshot survived the service replacement.

The companion connector implementation and sender-profile verification fix were
pushed to its existing repository (9072c43, then 82147a8). Its latest engineering
suite has 153 passing tests. Both new private ledgers are provisioned on their
separate volumes, with the correct service-user ownership. Private visitor
credentials have been configured while M3 sending remains disabled pending
connector readiness and the controlled live acceptance test. Owner write gates
and Google sign-in settings remain unchanged.

## Live visitor email acceptance — December 13, 2026

The isolated connector is healthy at commit 82147a8 and its readiness check
verifies the exact approved Gmail sender. The owner account's existing compose
scope permits the profile read; no new Google permission or owner gate change
was required. M3 and Vercel Production now have matching private email credentials,
and visitor delivery is enabled with the persistent three-per-India-day limit.

One controlled W49 visitor request to the approved owner address returned a
queued receipt and subsequently SENT, backed by Gmail confirmation. The shared
quota decreased from three to two. Replaying the identical request returned the
same SENT receipt with no additional quota consumption. The connector and M3
ledgers each contain one confirmed delivery record. Both ledgers have consistent
private backups on their own volumes. M3 restart/persistence verification is next.
No claim of inbox receipt or independent semantic acceptance is made.

M3's explicit redeployment completed successfully. Subsequent live checks
confirmed readiness, the original SENT receipt, and two remaining shared slots.
The persistent queue and confirmed send therefore survived service replacement
without a second delivery. Public browsing and visitor email are enabled.
The next reset is midnight Asia/Kolkata; actual inbox receipt remains a user
check, separate from Gmail's confirmed sending. The broader completion backlog
remains on hold. Private secrets, receipt details and ledger backups are not in Git.
