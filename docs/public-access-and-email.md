# Public reports and visitor email delivery

Implemented on December 13, 2026. Public browsing is deployed and verified;
current email rollout status is recorded in the deployment plan. The earlier completion backlog
is on hold; the narrow visitor-email queue is included in this change.

## Access and behavior

- `/` exposes the report dashboard without Google login.
- `/reports/2026-W49` and equivalent saved-week URLs open that weekly report.
- `/admin` requires the existing verified Google owner allowlist. Run history,
  Settings, private document links and visitor delivery history stay here.
- Visitors enter one email address. No CAPTCHA or visitor sign-in is required.
  A typed address is not proof of mailbox ownership.
- Emails contain the exact displayed canonical Markdown report and its public
  permalink. No Google Doc is created or shared by this flow.
- Three slots are shared across all visitors per `Asia/Kolkata` calendar day.
  Queued, in-flight, uncertain and confirmed requests occupy slots. Midnight is
  18:30 UTC; the limit is not a rolling 24-hour window.
- Recipient matching is case-insensitive, without stripping Gmail dots or plus
  aliases. Recipient/report-version duplicates reuse the same daily receipt.
  Confirmed reports may be requested again the following day. Unresolved sends
  block a duplicate across days until reconciled.
- Unstarted requests expire at midnight rather than silently using tomorrow's
  allowance. The connector independently checks the day immediately before
  provider dispatch. The cap bounds sending attempts, not arrival time in inboxes.

The public payload excludes run records, execution/analysis identifiers, provider
diagnostics, recipient details and private Docs links. Backend credentials remain
server-only. Public reads cannot authorize administration or email writes.

## Interfaces and persistence

| Interface | Authorization | Behavior |
| --- | --- | --- |
| `GET /v1/public/dashboard` | `M3_PUBLIC_READ_TOKEN` | Sanitized report/analytics bootstrap with report hashes |
| `GET /v1/public/email` | `M3_PUBLIC_EMAIL_TOKEN` | Availability, shared remaining quota and next IST reset |
| `POST /v1/public/email` | `M3_PUBLIC_EMAIL_TOKEN` | One recipient, week, exact report version and request UUID |
| `GET /v1/public/email/{receipt}` | `M3_PUBLIC_EMAIL_TOKEN` | Opaque receipt/state; no recipient or message content |
| `GET /v1/email-deliveries` | Existing `M3_API_TOKEN` | Owner-only recent delivery metadata |
| `/api/report-email` and receipt subroute | Public Next.js proxy | Same-origin POST validation and server-side credential use |
| `/m3/mcp` on Workspace connector | Separate visitor MCP token | Only readiness, exact report sending and operation status |

The M3 ledger is separate from the CLI's historical report-key Gmail tables.
Atomic SQLite transactions reserve at most three slots and deduplicate requests.
The worker marks dispatch before making a provider call; restart converts an
in-flight record to unknown and reconciles its existing connector operation.
Unknown/not-found status is never proof that it is safe to send again.

M3 and the connector keep separate durable ledgers on their respective volumes.
The connector enforces its own three-dispatch cap and duplicate fence before
Gmail, without changing owner tool scopes, write gates or recipient allowlists.
Both refuse to recreate missing database files automatically. One M3 replica and
one worker are required; a process lock prevents two workers using the same volume.
Completed records are purged after 30 days; unresolved records remain. Recipient
addresses and canonical bodies are private in the M3 volume, never application
logs. The connector stores only recipient HMACs and operation metadata.

## Manual rollout: public reading first

1. Deploy this M3 API change to Railway with the existing snapshot volume and one
   replica. Keep `M3_PUBLIC_EMAIL_ENABLED=false`.
2. Generate a new strong `M3_PUBLIC_READ_TOKEN` privately and set the same value
   in Railway and Vercel Production. It must differ from `M3_API_TOKEN`.
3. Retain existing Vercel `M3_API_URL`, `M3_API_TOKEN`, `NEXTAUTH_URL`, Google client,
   session secret and `M3_OWNER_EMAILS=priyank0993@gmail.com`. Set
   `M3_PUBLIC_ORIGIN=https://m3-weekly-pulse-groww.vercel.app`.
4. Deploy the frontend. Verify anonymous `/` and `/reports/2026-W49`, Google owner
   `/admin`, and denied non-owner administration. The Google callback remains
   `/api/auth/callback/google`; no additional Gmail scopes are added to frontend login.
5. Confirm public responses contain no run identifiers, private Docs links, API
   tokens or recipients. Email should display unavailable while disabled.

Keep Preview configuration separate. Do not attach Preview to Production email
credentials or its ledgers. Local snapshot mode remains available with
`M3_API_URL` unset; deliberate local API tests use `M3_API_ALLOW_LOCAL=true` only.

## Manual rollout: enable email separately

The companion implementation is in
[`deploy/workspace-report-email.patch`](../deploy/workspace-report-email.patch),
against Workspace commit `0ce5bbcbf288239949f498a0ecb398c41e3c2943`. Apply it in a
separate checkout of `priyank-agrawal-101/google-workspace-mcp`, verify it, commit
there and deploy that service. The implementation and sender-profile fix have since been pushed there; the
patch still applies against the recorded original base.

```sh
git apply --check '/absolute/path/to/m3-weekly-pulse-groww/deploy/workspace-report-email.patch'
git apply '/absolute/path/to/m3-weekly-pulse-groww/deploy/workspace-report-email.patch'
npm ci
npm run typecheck
npx eslint src/m3-report-email.ts src/http/server.ts tests/unit/m3-report-email.test.ts
npm test
npm run build
```

Configure these **private connector variables**, without altering owner gates:

| Variable | Value |
| --- | --- |
| `M3_VISITOR_EMAIL_ENABLED` | `true` only after ledger provisioning and account verification |
| `M3_VISITOR_MCP_TOKEN` | New 32 random bytes in base64url; distinct from existing MCP/admin tokens |
| `M3_VISITOR_HASH_SECRET` | Stable private random secret, at least 32 characters |
| `M3_VISITOR_PUBLIC_ORIGIN` | `https://m3-weekly-pulse-groww.vercel.app` |
| `M3_VISITOR_SENDER_EMAIL` | `priyank0993@gmail.com`; readiness verifies the connected Gmail identity, using the compose-authorized profile read when token information omits email |
| `M3_VISITOR_DB` | New file on the existing connector's own persistent volume |

Provision the new connector file once, with visitor delivery still disabled, from
its built image. Supply an absolute private volume path through the variable:

```sh
node --input-type=module -e 'import {initializeVisitorStore} from "./dist/m3-report-email.js"; initializeVisitorStore(process.env.M3_VISITOR_DB);'
```

The existing Google authorization must support Gmail send or compose. A missing
scope/account mismatch is an explicit setup dependency; readiness does not send
anything. The visitor feature has an independent enable flag. Existing global
owner dry-run and write gates remain unchanged.

On the **M3 Railway API**, provision its new ledger once as UID 10001 on its own
volume (an SSH root shell must subsequently give the file/parent to that UID):

```sh
python -m groww_pulse.api.delivery /data/service/public-delivery.sqlite3
chown 10001:10001 /data/service/public-delivery.sqlite3
chmod 600 /data/service/public-delivery.sqlite3
```

Then configure:

| Location | Variable | Value |
| --- | --- | --- |
| Railway + Vercel | `M3_PUBLIC_EMAIL_TOKEN` | Matching new strong token, distinct from read/owner tokens |
| Railway | `M3_DELIVERY_DB` | `/data/service/public-delivery.sqlite3` |
| Railway | `M3_EMAIL_HASH_SECRET` | Stable private secret of at least 32 characters |
| Railway | `M3_REPORT_MCP_URL` | `https://google-workspace-mcp-production-2af8bdc2.up.railway.app/m3/mcp` |
| Railway | `M3_REPORT_MCP_TOKEN` | Matching connector `M3_VISITOR_MCP_TOKEN` |
| Railway | `M3_PUBLIC_EMAIL_ENABLED` | `true` after the connector is ready |

Never rotate HMAC secrets without a ledger migration; matching would change.
Enabled M3 startup checks connector readiness and refuses to start with missing
storage, wrong sender authorization or a missing capability. Reserve a controlled
live test for the owner's address; it consumes one of that day's three slots.
Confirm Gmail's sent result, the receipt and counter, then restart and verify
the used slot persists. No live mail was sent during engineering tests. A separately authorized
production acceptance test has since confirmed one W49 send; see the deployment plan.

## Failure, backup and rollback

- Disable `M3_PUBLIC_EMAIL_ENABLED` to stop new visitor sending independently of
  public report reading. Disable the connector visitor flag as well for a complete
  delivery shutdown. Stop/drain the worker before changing storage.
- Preserve and back up both private ledgers with consistent SQLite backups. Never
  replace either ledger with an empty file to clear an error or counter.
- Restore only with sending disabled; reconcile missing/unknown operations against
  the connector and Gmail before re-enabling. A stale backup cannot establish unused
  capacity. If both ledgers are restored backwards, automated duplicate guarantees
  cannot reconstruct erased history.
- A connector-confirmed send can reconcile a lost API response automatically.
  A Gmail outcome that remains uncertain requires owner investigation; do not retry
  using a new operation key or delete its reservation.
- Track readiness, queue/unknown counts and failures without message bodies,
  recipient addresses or credentials. Google confirmation establishes sending,
  not inbox receipt.

Remaining scheduled refresh, owner bulk controls, persistent owner settings,
independent quality acceptance and broader operational finalization are **on hold**.
