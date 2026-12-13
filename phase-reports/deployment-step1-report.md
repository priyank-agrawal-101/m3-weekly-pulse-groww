# Deployment foundation — D01 and local D02

December 13, 2026. D01 authenticated read-only API is verified locally. D02
Google owner-login code and server-side API integration are implemented and
tested locally; actual Google sign-in still requires an OAuth client. No Railway
application service or Vercel deployment is claimed.

## Implemented behavior

- Python API serves typed reports, Google Play analytics, paginated/filterable
  evidence, recorded run history and a bounded dashboard bootstrap.
- A separate server credential protects data routes. Missing/weak configuration
  prevents startup; requests without credentials return 401. Liveness/readiness
  expose status only. Responses are private/no-store, with no browser CORS grant.
- The snapshot repository reads at most 8 MiB and validates scopes, count/share
  accounting, unique weeks/evidence and anonymous source text. Unknown fields are
  projected out; changed corrupt/missing data returns 503, not stale success.
- Railway container/config files contain code only and run a single non-root API
  process. Seeding the private volume and validating the container/host remain
  deployment tasks; Docker was unavailable in this environment.
- Next.js checks Google owner authentication before loading remote report data.
  Sign-in requires the Google provider, verified email and matching allowlisted
  user/profile addresses. The allowlist is rechecked for existing sessions.
  Actual owner configuration is stored in ignored private environment settings.
- The server-only frontend loader authenticates to the API, refuses redirects,
  limits streamed responses, times out requests and fails closed. Configured or
  Vercel-hosted remote mode never silently falls back to local review data.
- Local loopback snapshot mode remains available for the existing preview.
  The API has no job/write endpoint and does not publish/send or change gates.

## Verification

| Category | Result |
| --- | --- |
| Python engineering | 269 tests pass, including 23 API tests; Ruff/format and strict mypy pass across 49 source files. |
| Packaging | Python wheel builds successfully and includes API modules/entry point. Railway image build and hosted restart are not tested. |
| Real read-model validation | Both W48/W49 and 1,478 saved reviews pass; W49 has 793 Google Play reviews and six negative experience/support reviews. |
| Local HTTP | Health/readiness 200, unauthenticated dashboard 401, authenticated dashboard/evidence 200; evidence page size two retains total six. Bootstrap 451,366 bytes. One local smoke took 57.2 ms; this is not a production latency guarantee. |
| Frontend policy | Five unit tests pass for Google verified-owner policy, remote configuration, credential handling, API failures and response size. |
| Frontend/API integration | One test passes with real Next.js/Python processes and synthetic signed sessions: anonymous/non-owner denied, owner reads succeed, no service/session secret in HTML. No Google request occurs. |
| Existing UI | Ten desktop/mobile journey tests pass, including seven-screen accessibility scans. |
| Frontend build | TypeScript and Next.js production build pass; formatting passes. |
| External services | Actual Google login, Railway/Vercel hosting, volume persistence and live delivery remain unverified. |

## Next concrete setup

1. Configure a separate Google OAuth web client for frontend owner login, with
   OpenID/email/profile only. Use the exact callback
   `http://localhost:3003/api/auth/callback/google` for a local pilot and the
   approved Vercel preview callback later. Match `NEXTAUTH_URL` to the chosen
   origin. Add the owner as a test user if the consent application is in testing.
2. Put client ID/secret in ignored `frontend/.env.local` or hosting secrets;
   never paste secrets into chat or commit them. Verify actual approved/denied
   Google accounts before treating sign-in as accepted.
3. Connect Railway/Vercel account access, choose the new M3 service/project and
   private volume, securely seed the verified read model, then test hosted reads.
4. Connect the protected Vercel preview and validate the same journeys. Durable
   jobs and reviewed writes follow their existing guards, not frontend shortcuts.

See [deployment plan](../docs/deployment-plan.md) for the ordered steps and
[frontend setup](../frontend/README.md) for environment variables and checks.

## Hosting account inspection

The browser bridge was unavailable, so native Chrome was used for read-only
account inspection. Railway is signed in but shows a past-due subscription notice;
Vercel is signed out. Automatic approval review rejected the Vercel Google sign-in
action because approval for app-owner Google login did not authorize the separate
Vercel account connection. No payment, service configuration or deployment occurred.

Vercel follow-up: after explicit authorization to sign in, native Chrome showed an existing authenticated Vercel session and the Priyank Hobby project dashboard. Account access is verified; no deployment or OAuth-client setup was performed during this check.

OAuth preparation follow-up: the correct Google owner account and existing
Desktop Client NL Project were observed. The new Web application client draft
M3 Review Pulse Web has a localhost callback and is not submitted. The Vercel
frontend-only import is prepared, not deployed. Railway's past-due notice remains
visible. Automatic approval review rejected opening Vercel build settings because
it could not verify the UI control; no workaround was used.

Hosted API follow-up: direct HTTP verification of the user-supplied Railway URL
confirmed health 200, readiness 503 and unauthenticated report access 401.
Report data seeding/read permissions and hosted authenticated reads remain to be
verified; no credential or private snapshot was transmitted in these checks.

Hosted read-model follow-up: after the user’s SSH upload and Vercel environment
update/redeployment, direct checks confirm readiness 200, denied unauthenticated
report access 401, and a responding protected frontend sign-in screen. Hosted
owner-session report loading has not yet been independently observed.
